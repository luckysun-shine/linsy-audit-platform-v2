"""Employee presence trajectory bundle, source docs and notes against linsy_presence_audit."""

from __future__ import annotations

import os
import re
import uuid
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlparse
from urllib.request import Request, urlopen

import pymysql

DEDUP_WINDOW_SEC = 60
PHOTO_MAX_BYTES = 5 * 1024 * 1024
PHOTO_TIMEOUT_SEC = 15
_READ_INDEX_READY = False
_READ_INDEXES = (
    ("dws_employee_day", "idx_eday_biz_date", "biz_date, employee_no"),
    ("dws_trajectory_segment", "idx_seg_biz_date_emp", "biz_date, employee_no, seq_no"),
    ("dws_trajectory_mark", "idx_mark_biz_date", "biz_date, employee_no"),
    ("app_trajectory_note", "idx_note_biz_date", "biz_date, employee_no"),
    ("dwd_work_session", "idx_sess_biz_date", "biz_date, session_id"),
)


def presence_db_config() -> dict[str, Any]:
    uri = os.getenv("PRESENCE_DATABASE_URI", "").strip() or os.getenv("DATABASE_URL", "").strip()
    if uri:
        parsed = urlparse(uri)
        return {
            "host": parsed.hostname or "127.0.0.1",
            "port": int(parsed.port or 3306),
            "user": unquote(parsed.username or "root"),
            "password": unquote(parsed.password or ""),
            "database": "linsy_presence_audit",
            "charset": "utf8mb4",
            "cursorclass": pymysql.cursors.DictCursor,
            "autocommit": False,
            "connect_timeout": 10,
            "read_timeout": 120,
            "write_timeout": 120,
        }
    return {
        "host": os.getenv("MYSQL_HOST", "127.0.0.1"),
        "port": int(os.getenv("MYSQL_PORT", "3306")),
        "user": os.getenv("MYSQL_USER", "root"),
        "password": os.getenv("MYSQL_PASSWORD", ""),
        "database": "linsy_presence_audit",
        "charset": "utf8mb4",
        "cursorclass": pymysql.cursors.DictCursor,
        "autocommit": False,
        "connect_timeout": 10,
        "read_timeout": 120,
        "write_timeout": 120,
    }


def connect():
    return pymysql.connect(**presence_db_config())


def ensure_read_indexes(conn) -> None:
    """Create date-range indexes used by the trajectory page if they are missing."""

    global _READ_INDEX_READY
    if _READ_INDEX_READY:
        return
    try:
        with conn.cursor() as cur:
            for table, name, columns in _READ_INDEXES:
                cur.execute(
                    """
                    SELECT 1
                      FROM information_schema.statistics
                     WHERE table_schema = DATABASE()
                       AND table_name = %s
                       AND index_name = %s
                     LIMIT 1
                    """,
                    (table, name),
                )
                if cur.fetchone():
                    continue
                cur.execute(f"CREATE INDEX `{name}` ON `{table}` ({columns})")
        conn.commit()
        _READ_INDEX_READY = True
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass


def json_default(o):
    if isinstance(o, (datetime, date)):
        return o.isoformat(sep=" ", timespec="seconds") if isinstance(o, datetime) else o.isoformat()
    if isinstance(o, time):
        return o.strftime("%H:%M:%S")
    if isinstance(o, Decimal):
        return float(o)
    if isinstance(o, bytes):
        return o.decode("utf-8", "replace")
    raise TypeError(type(o))


def org_l1(org_name: str | None) -> str:
    if not org_name:
        return "未分部门"
    s = str(org_name).strip().strip(",").strip()
    if not s:
        return "未分部门"
    if "/" in s:
        # 林氏家居总部/产品中心 → 产品中心
        part = s.split("/")[-1].strip().strip(",")
        return part.split(",")[0].strip() or "未分部门"
    return s.split(",")[0].strip() or "未分部门"


def _doc_text(value) -> str:
    if value is None or value == "":
        return "—"
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, time):
        return value.strftime("%H:%M:%S")
    return str(value)


def fmt_hm(dt) -> str:
    if not dt:
        return ""
    if isinstance(dt, str):
        return dt[11:16] if len(dt) >= 16 else dt
    return dt.strftime("%H:%M")


def fmt_hms(dt) -> str:
    if not dt:
        return ""
    if isinstance(dt, str):
        if len(dt) >= 19:
            return dt[11:19]
        if len(dt) >= 16:
            return dt[11:16] + ":00"
        return dt
    return dt.strftime("%H:%M:%S")


def fmt_range(start, end) -> str:
    a = fmt_hms(start)
    b = fmt_hms(end)
    if a == "00:00:00" and b in ("23:59:00", "23:59:59"):
        return "全天"
    if a and b and a != b:
        return f"{a}–{b}"
    if a:
        return a
    if start and not isinstance(start, str):
        return start.strftime("%m/%d") if start.hour == 0 and start.minute == 0 else a
    return "全天"


_RE_LEAD_HM = re.compile(r"^(\d{2}:\d{2})(?=\s)")
_RE_RANGE_HM = re.compile(r"(\d{2}:\d{2})–(\d{2}:\d{2})")


def upgrade_label_hms(label: str, stype: str, start_hms: str, end_hms: str) -> str:
    if not label:
        return ""
    if start_hms and _RE_LEAD_HM.match(label):
        label = _RE_LEAD_HM.sub(start_hms, label, count=1)
    if stype == "desk_session" and start_hms and end_hms:
        label = _RE_RANGE_HM.sub(f"{start_hms}–{end_hms}", label, count=1)
    return label


def _hms_to_sec(hms: str) -> int | None:
    if not hms or len(hms) < 8:
        return None
    try:
        h, m, s = int(hms[0:2]), int(hms[3:5]), int(hms[6:8])
        if 0 <= h <= 23 and 0 <= m <= 59 and 0 <= s <= 59:
            return h * 3600 + m * 60 + s
    except ValueError:
        return None
    return None


def _dedup_key(item: dict) -> tuple | None:
    stype = item.get("segmentType") or ""
    place = (item.get("place") or "").strip()
    label = item.get("label") or ""
    if stype in ("on_site", "leave_site"):
        return ("face", stype, place)
    if stype == "vehicle":
        if "入场" in label:
            direction = "in"
        elif "出场" in label:
            direction = "out"
        else:
            direction = "unk"
        return ("vehicle", direction, place)
    if stype == "punch":
        if "上班" in label:
            direction = "in"
        elif "下班" in label:
            direction = "out"
        else:
            direction = "unk"
        return ("punch", direction, place)
    return None


def format_travel_doc(legs: list[dict]) -> dict:
    """将同一差旅单号的多段行程合并为完整回源详情，避免只展示第一段导致日期误解。"""
    legs_sorted = sorted(
        legs,
        key=lambda r: (str(r.get("start_date") or ""), str(r.get("end_date") or "")),
    )
    t = legs_sorted[0]
    starts = [str(r["start_date"]) for r in legs_sorted if r.get("start_date")]
    ends = [str(r["end_date"]) for r in legs_sorted if r.get("end_date")]
    start_times = [str(r["start_time"]) for r in legs_sorted if r.get("start_time")]
    end_times = [str(r["end_time"]) for r in legs_sorted if r.get("end_time")]
    min_start = min(start_times) if start_times else (min(starts) if starts else "—")
    max_end = max(end_times) if end_times else (max(ends) if ends else "—")
    departs = list(dict.fromkeys((r.get("depart_city") or "").strip() for r in legs_sorted if (r.get("depart_city") or "").strip()))
    dests = list(dict.fromkeys((r.get("dest_city") or "").strip() for r in legs_sorted if (r.get("dest_city") or "").strip()))
    modes = list(dict.fromkeys((r.get("transport_mode") or "").strip() for r in legs_sorted if (r.get("transport_mode") or "").strip()))
    fields = [
        ["*单据编码", t["request_no"]],
        ["*单据状态", t.get("request_status_raw") or t.get("request_status") or "—"],
        ["出差人.工号 / 姓名", f"{t.get('employee_no') or '—'} / {t.get('employee_name') or '—'}"],
        ["部门.名称", t.get("org_name") or "—"],
        ["出发地", "、".join(departs) or "—"],
        ["目的地", "、".join(dests) or "—"],
        ["交通方式", "、".join(modes) or "—"],
        ["*开始时间（最早）" if len(legs_sorted) > 1 and not start_times else "*开始时间", min_start],
        ["*结束时间（最晚）" if len(legs_sorted) > 1 and not end_times else "*结束时间", max_end],
    ]
    if len(legs_sorted) > 1:
        leg_lines = []
        for i, r in enumerate(legs_sorted, 1):
            sd = str(r.get("start_date") or "—")
            ed = str(r.get("end_date") or "—")
            dc = r.get("depart_city") or "—"
            tc = r.get("dest_city") or "—"
            mode = (r.get("transport_mode") or "").strip()
            extra = f" · {mode}" if mode else ""
            leg_lines.append(f"{i}. {sd} ~ {ed}（{dc} → {tc}）{extra}")
        fields.append([f"行程明细（共 {len(legs_sorted)} 段）", "\n".join(leg_lines)])
    fields.extend([
        ["*是否有同行人", t.get("has_companion") or "—"],
        ["同行人.工号", t.get("companion_nos") or "—"],
        ["同行人.姓名", t.get("companion_names") or "—"],
        ["*事由", t.get("reason") or "—"],
        ["*申请日期", t.get("apply_date_raw") or "—"],
        ["源行号", str(t.get("source_row_id") or "—")],
    ])
    return {
        "type": "差旅申请",
        "title": "差旅申请单详情",
        "subtitle": "来源 · linsy_risk_travle_db.ods_apply（视图）",
        "fields": fields,
    }


