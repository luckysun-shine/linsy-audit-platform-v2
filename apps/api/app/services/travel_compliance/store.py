# -*- coding: utf-8 -*-
"""差旅合规异常结果缓存：直接读取 ADS 结果表（合住/其他/履职），按批次签名失效。"""
from __future__ import annotations

import logging
import threading
import time
from collections import Counter, defaultdict
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

import pymysql

logger = logging.getLogger(__name__)

RULE_META = {
    "A": ("合住超订", "share"),
    "B": ("互证超订", "share"),
    "C": ("同城分住", "share"),
    "D1": ("重复预定", "other"),
    "D7": ("异常挂单", "other"),
    "D7X": ("无申请挂单", "other"),
    "D8": ("电竞酒店", "other"),
    "F1": ("出发履职", "duty"),
    "F2": ("返程履职", "duty"),
    "F3": ("用车场所", "duty"),
    "F4": ("用车时段", "duty"),
    "F5": ("酒店偏好", "duty"),
    "F6": ("用车轨迹", "duty"),
}
RULE_ORDER = list(RULE_META.keys())
CATEGORY_LABELS = {"share": "酒店合住", "other": "预定异常", "duty": "差旅履职"}

SIGNATURE_TTL_SECONDS = 60


def _ser(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, Decimal):
        return float(value)
    return value


def emp_key(emp_no: Any) -> str:
    raw = str(emp_no or "").strip()
    if not raw:
        return ""
    raw = raw.split(",")[0].strip()
    if raw.isdigit():
        return str(int(raw))
    return raw


def _split_list(value: Any) -> List[str]:
    return [p.strip() for p in str(value or "").split(",") if p.strip()]


