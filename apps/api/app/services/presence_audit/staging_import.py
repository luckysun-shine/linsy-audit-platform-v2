"""轨迹底表上传：全量覆盖 / 增量合并，staging 只保留当前快照。"""

from __future__ import annotations

import csv
import io
import json
import threading
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable

from openpyxl import load_workbook

from app.services.presence_audit.bundle import presence_db_config

LOCK_NAME = "linsy_presence_staging_import"
MESSAGE_LIMIT = 1000
JOB_TYPES = ("file_import", "compact_stg", "warehouse_run")
WAREHOUSE_ACTIONS = {
    "full": "整体更新",
    "promote": "提升贴源",
    "refresh_dims": "刷新主数据",
    "sync_attendance": "同步考勤",
    "build_days": "重算轨迹",
}
MAX_WAREHOUSE_DAYS = 400
SOURCES = {
    "door": {
        "table": "stg_door_open",
        "ods_table": "ods_face_pass",
        "label": "开门记录",
        "accept": [".xlsx"],
        "hint": "Excel，第 1 行为表头，从第 2 行起导入",
        "date_sql": "SELECT MIN(DATE(pass_time)) AS d1, MAX(DATE(pass_time)) AS d2, COUNT(*) AS cnt FROM stg_door_open",
    },
    "endpoint": {
        "table": "stg_endpoint_event",
        "ods_table": "ods_endpoint_event",
        "label": "员工设备记录",
        "accept": [".csv"],
        "hint": "CSV，支持 UTF-8 / GB18030，需包含设备标识码、行为、操作时间",
        "date_sql": "SELECT MIN(DATE(event_time)) AS d1, MAX(DATE(event_time)) AS d2, COUNT(*) AS cnt FROM stg_endpoint_event",
    },
    "parking": {
        "table": "stg_parking_access",
        "ods_table": "ods_vehicle_access",
        "label": "车场进出",
        "accept": [".xlsx"],
        "hint": "Excel，第 2 行为表头，从第 3 行起导入",
        "date_sql": "SELECT MIN(DATE(enter_time)) AS d1, MAX(DATE(COALESCE(leave_time, enter_time))) AS d2, COUNT(*) AS cnt FROM stg_parking_access",
    },
    "permit": {
        "table": "stg_vehicle_permit",
        "ods_table": None,
        "label": "车辆开通",
        "accept": [".xlsx"],
        "hint": "Excel，第 2 行为表头，从第 3 行起导入；多车牌会拆行",
        "date_sql": "SELECT NULL AS d1, NULL AS d2, COUNT(*) AS cnt FROM stg_vehicle_permit",
    },
}
SOURCE_ALIASES = {
    "stg_door_open": "door",
    "stg_endpoint_event": "endpoint",
    "stg_parking_access": "parking",
    "stg_vehicle_permit": "permit",
    **{key: key for key in SOURCES},
}

INSERT_SQL = {
    "door": """
        INSERT INTO stg_door_open(
          person_name, employee_no, person_id, org_path, pass_time, gate_name, area_name,
          open_mode, card_no, auth_result, temperature, temperature_status, image_url, alcohol_check, batch_id
        ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """,
    "endpoint": """
        INSERT INTO stg_endpoint_event(
          employee_account, user_name, user_dir, terminal_name, terminal_alias, terminal_user,
          device_fingerprint, terminal_group, terminal_ip, mac_addr, behavior, event_time, batch_id
        ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """,
    "parking": """
        INSERT INTO stg_parking_access(
          parking_lot, card_face_no, plate_no, owner_name, owner_mobile,
          enter_time, enter_gate, enter_identity, enter_mode, enter_reason,
          leave_time, leave_gate, leave_mode, leave_identity, leave_reason,
          park_fee, flow_no, batch_id
        ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """,
    "permit": """
        INSERT INTO stg_vehicle_permit(
          owner_name, owner_mobile, plate_no, ticket_type, stall_no, stall_qty,
          valid_range, valid_status, freeze_period, online_renew, apply_lots, batch_id
        ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """,
}


def connect_long():
    import pymysql

    cfg = presence_db_config()
    cfg.update({"read_timeout": 1800, "write_timeout": 1800, "autocommit": False})
    return pymysql.connect(**cfg)


def resolve_source(source: str) -> str:
    key = SOURCE_ALIASES.get((source or "").strip())
    if not key:
        raise ValueError("不支持的底表类型")
    return key


def source_spec(source: str) -> dict[str, Any]:
    return SOURCES[resolve_source(source)]


def parse_dt(value):
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.replace(microsecond=0)
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    text = str(value).strip().replace("/", "-")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(text[:19], fmt)
        except ValueError:
            continue
    return None


def _text(value, limit: int | None = None) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    return text[:limit] if limit else text


def _cell(row: tuple, index: int):
    return row[index] if row and len(row) > index else None


def parse_door(content: bytes) -> list[tuple]:
    wb = load_workbook(io.BytesIO(content), data_only=True)
    ws = wb.active
    rows = []
    for r in range(2, ws.max_row + 1):
        name = ws.cell(r, 1).value
        if name is None:
            continue
        rows.append(
            (
                _text(name, 64),
                _text(ws.cell(r, 2).value, 32),
                _text(ws.cell(r, 3).value, 64),
                _text(ws.cell(r, 4).value, 512),
                parse_dt(ws.cell(r, 5).value),
                _text(ws.cell(r, 6).value, 128),
                _text(ws.cell(r, 7).value, 128),
                _text(ws.cell(r, 8).value, 64),
                _text(ws.cell(r, 9).value, 64),
                _text(ws.cell(r, 10).value, 64),
                _text(ws.cell(r, 11).value, 32),
                _text(ws.cell(r, 12).value, 32),
                _text(ws.cell(r, 13).value, 512),
                _text(ws.cell(r, 14).value, 64),
            )
        )
    wb.close()
    return rows