def dedup_segments(items: list[dict], window_sec: int = DEDUP_WINDOW_SEC) -> list[dict]:
    """合并同一天内同方向、同点位、相邻间隔 <= window_sec 秒的重复点状记录。
    若相邻两条之间夹杂了不同方向/不同点位的同源记录，则不跨记录合并。
    保留最早一条（若最早条无照片而后续合并条有照片，则保留最早有照片的那条，避免丢抓拍）。
    """
    out: list[dict] = []
    # 记录最近一次合并链：(key, last_sec, out_index)
    last_chain: dict[str, tuple[tuple, int, int]] = {}
    for item in items:
        key = _dedup_key(item)
        sec = _hms_to_sec(item.get("sortTime") or "")
        if key is None or sec is None:
            out.append(item)
            continue
        kind = key[0]
        prev = last_chain.get(kind)
        if prev is not None and prev[0] == key and 0 <= sec - prev[1] <= window_sec:
            idx = prev[2]
            kept = out[idx]
            kept["mergedCount"] = kept.get("mergedCount", 0) + 1
            kept["mergedLastTime"] = item.get("sortTime") or kept.get("mergedLastTime")
            kept.setdefault("mergedIds", []).append(str(item.get("sourceId") or ""))
            # 若原保留条无照片而新条有照片，切换回源 ID 与照片标记
            if not kept.get("hasPhoto") and item.get("hasPhoto"):
                kept["hasPhoto"] = True
                kept["sourceId"] = item.get("sourceId")
            last_chain[kind] = (key, sec, idx)
        else:
            out.append(item)
            last_chain[kind] = (key, sec, len(out) - 1)
    return out


SOURCE_LABEL = {
    "door_open": "人脸",
    "endpoint_agent": "终端",
    "travel_request": "差旅申请",
    "shift": "排班",
    "kq_punch": "打卡",
    "kq_shift": "排班",
    "parking": "车辆",
    "kq_out": "外出",
    "leave": "请假",
    "trip_air": "机票",
    "trip_train": "火车票",
    "trip_taxi": "打车",
    "trip_hotel": "酒店",
}

TRACK_LABEL = {
    "declared": "申报",
    "observed": "实迹",
    "support": "旁证",
}

EVENT_TYPE_LABEL = {
    "boot": "开机",
    "login": "登录",
    "unlock": "解锁",
    "lock": "锁屏",
    "shutdown": "关机",
    "other": "其他",
}


def seg_sort_key(item: dict):
    t = item.get("sortTime") or item.get("time") or ""
    return (t, item.get("seq") or 0, item.get("label") or "")


def plate_mask(plate: str | None) -> str:
    """Match the historical DWS plate token so stored labels can be restored."""
    if not plate:
        return "—"
    p = str(plate)
    if len(p) >= 4:
        return f"{p[:2]}·{p[2:4]}***"
    return p


def restore_plate_in_label(label: str, plate: str | None) -> str:
    text = label or ""
    raw = str(plate or "").strip()
    if not text or not raw:
        return text
    masked = plate_mask(raw)
    if masked and masked != "—" and masked in text:
        return text.replace(masked, raw)
    return text