class TravelComplianceStore:
    _lock = threading.Lock()
    _cache: Optional[Dict[str, Any]] = None
    _signature: Optional[Tuple] = None
    _signature_checked_at: float = 0.0

    def __init__(self):
        from app.services.travel_compliance.db import travel_db_config

        self.db_config = travel_db_config()

    def _connect(self):
        return pymysql.connect(**self.db_config)

    @staticmethod
    def _fetch_dicts(cursor, sql: str, params=None) -> List[Dict[str, Any]]:
        cursor.execute(sql, params or ())
        cols = [d[0] for d in cursor.description]
        return [{cols[i]: _ser(r[i]) for i in range(len(cols))} for r in cursor.fetchall()]

    def _read_signature(self, cursor) -> Tuple:
        cursor.execute(
            """
            SELECT
              (SELECT CONCAT(COUNT(*), '|', IFNULL(MAX(etl_time), '')) FROM ads_share_finding),
              (SELECT CONCAT(COUNT(*), '|', IFNULL(MAX(etl_time), '')) FROM ads_other_finding),
              (SELECT CONCAT(COUNT(*), '|', IFNULL(MAX(etl_time), '')) FROM ads_duty_finding)
            """
        )
        return tuple(cursor.fetchone())

    def get(self, force: bool = False) -> Dict[str, Any]:
        cls = type(self)
        now = time.time()
        if (
            not force
            and cls._cache is not None
            and now - cls._signature_checked_at < SIGNATURE_TTL_SECONDS
        ):
            return cls._cache

        with cls._lock:
            conn = self._connect()
            try:
                with conn.cursor() as cursor:
                    signature = self._read_signature(cursor)
                    cls._signature_checked_at = time.time()
                    if not force and cls._cache is not None and signature == cls._signature:
                        return cls._cache
                    started = time.time()
                    cls._cache = self._load(cursor)
                    cls._signature = signature
                    logger.info(
                        "差旅合规异常缓存已加载：%s 条，耗时 %.2fs",
                        len(cls._cache["findings"]),
                        time.time() - started,
                    )
                    return cls._cache
            finally:
                conn.close()

    def _load(self, cursor) -> Dict[str, Any]:
        people_rows = self._fetch_dicts(
            cursor,
            """
            SELECT emp_k, MAX(emp_no) emp_no, MAX(emp_name) emp_name,
                   MAX(onename) dept_name
            FROM dws_trip_member
            GROUP BY emp_k
            """,
        )
        people: Dict[str, Dict[str, Any]] = {
            r["emp_k"]: {
                "empK": r["emp_k"],
                "empNo": r["emp_no"],
                "empName": r["emp_name"],
                "deptName": r["dept_name"] or "",
            }
            for r in people_rows
            if r.get("emp_k")
        }

        trip_rows = self._fetch_dicts(
            cursor,
            """
            SELECT trip_id, apply_no, applicant_emp, applicant_name, start_time, end_time,
                   dest_list, apply_status
            FROM dws_trip_wide
            """,
        )
        trips = {r["apply_no"]: r for r in trip_rows if r.get("apply_no")}

        findings: List[Dict[str, Any]] = []

        share_members: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for r in self._fetch_dicts(
            cursor,
            "SELECT finding_id, emp_k, emp_no, emp_name, onename, in_present FROM ads_share_member",
        ):
            share_members[r["finding_id"]].append(r)

        for r in self._fetch_dicts(
            cursor,
            """
            SELECT finding_id, rule_code, risk_level, city, hotel_names, onename,
                   share_cnt, expect_rooms, actual_rooms, extra_rooms, episode_start,
                   episode_end, episode_nights, amount_alloc, member_names, apply_no,
                   apply_nos, remark, flag_has_report, report_summary
            FROM ads_share_finding
            """,
        ):
            members = share_members.get(r["finding_id"], [])
            emp_keys = [m["emp_k"] for m in members if m.get("emp_k")]
            findings.append(
                {
                    "findingId": r["finding_id"],
                    "category": "share",
                    "ruleCode": r["rule_code"],
                    "riskLevel": r["risk_level"] or "",
                    "eventDate": r["episode_start"] or "",
                    "eventEnd": r["episode_end"] or "",
                    "empKeys": emp_keys,
                    "empK": emp_keys[0] if emp_keys else "",
                    "empName": r["member_names"] or "",
                    "deptName": r["onename"] or "",
                    "applyNo": r["apply_no"] or "",
                    "applyNos": _split_list(r["apply_nos"]) or _split_list(r["apply_no"]),
                    "city": r["city"] or "",
                    "place": r["hotel_names"] or "",
                    "amount": r["amount_alloc"],
                    "keyword": "",
                    "remark": r["remark"] or "",
                    "metric": (
                        f"应订{r['expect_rooms'] or 0}间/实订{r['actual_rooms'] or 0}间"
                        f"·{r['episode_nights'] or 0}晚"
                    ),
                    "hasReport": r["flag_has_report"] or "",
                }
            )

        for r in self._fetch_dicts(
            cursor,
            """
            SELECT finding_id, rule_code, risk_level, order_no, guest_name, emp_no, city,
                   hotel_name, room_type, check_in, check_out, amount, apply_no,
                   apply_status, hit_keyword, remark
            FROM ads_other_finding
            """,
        ):
            ek = emp_key(r["emp_no"])
            person = people.get(ek) or {}
            findings.append(
                {
                    "findingId": r["finding_id"],
                    "category": "other",
                    "ruleCode": r["rule_code"],
                    "riskLevel": r["risk_level"] or "",
                    "eventDate": r["check_in"] or "",
                    "eventEnd": r["check_out"] or "",
                    "empKeys": [ek] if ek else [],
                    "empK": ek,
                    "empName": r["guest_name"] or person.get("empName") or "",
                    "deptName": person.get("deptName") or "",
                    "applyNo": r["apply_no"] or "",
                    "applyNos": _split_list(r["apply_no"]),
                    "city": r["city"] or "",
                    "place": r["hotel_name"] or "",
                    "amount": r["amount"],
                    "keyword": r["hit_keyword"] or "",
                    "remark": r["remark"] or "",
                    "metric": r["room_type"] or "",
                    "orderNo": r["order_no"] or "",
                }
            )

        for r in self._fetch_dicts(
            cursor,
            """
            SELECT finding_id, rule_code, rule_name, risk_level, emp_k, emp_no, emp_name,
                   event_date, event_time, apply_no, order_no, transport_mode, from_place,
                   to_place, hit_side, hit_keyword, amount, freq_30d, link_strength, remark
            FROM ads_duty_finding
            """,
        ):
            ek = emp_key(r["emp_k"] or r["emp_no"])
            person = people.get(ek) or {}
            apply_nos = _split_list(r["apply_no"])
            route = " → ".join(p for p in [r["from_place"], r["to_place"]] if p)
            findings.append(
                {
                    "findingId": r["finding_id"],
                    "category": "duty",
                    "ruleCode": r["rule_code"],
                    "riskLevel": r["risk_level"] or "",
                    "eventDate": r["event_date"] or (r["event_time"] or "")[:10],
                    "eventEnd": "",
                    "eventTime": r["event_time"] or "",
                    "empKeys": [ek] if ek else [],
                    "empK": ek,
                    "empName": r["emp_name"] or person.get("empName") or "",
                    "deptName": person.get("deptName") or "",
                    "applyNo": apply_nos[0] if apply_nos else "",
                    "applyNos": apply_nos,
                    "city": "",
                    "place": route,
                    "amount": r["amount"],
                    "keyword": r["hit_keyword"] or "",
                    "remark": r["remark"] or "",
                    "metric": (
                        f"{r['transport_mode'] or ''}"
                        + (f"·30日{r['freq_30d']}次" if r.get("freq_30d") else "")
                    ),
                    "linkStrength": r["link_strength"] or "",
                    "hitSide": r["hit_side"] or "",
                    "orderNo": r["order_no"] or "",
                }
            )

        for f in findings:
            meta = RULE_META.get(f["ruleCode"])
            f["ruleName"] = meta[0] if meta else f["ruleCode"]
            if not f["deptName"]:
                for ek in f["empKeys"]:
                    dept = (people.get(ek) or {}).get("deptName")
                    if dept:
                        f["deptName"] = dept
                        break
            if not f["deptName"]:
                f["deptName"] = "未知部门"
            f["month"] = (f["eventDate"] or "")[:7]

        dates = sorted(f["eventDate"] for f in findings if f["eventDate"])
        batch_meta = {"batchId": "", "etlTime": ""}
        latest = None
        for table in ("ads_share_finding", "ads_other_finding", "ads_duty_finding"):
            cursor.execute(
                f"""
                SELECT batch_id, etl_time
                  FROM {table}
                 WHERE etl_time IS NOT NULL
                 ORDER BY etl_time DESC
                 LIMIT 1
                """
            )
            row = cursor.fetchone()
            if row and (latest is None or (row[1] and (latest[1] is None or row[1] > latest[1]))):
                latest = row
        if latest:
            batch_meta = {"batchId": latest[0] or "", "etlTime": _ser(latest[1]) or ""}

        by_id = {f["findingId"]: f for f in findings}
        by_emp: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for f in findings:
            for ek in f["empKeys"]:
                by_emp[ek].append(f)

        return {
            "findings": findings,
            "byId": by_id,
            "byEmp": by_emp,
            "people": people,
            "trips": trips,
            "dataRange": [dates[0], dates[-1]] if dates else ["", ""],
            "batchMeta": batch_meta,
            "loadedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

    # ------------------------------------------------------------------ details

    def finding_detail(self, finding_id: str) -> Optional[Dict[str, Any]]:
        cache = self.get()
        base = cache["byId"].get(finding_id)
        if not base:
            return None

        detail: Dict[str, Any] = {"finding": base}
        conn = self._connect()
        try:
            with conn.cursor() as cursor:
                if base["category"] == "share":
                    raw = self._fetch_dicts(
                        cursor, "SELECT * FROM ads_share_finding WHERE finding_id=%s", (finding_id,)
                    )
                    detail["raw"] = raw[0] if raw else {}
                    detail["members"] = self._fetch_dicts(
                        cursor,
                        """
                        SELECT emp_k, emp_no, emp_name, sex, onename, member_role,
                               in_present, in_share
                        FROM ads_share_member WHERE finding_id=%s
                        ORDER BY in_present DESC, emp_name
                        """,
                        (finding_id,),
                    )
                    detail["nights"] = self._fetch_dicts(
                        cursor,
                        """
                        SELECT stay_night, city, hotel_names, share_cnt, expect_rooms,
                               actual_rooms, hotel_cnt
                        FROM ads_share_night WHERE finding_id=%s ORDER BY stay_night
                        """,
                        (finding_id,),
                    )
                    detail["orders"] = self._fetch_dicts(
                        cursor,
                        """
                        SELECT o.order_no, o.tag, h.guest_name, h.hotel_name, h.room_type,
                               h.check_in, h.effective_check_out, h.effective_nights,
                               h.rooms, h.amount, h.order_status
                        FROM ads_share_order o
                        LEFT JOIN dws_hotel_book_wide h ON h.order_no = o.order_no
                        WHERE o.finding_id=%s
                        ORDER BY h.check_in
                        """,
                        (finding_id,),
                    )
                elif base["category"] == "other":
                    raw = self._fetch_dicts(
                        cursor, "SELECT * FROM ads_other_finding WHERE finding_id=%s", (finding_id,)
                    )
                    detail["raw"] = raw[0] if raw else {}
                    order_nos = _split_list(base.get("orderNo"))
                    if order_nos:
                        placeholders = ",".join(["%s"] * len(order_nos))
                        detail["orders"] = self._fetch_dicts(
                            cursor,
                            f"""
                            SELECT order_no, guest_name, hotel_name, hotel_type, room_type,
                                   city, check_in, effective_check_out, effective_nights,
                                   rooms, amount, order_status, apply_no, apply_status
                            FROM dws_hotel_book_wide WHERE order_no IN ({placeholders})
                            """,
                            order_nos,
                        )
                    else:
                        detail["orders"] = []
                else:
                    raw = self._fetch_dicts(
                        cursor, "SELECT * FROM ads_duty_finding WHERE finding_id=%s", (finding_id,)
                    )
                    detail["raw"] = raw[0] if raw else {}
                    detail["evidence"] = self._fetch_dicts(
                        cursor,
                        """
                        SELECT evidence_seq, evidence_type, ref_id, evidence_time, evidence_txt
                        FROM ads_duty_evidence WHERE finding_id=%s ORDER BY evidence_seq
                        """,
                        (finding_id,),
                    )
        finally:
            conn.close()

        detail["trips"] = [
            cache["trips"][a] for a in base.get("applyNos") or [] if a in cache["trips"]
        ]
        related = []
        for ek in base.get("empKeys") or []:
            for f in cache["byEmp"].get(ek, []):
                if f["findingId"] != finding_id:
                    related.append(f)
        related.sort(key=lambda x: x.get("eventDate") or "", reverse=True)
        seen = set()
        detail["related"] = []
        for f in related:
            if f["findingId"] in seen:
                continue
            seen.add(f["findingId"])
            detail["related"].append(f)
            if len(detail["related"]) >= 20:
                break
        return detail

    def employee_profile(self, emp_k: str) -> Optional[Dict[str, Any]]:
        cache = self.get()
        ek = emp_key(emp_k)
        items = sorted(
            cache["byEmp"].get(ek, []), key=lambda x: x.get("eventDate") or "", reverse=True
        )
        if not items:
            return None
        person = cache["people"].get(ek) or {}
        rule_counter = Counter(f["ruleCode"] for f in items)
        month_counter = Counter(f["month"] for f in items if f["month"])
        return {
            "employee": {
                "empK": ek,
                "empNo": person.get("empNo") or ek,
                "empName": person.get("empName") or items[0].get("empName"),
                "deptName": person.get("deptName") or items[0].get("deptName"),
            },
            "total": len(items),
            "highCount": sum(1 for f in items if f["riskLevel"] == "高"),
            "rules": [
                {"ruleCode": c, "ruleName": RULE_META.get(c, (c,))[0], "count": n}
                for c, n in sorted(
                    rule_counter.items(),
                    key=lambda kv: RULE_ORDER.index(kv[0]) if kv[0] in RULE_ORDER else 99,
                )
            ],
            "months": [{"month": m, "count": n} for m, n in sorted(month_counter.items())],
            "findings": items[:200],
        }