def parse_endpoint(content: bytes) -> list[tuple]:
    text = None
    for encoding in ("utf-8-sig", "gb18030", "gbk"):
        try:
            text = content.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        text = content.decode("gb18030", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    rows = []
    for row in reader:
        rows.append(
            (
                _text(row.get("员工账号"), 64),
                _text(row.get("用户姓名"), 64),
                _text(row.get("用户目录"), 128),
                _text(row.get("终端名"), 128),
                _text(row.get("终端备注名"), 128),
                _text(row.get("终端用户名"), 64),
                _text(row.get("设备标识码"), 128),
                _text(row.get("终端分组"), 128),
                _text(row.get("终端IP"), 64),
                _text(row.get("MAC地址"), 64),
                _text(row.get("行为"), 64),
                parse_dt(row.get("操作时间")),
            )
        )
    return rows


def parse_parking(content: bytes) -> list[tuple]:
    wb = load_workbook(io.BytesIO(content), data_only=True)
    ws = wb.active
    rows = []
    for row in ws.iter_rows(min_row=3, values_only=True):
        if not row or _cell(row, 2) is None:
            continue
        fee = _cell(row, 19)
        try:
            fee = float(fee) if fee not in (None, "") else None
        except Exception:
            fee = None
        rows.append(
            (
                _cell(row, 0),
                _cell(row, 1),
                _cell(row, 2),
                _cell(row, 3),
                str(_cell(row, 4)) if _cell(row, 4) is not None else None,
                parse_dt(_cell(row, 5)),
                _cell(row, 6),
                _cell(row, 7),
                _cell(row, 8),
                _cell(row, 9),
                parse_dt(_cell(row, 12)),
                _cell(row, 13),
                _cell(row, 14),
                _cell(row, 15),
                _cell(row, 16),
                fee,
                _cell(row, 24),
            )
        )
    wb.close()
    return rows


def parse_permit(content: bytes) -> list[tuple]:
    wb = load_workbook(io.BytesIO(content), data_only=True)
    ws = wb.active
    rows = []
    for row in ws.iter_rows(min_row=3, values_only=True):
        if not row or _cell(row, 2) is None:
            continue
        qty = _cell(row, 5)
        try:
            qty = int(qty) if qty not in (None, "") else None
        except Exception:
            qty = None
        plates = [p.strip() for p in str(_cell(row, 2)).replace("，", ",").split(",") if p.strip()]
        valid_range = _cell(row, 6)
        vr = str(valid_range)[:256] if valid_range is not None else None
        for plate in plates:
            rows.append(
                (
                    _cell(row, 0),
                    str(_cell(row, 1)) if _cell(row, 1) is not None else None,
                    plate[:64],
                    _cell(row, 3),
                    _cell(row, 4),
                    qty,
                    vr,
                    _cell(row, 7),
                    _cell(row, 8),
                    _cell(row, 9),
                    _cell(row, 10),
                )
            )
    wb.close()
    return rows


def parse_upload(source: str, content: bytes) -> list[tuple]:
    source = resolve_source(source)
    if source == "door":
        return parse_door(content)
    if source == "endpoint":
        return parse_endpoint(content)
    if source == "parking":
        return parse_parking(content)
    return parse_permit(content)


def row_key(source: str, row: tuple) -> str:
    source = resolve_source(source)
    if source == "door":
        return "|".join([str(row[1] or ""), str(row[4] or ""), str(row[5] or "")])
    if source == "endpoint":
        return "|".join([str(row[6] or ""), str(row[11] or ""), str(row[10] or "")])
    if source == "parking":
        if row[16]:
            return f"FLOW|{row[16]}"
        return "|".join([str(row[2] or ""), str(row[5] or ""), str(row[10] or "")])
    return "|".join([str(row[2] or ""), str(row[6] or ""), str(row[0] or "")])


def collect_dates(source: str, rows: Iterable[tuple]) -> set[str]:
    source = resolve_source(source)
    dates: set[str] = set()
    for row in rows:
        values = []
        if source == "door":
            values = [row[4]]
        elif source == "endpoint":
            values = [row[11]]
        elif source == "parking":
            values = [row[5], row[10]]
        for value in values:
            if isinstance(value, datetime):
                dates.add(value.date().isoformat())
            elif isinstance(value, date):
                dates.add(value.isoformat())
    return dates


def _dump(detail: dict[str, Any]) -> str:
    text = json.dumps(detail, ensure_ascii=False, default=str)
    if len(text) <= MESSAGE_LIMIT:
        return text
    slim = {
        key: detail[key]
        for key in (
            "source", "mode", "filename", "action", "step", "error", "parsed", "inserted", "after",
            "dateFrom", "dateTo", "current", "total", "percent", "currentDate",
        )
        if key in detail
    }
    text = json.dumps(slim, ensure_ascii=False, default=str)
    return text[:MESSAGE_LIMIT]


def _job_payload(row: dict[str, Any]) -> dict[str, Any]:
    detail: dict[str, Any] = {}
    raw = row.get("message") or ""
    if raw.startswith("{"):
        try:
            detail = json.loads(raw)
        except json.JSONDecodeError:
            detail = {"text": raw}
    else:
        detail = {"text": raw}
    return {
        "id": row["batch_id"],
        "type": row.get("batch_type"),
        "status": row["status"],
        "startedAt": row["started_at"].isoformat(sep=" ", timespec="seconds") if row.get("started_at") else None,
        "finishedAt": row["finished_at"].isoformat(sep=" ", timespec="seconds") if row.get("finished_at") else None,
        **detail,
    }


def _write_job(cur, job_id: str, batch_type: str, status: str, detail: dict[str, Any], finished: bool = False):
    cur.execute(
        """
        INSERT INTO etl_batch_log(batch_id, batch_type, biz_date, status, message, started_at, finished_at)
        VALUES (%s,%s,'1970-01-01',%s,%s,NOW(), IF(%s, NOW(), NULL))
        ON DUPLICATE KEY UPDATE status=VALUES(status), message=VALUES(message),
          finished_at=IF(%s, NOW(), finished_at)
        """,
        (job_id, batch_type, status, _dump(detail), finished, finished),
    )


def _lock_ok(cur) -> bool:
    cur.execute("SELECT GET_LOCK(%s, 0) AS ok", (LOCK_NAME,))
    return int((cur.fetchone() or {}).get("ok") or 0) == 1


def _release_lock(conn) -> None:
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT RELEASE_LOCK(%s)", (LOCK_NAME,))
        conn.commit()
    except Exception:
        pass


def _recover_stale_jobs(conn) -> None:
    with conn.cursor() as cur:
        if not _lock_ok(cur):
            return
        cur.execute(
            """
            UPDATE etl_batch_log
               SET status='failed', message=%s, finished_at=NOW()
             WHERE batch_type IN ('file_import', 'compact_stg', 'warehouse_run')
               AND status='running'
            """,
            (_dump({"step": "任务中断", "error": "后台进程已结束，请重新提交"}),),
        )
        cur.execute("SELECT RELEASE_LOCK(%s)", (LOCK_NAME,))
    conn.commit()


def list_sources() -> dict[str, Any]:
    conn = connect_long()
    try:
        _recover_stale_jobs(conn)
        items = []
        with conn.cursor() as cur:
            for key, spec in SOURCES.items():
                cur.execute(spec["date_sql"])
                row = cur.fetchone() or {}
                cur.execute(
                    "SELECT COUNT(DISTINCT batch_id) AS batches, MAX(load_time) AS last_load FROM " + spec["table"]
                )
                extra = cur.fetchone() or {}
                last_load = extra.get("last_load")
                items.append(
                    {
                        "key": key,
                        "label": spec["label"],
                        "table": spec["table"],
                        "accept": spec["accept"],
                        "hint": spec["hint"],
                        "rowCount": int(row.get("cnt") or 0),
                        "dateFrom": str(row["d1"])[:10] if row.get("d1") else None,
                        "dateTo": str(row["d2"])[:10] if row.get("d2") else None,
                        "batchCount": int(extra.get("batches") or 0),
                        "lastLoad": last_load.isoformat(sep=" ", timespec="seconds") if last_load else None,
                    }
                )
            cur.execute(
                """
                SELECT batch_id, batch_type, status, message, started_at, finished_at
                  FROM etl_batch_log
                 WHERE batch_type IN ('file_import', 'compact_stg', 'warehouse_run')
                 ORDER BY started_at DESC
                 LIMIT 12
                """
            )
            jobs = [_job_payload(item) for item in cur.fetchall()]
            warehouse = _warehouse_status(cur, items)
            cur.execute("SELECT IS_USED_LOCK(%s) AS holder", (LOCK_NAME,))
            running = bool((cur.fetchone() or {}).get("holder"))
        return {"sources": items, "jobs": jobs, "running": running, "warehouse": warehouse}
    finally:
        conn.close()


def get_job(job_id: str) -> dict[str, Any] | None:
    conn = connect_long()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT batch_id, batch_type, status, message, started_at, finished_at
                  FROM etl_batch_log
                 WHERE batch_id=%s AND batch_type IN ('file_import', 'compact_stg', 'warehouse_run')
                 ORDER BY started_at DESC LIMIT 1
                """,
                (job_id,),
            )
            row = cur.fetchone()
            return _job_payload(row) if row else None
    finally:
        conn.close()


def start_import_job(
    *,
    source: str,
    mode: str,
    filename: str,
    content: bytes,
    rebuild: bool,
    actor: str,
    upload_root: str,
) -> dict[str, Any]:
    source = resolve_source(source)
    spec = source_spec(source)
    if mode not in {"full", "incremental"}:
        raise ValueError("更新方式只能是全量或增量")
    suffix = Path(filename).suffix.lower()
    if suffix not in spec["accept"]:
        raise ValueError(f"{spec['label']} 仅支持 {' / '.join(spec['accept'])}")
    if not content:
        raise ValueError("上传文件为空")

    conn = connect_long()
    try:
        with conn.cursor() as cur:
            if not _lock_ok(cur):
                raise RuntimeError("已有底表导入或仓更新任务在执行，请等当前任务结束")
            job_id = "I" + datetime.now().strftime("%Y%m%d%H%M%S") + uuid.uuid4().hex[:6]
            folder = Path(upload_root) / "presence-staging"
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / f"{job_id}{suffix}"
            path.write_bytes(content)
            _write_job(
                cur,
                job_id,
                "file_import",
                "running",
                {
                    "source": source,
                    "mode": mode,
                    "filename": filename,
                    "rebuild": rebuild,
                    "actor": actor,
                    "step": "已接收文件，开始导入",
                },
            )
        conn.commit()
    except Exception:
        _release_lock(conn)
        conn.close()
        raise

    thread = threading.Thread(
        target=_run_import_job,
        kwargs={
            "conn": conn,
            "job_id": job_id,
            "source": source,
            "mode": mode,
            "path": str(path),
            "filename": filename,
            "rebuild": rebuild,
            "actor": actor,
        },
        daemon=True,
        name=f"presence-import-{job_id}",
    )
    thread.start()
    return {"id": job_id, "status": "running"}


def start_compact_job(actor: str) -> dict[str, Any]:
    conn = connect_long()
    try:
        with conn.cursor() as cur:
            if not _lock_ok(cur):
                raise RuntimeError("已有底表导入或仓更新任务在执行，请等当前任务结束")
            job_id = "C" + datetime.now().strftime("%Y%m%d%H%M%S") + uuid.uuid4().hex[:6]
            _write_job(cur, job_id, "compact_stg", "running", {"actor": actor, "step": "开始清理重复底表"})
        conn.commit()
    except Exception:
        _release_lock(conn)
        conn.close()
        raise
    threading.Thread(
        target=_run_compact_job,
        args=(conn, job_id, actor),
        daemon=True,
        name=f"presence-compact-{job_id}",
    ).start()
    return {"id": job_id, "status": "running"}


def _call_proc(conn, sql: str, params: tuple) -> None:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        while cur.nextset():
            pass
    conn.commit()


def _run_import_job(conn, job_id: str, source: str, mode: str, path: str, filename: str, rebuild: bool, actor: str):
    spec = source_spec(source)
    try:
        _update_job(conn, job_id, "file_import", {"step": "正在解析文件", "source": source, "mode": mode, "filename": filename})
        rows = parse_upload(source, Path(path).read_bytes())
        if not rows:
            raise ValueError("文件中没有可导入的数据行")
        dates = collect_dates(source, rows)
        old_dates = existing_dates(conn, source) if mode == "full" else dates_for_keys(conn, source, rows)
        _update_job(
            conn,
            job_id,
            "file_import",
            {"step": f"正在写入 {spec['table']}", "parsed": len(rows), "source": source, "mode": mode, "filename": filename},
        )
        stats = apply_rows(conn, source, mode, rows, job_id)
        stamp_current_batch(conn, source, job_id)
        if mode == "full" and spec["ods_table"]:
            with conn.cursor() as cur:
                cur.execute(f"DELETE FROM {spec['ods_table']}")
            conn.commit()
        _update_job(conn, job_id, "file_import", {"step": "正在提升到贴源表", "source": source, "mode": mode, **stats})
        _call_proc(conn, "CALL sp_promote_stg_to_ods(%s)", (job_id,))
        _call_proc(conn, "CALL sp_refresh_dims(%s)", (job_id,))
        rebuilt: list[str] = []
        if rebuild:
            targets = sorted(dates | old_dates)
            if source == "permit":
                targets = sorted(existing_dates(conn, "parking"))
            for index, biz in enumerate(targets, start=1):
                _update_job(
                    conn,
                    job_id,
                    "file_import",
                    {
                        "step": f"正在重算 {biz}（{index}/{len(targets)}）",
                        "source": source,
                        "mode": mode,
                        **stats,
                        "rebuildTotal": len(targets),
                    },
                )
                _call_proc(conn, "CALL sp_build_employee_day(%s, %s)", (biz, job_id))
                rebuilt.append(biz)
        detail = {
            "source": source,
            "mode": mode,
            "filename": filename,
            "actor": actor,
            "step": "导入完成",
            "parsed": len(rows),
            **stats,
            "rebuiltDays": len(rebuilt),
        }
        with conn.cursor() as cur:
            _write_job(cur, job_id, "file_import", "success", detail, finished=True)
        conn.commit()
    except Exception as exc:
        try:
            conn.rollback()
        except Exception:
            pass
        try:
            with conn.cursor() as cur:
                _write_job(
                    cur,
                    job_id,
                    "file_import",
                    "failed",
                    {"source": source, "mode": mode, "filename": filename, "step": "导入失败", "error": str(exc)[:400]},
                    finished=True,
                )
            conn.commit()
        except Exception:
            pass
    finally:
        _release_lock(conn)
        conn.close()
        try:
            Path(path).unlink(missing_ok=True)
        except OSError:
            pass


def _run_compact_job(conn, job_id: str, actor: str):
    try:
        summary = compact_staging(conn, job_id)
        _call_proc(conn, "CALL sp_promote_stg_to_ods(%s)", (job_id,))
        _call_proc(conn, "CALL sp_refresh_dims(%s)", (job_id,))
        with conn.cursor() as cur:
            _write_job(
                cur,
                job_id,
                "compact_stg",
                "success",
                {"actor": actor, "step": "重复底表已清理", "tables": summary},
                finished=True,
            )
        conn.commit()
    except Exception as exc:
        try:
            conn.rollback()
        except Exception:
            pass
        try:
            with conn.cursor() as cur:
                _write_job(cur, job_id, "compact_stg", "failed", {"step": "清理失败", "error": str(exc)[:400]}, finished=True)
            conn.commit()
        except Exception:
            pass
    finally:
        _release_lock(conn)
        conn.close()


def _update_job(conn, job_id: str, batch_type: str, detail: dict[str, Any]):
    with conn.cursor() as cur:
        _write_job(cur, job_id, batch_type, "running", detail)
    conn.commit()


def apply_rows(conn, source: str, mode: str, rows: list[tuple], batch_id: str) -> dict[str, int]:
    source = resolve_source(source)
    spec = source_spec(source)
    table = spec["table"]
    unique = {}
    for row in rows:
        unique[row_key(source, row)] = row
    kept = list(unique.values())
    with conn.cursor() as cur:
        cur.execute(f"SELECT COUNT(*) AS c FROM {table}")
        before = int((cur.fetchone() or {}).get("c") or 0)
        deleted = 0
        if mode == "full":
            cur.execute(f"DELETE FROM {table}")
            deleted = before
        else:
            deleted = _delete_matching(cur, source, kept)
        payload = [tuple(list(row) + [batch_id]) for row in kept]
        sql = INSERT_SQL[source]
        for i in range(0, len(payload), 1000):
            cur.executemany(sql, payload[i : i + 1000])
        cur.execute(f"SELECT COUNT(*) AS c FROM {table}")
        after = int((cur.fetchone() or {}).get("c") or 0)
    conn.commit()
    return {
        "before": before,
        "deleted": deleted,
        "inserted": len(kept),
        "deduped": len(rows) - len(kept),
        "after": after,
    }


def _delete_matching(cur, source: str, rows: list[tuple]) -> int:
    if not rows:
        return 0
    table = source_spec(source)["table"]
    if source == "door":
        cur.execute(
            """
            CREATE TEMPORARY TABLE tmp_presence_keys (
              employee_no VARCHAR(32) NULL,
              pass_time DATETIME NULL,
              gate_name VARCHAR(128) NULL,
              KEY idx_tmp_door (employee_no, pass_time)
            )
            """
        )
        cur.executemany(
            "INSERT INTO tmp_presence_keys(employee_no, pass_time, gate_name) VALUES (%s,%s,%s)",
            [(row[1], row[4], row[5]) for row in rows],
        )
        cur.execute(
            f"""
            DELETE s FROM {table} s
            JOIN tmp_presence_keys k
              ON s.employee_no <=> k.employee_no
             AND s.pass_time <=> k.pass_time
             AND s.gate_name <=> k.gate_name
            """
        )
    elif source == "endpoint":
        cur.execute(
            """
            CREATE TEMPORARY TABLE tmp_presence_keys (
              device_fingerprint VARCHAR(128) NULL,
              event_time DATETIME NULL,
              behavior VARCHAR(64) NULL,
              KEY idx_tmp_ep (device_fingerprint, event_time)
            )
            """
        )
        cur.executemany(
            "INSERT INTO tmp_presence_keys(device_fingerprint, event_time, behavior) VALUES (%s,%s,%s)",
            [(row[6], row[11], row[10]) for row in rows],
        )
        cur.execute(
            f"""
            DELETE s FROM {table} s
            JOIN tmp_presence_keys k
              ON s.device_fingerprint <=> k.device_fingerprint
             AND s.event_time <=> k.event_time
             AND s.behavior <=> k.behavior
            """
        )
    elif source == "parking":
        cur.execute(
            """
            CREATE TEMPORARY TABLE tmp_presence_keys (
              flow_no VARCHAR(64) NULL,
              plate_no VARCHAR(64) NULL,
              enter_time DATETIME NULL,
              leave_time DATETIME NULL,
              KEY idx_tmp_park_flow (flow_no),
              KEY idx_tmp_park_plate (plate_no, enter_time)
            )
            """
        )
        cur.executemany(
            "INSERT INTO tmp_presence_keys(flow_no, plate_no, enter_time, leave_time) VALUES (%s,%s,%s,%s)",
            [(row[16], row[2], row[5], row[10]) for row in rows],
        )
        cur.execute(
            f"""
            DELETE s FROM {table} s
            JOIN tmp_presence_keys k
              ON (
                   (k.flow_no IS NOT NULL AND k.flow_no <> '' AND s.flow_no = k.flow_no)
                OR (
                     (k.flow_no IS NULL OR k.flow_no = '')
                 AND s.plate_no <=> k.plate_no
                 AND s.enter_time <=> k.enter_time
                 AND s.leave_time <=> k.leave_time
                )
              )
            """
        )
    else:
        cur.execute(
            """
            CREATE TEMPORARY TABLE tmp_presence_keys (
              plate_no VARCHAR(64) NULL,
              valid_range VARCHAR(256) NULL,
              owner_name VARCHAR(64) NULL,
              KEY idx_tmp_permit (plate_no)
            )
            """
        )
        cur.executemany(
            "INSERT INTO tmp_presence_keys(plate_no, valid_range, owner_name) VALUES (%s,%s,%s)",
            [(row[2], row[6], row[0]) for row in rows],
        )
        cur.execute(
            f"""
            DELETE s FROM {table} s
            JOIN tmp_presence_keys k
              ON s.plate_no <=> k.plate_no
             AND s.valid_range <=> k.valid_range
             AND s.owner_name <=> k.owner_name
            """
        )
    deleted = cur.rowcount
    cur.execute("DROP TEMPORARY TABLE IF EXISTS tmp_presence_keys")
    return max(deleted, 0)


def stamp_current_batch(conn, source: str, batch_id: str):
    table = source_spec(source)["table"]
    with conn.cursor() as cur:
        cur.execute(f"UPDATE {table} SET batch_id=%s", (batch_id,))
    conn.commit()


def compact_staging(conn, batch_id: str) -> dict[str, Any]:
    summary = {}
    statements = {
        "stg_door_open": """
            DELETE t FROM stg_door_open t
            JOIN (
              SELECT employee_no, pass_time, gate_name, MAX(stg_id) AS keep_id
                FROM stg_door_open
               GROUP BY employee_no, pass_time, gate_name
              HAVING COUNT(*) > 1
            ) d
              ON t.employee_no <=> d.employee_no
             AND t.pass_time <=> d.pass_time
             AND t.gate_name <=> d.gate_name
            WHERE t.stg_id <> d.keep_id
        """,
        "stg_endpoint_event": """
            DELETE t FROM stg_endpoint_event t
            JOIN (
              SELECT device_fingerprint, event_time, behavior, MAX(stg_id) AS keep_id
                FROM stg_endpoint_event
               GROUP BY device_fingerprint, event_time, behavior
              HAVING COUNT(*) > 1
            ) d
              ON t.device_fingerprint <=> d.device_fingerprint
             AND t.event_time <=> d.event_time
             AND t.behavior <=> d.behavior
            WHERE t.stg_id <> d.keep_id
        """,
        "stg_parking_access": """
            DELETE t FROM stg_parking_access t
            JOIN (
              SELECT flow_no, MAX(stg_id) AS keep_id
                FROM stg_parking_access
               WHERE flow_no IS NOT NULL AND flow_no <> ''
               GROUP BY flow_no
              HAVING COUNT(*) > 1
            ) d ON t.flow_no = d.flow_no
            WHERE t.stg_id <> d.keep_id
        """,
        "stg_vehicle_permit": """
            DELETE t FROM stg_vehicle_permit t
            JOIN (
              SELECT plate_no, valid_range, owner_name, MAX(stg_id) AS keep_id
                FROM stg_vehicle_permit
               GROUP BY plate_no, valid_range, owner_name
              HAVING COUNT(*) > 1
            ) d
              ON t.plate_no <=> d.plate_no
             AND t.valid_range <=> d.valid_range
             AND t.owner_name <=> d.owner_name
            WHERE t.stg_id <> d.keep_id
        """,
    }
    parking_fallback = """
        DELETE t FROM stg_parking_access t
        JOIN (
          SELECT plate_no, enter_time, leave_time, MAX(stg_id) AS keep_id
            FROM stg_parking_access
           WHERE flow_no IS NULL OR flow_no = ''
           GROUP BY plate_no, enter_time, leave_time
          HAVING COUNT(*) > 1
        ) d
          ON t.plate_no <=> d.plate_no
         AND t.enter_time <=> d.enter_time
         AND t.leave_time <=> d.leave_time
        WHERE (t.flow_no IS NULL OR t.flow_no = '')
          AND t.stg_id <> d.keep_id
    """
    with conn.cursor() as cur:
        for table, sql in statements.items():
            cur.execute(f"SELECT COUNT(*) AS c FROM {table}")
            before = int((cur.fetchone() or {}).get("c") or 0)
            cur.execute(sql)
            if table == "stg_parking_access":
                cur.execute(parking_fallback)
            cur.execute(f"UPDATE {table} SET batch_id=%s", (batch_id,))
            cur.execute(f"SELECT COUNT(*) AS c FROM {table}")
            after = int((cur.fetchone() or {}).get("c") or 0)
            summary[table] = {"before": before, "after": after, "removed": before - after}
    conn.commit()
    return summary


def existing_dates(conn, source: str) -> set[str]:
    source = resolve_source(source)
    spec = source_spec(source)
    dates: set[str] = set()
    table_sql = {
        "door": "SELECT DISTINCT DATE(pass_time) AS d FROM stg_door_open WHERE pass_time IS NOT NULL",
        "endpoint": "SELECT DISTINCT DATE(event_time) AS d FROM stg_endpoint_event WHERE event_time IS NOT NULL",
        "parking": """
            SELECT DISTINCT DATE(enter_time) AS d FROM stg_parking_access WHERE enter_time IS NOT NULL
            UNION
            SELECT DISTINCT DATE(leave_time) AS d FROM stg_parking_access WHERE leave_time IS NOT NULL
        """,
        "permit": None,
    }[source]
    with conn.cursor() as cur:
        if table_sql:
            cur.execute(table_sql)
            for row in cur.fetchall():
                if row.get("d"):
                    dates.add(str(row["d"])[:10])
        if spec.get("ods_table"):
            cur.execute(f"SELECT DISTINCT biz_date AS d FROM {spec['ods_table']}")
            for row in cur.fetchall():
                if row.get("d"):
                    dates.add(str(row["d"])[:10])
    return dates


def dates_for_keys(conn, source: str, rows: list[tuple]) -> set[str]:
    source = resolve_source(source)
    if source == "permit" or not rows:
        return set()
    dates: set[str] = set()
    with conn.cursor() as cur:
        if source == "door":
            cur.execute(
                """
                CREATE TEMPORARY TABLE tmp_presence_dates (
                  employee_no VARCHAR(32) NULL, pass_time DATETIME NULL, gate_name VARCHAR(128) NULL
                )
                """
            )
            cur.executemany(
                "INSERT INTO tmp_presence_dates VALUES (%s,%s,%s)",
                [(row[1], row[4], row[5]) for row in rows],
            )
            cur.execute(
                """
                SELECT DISTINCT DATE(s.pass_time) AS d
                  FROM stg_door_open s
                  JOIN tmp_presence_dates k
                    ON s.employee_no <=> k.employee_no
                   AND s.pass_time <=> k.pass_time
                   AND s.gate_name <=> k.gate_name
                 WHERE s.pass_time IS NOT NULL
                """
            )
        elif source == "endpoint":
            cur.execute(
                """
                CREATE TEMPORARY TABLE tmp_presence_dates (
                  device_fingerprint VARCHAR(128) NULL, event_time DATETIME NULL, behavior VARCHAR(64) NULL
                )
                """
            )
            cur.executemany(
                "INSERT INTO tmp_presence_dates VALUES (%s,%s,%s)",
                [(row[6], row[11], row[10]) for row in rows],
            )
            cur.execute(
                """
                SELECT DISTINCT DATE(s.event_time) AS d
                  FROM stg_endpoint_event s
                  JOIN tmp_presence_dates k
                    ON s.device_fingerprint <=> k.device_fingerprint
                   AND s.event_time <=> k.event_time
                   AND s.behavior <=> k.behavior
                 WHERE s.event_time IS NOT NULL
                """
            )
        else:
            cur.execute(
                """
                CREATE TEMPORARY TABLE tmp_presence_dates (
                  flow_no VARCHAR(64) NULL, plate_no VARCHAR(64) NULL,
                  enter_time DATETIME NULL, leave_time DATETIME NULL
                )
                """
            )
            cur.executemany(
                "INSERT INTO tmp_presence_dates VALUES (%s,%s,%s,%s)",
                [(row[16], row[2], row[5], row[10]) for row in rows],
            )
            cur.execute(
                """
                SELECT DISTINCT DATE(s.enter_time) AS d
                  FROM stg_parking_access s
                  JOIN tmp_presence_dates k
                    ON (
                         (k.flow_no IS NOT NULL AND k.flow_no <> '' AND s.flow_no = k.flow_no)
                      OR (
                           (k.flow_no IS NULL OR k.flow_no = '')
                       AND s.plate_no <=> k.plate_no
                       AND s.enter_time <=> k.enter_time
                       AND s.leave_time <=> k.leave_time
                      )
                    )
                 WHERE s.enter_time IS NOT NULL
                UNION
                SELECT DISTINCT DATE(s.leave_time) AS d
                  FROM stg_parking_access s
                  JOIN tmp_presence_dates k
                    ON (
                         (k.flow_no IS NOT NULL AND k.flow_no <> '' AND s.flow_no = k.flow_no)
                      OR (
                           (k.flow_no IS NULL OR k.flow_no = '')
                       AND s.plate_no <=> k.plate_no
                       AND s.enter_time <=> k.enter_time
                       AND s.leave_time <=> k.leave_time
                      )
                    )
                 WHERE s.leave_time IS NOT NULL
                """
            )
        for row in cur.fetchall():
            if row.get("d"):
                dates.add(str(row["d"])[:10])
        cur.execute("DROP TEMPORARY TABLE IF EXISTS tmp_presence_dates")
    return dates


def _as_date(value) -> str | None:
    if not value:
        return None
    return str(value)[:10]


def _warehouse_status(cur, sources: list[dict[str, Any]]) -> dict[str, Any]:
    cur.execute(
        "SELECT MIN(biz_date) AS d1, MAX(biz_date) AS d2, COUNT(DISTINCT biz_date) AS days, COUNT(*) AS cnt FROM dws_employee_day"
    )
    dws = cur.fetchone() or {}
    cur.execute("SELECT MIN(schedule_date) AS d1, MAX(schedule_date) AS d2 FROM ods_shift_schedule")
    attendance = cur.fetchone() or {}
    dates = []
    for item in sources:
        if item.get("dateFrom"):
            dates.append(item["dateFrom"])
        if item.get("dateTo"):
            dates.append(item["dateTo"])
    for value in (dws.get("d1"), dws.get("d2"), attendance.get("d1"), attendance.get("d2")):
        if value:
            dates.append(_as_date(value))
    suggested_from = min(dates) if dates else date.today().replace(month=1, day=1).isoformat()
    suggested_to = max(dates) if dates else date.today().isoformat()
    return {
        "dwsFrom": _as_date(dws.get("d1")),
        "dwsTo": _as_date(dws.get("d2")),
        "dwsDays": int(dws.get("days") or 0),
        "dwsRows": int(dws.get("cnt") or 0),
        "attendanceFrom": _as_date(attendance.get("d1")),
        "attendanceTo": _as_date(attendance.get("d2")),
        "suggestedFrom": suggested_from,
        "suggestedTo": suggested_to,
        "actions": [{"key": key, "label": label} for key, label in WAREHOUSE_ACTIONS.items()],
    }


def parse_warehouse_range(date_from: str | None, date_to: str | None) -> tuple[str, str]:
    if not date_from or not date_to:
        raise ValueError("请选择开始日期和结束日期")
    try:
        start = date.fromisoformat(str(date_from)[:10])
        end = date.fromisoformat(str(date_to)[:10])
    except ValueError as exc:
        raise ValueError("日期格式应为 YYYY-MM-DD") from exc
    if end < start:
        raise ValueError("结束日期不能早于开始日期")
    if (end - start).days + 1 > MAX_WAREHOUSE_DAYS:
        raise ValueError(f"一次最多重算 {MAX_WAREHOUSE_DAYS} 天")
    return start.isoformat(), end.isoformat()


def _iter_dates(date_from: str, date_to: str) -> list[str]:
    start = date.fromisoformat(date_from)
    end = date.fromisoformat(date_to)
    days = []
    current = start
    while current <= end:
        days.append(current.isoformat())
        current = date.fromordinal(current.toordinal() + 1)
    return days


def stamp_all_staging(conn, batch_id: str) -> None:
    with conn.cursor() as cur:
        for spec in SOURCES.values():
            cur.execute(f"UPDATE {spec['table']} SET batch_id=%s", (batch_id,))
    conn.commit()


def start_warehouse_job(
    *,
    action: str,
    actor: str,
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict[str, Any]:
    action = (action or "").strip()
    if action not in WAREHOUSE_ACTIONS:
        raise ValueError("不支持的仓更新动作")
    needs_dates = action in {"full", "sync_attendance", "build_days"}
    if needs_dates:
        date_from, date_to = parse_warehouse_range(date_from, date_to)
    conn = connect_long()
    try:
        with conn.cursor() as cur:
            if not _lock_ok(cur):
                raise RuntimeError("已有底表导入或仓更新任务在执行，请等当前任务结束")
            job_id = "W" + datetime.now().strftime("%Y%m%d%H%M%S") + uuid.uuid4().hex[:6]
            _write_job(
                cur,
                job_id,
                "warehouse_run",
                "running",
                {
                    "action": action,
                    "mode": action,
                    "actor": actor,
                    "dateFrom": date_from,
                    "dateTo": date_to,
                    "step": f"开始{WAREHOUSE_ACTIONS[action]}",
                    "percent": 0,
                },
            )
        conn.commit()
    except Exception:
        _release_lock(conn)
        conn.close()
        raise
    threading.Thread(
        target=_run_warehouse_job,
        kwargs={
            "conn": conn,
            "job_id": job_id,
            "action": action,
            "actor": actor,
            "date_from": date_from,
            "date_to": date_to,
        },
        daemon=True,
        name=f"presence-warehouse-{job_id}",
    ).start()
    return {"id": job_id, "status": "running"}


def _run_warehouse_job(conn, job_id: str, action: str, actor: str, date_from: str | None, date_to: str | None):
    label = WAREHOUSE_ACTIONS[action]
    try:
        if action in {"full", "promote", "refresh_dims"}:
            _update_job(conn, job_id, "warehouse_run", {"action": action, "step": "正在统一当前底表批号", "percent": 5})
            stamp_all_staging(conn, job_id)
        if action in {"full", "promote"}:
            _update_job(conn, job_id, "warehouse_run", {"action": action, "step": "正在提升贴源表", "percent": 15})
            _call_proc(conn, "CALL sp_promote_stg_to_ods(%s)", (job_id,))
        if action in {"full", "refresh_dims"}:
            _update_job(conn, job_id, "warehouse_run", {"action": action, "step": "正在刷新主数据", "percent": 30 if action == "full" else 50})
            _call_proc(conn, "CALL sp_refresh_dims(%s)", (job_id,))
        if action in {"full", "sync_attendance"}:
            _update_job(
                conn,
                job_id,
                "warehouse_run",
                {
                    "action": action,
                    "dateFrom": date_from,
                    "dateTo": date_to,
                    "step": f"正在同步考勤 {date_from} 至 {date_to}",
                    "percent": 40 if action == "full" else 20,
                },
            )
            _call_proc(conn, "CALL sp_sync_attendance_from_kq(%s, %s, %s)", (date_from, date_to, job_id))
        rebuilt = 0
        if action in {"full", "build_days"}:
            days = _iter_dates(date_from, date_to)
            total = len(days)
            base = 50 if action == "full" else 5
            span = 49 if action == "full" else 94
            for index, biz in enumerate(days, start=1):
                percent = base + int(span * (index - 1) / max(total, 1))
                _update_job(
                    conn,
                    job_id,
                    "warehouse_run",
                    {
                        "action": action,
                        "dateFrom": date_from,
                        "dateTo": date_to,
                        "current": index,
                        "total": total,
                        "currentDate": biz,
                        "percent": percent,
                        "step": f"正在重算 {biz}（{index}/{total}）",
                    },
                )
                _call_proc(conn, "CALL sp_build_employee_day(%s, %s)", (biz, job_id))
                rebuilt = index
        detail = {
            "action": action,
            "mode": action,
            "actor": actor,
            "dateFrom": date_from,
            "dateTo": date_to,
            "rebuiltDays": rebuilt,
            "percent": 100,
            "step": f"{label}完成",
        }
        with conn.cursor() as cur:
            _write_job(cur, job_id, "warehouse_run", "success", detail, finished=True)
        conn.commit()
    except Exception as exc:
        try:
            conn.rollback()
        except Exception:
            pass
        try:
            with conn.cursor() as cur:
                _write_job(
                    cur,
                    job_id,
                    "warehouse_run",
                    "failed",
                    {
                        "action": action,
                        "dateFrom": date_from,
                        "dateTo": date_to,
                        "step": f"{label}失败",
                        "error": str(exc)[:400],
                    },
                    finished=True,
                )
            conn.commit()
        except Exception:
            pass
    finally:
        _release_lock(conn)
        conn.close()