def build_bundle(conn, date_from: str, date_to: str) -> dict:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT finished_at FROM etl_batch_log
             WHERE batch_type='build_day' AND status='success'
             ORDER BY finished_at DESC LIMIT 1
            """
        )
        batch_row = cur.fetchone()
        finished = batch_row["finished_at"] if batch_row else None
        if finished:
            batch_label = f"数据截至 {finished.month} 月 {finished.day} 日 {finished.strftime('%H:%M')} 的日批（真实库）"
        else:
            batch_label = "真实库日批（无完成时间）"

        cur.execute(
            """
            SELECT employee_no, biz_date, org_name, employee_name, home_site_code, expect_type,
                   expect_site_code, expect_city, expect_doc_type, expect_doc_no,
                   companions_text, punch_in_time, punch_out_time, punch_count, face_pass_count,
                   face_first_in_time, face_last_out_time, session_bound, active_minutes, remote_session,
                   ticket_link_status, travel_city, travel_request_no, mark_text, trajectory_pattern,
                   trajectory_text, start_place_name, end_place_name, city_path, segment_count
              FROM dws_employee_day
             WHERE biz_date BETWEEN %s AND %s
             ORDER BY biz_date, org_name, employee_no
            """,
            (date_from, date_to),
        )
        days = cur.fetchall()

        cur.execute(
            """
            SELECT segment_id, employee_no, biz_date, seq_no, track, segment_type, start_time, end_time,
                   place_name, city, source_system, source_record_id, label
              FROM dws_trajectory_segment
             WHERE biz_date BETWEEN %s AND %s
             ORDER BY employee_no, biz_date, seq_no, start_time
            """,
            (date_from, date_to),
        )
        segs = cur.fetchall()

        plate_map: dict[str, str] = {}
        vehicle_ids = sorted(
            {
                str(s.get("source_record_id"))
                for s in segs
                if s.get("segment_type") == "vehicle" and s.get("source_record_id")
            }
        )
        if vehicle_ids:
            for i in range(0, len(vehicle_ids), 200):
                chunk = vehicle_ids[i : i + 200]
                placeholders = ",".join(["%s"] * len(chunk))
                cur.execute(
                    f"""
                    SELECT stg_id, plate_no
                      FROM stg_parking_access
                     WHERE stg_id IN ({placeholders})
                    """,
                    chunk,
                )
                for parking in cur.fetchall():
                    plate = str(parking.get("plate_no") or "").strip()
                    if plate:
                        plate_map[str(parking["stg_id"])] = plate

        face_photo_ids: set[str] = set()
        face_ids = sorted(
            {
                str(s.get("source_record_id"))
                for s in segs
                if s.get("segment_type") in ("on_site", "leave_site") and s.get("source_record_id")
            }
        )
        if face_ids:
            for i in range(0, len(face_ids), 200):
                chunk = face_ids[i : i + 200]
                placeholders = ",".join(["%s"] * len(chunk))
                cur.execute(
                    f"""
                    SELECT stg_id
                      FROM stg_door_open
                     WHERE stg_id IN ({placeholders})
                       AND image_url IS NOT NULL AND TRIM(image_url) <> ''
                    """,
                    chunk,
                )
                for face in cur.fetchall():
                    face_photo_ids.add(str(face["stg_id"]))
                missing = [item for item in chunk if item not in face_photo_ids]
                if missing:
                    miss_placeholders = ",".join(["%s"] * len(missing))
                    cur.execute(
                        f"""
                        SELECT source_record_id
                          FROM ods_face_pass
                         WHERE source_record_id IN ({miss_placeholders})
                           AND image_url IS NOT NULL AND TRIM(image_url) <> ''
                        """,
                        missing,
                    )
                    for face in cur.fetchall():
                        face_photo_ids.add(str(face["source_record_id"]))

        cur.execute(
            """
            SELECT employee_no, biz_date, title, detail, rule_code, severity FROM dws_trajectory_mark
             WHERE biz_date BETWEEN %s AND %s
             ORDER BY severity, title
            """,
            (date_from, date_to),
        )
        marks = cur.fetchall()

        cur.execute(
            """
            SELECT note_id, employee_no, biz_date, author_id, content, created_at
              FROM app_trajectory_note
             WHERE biz_date BETWEEN %s AND %s
             ORDER BY created_at ASC, note_id ASC
            """,
            (date_from, date_to),
        )
        notes = cur.fetchall()

        # 差旅单回源（仅本窗涉及的单号）
        travel_nos = sorted(
            {
                d["travel_request_no"]
                for d in days
                if d.get("travel_request_no")
            }
            | {
                s["source_record_id"]
                for s in segs
                if s.get("segment_type") == "travel_request" and s.get("source_record_id")
            }
        )
        source_docs = {}
        if travel_nos:
            # 分批查视图
            for i in range(0, len(travel_nos), 200):
                chunk = travel_nos[i : i + 200]
                placeholders = ",".join(["%s"] * len(chunk))
                cur.execute(
                    f"""
                    SELECT request_no, employee_no, employee_name, org_name, dest_city, depart_city,
                           transport_mode, start_date, end_date, start_time, end_time, request_status_raw,
                           request_status, has_companion, companion_nos, companion_names, reason,
                           apply_date_raw, source_row_id
                      FROM v_ods_travel_request
                     WHERE request_no IN ({placeholders})
                    """,
                    chunk,
                )
                grouped_legs: dict[str, list[dict]] = {}
                for t in cur.fetchall():
                    grouped_legs.setdefault(t["request_no"], []).append(t)
                for no, legs in grouped_legs.items():
                    if no not in source_docs:
                        source_docs[no] = format_travel_doc(legs)

    session_meta: dict[str, dict] = {}
    sessions_by_day: dict[tuple, list] = {}
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT session_id, employee_no, biz_date, remote_flag, terminal_ip, mac_addr,
                   terminal_name, employee_account, terminal_user, asset_no,
                   start_time, end_time, active_minutes
              FROM dwd_work_session
             WHERE biz_date BETWEEN %s AND %s
            """,
            (date_from, date_to),
        )
        for sess in cur.fetchall():
            session_meta[sess["session_id"]] = sess
            sessions_by_day.setdefault((sess["employee_no"], str(sess["biz_date"])), []).append(sess)

    mark_map: dict[tuple, list] = {}
    for m in marks:
        key = (m["employee_no"], str(m["biz_date"]))
        mark_map.setdefault(key, []).append(
            {
                "title": m["title"],
                "detail": m.get("detail") or "",
                "ruleCode": m.get("rule_code") or "",
                "severity": m.get("severity") or "",
            }
        )

    note_map: dict[tuple, list] = {}
    for n in notes:
        key = (n["employee_no"], str(n["biz_date"]))
        note_map.setdefault(key, []).append(
            {
                "id": n["note_id"],
                "author": n["author_id"],
                "time": n["created_at"].strftime("%Y-%m-%d %H:%M:%S") if n["created_at"] else "",
                "content": n["content"],
            }
        )

    seg_map: dict[tuple, list] = {}
    for s in segs:
        key = (s["employee_no"], str(s["biz_date"]))
        seg_map.setdefault(key, []).append(s)

    rows = []
    org_day_acc: dict[tuple, dict] = {}

    for d in days:
        emp = d["employee_no"]
        biz = str(d["biz_date"])
        l1 = org_l1(d.get("org_name"))
        key = (emp, biz)
        mark_items = mark_map.get(key, [])
        mark_titles = [item["title"] for item in mark_items if item.get("title")]
        if not mark_titles and d.get("mark_text"):
            mark_titles = [x for x in re.split(r"[；;]", d["mark_text"]) if x]
            mark_items = [{"title": title, "detail": "", "ruleCode": "", "severity": ""} for title in mark_titles]

        expect_type = d.get("expect_type") or "on_duty"
        expect_bits = []
        if expect_type == "travel":
            expect_bits.append("差旅")
            if d.get("travel_city"):
                expect_bits.append(d["travel_city"])
            if d.get("travel_request_no"):
                expect_bits.append(d["travel_request_no"])
                tdoc = source_docs.get(d["travel_request_no"])
                if tdoc and tdoc.get("fields"):
                    st_val = next((v for k, v in tdoc["fields"] if k.startswith("*开始时间")), "")
                    et_val = next((v for k, v in tdoc["fields"] if k.startswith("*结束时间")), "")
                    if st_val and et_val and st_val != "—" and et_val != "—":
                        s_short = st_val[5:16] if len(st_val) >= 16 else st_val
                        e_short = et_val[5:16] if len(et_val) >= 16 else et_val
                        expect_bits.append(f"{s_short} ~ {e_short}")
            if d.get("companions_text"):
                expect_bits.append(d["companions_text"])
        elif expect_type == "leave":
            expect_bits.append("请假/休息")
        else:
            expect_bits.append("在岗")
            if d.get("expect_doc_no"):
                # expect_doc_no 已存班次名称（非 UUID 班次ID）
                expect_bits.append(d["expect_doc_no"])
        expect_text = " · ".join(expect_bits) if expect_bits else "—"

        punch_bits = []
        if d.get("punch_in_time"):
            punch_bits.append(f"上班 {fmt_hms(d['punch_in_time'])}")
        if d.get("punch_out_time"):
            punch_bits.append(f"下班 {fmt_hms(d['punch_out_time'])}")
        punch_txt = "、".join(punch_bits) if punch_bits else "无打卡"

        # segments：按轨分类 + 全日按时间混排
        declared, observed, support, timeline = [], [], [], []
        marked_set = set(mark_titles)
        for s in seg_map.get(key, []):
            track = s["track"]
            stype = s.get("segment_type") or ""
            src = SOURCE_LABEL.get(s.get("source_system") or "", s.get("source_system") or "系统")
            if stype == "travel_request":
                src = "差旅申请"
            elif stype == "shift":
                src = "排班"
            elif stype == "punch":
                src = "打卡"
            elif stype == "vehicle":
                src = "车辆"
            elif stype in ("field_out", "field_in"):
                src = "外出"
            elif stype == "leave":
                src = "请假"
            elif stype == "desk_session":
                src = "终端"
            elif stype in ("on_site", "leave_site"):
                src = "人脸"
            elif stype == "flight":
                src = "机票"
            elif stype == "train":
                src = "火车票"
            elif stype == "taxi":
                src = "打车"
            elif stype == "hotel":
                src = "酒店"
            start_hms = fmt_hms(s.get("start_time"))
            end_hms = fmt_hms(s.get("end_time"))
            time_txt = fmt_range(s.get("start_time"), s.get("end_time"))
            if not time_txt:
                time_txt = "全天"
            sort_time = start_hms
            sid = (
                s.get("source_record_id")
                or (s.get("source_system") and s["segment_id"])
                or s["segment_id"]
            )
            item = {
                "track": track,
                "trackLabel": TRACK_LABEL.get(track, track),
                "segmentType": stype,
                "time": time_txt,
                "sortTime": sort_time or "99:99:99",
                "seq": s.get("seq_no") or 0,
                "label": restore_plate_in_label(
                    upgrade_label_hms(s.get("label") or "", stype, start_hms, end_hms),
                    plate_map.get(str(s.get("source_record_id") or "")) if stype == "vehicle" else None,
                ),
                "place": s.get("place_name") or s.get("city") or "—",
                "source": src,
                "sourceId": sid,
                "marked": bool(marked_set) and track == "observed" and d.get("trajectory_pattern")
                in ("base_during_travel", "punch_only"),
            }
            if src == "人脸" and str(sid) in face_photo_ids:
                item["hasPhoto"] = True
            if src == "终端" and str(sid) in session_meta:
                sm = session_meta[str(sid)]
                rf = sm.get("remote_flag") or "unknown"
                item["intranetLabel"] = "内网" if rf == "no" else ("非内网" if rf == "yes" else "未知")
                item["terminalIp"] = str(sm.get("terminal_ip") or "").strip()
                item["macAddr"] = str(sm.get("mac_addr") or "").strip()
                item["terminalName"] = str(sm.get("terminal_name") or "").strip()
                item["terminalUser"] = str(sm.get("terminal_user") or sm.get("employee_account") or "").strip()
                item["assetNo"] = str(sm.get("asset_no") or "").strip()
            if track == "declared":
                declared.append(item)
            elif track == "support":
                support.append(item)
            else:
                observed.append(item)
            timeline.append(item)

        timeline.sort(key=seg_sort_key)
        timeline = dedup_segments(timeline)
        declared = [x for x in timeline if x["track"] == "declared"]
        support = [x for x in timeline if x["track"] == "support"]
        observed = [x for x in timeline if x["track"] not in ("declared", "support")]

        # 台账轨迹列：由去重且带秒的时间轴直接拼出（不含排班段）
        bits = []
        for x in timeline:
            if x.get("segmentType") == "shift" or not x.get("label"):
                continue
            mc = x.get("mergedCount") or 0
            bits.append(f"{x['label']}(×{mc + 1})" if mc > 0 else x["label"])
        traj_text = " → ".join(bits[:40]) if bits else (d.get("trajectory_text") or "全天无实迹信号")

        veh_n = sum(1 for x in support if x.get("segmentType") == "vehicle")
        taxi_n = sum(1 for x in support if x.get("segmentType") == "taxi")
        hotel_n = sum(1 for x in support if x.get("segmentType") == "hotel")
        out_n = sum(1 for x in declared if x.get("segmentType") in ("field_out", "field_in", "leave"))
        sig_bits = [
            f"人脸 {d.get('face_pass_count') or 0}",
            f"会话 {d.get('active_minutes') or 0} 分钟",
            f"打卡 {punch_txt}",
            f"车辆 {veh_n}",
            f"外出 {out_n}",
            "有票" if (d.get("ticket_link_status") or "none") not in ("none", "", None) else "无票",
        ]
        if taxi_n:
            sig_bits.append(f"打车 {taxi_n}")
        if hotel_n:
            sig_bits.append(f"酒店 {hotel_n}")
        day_sessions = sessions_by_day.get(key, [])
        terminal_ips = list(dict.fromkeys(str(s.get("terminal_ip") or "").strip() for s in day_sessions if str(s.get("terminal_ip") or "").strip()))
        terminal_macs = list(dict.fromkeys(str(s.get("mac_addr") or "").strip() for s in day_sessions if str(s.get("mac_addr") or "").strip()))
        terminal_names = list(dict.fromkeys(str(s.get("terminal_name") or "").strip() for s in day_sessions if str(s.get("terminal_name") or "").strip()))
        if terminal_ips:
            sig_bits.append("IP " + " / ".join(terminal_ips[:3]) + ("…" if len(terminal_ips) > 3 else ""))
        signal = " · ".join(sig_bits)
        terminal_sessions = [
            {
                "sessionId": s.get("session_id") or "",
                "terminalIp": str(s.get("terminal_ip") or "").strip(),
                "macAddr": str(s.get("mac_addr") or "").strip(),
                "terminalName": str(s.get("terminal_name") or "").strip(),
                "terminalUser": str(s.get("terminal_user") or s.get("employee_account") or "").strip(),
                "assetNo": str(s.get("asset_no") or "").strip(),
                "startTime": str(s.get("start_time") or ""),
                "endTime": str(s.get("end_time") or ""),
                "activeMinutes": s.get("active_minutes") or 0,
                "intranetLabel": "内网" if (s.get("remote_flag") or "") == "no" else ("非内网" if (s.get("remote_flag") or "") == "yes" else "未知"),
            }
            for s in sorted(day_sessions, key=lambda item: str(item.get("start_time") or ""))
        ]

        row = {
            "id": f"{emp}-{biz}",
            "date": biz,
            "org": l1,
            "orgFull": d.get("org_name") or l1,
            "employeeNo": emp,
            "name": d.get("employee_name") or emp,
            "homeSite": d.get("home_site_code") or "",
            "expectType": expect_type,
            "expectText": expect_text,
            "expectSite": d.get("expect_site_code") or "",
            "expectCity": d.get("expect_city") or "",
            "expectDocType": d.get("expect_doc_type") or "",
            "expectDocNo": d.get("expect_doc_no") or "",
            "trajectory": traj_text,
            "startPlace": d.get("start_place_name") or "—",
            "endPlace": d.get("end_place_name") or "—",
            "cityPath": d.get("city_path") or "—",
            "pattern": d.get("trajectory_pattern") or "unknown",
            "signal": signal,
            "marks": mark_titles,
            "markDetails": mark_items,
            "hasFace": bool(d.get("face_pass_count")),
            "hasSession": bool(d.get("session_bound")),
            "hasRemoteSession": bool(d.get("remote_session")),
            "hasPunch": bool(d.get("punch_count")),
            "hasVehicle": veh_n > 0,
            "hasTicket": (d.get("ticket_link_status") or "none") not in ("none", "", None),
            "travelCity": d.get("travel_city") or "",
            "travelRequestNo": d.get("travel_request_no") or "",
            "punchIn": fmt_hms(d.get("punch_in_time")),
            "punchOut": fmt_hms(d.get("punch_out_time")),
            "punchCount": d.get("punch_count") or 0,
            "facePassCount": d.get("face_pass_count") or 0,
            "faceFirstIn": fmt_hms(d.get("face_first_in_time")),
            "faceLastOut": fmt_hms(d.get("face_last_out_time")),
            "activeMinutes": d.get("active_minutes") or 0,
            "segmentCount": d.get("segment_count") or len(timeline),
            "ticketLinkStatus": d.get("ticket_link_status") or "none",
            "terminalIps": terminal_ips,
            "terminalMacs": terminal_macs,
            "terminalNames": terminal_names,
            "terminalSessions": terminal_sessions,
            "segments": {
                "timeline": timeline,
                "declared": declared,
                "observed": observed,
                "support": support,
            },
            "notes": note_map.get(key, []),
        }
        rows.append(row)

        # board agg
        od_key = (l1, biz)
        if od_key not in org_day_acc:
            org_day_acc[od_key] = {
                "org": l1,
                "date": biz,
                "person_day": 0,
                "on_site": 0,
                "short_leave": 0,
                "travel": 0,
                "base_during_travel": 0,
                "punch_only": 0,
                "remote_online": 0,
                "leave_or_rest": 0,
                "unknown": 0,
                "marked": 0,
                "with_face": 0,
                "with_session": 0,
                "with_remote_session": 0,
                "with_punch": 0,
                "with_vehicle": 0,
                "with_ticket": 0,
            }
        acc = org_day_acc[od_key]
        acc["person_day"] += 1
        pat = row["pattern"]
        if pat in acc:
            acc[pat] += 1
        if row["marks"]:
            acc["marked"] += 1
        if row["hasFace"]:
            acc["with_face"] += 1
        if row["hasSession"]:
            acc["with_session"] += 1
        if row["hasRemoteSession"]:
            acc["with_remote_session"] += 1
        if row["hasPunch"]:
            acc["with_punch"] += 1
        if row["hasVehicle"]:
            acc["with_vehicle"] += 1
        if row["hasTicket"]:
            acc["with_ticket"] += 1

    org_days = sorted(org_day_acc.values(), key=lambda x: (x["date"], -x["person_day"], x["org"]))

    # 按 ods_bi 月度冻结版本（dim_employee.source_system='monthfreeze'）读取每月在职一级部门清单
    orgs_by_month_raw: dict[str, list[tuple[str, int]]] = {}
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT DATE_FORMAT(valid_from, '%Y%m') AS ym,
                   SUBSTRING_INDEX(TRIM(BOTH ',' FROM TRIM(org_name)), ',', 1) AS l1,
                   COUNT(*) AS cnt
              FROM dim_employee
             WHERE source_system = 'monthfreeze'
               AND employee_status = 'active'
               AND org_name IS NOT NULL
               AND TRIM(BOTH ',' FROM TRIM(org_name)) <> ''
             GROUP BY ym, l1
            """
        )
        for r in cur.fetchall():
            ym = r["ym"]
            l1 = (r["l1"] or "").strip()
            if ym and l1:
                orgs_by_month_raw.setdefault(ym, []).append((l1, int(r["cnt"])))
    orgs_by_month: dict[str, list[str]] = {
        ym: [name for name, _ in sorted(items, key=lambda x: (-x[1], x[0]))]
        for ym, items in sorted(orgs_by_month_raw.items())
    }
    latest_freeze_ym = max(orgs_by_month.keys()) if orgs_by_month else ""
    if latest_freeze_ym:
        orgs = orgs_by_month[latest_freeze_ym]
    else:
        orgs = sorted({o["org"] for o in org_days}, key=lambda x: (-sum(z["person_day"] for z in org_days if z["org"] == x), x))

    # 默认日期：有数据的最小最大
    dates = sorted({r["date"] for r in rows})
    return {
        "BATCH_LABEL": batch_label,
        "dateFrom": dates[0] if dates else date_from,
        "dateTo": dates[-1] if dates else date_to,
        "orgs": orgs,
        "orgsByMonth": orgs_by_month,
        "latestFreezeYm": latest_freeze_ym,
        "ORG_DAYS": org_days,
        "ROWS": rows,
        "SOURCE_DOCS": source_docs,
        "meta": {
            "rowCount": len(rows),
            "orgCount": len(orgs),
            "segmentCount": len(segs),
            "markCount": len(marks),
            "latestFreezeYm": latest_freeze_ym,
        },
    }


def classify_ip_note(conn, ip: str | None) -> tuple[str, str]:
    """返回 (是否内网登录中文, 判定依据)。"""
    if not ip or not str(ip).strip():
        return ("未知（无IP）", "终端未上报 IP")
    s = str(ip).strip()
    if s.startswith("10.") or s.startswith("192.168.") or re.match(r"^172\.(1[6-9]|2[0-9]|3[01])\.", s):
        return ("是（内网）", "RFC1918 私有网段")
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT ip_pattern, match_type, site_name, isp_note
              FROM dim_intranet_ip
             WHERE is_active = 1
               AND ((match_type='exact' AND ip_pattern=%s)
                 OR (match_type='prefix' AND %s LIKE ip_pattern))
             LIMIT 1
            """,
            (s, s),
        )
        hit = cur.fetchone()
    if hit:
        note = " · ".join(x for x in [hit.get("site_name"), hit.get("isp_note"), hit.get("ip_pattern")] if x)
        return ("是（内网）", f"命中内网白名单：{note}")
    return ("否（非内网）", "未命中 RFC1918 或公司出口IP白名单（dim_intranet_ip）")


