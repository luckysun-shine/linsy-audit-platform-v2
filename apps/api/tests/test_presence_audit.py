import re
from datetime import date, datetime, time
from decimal import Decimal

import pytest

from app.api.v2 import presence as presence_api
from app.services.presence_audit import bundle as presence

DAY = date(2026, 12, 10)


def at(hour, minute=0, second=0):
    return datetime(2026, 12, 10, hour, minute, second)


class FakeConn:
    def __init__(self, tables=None):
        self.tables = tables or {}
        self.rows = []
        self.writes = []
        self.commits = 0

    def cursor(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def execute(self, sql, params=None):
        if sql.lstrip().upper().startswith(("INSERT", "DELETE")):
            self.writes.append(params)
            return
        if sql.startswith("SHOW COLUMNS"):
            self.rows = [{"Field": "id"}]
            return
        table = re.search(r"FROM\s+([a-z_]+)", sql).group(1)
        self.rows = list(self.tables.get(table, []))

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return self.rows

    def commit(self):
        self.commits += 1

    def close(self):
        pass


def seg(index, stype, track="observed", **extra):
    return {
        "segment_id": f"S{index}", "employee_no": "E1", "biz_date": DAY, "seq_no": index,
        "segment_type": stype, "track": track, "start_time": at(8 + index % 10), "end_time": at(8 + index % 10, 30),
        "label": f"08:00 {stype}", "place_name": "总部", **extra,
    }


def warehouse():
    types = [
        ("travel_request", "declared"), ("shift", "declared"), ("punch", "observed"), ("vehicle", "support"),
        ("field_out", "declared"), ("leave", "declared"), ("desk_session", "observed"), ("on_site", "observed"),
        ("flight", "support"), ("train", "support"), ("taxi", "support"), ("hotel", "support"), ("other", "other"),
    ]
    segments = [seg(i, stype, track, source_record_id=f"R{i}") for i, (stype, track) in enumerate(types)]
    segments[0]["source_record_id"] = "T1"
    segments[6]["label"] = "终端 09:00–10:00"
    segments[7].update(start_time=at(9), end_time=at(9))
    segments.append(seg(20, "on_site", start_time=at(9, 0, 30), end_time=at(9, 0, 30), source_record_id="R20"))
    segments.append(seg(21, "other", start_time=None, end_time=None, label="", source_system="custom"))
    return FakeConn({
        "etl_batch_log": [{"finished_at": at(23)}],
        "dws_employee_day": [
            {"employee_no": "E1", "biz_date": DAY, "org_name": "总部/产品中心", "expect_type": "travel",
             "travel_city": "上海", "travel_request_no": "T1", "companions_text": "同行1人",
             "punch_in_time": at(9), "punch_out_time": at(18), "trajectory_pattern": "base_during_travel",
             "face_pass_count": 2, "session_bound": 1, "remote_session": 1, "punch_count": 2,
             "ticket_link_status": "linked", "n": 3, "d1": DAY, "d2": "2026-12-10"},
            {"employee_no": "E2", "biz_date": DAY, "org_name": "产品中心", "expect_type": "leave",
             "mark_text": "异常；待核", "trajectory_pattern": "custom"},
            {"employee_no": "E3", "biz_date": DAY, "org_name": None, "expect_doc_no": "早班"},
        ],
        "dws_trajectory_segment": segments,
        "dws_trajectory_mark": [{"employee_no": "E1", "biz_date": DAY, "title": "差旅期间在岗"}],
        "app_trajectory_note": [{"note_id": "N1", "employee_no": "E1", "biz_date": DAY, "author_id": "a",
                                 "content": "已核", "created_at": at(10)}],
        "v_ods_travel_request": [
            {"request_no": "T1", "start_date": "2026-12-10", "end_date": "2026-12-11",
             "start_time": "2026-12-10 08:00:00", "end_time": "2026-12-11 18:00:00", "depart_city": "佛山", "dest_city": "上海"},
            {"request_no": "T1", "start_date": "2026-12-12", "end_date": "2026-12-12"},
        ],
        "ods_face_pass": [{"source_record_id": "R7"}],
        "dwd_work_session": [{"session_id": "R6", "employee_no": "E1", "biz_date": DAY, "remote_flag": "no",
                              "terminal_ip": "10.0.0.8", "mac_addr": "AA:BB:CC:DD:EE:FF",
                              "terminal_name": "PC-01", "terminal_user": "desk-user", "asset_no": "A1"}],
        "dim_employee": [{"ym": "202612", "l1": "产品中心", "cnt": 5}, {"ym": "", "l1": "x", "cnt": 1}],
    })


def test_presence_helpers(monkeypatch):
    monkeypatch.setenv("PRESENCE_DATABASE_URI", "mysql://user:p%40ss@db:3307/x")
    config = presence.presence_db_config()
    assert (config["host"], config["port"], config["password"]) == ("db", 3307, "p@ss")
    monkeypatch.delenv("PRESENCE_DATABASE_URI")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MYSQL_HOST", "local")
    assert presence.presence_db_config()["host"] == "local"

    assert presence.json_default(at(1)) == "2026-12-10 01:00:00"
    assert presence.json_default(DAY) == "2026-12-10"
    assert presence.json_default(time(1, 2, 3)) == "01:02:03"
    assert presence.json_default(Decimal("1.5")) == 1.5
    assert presence.json_default(b"x") == "x"
    with pytest.raises(TypeError):
        presence.json_default(object())

    assert presence.org_l1(",") == "未分部门"
    assert presence.org_l1("财务部,一组") == "财务部"
    assert [presence.fmt_hm(v) for v in (None, "2026-12-10 08:01:02", "08:00", at(8))] == ["", "08:01", "08:00", "08:00"]
    assert presence.fmt_hms("2026-12-10 08:01:02") == "08:01:02"
    assert presence.fmt_hms("2026-12-10 08:01") == "08:01:00"
    assert presence.fmt_hms("08:00") == "08:00"
    assert presence.fmt_range(at(0), at(23, 59)) == "全天"
    assert presence.fmt_range(at(8), at(8)) == "08:00:00"
    assert presence.upgrade_label_hms("", "x", "", "") == ""
    assert presence._hms_to_sec("") is None
    assert presence._hms_to_sec("aa:bb:cc") is None
    assert presence._hms_to_sec("99:99:99") is None
    assert presence.plate_mask(None) == "—"
    assert presence.plate_mask("AB") == "AB"
    assert presence.plate_mask("粤A12345") == "粤A·12***"
    assert presence.restore_plate_in_label("08:23 粤E·06*** 入场", "粤E06F17") == "08:23 粤E06F17 入场"
    assert presence.restore_plate_in_label("08:23 粤E06F17 入场", "粤E06F17") == "08:23 粤E06F17 入场"

    for stype, labels in (("vehicle", ("入场", "出场", "停")), ("punch", ("上班", "下班", "卡"))):
        assert [presence._dedup_key({"segmentType": stype, "label": label})[1] for label in labels] == ["in", "out", "unk"]

    merged = presence.dedup_segments([
        {"segmentType": "on_site", "sortTime": "09:00:00", "sourceId": "1"},
        {"segmentType": "on_site", "sortTime": "09:00:20", "sourceId": "2", "hasPhoto": True},
    ])
    assert len(merged) == 1 and merged[0]["sourceId"] == "2"

    doc = presence.format_travel_doc([
        {"request_no": "T", "start_date": "2026-12-01", "end_date": "2026-12-02"},
        {"request_no": "T", "start_date": "2026-12-03", "end_date": "2026-12-04"},
    ])
    assert ["*开始时间（最早）", "2026-12-01"] in doc["fields"]


def test_build_bundle():
    result = presence.build_bundle(warehouse(), "2026-12-10", "2026-12-10")
    first, second, third = result["ROWS"]
    assert first["expectText"] == "差旅 · 上海 · T1 · 12-10 08:00 ~ 12-11 18:00 · 同行1人"
    assert "(×2)" in first["trajectory"]
    assert "打车 1" in first["signal"] and "酒店 1" in first["signal"]
    assert first["notes"][0]["content"] == "已核"
    assert first["terminalIps"] == ["10.0.0.8"]
    assert "10.0.0.8" in first["signal"]
    session_seg = next(item for item in first["segments"]["timeline"] if item.get("segmentType") == "desk_session")
    assert session_seg["terminalIp"] == "10.0.0.8"
    assert session_seg["terminalUser"] == "desk-user"
    assert second["marks"] == ["异常", "待核"] and second["trajectory"] == "全天无实迹信号"
    assert third["expectText"] == "在岗 · 早班"
    assert result["orgs"] == ["产品中心"]
    product = next(item for item in result["ORG_DAYS"] if item["org"] == "产品中心")
    assert product["person_day"] == 2 and product["with_vehicle"] == 1

    conn = warehouse()
    conn.tables["etl_batch_log"] = []
    conn.tables["dim_employee"] = []
    fallback = presence.build_bundle(conn, "2026-12-10", "2026-12-10")
    assert fallback["orgs"][0] == "产品中心"
    assert "无完成时间" in fallback["BATCH_LABEL"]

    plated = warehouse()
    plated.tables["dws_trajectory_segment"][3].update(
        source_record_id="341",
        label="08:23 粤E·06*** 入场 · 侧门入口2（旁证）",
    )
    plated.tables["stg_parking_access"] = [{"stg_id": 341, "plate_no": "粤E06F17"}]
    restored = presence.build_bundle(plated, "2026-12-10", "2026-12-10")
    assert "粤E06F17" in restored["ROWS"][0]["trajectory"]
    assert "粤E·06***" not in restored["ROWS"][0]["trajectory"]


@pytest.mark.parametrize("source,table,row,kind", [
    ("人脸", "stg_door_open", {"stg_id": 1, "gate_name": "东门入口", "image_url": "photo"}, "人脸通行"),
    ("终端", "dwd_work_session", {"session_id": "1", "biz_date": DAY, "employee_no": "E1", "asset_no": "A",
                                 "terminal_ip": "8.8.8.8", "mac_addr": "AA:BB", "terminal_name": "PC-01",
                                 "remote_flag": "no", "terminal_user": "desk-user"}, "终端会话"),
    ("车辆", "stg_parking_access", {"stg_id": 1, "plate_no": "粤A12345"}, "车辆旁证"),
    ("差旅申请", "v_ods_travel_request", {"request_no": "1"}, "差旅申请"),
    ("机票", "v_dwd_air_order", {"order_no": "1"}, "机票订单"),
    ("火车票", "v_dwd_train_order", {"order_no": "1"}, "火车票订单"),
    ("打车", "v_dwd_taxi_order", {"order_no": "1", "from_poi": "酒店门口", "to_poi": "园区"}, "打车订单"),
    ("酒店", "v_dwd_hotel_order", {"order_no": "1", "room_type": "大床"}, "酒店订单"),
    ("打卡", "ods_attendance_punch", {"source_record_id": "1", "employee_no": "E1", "punch_type": "in", "punch_time": at(8, 30), "biz_date": DAY}, "打卡"),
    ("外出", "ods_campus_out", {"source_record_id": "1", "employee_no": "E1", "event_kind": "out", "event_time": at(12), "biz_date": DAY}, "外出"),
])
def test_source_docs(source, table, row, kind):
    conn = FakeConn({table: [row], "ods_endpoint_event": [{"terminal_ip": "8.8.8.8", "remote_flag": "yes"}]})
    doc = presence.fetch_source_doc(conn, source, "1")
    assert doc["type"] == kind
    if source == "人脸":
        assert doc["hasPhoto"] is True
        assert doc["photoId"] == "1"
        assert ["抓拍照片", "见上方预览，可点开原图"] in doc["fields"]
    else:
        assert "photo" not in str(doc)
    if source == "车辆":
        assert ["车牌号码", "粤A12345"] in doc["fields"]
    if source == "打车":
        assert ["上车地点", "酒店门口"] in doc["fields"]
        assert ["下车地点", "园区"] in doc["fields"]
    if source == "终端":
        assert ["终端登录 IP", "8.8.8.8"] in doc["fields"]
        assert ["MAC 地址", "AA:BB"] in doc["fields"]
        assert ["终端名", "PC-01"] in doc["fields"]
    assert presence.fetch_source_doc(FakeConn(), source, "1") is None


def test_source_doc_edges():
    conn = FakeConn()
    assert presence.fetch_source_doc(conn, "人脸", "") is None
    assert presence.fetch_source_doc(conn, "人脸", "FP-x") is None
    assert presence.fetch_source_doc(conn, "车辆", "x") is None
    assert presence.fetch_source_doc(conn, "未知", "1") is None
    shift_conn = FakeConn({
        "ods_shift_schedule": [{
            "employee_no": "E1", "schedule_date": DAY, "shift_name": "上班",
            "plan_start": at(8, 45), "plan_end": at(18, 15), "source_record_id": "E1|2026-12-10|S1",
        }],
    })
    assert presence.fetch_source_doc(shift_conn, "排班", "上班", "E1", "2026-12-10")["type"] == "排班"
    leave_conn = FakeConn({
        "ods_shift_schedule": [{
            "employee_no": "E1", "schedule_date": DAY, "shift_name": "休息",
            "plan_start": at(0), "plan_end": at(23, 59), "source_record_id": "休息",
        }],
    })
    assert presence.fetch_source_doc(leave_conn, "请假", "休息", "E1", "2026-12-10")["type"] == "请假"
    photo_conn = FakeConn({"stg_door_open": [{"stg_id": 1, "image_url": "https://open.ys7.com/a.jpg"}]})
    assert presence.lookup_face_photo_url(photo_conn, "FP-1") == "https://open.ys7.com/a.jpg"
    assert presence.lookup_face_photo_url(FakeConn(), "1") == ""
    assert presence.photo_url_allowed("https://open.ys7.com/a.jpg")
    assert not presence.photo_url_allowed("https://example.com/a.jpg")
    assert presence.classify_ip_note(conn, "")[0] == "未知（无IP）"
    assert presence.classify_ip_note(conn, "10.0.0.1")[0] == "是（内网）"
    hit = FakeConn({"dim_intranet_ip": [{"site_name": "总部", "ip_pattern": "8.8.8.8"}]})
    assert "总部" in presence.classify_ip_note(hit, "8.8.8.8")[1]


def test_presence_loaders(monkeypatch):
    conn = warehouse()
    conn.tables["app_data_issue"] = [{"id": 1, "day": DAY}]
    monkeypatch.setattr(presence, "connect", lambda: conn)
    assert presence.health()["status"] == "UP"
    slim = presence.load_bundle()
    assert slim["dateFrom"] == "2026-12-04"
    assert slim["ROWS"][0]["segments"]["timeline"] == []
    assert presence.load_day_timeline("E1", "2026-12-10")["timeline"]
    empty = warehouse()
    empty.tables["dws_trajectory_segment"] = []
    empty.tables["ods_attendance_punch"] = [{
        "employee_no": "E1", "biz_date": DAY, "punch_time": at(8, 30, 22),
        "punch_type": "in", "source_record_id": "E1|2026-12-10|in", "site_code": None,
    }]
    empty.tables["ods_shift_schedule"] = [{
        "employee_no": "E1", "schedule_date": DAY, "shift_name": "上班",
        "plan_start": at(8, 45), "plan_end": at(18, 15), "source_record_id": "上班",
    }]
    empty.tables["ods_campus_out"] = []
    empty.tables["ods_face_pass"] = []
    monkeypatch.setattr(presence, "connect", lambda: empty)
    fallback = presence.load_day_timeline("E1", "2026-12-10")["timeline"]
    assert any(item["source"] == "打卡" for item in fallback)
    monkeypatch.setattr(presence, "connect", lambda: conn)
    with pytest.raises(ValueError):
        presence.load_bundle("2026-12-10", "2026-12-01")
    with pytest.raises(ValueError):
        presence.load_bundle("2026-10-01", "2026-12-01")
    assert presence.load_source_doc("差旅申请", "T1")["type"] == "差旅申请"
    assert presence.add_note("E1", "2026-12-10", " 备注 ", "a")["content"] == "备注"
    presence.delete_note("N1")
    assert conn.commits == 2
    for args in (("", "d", "c", "a"), ("E1", "d", "x" * 501, "a")):
        with pytest.raises(ValueError):
            presence.add_note(*args)
    with pytest.raises(ValueError):
        presence.delete_note("")
    assert presence.list_data_issues() == [{"id": 1, "day": "2026-12-10"}]

    def down():
        raise OSError("down")

    monkeypatch.setattr(presence, "connect", down)
    assert presence.health()["status"] == "DOWN"


def test_presence_api(client, auth_headers, monkeypatch):
    conn = warehouse()
    monkeypatch.setattr(presence, "connect", lambda: conn)
    base = "/api/v2/presence"
    assert client.get(f"{base}/health", headers=auth_headers).status_code == 200
    bundle = client.get(f"{base}/bundle?from=2026-12-10&to=2026-12-10", headers=auth_headers)
    assert bundle.status_code == 200
    assert bundle.get_json()["data"]["ROWS"][0]["segments"]["timeline"]
    slim = client.get(f"{base}/bundle?from=2026-12-10&to=2026-12-10&includeSegments=0", headers=auth_headers)
    assert slim.status_code == 200
    assert slim.get_json()["data"]["ROWS"][0]["segments"]["timeline"] == []
    timeline = client.get(f"{base}/day-timeline?employeeNo=E1&date=2026-12-10", headers=auth_headers)
    assert timeline.status_code == 200
    assert timeline.get_json()["data"]["timeline"]
    assert client.get(f"{base}/day-timeline", headers=auth_headers).status_code == 422
    assert client.get(f"{base}/bundle?from=2026-12-11&to=2026-12-10", headers=auth_headers).status_code == 422
    assert client.get(f"{base}/source-doc", headers=auth_headers).status_code == 422
    assert client.get(f"{base}/source-doc?source=差旅申请&id=T1", headers=auth_headers).status_code == 200
    assert client.get(f"{base}/source-doc?source=未知&id=1", headers=auth_headers).status_code == 404
    assert client.get(f"{base}/face-photo", headers=auth_headers).status_code == 422
    monkeypatch.setattr(presence_api, "load_face_photo", lambda _id: None)
    assert client.get(f"{base}/face-photo?id=1", headers=auth_headers).status_code == 404
    monkeypatch.setattr(presence_api, "load_face_photo", lambda _id: (b"\xff\xd8fake", "image/jpeg"))
    photo = client.get(f"{base}/face-photo?id=1", headers=auth_headers)
    assert photo.status_code == 200
    assert photo.data.startswith(b"\xff\xd8")
    note = {"employeeNo": "E1", "bizDate": "2026-12-10", "content": "备注"}
    assert client.post(f"{base}/notes", json=note, headers=auth_headers).status_code == 201
    assert client.post(f"{base}/notes", json={}, headers=auth_headers).status_code == 422
    assert client.delete(f"{base}/notes/N1", headers=auth_headers).status_code == 200
    assert client.get(f"{base}/data-issues", headers=auth_headers).status_code == 200

    def invalid(*_):
        raise ValueError("bad")

    monkeypatch.setattr(presence_api, "delete_note", invalid)
    assert client.delete(f"{base}/notes/N1", headers=auth_headers).status_code == 422
    monkeypatch.undo()

    def down():
        raise OSError("down")

    monkeypatch.setattr(presence, "connect", down)
    for method, path in (("get", "bundle"), ("get", "day-timeline?employeeNo=E1&date=2026-12-10"),
                         ("get", "source-doc?source=a&id=1"), ("post", "notes"),
                         ("delete", "notes/N1"), ("get", "data-issues")):
        response = getattr(client, method)(f"{base}/{path}", json=note, headers=auth_headers)
        assert response.status_code == 503
