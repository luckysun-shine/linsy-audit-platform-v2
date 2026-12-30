import io
import json
from datetime import datetime

from openpyxl import Workbook

from app.api.v2 import presence as presence_api
from app.services.presence_audit import staging_import as staging


def workbook_bytes(rows, start_row=1):
    wb = Workbook()
    ws = wb.active
    for offset, row in enumerate(rows):
        for col, value in enumerate(row, start=1):
            ws.cell(start_row + offset, col, value)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_parse_and_keys():
    door = staging.parse_door(
        workbook_bytes(
            [
                ["姓名", "工号"],
                ["张三", "E1", "P1", "总部", datetime(2026, 12, 10, 9, 0, 0), "东门入口"],
                [None, "skip"],
            ]
        )
    )
    assert len(door) == 1
    assert staging.row_key("door", door[0]) == "E1|2026-12-10 09:00:00|东门入口"
    assert staging.collect_dates("door", door) == {"2026-12-10"}

    csv_text = "员工账号,用户姓名,用户目录,终端名,终端备注名,终端用户名,设备标识码,终端分组,终端IP,MAC地址,行为,操作时间\nE1,张三,总部,PC1,,e1,FP1,组,10.0.0.1,aa,解锁,2026-11-18 08:01:02\n"
    endpoint = staging.parse_endpoint(csv_text.encode("gb18030"))
    assert endpoint[0][6] == "FP1"
    assert staging.row_key("stg_endpoint_event", endpoint[0]).startswith("FP1|")

    parking_header = [None] * 25
    parking_row = [None] * 25
    parking_row[2] = "粤A12345"
    parking_row[5] = datetime(2026, 12, 1, 8, 0, 0)
    parking_row[12] = datetime(2026, 12, 1, 18, 0, 0)
    parking_row[19] = 12.5
    parking_row[24] = "F001"
    parking = staging.parse_parking(workbook_bytes([["title"], parking_header, parking_row], start_row=1))
    assert parking[0][16] == "F001"
    assert staging.row_key("parking", parking[0]) == "FLOW|F001"

    permit_row = [None] * 11
    permit_row[0] = "张三"
    permit_row[2] = "粤A12345,粤B88888"
    permit_row[6] = "2026-12-17至2036-12-17"
    permits = staging.parse_permit(workbook_bytes([["title"], [None] * 11, permit_row]))
    assert [row[2] for row in permits] == ["粤A12345", "粤B88888"]
    assert staging.resolve_source("stg_vehicle_permit") == "permit"
    assert staging.parse_warehouse_range("2026-12-15", "2026-12-16") == ("2026-12-15", "2026-12-16")
    try:
        staging.parse_warehouse_range("2026-12-16", "2026-12-15")
        assert False
    except ValueError as exc:
        assert "结束日期" in str(exc)


def test_parse_rejects_unknown_source():
    try:
        staging.resolve_source("stg_other")
        assert False
    except ValueError as exc:
        assert "不支持" in str(exc)


def test_import_and_compact_only_update_staging():
    import inspect

    import_src = inspect.getsource(staging._run_import_job)
    compact_src = inspect.getsource(staging._run_compact_job)
    warehouse_src = inspect.getsource(staging._run_warehouse_job)
    for src in (import_src, compact_src):
        assert "sp_promote_stg_to_ods" not in src
        assert "sp_refresh_dims" not in src
        assert "sp_build_employee_day" not in src
        assert "DELETE FROM" not in src
    assert "reset_ods_snapshot" in warehouse_src
    assert "sp_promote_stg_to_ods" in warehouse_src