def fetch_source_doc(
    conn,
    source: str,
    record_id: str,
    employee_no: str = "",
    biz_date: str = "",
) -> dict | None:
    if not record_id:
        return None
    employee_no = (employee_no or "").strip()
    biz_date = (biz_date or "").strip()
    with conn.cursor() as cur:
        if source in ("人脸", "door_open"):
            stg_id = record_id[3:] if record_id.startswith("FP-") else record_id
            if not str(stg_id).isdigit():
                return None
            cur.execute(
                """
                SELECT stg_id, person_name, employee_no, person_id, org_path, pass_time,
                       gate_name, area_name, open_mode, card_no, auth_result,
                       temperature, temperature_status, image_url, alcohol_check
                  FROM stg_door_open WHERE stg_id = %s LIMIT 1
                """,
                (int(stg_id),),
            )
            r = cur.fetchone()
            if not r:
                return None
            gate = r.get("gate_name") or ""
            direction = "离开" if ("出口" in gate or "离" in gate) else ("进入" if ("入口" in gate or "进" in gate) else "unknown")
            img_url = (r.get("image_url") or "").strip()
            return {
                "type": "人脸通行",
                "title": "开门/人脸通行记录",
                "subtitle": "来源 · stg_door_open",
                "hasPhoto": bool(img_url),
                "photoId": str(r["stg_id"]) if img_url else "",
                "fields": [
                    ["记录号", str(r["stg_id"])],
                    ["姓名 / 工号", f"{r.get('person_name') or '—'} / {r.get('employee_no') or '—'}"],
                    ["人员ID", r.get("person_id") or "—"],
                    ["组织", r.get("org_path") or "—"],
                    ["通行时间", str(r.get("pass_time") or "—")],
                    ["门禁点", gate or "—"],
                    ["方向（推断）", direction],
                    ["区域", r.get("area_name") or "—"],
                    ["开门方式", r.get("open_mode") or "—"],
                    ["卡号", r.get("card_no") or "—"],
                    ["认证结果", r.get("auth_result") or "—"],
                    ["温度 / 状态", f"{r.get('temperature') or '—'} / {r.get('temperature_status') or '—'}"],
                    ["酒精检测", r.get("alcohol_check") or "—"],
                    ["抓拍照片", "见上方预览，可点开原图" if img_url else "无照片"],
                ],
            }

        if source in ("终端", "endpoint_agent"):
            cur.execute(
                """
                SELECT session_id, employee_no, biz_date, asset_no,
                       employee_account, terminal_user, terminal_name, terminal_ip, mac_addr,
                       start_time, end_time, active_minutes, remote_flag
                  FROM dwd_work_session WHERE session_id = %s LIMIT 1
                """,
                (record_id,),
            )
            s = cur.fetchone()
            if not s:
                return None
            cur.execute(
                """
                SELECT DISTINCT terminal_ip, remote_flag
                  FROM ods_endpoint_event
                 WHERE biz_date = %s AND employee_no_guess = %s AND asset_no = %s
                   AND terminal_ip IS NOT NULL AND terminal_ip <> ''
                 ORDER BY CASE remote_flag WHEN 'no' THEN 0 WHEN 'yes' THEN 1 ELSE 2 END, terminal_ip
                """,
                (s["biz_date"], s["employee_no"], s["asset_no"]),
            )
            ip_rows = cur.fetchall()
            ip_list_txt = "；".join(
                f"{x['terminal_ip']}（{'内网' if x['remote_flag']=='no' else ('非内网' if x['remote_flag']=='yes' else '未知')}）"
                for x in ip_rows
            ) or "—"
            cur.execute(
                """
                SELECT event_time, event_type, terminal_ip, mac_addr, account_name, remote_flag
                  FROM ods_endpoint_event
                 WHERE biz_date = %s AND employee_no_guess = %s AND asset_no = %s
                 ORDER BY event_time
                """,
                (s["biz_date"], s["employee_no"], s["asset_no"]),
            )
            event_lines = []
            for ev in cur.fetchall():
                et = str(ev.get("event_type") or "")
                rf_ev = ev.get("remote_flag") or "unknown"
                net = "内网" if rf_ev == "no" else ("非内网" if rf_ev == "yes" else "未知")
                event_lines.append(
                    f"{_doc_text(ev.get('event_time'))}  {EVENT_TYPE_LABEL.get(et, et or '事件')}  "
                    f"IP {ev.get('terminal_ip') or '—'}  MAC {ev.get('mac_addr') or '—'}  "
                    f"账号 {ev.get('account_name') or '—'}  {net}"
                )
            rf = s.get("remote_flag") or "unknown"
            intranet_text, ip_note = classify_ip_note(conn, s.get("terminal_ip"))
            if rf == "no" and intranet_text.startswith("否"):
                intranet_text = "是（内网）"
                ip_note = "当日该终端至少有一笔事件命中内网IP"
            emp_acc = s.get("employee_account") or s.get("employee_no") or "—"
            term_user = s.get("terminal_user") or "—"
            return {
                "type": "终端会话",
                "title": "终端会话详情",
                "subtitle": "来源 · dwd_work_session / ods_endpoint_event",
                "fields": [
                    ["会话ID", s["session_id"]],
                    ["工号", s.get("employee_no") or "—"],
                    ["业务日期", _doc_text(s.get("biz_date"))],
                    ["终端登录 IP", s.get("terminal_ip") or "—"],
                    ["MAC 地址", s.get("mac_addr") or "—"],
                    ["当日出现过的 IP", ip_list_txt],
                    ["是否内网登录", intranet_text],
                    ["内网判定依据", ip_note],
                    ["员工账号 / 终端用户名", f"{emp_acc} / {term_user}"],
                    ["终端名", s.get("terminal_name") or "—"],
                    ["设备标识码", s.get("asset_no") or "—"],
                    ["会话开始", str(s.get("start_time") or "—")],
                    ["会话结束", str(s.get("end_time") or "—")],
                    ["有效活动时长", f"{s.get('active_minutes') or 0} 分钟（unlock→lock 配对汇总）"],
                    ["当日终端事件", "\n".join(event_lines) or "—"],
                ],
            }

        if source in ("车辆", "parking"):
            if not str(record_id).isdigit():
                return None
            cur.execute(
                """
                SELECT stg_id, parking_lot, card_face_no, plate_no, owner_name, owner_mobile,
                       enter_time, enter_gate, enter_identity, enter_mode, enter_reason,
                       leave_time, leave_gate, leave_identity, leave_mode, leave_reason,
                       park_fee, flow_no
                  FROM stg_parking_access WHERE stg_id = %s LIMIT 1
                """,
                (int(record_id),),
            )
            v = cur.fetchone()
            if not v:
                return None
            return {
                "type": "车辆旁证",
                "title": "车场进出记录",
                "subtitle": "来源 · stg_parking_access（旁证）",
                "fields": [
                    ["记录号", str(v["stg_id"])],
                    ["停车场", v.get("parking_lot") or "—"],
                    ["车牌号码", v.get("plate_no") or "—"],
                    ["卡面号码", v.get("card_face_no") or "—"],
                    ["车主姓名", v.get("owner_name") or "—"],
                    ["车主手机号", v.get("owner_mobile") or "—"],
                    ["进场时间 / 通道", f"{v.get('enter_time') or '—'} / {v.get('enter_gate') or '—'}"],
                    ["进场身份 / 放行", f"{v.get('enter_identity') or '—'} / {v.get('enter_mode') or '—'}"],
                    ["进场原因", v.get("enter_reason") or "—"],
                    ["出场时间 / 通道", f"{v.get('leave_time') or '—'} / {v.get('leave_gate') or '—'}"],
                    ["出场身份 / 放行", f"{v.get('leave_identity') or '—'} / {v.get('leave_mode') or '—'}"],
                    ["离场原因", v.get("leave_reason") or "—"],
                    ["停车费用", f"{v.get('park_fee') if v.get('park_fee') is not None else '—'} 元"],
                    ["流水号", v.get("flow_no") or "—"],
                ],
            }

        if source in ("差旅申请", "travel_request"):
            cur.execute(
                """
                SELECT request_no, employee_no, employee_name, org_name, dest_city, depart_city,
                       transport_mode, start_date, end_date, start_time, end_time, request_status_raw,
                       request_status, has_companion, companion_nos, companion_names, reason,
                       apply_date_raw, source_row_id
                  FROM v_ods_travel_request WHERE request_no = %s
                """,
                (record_id,),
            )
            legs = cur.fetchall()
            if not legs:
                return None
            return format_travel_doc(legs)

        if source in ("机票", "trip_air", "flight"):
            cur.execute(
                """
                SELECT order_no, employee_no, passenger_name, flight_no, travel_day,
                       dep_time, arr_time, from_city, to_city, order_status, apply_no
                  FROM v_dwd_air_order WHERE order_no = %s LIMIT 1
                """,
                (record_id,),
            )
            r = cur.fetchone()
            if not r:
                return None
            return {
                "type": "机票订单",
                "title": f"航班 {r.get('flight_no') or '—'}",
                "subtitle": "来源 · linsy_risk_travle_db.dwd_air_order（视图）",
                "fields": [
                    ["订单号", r["order_no"]],
                    ["订单状态", r.get("order_status") or "—"],
                    ["乘机人", f"{r.get('employee_no') or '—'} / {r.get('passenger_name') or '—'}"],
                    ["航班号", r.get("flight_no") or "—"],
                    ["出行日", _doc_text(r.get("travel_day"))],
                    ["航程", f"{r.get('from_city') or '—'} → {r.get('to_city') or '—'}"],
                    ["出发时间", str(r.get("dep_time") or "—")],
                    ["到达时间", str(r.get("arr_time") or "—")],
                    ["关联差旅单", r.get("apply_no") or "未关联"],
                ],
            }

        if source in ("火车票", "trip_train", "train"):
            cur.execute(
                """
                SELECT order_no, employee_no, passenger_name, train_no, travel_day,
                       dep_time, arr_time, from_station, to_station, order_status, apply_no
                  FROM v_dwd_train_order WHERE order_no = %s LIMIT 1
                """,
                (record_id,),
            )
            r = cur.fetchone()
            if not r:
                return None
            return {
                "type": "火车票订单",
                "title": f"列车 {r.get('train_no') or '—'}",
                "subtitle": "来源 · linsy_risk_travle_db.dwd_train_order（视图）",
                "fields": [
                    ["订单号", r["order_no"]],
                    ["订单状态", r.get("order_status") or "—"],
                    ["乘车人", f"{r.get('employee_no') or '—'} / {r.get('passenger_name') or '—'}"],
                    ["车次", r.get("train_no") or "—"],
                    ["出行日", _doc_text(r.get("travel_day"))],
                    ["区间", f"{r.get('from_station') or '—'} → {r.get('to_station') or '—'}"],
                    ["发车时间", str(r.get("dep_time") or "—")],
                    ["到达时间", str(r.get("arr_time") or "—")],
                    ["关联差旅单", r.get("apply_no") or "未关联"],
                ],
            }

        if source in ("打车", "trip_taxi", "taxi"):
            cur.execute(
                """
                SELECT order_no, employee_no, passenger_name, dep_time, arr_time,
                       from_city, to_city, from_poi, to_poi, reason, purpose, amount, fee_type, apply_no
                  FROM v_dwd_taxi_order WHERE order_no = %s LIMIT 1
                """,
                (record_id,),
            )
            r = cur.fetchone()
            if not r:
                return None
            return {
                "type": "打车订单",
                "title": "用车记录",
                "subtitle": "来源 · linsy_risk_travle_db.dwd_taxi_order（视图）",
                "fields": [
                    ["订单号", r["order_no"]],
                    ["乘车人", f"{r.get('employee_no') or '—'} / {r.get('passenger_name') or '—'}"],
                    ["上车时间", str(r.get("dep_time") or "—")],
                    ["下车时间", str(r.get("arr_time") or "—")],
                    ["城市", f"{r.get('from_city') or '—'} → {r.get('to_city') or '—'}"],
                    ["上车地点", r.get("from_poi") or "—"],
                    ["下车地点", r.get("to_poi") or "—"],
                    ["出行日", _doc_text(r.get("dep_date"))],
                    ["用车事由", r.get("reason") or "—"],
                    ["用途", r.get("purpose") or "—"],
                    ["费用类型 / 金额", f"{r.get('fee_type') or '—'} · ¥{r.get('amount') if r.get('amount') is not None else '—'}"],
                    ["关联差旅单", r.get("apply_no") or "未关联"],
                ],
            }

        if source in ("酒店", "trip_hotel", "hotel"):
            cur.execute(
                """
                SELECT order_no, employee_no, guest_name, city, hotel_name, hotel_type,
                       room_type, check_in, check_out, nights, amount, order_status, apply_no
                  FROM v_dwd_hotel_order WHERE order_no = %s LIMIT 1
                """,
                (record_id,),
            )
            r = cur.fetchone()
            if not r:
                return None
            return {
                "type": "酒店订单",
                "title": r.get("hotel_name") or "酒店订单详情",
                "subtitle": "来源 · linsy_risk_travle_db.dwd_hotel_order（视图）",
                "fields": [
                    ["订单号", r["order_no"]],
                    ["订单状态", r.get("order_status") or "—"],
                    ["入住人", f"{r.get('employee_no') or '—'} / {r.get('guest_name') or '—'}"],
                    ["城市", r.get("city") or "—"],
                    ["酒店名称", r.get("hotel_name") or "—"],
                    ["房型 / 档次", " / ".join(x for x in (r.get("room_type"), r.get("hotel_type")) if x) or "—"],
                    ["入住 / 离店", f"{r.get('check_in') or '—'} ~ {r.get('check_out') or '—'}（{r.get('nights') if r.get('nights') is not None else '—'} 晚）"],
                    ["金额", f"¥{r.get('amount') if r.get('amount') is not None else '—'}"],
                    ["关联差旅单", r.get("apply_no") or "未关联"],
                ],
            }

        if source in ("打卡", "kq_punch", "punch"):
            cur.execute(
                """
                SELECT source_record_id, employee_no, biz_date, punch_time, punch_type,
                       site_code, device_code, ods_id
                  FROM ods_attendance_punch
                 WHERE source_record_id = %s OR ods_id = %s
                 LIMIT 1
                """,
                (record_id, record_id),
            )
            punch = cur.fetchone()
            if not punch:
                return None
            punch_type = str(punch.get("punch_type") or "")
            direction = "上班" if punch_type == "in" else ("下班" if punch_type == "out" else (punch_type or "—"))
            return {
                "type": "打卡",
                "title": "考勤打卡详情",
                "subtitle": "来源 · ods_attendance_punch",
                "fields": [
                    ["记录号", punch.get("source_record_id") or punch.get("ods_id") or record_id],
                    ["工号", punch.get("employee_no") or "—"],
                    ["业务日期", _doc_text(punch.get("biz_date"))],
                    ["打卡时间", _doc_text(punch.get("punch_time"))],
                    ["打卡类型", direction],
                    ["站点", punch.get("site_code") or "考勤机"],
                    ["考勤设备", punch.get("device_code") or "—"],
                    ["仓内记录号", punch.get("ods_id") or "—"],
                ],
            }

        if source in ("排班", "shift", "kq_shift", "请假", "leave"):
            shift = None
            if employee_no and biz_date:
                cur.execute(
                    """
                    SELECT employee_no, schedule_date, shift_code, shift_name, site_code,
                           plan_start, plan_end, cross_day, schedule_status, source_record_id
                      FROM ods_shift_schedule
                     WHERE employee_no = %s AND schedule_date = %s
                     ORDER BY plan_start
                     LIMIT 1
                    """,
                    (employee_no, biz_date),
                )
                shift = cur.fetchone()
            if not shift:
                cur.execute(
                    """
                    SELECT employee_no, schedule_date, shift_code, shift_name, site_code,
                           plan_start, plan_end, cross_day, schedule_status, source_record_id
                      FROM ods_shift_schedule
                     WHERE source_record_id = %s OR ods_id = %s
                     LIMIT 1
                    """,
                    (record_id, record_id),
                )
                shift = cur.fetchone()
            if not shift:
                return None
            is_leave = source in ("请假", "leave") or "休息" in str(shift.get("shift_name") or "") or "假" in str(shift.get("shift_name") or "")
            return {
                "type": "请假" if is_leave else "排班",
                "title": "请假/休息安排" if is_leave else "排班详情",
                "subtitle": "来源 · ods_shift_schedule",
                "fields": [
                    ["工号", shift.get("employee_no") or employee_no or "—"],
                    ["排班日期", _doc_text(shift.get("schedule_date"))],
                    ["班次", shift.get("shift_name") or record_id or "—"],
                    ["班次编码", shift.get("shift_code") or "—"],
                    ["计划开始", _doc_text(shift.get("plan_start"))],
                    ["计划结束", _doc_text(shift.get("plan_end"))],
                    ["是否跨天", "是" if shift.get("cross_day") else "否"],
                    ["站点", shift.get("site_code") or "—"],
                    ["状态", shift.get("schedule_status") or "—"],
                    ["记录号", shift.get("source_record_id") or record_id],
                ],
            }

        if source in ("外出", "kq_out", "field_out", "field_in"):
            cur.execute(
                """
                SELECT source_record_id, employee_no, biz_date, event_time, event_kind,
                       seq_no, duration_min, abnormal_flag, ods_id
                  FROM ods_campus_out
                 WHERE source_record_id = %s OR ods_id = %s
                 LIMIT 1
                """,
                (record_id, record_id),
            )
            event = cur.fetchone()
            if not event:
                return None
            kind = str(event.get("event_kind") or "")
            kind_label = {
                "out": "外出",
                "in": "回园",
                "leave_start": "请假开始",
                "leave_end": "请假结束",
            }.get(kind, kind or "—")
            return {
                "type": "外出",
                "title": "外出/回园记录",
                "subtitle": "来源 · ods_campus_out",
                "fields": [
                    ["记录号", event.get("source_record_id") or event.get("ods_id") or record_id],
                    ["工号", event.get("employee_no") or "—"],
                    ["业务日期", _doc_text(event.get("biz_date"))],
                    ["事件时间", _doc_text(event.get("event_time"))],
                    ["事件类型", kind_label],
                    ["次序", str(event.get("seq_no") if event.get("seq_no") is not None else "—")],
                    ["时长（分钟）", str(event.get("duration_min") if event.get("duration_min") is not None else "—")],
                    ["是否异常外出", "是" if event.get("abnormal_flag") else "否"],
                    ["仓内记录号", event.get("ods_id") or "—"],
                ],
            }
    return None



def health() -> dict[str, Any]:
    try:
        conn = connect()
    except Exception as exc:
        return {"status": "DOWN", "configured": True, "message": f"轨迹仓不可用：{exc}"}
    try:
        ensure_read_indexes(conn)
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n, MIN(biz_date) AS d1, MAX(biz_date) AS d2 FROM dws_employee_day")
            row = cur.fetchone() or {}
        return {
            "status": "UP",
            "configured": True,
            "rowCount": int(row.get("n") or 0),
            "dateFrom": str(row.get("d1") or ""),
            "dateTo": str(row.get("d2") or ""),
            "message": "已连接 linsy_presence_audit",
        }
    finally:
        conn.close()


def default_range() -> tuple[str, str]:
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT MAX(biz_date) AS d2 FROM dws_employee_day")
            row = cur.fetchone() or {}
        end = row.get("d2") or date.today()
        if isinstance(end, str):
            end = date.fromisoformat(end)
        start = end - timedelta(days=6)
        return start.isoformat(), end.isoformat()
    finally:
        conn.close()


def _empty_segments() -> dict[str, list]:
    return {"timeline": [], "declared": [], "observed": [], "support": []}


def slim_bundle(bundle: dict[str, Any]) -> dict[str, Any]:
    """Drop per-row timelines from the list payload; the page loads them on expand."""

    for row in bundle.get("ROWS") or []:
        row["segments"] = _empty_segments()
        row["segmentsLoaded"] = False
    bundle["SOURCE_DOCS"] = {}
    return bundle