def test_job_message_keeps_rebuild_progress():
    dumped = staging._dump(
        {
            "source": "endpoint",
            "mode": "full",
            "filename": "endpoint.csv",
            "step": "底表已导入，正在重算 2026-10-20（3/18）",
            "parsed": 12,
            "inserted": 12,
            "deleted": 572568,
            "after": 12,
            "current": 3,
            "total": 18,
            "percent": 62,
            "currentDate": "2026-10-20",
            "rebuild": True,
            "rebuildTotal": 18,
            "heartbeatAt": "2026-12-29 19:20:00",
            "noise": "x" * 1200,
        }
    )
    payload = json.loads(dumped)
    assert payload["step"].startswith("底表已导入")
    assert payload["total"] == 18
    assert payload["percent"] == 62
    assert payload["rebuildTotal"] == 18
    assert staging.JOB_DB_TIMEOUT_SEC >= 2 * 3600


def test_staging_api(client, auth_headers, monkeypatch):
    overview = {
        "sources": [{"key": "door", "label": "开门记录", "table": "stg_door_open", "accept": [".xlsx"], "hint": "", "rowCount": 2, "batchCount": 1}],
        "jobs": [],
        "running": False,
    }
    monkeypatch.setattr(staging, "list_sources", lambda: overview)
    monkeypatch.setattr(staging, "get_job", lambda job_id: {"id": job_id, "status": "success", "step": "导入完成"} if job_id == "I1" else None)
    monkeypatch.setattr(
        staging,
        "start_import_job",
        lambda **kwargs: {"id": "I1", "status": "running"},
    )
    monkeypatch.setattr(staging, "start_compact_job", lambda actor: {"id": "C1", "status": "running"})
    monkeypatch.setattr(staging, "start_warehouse_job", lambda **kwargs: {"id": "W1", "status": "running"})

    base = "/api/v2/presence/staging"
    assert client.get(base).status_code == 401
    assert client.get(base, headers=auth_headers).get_json()["data"]["sources"][0]["table"] == "stg_door_open"
    assert client.get(f"{base}/jobs/I1", headers=auth_headers).status_code == 200
    assert client.get(f"{base}/jobs/missing", headers=auth_headers).status_code == 404
    assert client.post(f"{base}/import", headers=auth_headers).status_code == 422

    data = {
        "source": "door",
        "mode": "incremental",
        "file": (io.BytesIO(b"xlsx"), "door.xlsx"),
    }
    created = client.post(f"{base}/import", data=data, headers=auth_headers, content_type="multipart/form-data")
    assert created.status_code == 202
    assert created.get_json()["data"]["id"] == "I1"
    compact = client.post(f"{base}/compact", headers=auth_headers)
    assert compact.status_code == 202
    warehouse = client.post(
        f"{base}/warehouse",
        json={"action": "full", "dateFrom": "2026-12-15", "dateTo": "2026-12-16"},
        headers=auth_headers,
    )
    assert warehouse.status_code == 202
    assert warehouse.get_json()["data"]["id"] == "W1"

    def bad_source(**kwargs):
        raise ValueError("不支持的底表类型")

    monkeypatch.setattr(staging, "start_import_job", bad_source)
    bad = client.post(
        f"{base}/import",
        data={"source": "x", "mode": "full", "file": (io.BytesIO(b"x"), "door.xlsx")},
        headers=auth_headers,
        content_type="multipart/form-data",
    )
    assert bad.status_code == 422

    def busy(_actor):
        raise RuntimeError("已有底表导入任务在执行，请等当前任务结束")

    monkeypatch.setattr(staging, "start_compact_job", busy)
    assert client.post(f"{base}/compact", headers=auth_headers).status_code == 409

    def bad_action(**kwargs):
        raise ValueError("不支持的仓更新动作")

    monkeypatch.setattr(staging, "start_warehouse_job", bad_action)
    assert client.post(f"{base}/warehouse", json={"action": "noop"}, headers=auth_headers).status_code == 422

    def down():
        raise OSError("down")

    monkeypatch.setattr(staging, "list_sources", down)
    assert client.get(base, headers=auth_headers).status_code == 503
    monkeypatch.setattr(presence_api.staging_import, "get_job", down)
    assert client.get(f"{base}/jobs/I1", headers=auth_headers).status_code == 503