def load_bundle(
    date_from: str | None = None,
    date_to: str | None = None,
    *,
    include_segments: bool = False,
) -> dict[str, Any]:
    conn = connect()
    try:
        ensure_read_indexes(conn)
        if not date_from or not date_to:
            date_from, date_to = default_range()
        start = date.fromisoformat(date_from)
        end = date.fromisoformat(date_to)
        if end < start:
            raise ValueError("结束日期不能早于开始日期")
        if (end - start).days > 31:
            raise ValueError("单次查询日期跨度不能超过 31 天")
        bundle = build_bundle(conn, date_from, date_to)
        bundle["dateFrom"] = date_from
        bundle["dateTo"] = date_to
        if not include_segments:
            slim_bundle(bundle)
        return bundle
    finally:
        conn.close()


def _fallback_timeline_from_ods(conn, employee_no: str, biz_date: str) -> list[dict[str, Any]]:
    """Rebuild a day timeline from ODS when DWS segments are missing."""

    items: list[dict[str, Any]] = []
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT shift_name, plan_start, plan_end, source_record_id, schedule_status
              FROM ods_shift_schedule
             WHERE employee_no = %s AND schedule_date = %s
             ORDER BY plan_start
            """,
            (employee_no, biz_date),
        )
        for shift in cur.fetchall():
            name = shift.get("shift_name") or "未命名班次"
            is_leave = "休息" in name or "假" in name
            start_hms = fmt_hms(shift.get("plan_start"))
            end_hms = fmt_hms(shift.get("plan_end"))
            items.append(
                {
                    "track": "declared",
                    "trackLabel": TRACK_LABEL["declared"],
                    "segmentType": "leave" if is_leave else "shift",
                    "time": fmt_range(shift.get("plan_start"), shift.get("plan_end")) or "全天",
                    "sortTime": start_hms or "00:00:00",
                    "seq": 1,
                    "label": f"请假/休息 · {name}" if is_leave else f"排班：{name}",
                    "place": "—",
                    "source": "请假" if is_leave else "排班",
                    "sourceId": shift.get("source_record_id") or name,
                    "marked": False,
                }
            )

        cur.execute(
            """
            SELECT source_record_id, punch_time, punch_type, site_code
              FROM ods_attendance_punch
             WHERE employee_no = %s AND biz_date = %s
             ORDER BY punch_time
            """,
            (employee_no, biz_date),
        )
        for index, punch in enumerate(cur.fetchall(), start=2):
            start_hms = fmt_hms(punch.get("punch_time"))
            punch_type = str(punch.get("punch_type") or "")
            direction = "上班打卡" if punch_type == "in" else ("下班打卡" if punch_type == "out" else "打卡")
            items.append(
                {
                    "track": "declared",
                    "trackLabel": TRACK_LABEL["declared"],
                    "segmentType": "punch",
                    "time": start_hms or "—",
                    "sortTime": start_hms or "99:99:99",
                    "seq": index,
                    "label": f"{start_hms} {direction}".strip(),
                    "place": punch.get("site_code") or "考勤机",
                    "source": "打卡",
                    "sourceId": punch.get("source_record_id") or "",
                    "marked": False,
                }
            )

        cur.execute(
            """
            SELECT source_record_id, event_time, event_kind, seq_no
              FROM ods_campus_out
             WHERE employee_no = %s AND biz_date = %s
             ORDER BY event_time
            """,
            (employee_no, biz_date),
        )
        for event in cur.fetchall():
            start_hms = fmt_hms(event.get("event_time"))
            kind = str(event.get("event_kind") or "")
            if kind == "out":
                stype, label = "field_out", f"{start_hms} 外出第{event.get('seq_no') or 1}次"
            elif kind == "in":
                stype, label = "field_in", f"{start_hms} 回园"
            elif kind.startswith("leave"):
                stype, label = "leave", f"{start_hms} 请假"
            else:
                stype, label = "field_out", f"{start_hms} {kind or '外出'}"
            items.append(
                {
                    "track": "declared",
                    "trackLabel": TRACK_LABEL["declared"],
                    "segmentType": stype,
                    "time": start_hms or "—",
                    "sortTime": start_hms or "99:99:99",
                    "seq": 20,
                    "label": label.strip(),
                    "place": "—",
                    "source": "请假" if stype == "leave" else "外出",
                    "sourceId": event.get("source_record_id") or "",
                    "marked": False,
                }
            )

        cur.execute(
            """
            SELECT source_record_id, pass_time, direction, gate_code, image_url
              FROM ods_face_pass
             WHERE employee_no = %s AND biz_date = %s
             ORDER BY pass_time
            """,
            (employee_no, biz_date),
        )
        for face in cur.fetchall():
            start_hms = fmt_hms(face.get("pass_time"))
            direction = str(face.get("direction") or "")
            stype = "on_site" if direction == "in" else "leave_site"
            gate = face.get("gate_code") or "门禁"
            items.append(
                {
                    "track": "observed",
                    "trackLabel": TRACK_LABEL["observed"],
                    "segmentType": stype,
                    "time": start_hms or "—",
                    "sortTime": start_hms or "99:99:99",
                    "seq": 30,
                    "label": f"{start_hms} {gate} {'进入' if stype == 'on_site' else '离开'}".strip(),
                    "place": gate,
                    "source": "人脸",
                    "sourceId": str(face.get("source_record_id") or ""),
                    "marked": False,
                    "hasPhoto": bool(str(face.get("image_url") or "").strip()),
                }
            )

        cur.execute(
            """
            SELECT session_id, terminal_ip, mac_addr, terminal_name, terminal_user, employee_account,
                   asset_no, start_time, end_time, remote_flag
              FROM dwd_work_session
             WHERE employee_no = %s AND biz_date = %s
             ORDER BY start_time
            """,
            (employee_no, biz_date),
        )
        for sess in cur.fetchall():
            start_hms = fmt_hms(sess.get("start_time"))
            end_hms = fmt_hms(sess.get("end_time"))
            rf = sess.get("remote_flag") or "unknown"
            items.append(
                {
                    "track": "observed",
                    "trackLabel": TRACK_LABEL["observed"],
                    "segmentType": "desk_session",
                    "time": fmt_range(sess.get("start_time"), sess.get("end_time")) or start_hms or "—",
                    "sortTime": start_hms or "99:99:99",
                    "seq": 40,
                    "label": f"终端 {start_hms}–{end_hms}".strip(" –") if start_hms or end_hms else "终端会话",
                    "place": sess.get("terminal_name") or "终端",
                    "source": "终端",
                    "sourceId": sess.get("session_id") or "",
                    "marked": False,
                    "intranetLabel": "内网" if rf == "no" else ("非内网" if rf == "yes" else "未知"),
                    "terminalIp": str(sess.get("terminal_ip") or "").strip(),
                    "macAddr": str(sess.get("mac_addr") or "").strip(),
                    "terminalName": str(sess.get("terminal_name") or "").strip(),
                    "terminalUser": str(sess.get("terminal_user") or sess.get("employee_account") or "").strip(),
                    "assetNo": str(sess.get("asset_no") or "").strip(),
                }
            )

    items.sort(key=seg_sort_key)
    return dedup_segments(items)


def load_day_timeline(employee_no: str, biz_date: str) -> dict[str, Any]:
    employee_no = (employee_no or "").strip()
    biz_date = (biz_date or "").strip()
    if not employee_no or not biz_date:
        raise ValueError("需要工号与日期")
    date.fromisoformat(biz_date)
    conn = connect()
    try:
        ensure_read_indexes(conn)
        bundle = build_bundle(conn, biz_date, biz_date)
        timeline: list[dict[str, Any]] = []
        for row in bundle.get("ROWS") or []:
            if str(row.get("employeeNo") or "").strip() == employee_no and str(row.get("date")) == biz_date:
                timeline = (row.get("segments") or {}).get("timeline") or []
                break
        if not timeline:
            timeline = _fallback_timeline_from_ods(conn, employee_no, biz_date)
        return {"employeeNo": employee_no, "bizDate": biz_date, "timeline": timeline}
    finally:
        conn.close()


def _normalize_face_id(record_id: str) -> str:
    text = (record_id or "").strip()
    if text.startswith("FP-"):
        text = text[3:]
    return text


def lookup_face_photo_url(conn, record_id: str) -> str:
    face_id = _normalize_face_id(record_id)
    if not face_id.isdigit():
        return ""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT image_url FROM stg_door_open WHERE stg_id = %s LIMIT 1",
            (int(face_id),),
        )
        row = cur.fetchone() or {}
        url = str(row.get("image_url") or "").strip()
        if url:
            return url
        cur.execute(
            """
            SELECT image_url FROM ods_face_pass
             WHERE source_record_id = %s
               AND image_url IS NOT NULL AND TRIM(image_url) <> ''
             LIMIT 1
            """,
            (face_id,),
        )
        row = cur.fetchone() or {}
        return str(row.get("image_url") or "").strip()


def photo_url_allowed(url: str) -> bool:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    return parsed.scheme in {"http", "https"} and (host == "ys7.com" or host.endswith(".ys7.com"))


def fetch_remote_photo(url: str) -> tuple[bytes, str]:
    if not photo_url_allowed(url):
        raise ValueError("照片地址不受支持")
    req = Request(url, headers={"User-Agent": "linsy-audit-presence/1.0"})
    try:
        with urlopen(req, timeout=PHOTO_TIMEOUT_SEC) as resp:
            final_url = resp.geturl() or url
            if not photo_url_allowed(final_url):
                raise ValueError("照片跳转地址不受支持")
            content_type = (resp.headers.get("Content-Type") or "image/jpeg").split(";")[0].strip().lower()
            data = resp.read(PHOTO_MAX_BYTES + 1)
    except HTTPError as exc:
        raise ValueError(f"照片源返回 {exc.code}") from exc
    except URLError as exc:
        raise ValueError("照片源暂时无法访问") from exc
    if not data:
        raise ValueError("照片内容为空")
    if len(data) > PHOTO_MAX_BYTES:
        raise ValueError("照片超过大小上限")
    if content_type not in {"image/jpeg", "image/jpg", "image/png", "image/webp", "image/gif"}:
        if data.startswith(b"\xff\xd8"):
            content_type = "image/jpeg"
        elif data.startswith(b"\x89PNG"):
            content_type = "image/png"
        else:
            raise ValueError("照片格式无法识别")
    return data, content_type


def load_face_photo(record_id: str) -> tuple[bytes, str] | None:
    conn = connect()
    try:
        url = lookup_face_photo_url(conn, record_id)
    finally:
        conn.close()
    if not url:
        return None
    return fetch_remote_photo(url)


def load_source_doc(
    source: str,
    record_id: str,
    employee_no: str = "",
    biz_date: str = "",
) -> dict[str, Any] | None:
    conn = connect()
    try:
        return fetch_source_doc(conn, source, record_id, employee_no, biz_date)
    finally:
        conn.close()


def add_note(employee_no: str, biz_date: str, content: str, author: str) -> dict[str, Any]:
    text = (content or "").strip()
    if not employee_no or not biz_date or not text:
        raise ValueError("工号、日期和备注内容不能为空")
    if len(text) > 500:
        raise ValueError("备注不超过 500 字")
    note_id = uuid.uuid4().hex
    now = datetime.now()
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO app_trajectory_note (note_id, employee_no, biz_date, author_id, content, created_at)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (note_id, employee_no, biz_date, author, text, now.strftime("%Y-%m-%d %H:%M:%S")),
            )
        conn.commit()
    finally:
        conn.close()
    return {
        "id": note_id,
        "employeeNo": employee_no,
        "bizDate": biz_date,
        "author": author,
        "time": now.strftime("%Y-%m-%d %H:%M:%S"),
        "content": text,
    }


def delete_note(note_id: str) -> None:
    if not note_id:
        raise ValueError("备注编号不能为空")
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM app_trajectory_note WHERE note_id = %s", (note_id,))
        conn.commit()
    finally:
        conn.close()


def list_data_issues(limit: int = 100) -> list[dict[str, Any]]:
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SHOW COLUMNS FROM app_data_issue")
            cols = [r["Field"] for r in cur.fetchall()]
            cur.execute("SELECT * FROM app_data_issue ORDER BY 1 DESC LIMIT %s", (limit,))
            rows = cur.fetchall()
        items = []
        for row in rows:
            item = {}
            for k, v in row.items():
                if isinstance(v, (datetime, date, time, Decimal, bytes)):
                    item[k] = json_default(v)
                else:
                    item[k] = v
            items.append(item)
        return items
    finally:
        conn.close()
