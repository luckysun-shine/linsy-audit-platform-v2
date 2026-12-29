# -*- coding: utf-8 -*-
"""全员差旅监管台账：行程宽表 + 合住/其他/履职 ADS 结果。"""
from __future__ import annotations

import logging
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from io import BytesIO
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import pymysql

logger = logging.getLogger(__name__)

EXPORT_COLUMNS = [
    ("申请单号", "applyNo"),
    ("申请人", "applicantName"),
    ("申请人工号", "applicantEmp"),
    ("一级部门", "deptName"),
    ("申请状态", "applyStatus"),
    ("出差类型", "travelType"),
    ("开始时间", "startTime"),
    ("结束时间", "endTime"),
    ("目的地", "destList"),
    ("成员数", "memberCnt"),
    ("成员工号", "memberEmps"),
    ("成员姓名", "memberNames"),
    ("关联机票数", "linkedAirCnt"),
    ("关联火车数", "linkedTrainCnt"),
    ("关联酒店数", "linkedHotelCnt"),
    ("差旅报备", "hasTravelReport"),
    ("报备标签", "reportTags"),
    ("合住异常摘要", "shareSummary"),
    ("其他异常摘要", "otherSummary"),
    ("履职异常摘要", "dutySummary"),
    ("合规摘要", "complianceSummary"),
    ("最高风险", "maxRisk"),
    ("风险回写摘要", "riskSummary"),
    ("批次号", "batchId"),
]

RISK_RANK = {"高": 3, "中": 2, "低": 1}


class TravelComplianceReport:
    def __init__(self):
        from app.services.travel_compliance.db import travel_db_config

        self.db_config = travel_db_config()

    def _get_connection(self):
        try:
            return pymysql.connect(**self.db_config)
        except Exception as exc:
            logger.error("差旅合规库连接失败: %s", exc)
            return None

    @staticmethod
    def _serialize_value(value: Any) -> Any:
        if isinstance(value, datetime):
            return value.strftime("%Y-%m-%d %H:%M:%S")
        if isinstance(value, date):
            return value.strftime("%Y-%m-%d")
        if isinstance(value, Decimal):
            return float(value)
        return value

    @staticmethod
    def _default_date_range() -> Tuple[str, str]:
        end = datetime.now().date()
        start = end - timedelta(days=30)
        return start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")

    def _normalize_filters(self, filters: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        filters = dict(filters or {})
        date_range = filters.get("dateRange")
        if not date_range or not isinstance(date_range, (list, tuple)) or len(date_range) != 2:
            start = (filters.get("dateStart") or "").strip()
            end = (filters.get("dateEnd") or "").strip()
            if start or end:
                date_range = [start or None, end or None]
            elif (filters.get("applyNo") or "").strip():
                date_range = []
            else:
                date_range = list(self._default_date_range())
        filters["dateRange"] = date_range
        return filters

    @staticmethod
    def _duty_match_sql(alias: str = "f") -> str:
        return (
            f"({alias}.apply_no = t.apply_no "
            f"OR FIND_IN_SET(t.apply_no, REPLACE(IFNULL({alias}.apply_no, ''), ' ', '')) > 0)"
        )

    def _build_where(self, filters: Dict[str, Any]) -> Tuple[str, List[Any]]:
        conditions: List[str] = []
        params: List[Any] = []

        date_range = filters.get("dateRange") or []
        if len(date_range) == 2:
            start_date, end_date = date_range
            if start_date:
                conditions.append("DATE(t.start_time) >= %s")
                params.append(str(start_date)[:10])
            if end_date:
                conditions.append("DATE(t.start_time) <= %s")
                params.append(str(end_date)[:10])

        apply_no = (filters.get("applyNo") or "").strip()
        if apply_no:
            conditions.append("t.apply_no LIKE %s")
            params.append(f"%{apply_no}%")

        applicant = (filters.get("applicant") or "").strip()
        if applicant:
            conditions.append("(t.applicant_name LIKE %s OR t.applicant_emp LIKE %s)")
            params.extend([f"%{applicant}%", f"%{applicant}%"])

        emp_no = (filters.get("empNo") or "").strip()
        if emp_no:
            conditions.append(
                "EXISTS ("
                "SELECT 1 FROM dws_trip_member tm "
                "WHERE tm.trip_id = t.trip_id AND (tm.emp_no LIKE %s OR tm.emp_k LIKE %s)"
                ")"
            )
            params.extend([f"%{emp_no}%", f"%{emp_no}%"])

        dept_name = (filters.get("deptName") or "").strip()
        if dept_name:
            conditions.append(
                "EXISTS ("
                "SELECT 1 FROM dws_trip_member tm "
                "WHERE tm.trip_id = t.trip_id AND tm.emp_k = t.applicant_emp "
                "AND IFNULL(tm.onename, '') LIKE %s"
                ")"
            )
            params.append(f"%{dept_name}%")

        apply_status = (filters.get("applyStatus") or "").strip()
        if apply_status:
            conditions.append("t.apply_status = %s")
            params.append(apply_status)

        risk_level = (filters.get("riskLevel") or "").strip()
        rule_code = (filters.get("ruleCode") or "").strip().upper()
        compliance_type = (filters.get("complianceType") or "").strip().lower()

        share_exists = (
            "EXISTS (SELECT 1 FROM ads_share_finding sf WHERE sf.apply_no = t.apply_no"
        )
        other_exists = (
            "EXISTS (SELECT 1 FROM ads_other_finding ofn WHERE ofn.apply_no = t.apply_no"
        )
        duty_exists = (
            f"EXISTS (SELECT 1 FROM ads_duty_finding df WHERE {self._duty_match_sql('df')}"
        )

        if rule_code:
            if rule_code in {"A", "B", "C"}:
                conditions.append(f"{share_exists} AND sf.rule_code = %s)")
                params.append(rule_code)
            elif rule_code.startswith("D"):
                conditions.append(f"{other_exists} AND ofn.rule_code = %s)")
                params.append(rule_code)
            elif rule_code.startswith("F"):
                conditions.append(f"{duty_exists} AND df.rule_code = %s)")
                params.append(rule_code)
            else:
                conditions.append("1=0")

        if risk_level:
            conditions.append(
                "("
                f"{share_exists} AND sf.risk_level = %s) OR "
                f"{other_exists} AND ofn.risk_level = %s) OR "
                f"{duty_exists} AND df.risk_level = %s)"
                ")"
            )
            params.extend([risk_level, risk_level, risk_level])

        if compliance_type == "share":
            conditions.append(f"{share_exists})")
        elif compliance_type == "other":
            conditions.append(f"{other_exists})")
        elif compliance_type == "duty":
            conditions.append(f"{duty_exists})")
        elif compliance_type == "any":
            conditions.append(
                f"({share_exists}) OR {other_exists}) OR {duty_exists}))"
            )
        elif compliance_type == "none":
            conditions.append(
                f"NOT {share_exists}) AND NOT {other_exists}) AND NOT {duty_exists})"
            )

        where_sql = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        return where_sql, params

    @staticmethod
    def _summarize_rules(counter: Dict[str, int]) -> str:
        if not counter:
            return ""
        parts = [f"{code}×{cnt}" for code, cnt in sorted(counter.items())]
        return "、".join(parts)

    @staticmethod
    def _max_risk(*levels: Any) -> str:
        best = ""
        best_rank = 0
        for level in levels:
            if not level:
                continue
            rank = RISK_RANK.get(str(level), 0)
            if rank > best_rank:
                best_rank = rank
                best = str(level)
        return best

    def _fetch_finding_maps(
        self, conn, apply_nos: List[str]
    ) -> Tuple[Dict[str, List[Dict]], Dict[str, List[Dict]], Dict[str, List[Dict]]]:
        share_map: Dict[str, List[Dict]] = defaultdict(list)
        other_map: Dict[str, List[Dict]] = defaultdict(list)
        duty_map: Dict[str, List[Dict]] = defaultdict(list)
        if not apply_nos:
            return share_map, other_map, duty_map

        placeholders = ",".join(["%s"] * len(apply_nos))
        with conn.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT finding_id, rule_code, risk_level, apply_no, city, hotel_names,
                       episode_start, episode_end, remark, member_names
                FROM ads_share_finding
                WHERE apply_no IN ({placeholders})
                """,
                apply_nos,
            )
            cols = [d[0] for d in cursor.description]
            for row in cursor.fetchall():
                item = {cols[i]: self._serialize_value(row[i]) for i in range(len(cols))}
                share_map[item["apply_no"]].append(item)

            cursor.execute(
                f"""
                SELECT finding_id, rule_code, rule_name, risk_level, apply_no, order_no,
                       guest_name, emp_no, city, hotel_name, check_in, check_out,
                       hit_keyword, remark
                FROM ads_other_finding
                WHERE apply_no IN ({placeholders})
                """,
                apply_nos,
            )
            cols = [d[0] for d in cursor.description]
            for row in cursor.fetchall():
                item = {cols[i]: self._serialize_value(row[i]) for i in range(len(cols))}
                other_map[item["apply_no"]].append(item)

            # 精确匹配 + 逗号列表匹配（F5）
            duty_sql = """
                SELECT finding_id, rule_code, rule_name, risk_level, emp_k, emp_no, emp_name,
                       event_date, event_time, apply_no, order_no, transport_mode,
                       from_place, to_place, hit_side, hit_keyword, amount, freq_30d,
                       link_strength, cluster_key, remark
                FROM ads_duty_finding
            """
            cursor.execute(f"{duty_sql} WHERE apply_no IN ({placeholders})", apply_nos)
            duty_rows = list(cursor.fetchall())
            duty_cols = [d[0] for d in cursor.description]
            find_sql = " OR ".join(["FIND_IN_SET(%s, REPLACE(apply_no, ' ', ''))"] * len(apply_nos))
            cursor.execute(
                f"{duty_sql} WHERE apply_no LIKE '%%,%%' AND ({find_sql})",
                apply_nos,
            )
            duty_rows.extend(cursor.fetchall())
            apply_set = set(apply_nos)
            seen_duty: set[tuple[str, str]] = set()
            for row in duty_rows:
                item = {duty_cols[i]: self._serialize_value(row[i]) for i in range(len(duty_cols))}
                raw = str(item.get("apply_no") or "")
                parts = [p.strip() for p in raw.split(",") if p.strip()]
                matched = [p for p in parts if p in apply_set]
                if not matched and raw in apply_set:
                    matched = [raw]
                for ano in matched:
                    key = (str(item.get("finding_id") or ""), ano)
                    if key in seen_duty:
                        continue
                    seen_duty.add(key)
                    duty_map[ano].append(item)

        return share_map, other_map, duty_map

    def _enrich_rows(
        self,
        rows: List[Dict[str, Any]],
        share_map: Dict[str, List[Dict]],
        other_map: Dict[str, List[Dict]],
        duty_map: Dict[str, List[Dict]],
        sync_map: Dict[str, Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        result = []
        for item in rows:
            apply_no = item.get("applyNo") or ""
            share_list = share_map.get(apply_no, [])
            other_list = other_map.get(apply_no, [])
            duty_list = duty_map.get(apply_no, [])

            share_counter: Dict[str, int] = defaultdict(int)
            other_counter: Dict[str, int] = defaultdict(int)
            duty_counter: Dict[str, int] = defaultdict(int)
            for f in share_list:
                share_counter[f.get("rule_code") or "?"] += 1
            for f in other_list:
                other_counter[f.get("rule_code") or "?"] += 1
            for f in duty_list:
                duty_counter[f.get("rule_code") or "?"] += 1

            share_summary = self._summarize_rules(share_counter)
            other_summary = self._summarize_rules(other_counter)
            duty_summary = self._summarize_rules(duty_counter)

            parts = []
            if share_summary:
                parts.append(f"合住:{share_summary}")
            if other_summary:
                parts.append(f"其他:{other_summary}")
            if duty_summary:
                parts.append(f"履职:{duty_summary}")
            compliance_summary = " | ".join(parts) if parts else "无异常"

            max_risk = self._max_risk(
                *[f.get("risk_level") for f in share_list],
                *[f.get("risk_level") for f in other_list],
                *[f.get("risk_level") for f in duty_list],
            )

            sync = sync_map.get(apply_no) or {}
            item["shareSummary"] = share_summary
            item["otherSummary"] = other_summary
            item["dutySummary"] = duty_summary
            item["complianceSummary"] = compliance_summary
            item["maxRisk"] = max_risk or ""
            item["shareCount"] = len(share_list)
            item["otherCount"] = len(other_list)
            item["dutyCount"] = len(duty_list)
            item["findingCount"] = len(share_list) + len(other_list) + len(duty_list)
            item["hasAnomaly"] = item["findingCount"] > 0
            item["riskSummary"] = sync.get("riskSummary") or ""
            item["hasTravelReport"] = "是" if int(item.get("flagHasTravelReport") or 0) == 1 else "否"
            result.append(item)
        return result

    def get_batch_meta(self) -> Dict[str, Any]:
        conn = self._get_connection()
        if not conn:
            return {"batchId": "", "etlTime": ""}
        try:
            latest = None
            with conn.cursor() as cursor:
                for table in ("dws_trip_wide", "ads_share_finding", "ads_other_finding", "ads_duty_finding"):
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
                    if not row:
                        continue
                    if latest is None or (row[1] and (latest[1] is None or row[1] > latest[1])):
                        latest = row
            if not latest:
                return {"batchId": "", "etlTime": ""}
            return {
                "batchId": latest[0] or "",
                "etlTime": self._serialize_value(latest[1]) or "",
            }
        except Exception as exc:
            logger.error("读取差旅合规批次信息失败: %s", exc)
            return {"batchId": "", "etlTime": ""}
        finally:
            conn.close()

    def query(self, filters: Dict[str, Any], limit: Optional[int] = 100) -> Dict[str, Any]:
        filters = self._normalize_filters(filters)
        conn = self._get_connection()
        if not conn:
            return {"list": [], "total": 0, "hasMore": False, "batchMeta": {}}

        try:
            where_sql, params = self._build_where(filters)
            data_sql = f"""
                SELECT
                  t.trip_id,
                  t.apply_no,
                  t.apply_status,
                  t.travel_type,
                  t.applicant_emp,
                  t.applicant_name,
                  t.start_time,
                  t.end_time,
                  t.dest_list,
                  t.member_cnt,
                  t.member_emps,
                  t.member_names,
                  t.linked_air_cnt,
                  t.linked_train_cnt,
                  t.linked_hotel_cnt,
                  t.flag_has_travel_report,
                  t.report_tags,
                  t.batch_id,
                  t.etl_time,
                  m.onename AS dept_name
                FROM dws_trip_wide t
                LEFT JOIN dws_trip_member m
                  ON m.trip_id = t.trip_id AND m.emp_k = t.applicant_emp
                {where_sql}
                ORDER BY t.start_time DESC, t.apply_no DESC
            """
            query_params = list(params)
            if limit is not None:
                data_sql += " LIMIT %s"
                query_params.append(int(limit) + 1)

            with conn.cursor() as cursor:
                cursor.execute(data_sql, query_params)
                columns = [d[0] for d in cursor.description]
                raw_rows = cursor.fetchall()

            has_more = False
            if limit is not None and len(raw_rows) > limit:
                has_more = True
                raw_rows = raw_rows[:limit]

            field_map = {
                "trip_id": "tripId",
                "apply_no": "applyNo",
                "apply_status": "applyStatus",
                "travel_type": "travelType",
                "applicant_emp": "applicantEmp",
                "applicant_name": "applicantName",
                "start_time": "startTime",
                "end_time": "endTime",
                "dest_list": "destList",
                "member_cnt": "memberCnt",
                "member_emps": "memberEmps",
                "member_names": "memberNames",
                "linked_air_cnt": "linkedAirCnt",
                "linked_train_cnt": "linkedTrainCnt",
                "linked_hotel_cnt": "linkedHotelCnt",
                "flag_has_travel_report": "flagHasTravelReport",
                "report_tags": "reportTags",
                "batch_id": "batchId",
                "etl_time": "etlTime",
                "dept_name": "deptName",
            }
            rows: List[Dict[str, Any]] = []
            apply_nos: List[str] = []
            for row in raw_rows:
                item = {
                    field_map.get(columns[i], columns[i]): self._serialize_value(row[i])
                    for i in range(len(columns))
                }
                rows.append(item)
                if item.get("applyNo"):
                    apply_nos.append(item["applyNo"])

            share_map, other_map, duty_map = self._fetch_finding_maps(conn, apply_nos)

            sync_map: Dict[str, Dict[str, Any]] = {}
            if apply_nos:
                placeholders = ",".join(["%s"] * len(apply_nos))
                with conn.cursor() as cursor:
                    cursor.execute(
                        f"""
                        SELECT apply_no, risk_summary, share_finding_ids, other_finding_ids,
                               report_tags, batch_id, sync_time
                        FROM ads_apply_sync
                        WHERE apply_no IN ({placeholders})
                        """,
                        apply_nos,
                    )
                    cols = [d[0] for d in cursor.description]
                    for row in cursor.fetchall():
                        raw = {cols[i]: self._serialize_value(row[i]) for i in range(len(cols))}
                        sync_map[raw["apply_no"]] = {
                            "riskSummary": raw.get("risk_summary") or "",
                            "shareFindingIds": raw.get("share_finding_ids") or "",
                            "otherFindingIds": raw.get("other_finding_ids") or "",
                            "reportTags": raw.get("report_tags") or "",
                            "batchId": raw.get("batch_id") or "",
                            "syncTime": raw.get("sync_time") or "",
                        }

            enriched = self._enrich_rows(rows, share_map, other_map, duty_map, sync_map)
            batch_meta = self.get_batch_meta()
            tip = ""
            if not enriched:
                tip = "未查询到行程；请确认合规跑批已写入 ADS，或调整筛选条件"

            return {
                "list": enriched,
                "total": len(enriched),
                "hasMore": has_more,
                "batchMeta": batch_meta,
                "tip": tip,
            }
        except Exception as exc:
            logger.error("查询全员差旅监管台账失败: %s", exc)
            raise
        finally:
            conn.close()

    def get_trip_detail(self, trip_id: str) -> Dict[str, Any]:
        trip_id = (trip_id or "").strip()
        if not trip_id:
            return {}

        conn = self._get_connection()
        if not conn:
            return {}

        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                      t.trip_id, t.apply_no, t.apply_status, t.travel_type,
                      t.applicant_emp, t.applicant_name, t.start_time, t.end_time,
                      t.dest_list, t.member_cnt, t.member_emps, t.member_names,
                      t.evidence_level, t.source_rule, t.linked_air_cnt,
                      t.linked_train_cnt, t.linked_hotel_cnt,
                      t.flag_apply_status_abnormal, t.flag_has_travel_report,
                      t.flag_report_split, t.flag_report_share, t.report_tags,
                      t.batch_id, t.etl_time, m.onename AS dept_name
                    FROM dws_trip_wide t
                    LEFT JOIN dws_trip_member m
                      ON m.trip_id = t.trip_id AND m.emp_k = t.applicant_emp
                    WHERE t.trip_id = %s
                    LIMIT 1
                    """,
                    (trip_id,),
                )
                row = cursor.fetchone()
                if not row:
                    return {}
                cols = [d[0] for d in cursor.description]
                trip_raw = {cols[i]: self._serialize_value(row[i]) for i in range(len(cols))}

                cursor.execute(
                    """
                    SELECT emp_k, emp_no, emp_name, sex, oneno, onename, role_type,
                           in_e1, in_e2, in_e3, in_e5
                    FROM dws_trip_member
                    WHERE trip_id = %s
                    ORDER BY role_type, emp_name
                    """,
                    (trip_id,),
                )
                mcols = [d[0] for d in cursor.description]
                members = [
                    {mcols[i]: self._serialize_value(r[i]) for i in range(len(mcols))}
                    for r in cursor.fetchall()
                ]

            apply_no = trip_raw.get("apply_no") or trip_id
            share_map, other_map, duty_map = self._fetch_finding_maps(conn, [apply_no])
            share_list = share_map.get(apply_no, [])
            other_list = other_map.get(apply_no, [])
            duty_list = duty_map.get(apply_no, [])

            evidence_map: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
            duty_ids = [f["finding_id"] for f in duty_list if f.get("finding_id")]
            if duty_ids:
                placeholders = ",".join(["%s"] * len(duty_ids))
                with conn.cursor() as cursor:
                    cursor.execute(
                        f"""
                        SELECT finding_id, evidence_seq, evidence_type, ref_id,
                               evidence_time, evidence_txt
                        FROM ads_duty_evidence
                        WHERE finding_id IN ({placeholders})
                        ORDER BY finding_id, evidence_seq
                        """,
                        duty_ids,
                    )
                    ecols = [d[0] for d in cursor.description]
                    for r in cursor.fetchall():
                        item = {ecols[i]: self._serialize_value(r[i]) for i in range(len(ecols))}
                        evidence_map[item["finding_id"]].append(
                            {
                                "seq": item.get("evidence_seq"),
                                "type": item.get("evidence_type"),
                                "refId": item.get("ref_id"),
                                "time": item.get("evidence_time"),
                                "text": item.get("evidence_txt"),
                            }
                        )

            share_members: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
            share_nights: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
            share_ids = [f["finding_id"] for f in share_list if f.get("finding_id")]
            if share_ids:
                placeholders = ",".join(["%s"] * len(share_ids))
                with conn.cursor() as cursor:
                    cursor.execute(
                        f"""
                        SELECT finding_id, emp_k, emp_no, emp_name, sex, onename,
                               member_role, in_present, in_share
                        FROM ads_share_member
                        WHERE finding_id IN ({placeholders})
                        """,
                        share_ids,
                    )
                    scols = [d[0] for d in cursor.description]
                    for r in cursor.fetchall():
                        item = {scols[i]: self._serialize_value(r[i]) for i in range(len(scols))}
                        share_members[item["finding_id"]].append(item)

                    cursor.execute(
                        f"""
                        SELECT finding_id, stay_night, city, hotel_names, share_cnt,
                               expect_rooms, actual_rooms, hotel_cnt
                        FROM ads_share_night
                        WHERE finding_id IN ({placeholders})
                        ORDER BY stay_night
                        """,
                        share_ids,
                    )
                    ncols = [d[0] for d in cursor.description]
                    for r in cursor.fetchall():
                        item = {ncols[i]: self._serialize_value(r[i]) for i in range(len(ncols))}
                        share_nights[item["finding_id"]].append(item)

            for f in duty_list:
                f["evidence"] = evidence_map.get(f.get("finding_id") or "", [])
            for f in share_list:
                fid = f.get("finding_id") or ""
                f["members"] = share_members.get(fid, [])
                f["nights"] = share_nights.get(fid, [])

            trip = {
                "tripId": trip_raw.get("trip_id"),
                "applyNo": trip_raw.get("apply_no"),
                "applyStatus": trip_raw.get("apply_status"),
                "travelType": trip_raw.get("travel_type"),
                "applicantEmp": trip_raw.get("applicant_emp"),
                "applicantName": trip_raw.get("applicant_name"),
                "deptName": trip_raw.get("dept_name"),
                "startTime": trip_raw.get("start_time"),
                "endTime": trip_raw.get("end_time"),
                "destList": trip_raw.get("dest_list"),
                "memberCnt": trip_raw.get("member_cnt"),
                "memberEmps": trip_raw.get("member_emps"),
                "memberNames": trip_raw.get("member_names"),
                "evidenceLevel": trip_raw.get("evidence_level"),
                "sourceRule": trip_raw.get("source_rule"),
                "linkedAirCnt": trip_raw.get("linked_air_cnt"),
                "linkedTrainCnt": trip_raw.get("linked_train_cnt"),
                "linkedHotelCnt": trip_raw.get("linked_hotel_cnt"),
                "flagApplyStatusAbnormal": trip_raw.get("flag_apply_status_abnormal"),
                "flagHasTravelReport": trip_raw.get("flag_has_travel_report"),
                "flagReportSplit": trip_raw.get("flag_report_split"),
                "flagReportShare": trip_raw.get("flag_report_share"),
                "reportTags": trip_raw.get("report_tags"),
                "batchId": trip_raw.get("batch_id"),
                "etlTime": trip_raw.get("etl_time"),
                "hasTravelReport": "是" if int(trip_raw.get("flag_has_travel_report") or 0) == 1 else "否",
            }

            return {
                "trip": trip,
                "members": [
                    {
                        "empK": m.get("emp_k"),
                        "empNo": m.get("emp_no"),
                        "empName": m.get("emp_name"),
                        "sex": m.get("sex"),
                        "deptCode": m.get("oneno"),
                        "deptName": m.get("onename"),
                        "roleType": m.get("role_type"),
                        "inE1": m.get("in_e1"),
                        "inE2": m.get("in_e2"),
                        "inE3": m.get("in_e3"),
                        "inE5": m.get("in_e5"),
                    }
                    for m in members
                ],
                "shareFindings": share_list,
                "otherFindings": other_list,
                "dutyFindings": duty_list,
                "batchMeta": self.get_batch_meta(),
            }
        except Exception as exc:
            logger.error("查询行程详情失败 trip_id=%s: %s", trip_id, exc)
            raise
        finally:
            conn.close()

    def export_file(self, filters: Dict[str, Any], export_format: str = "excel") -> Tuple[BytesIO, str, str]:
        data = self.query(filters, limit=None)
        export_rows = [
            {label: row.get(field, "") for label, field in EXPORT_COLUMNS}
            for row in data["list"]
        ]
        df = pd.DataFrame(export_rows)
        output = BytesIO()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        if export_format.lower() == "csv":
            output.write(df.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig"))
            output.seek(0)
            return output, f"全员差旅监管台账_{timestamp}.csv", "text/csv"

        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            df.to_excel(writer, sheet_name="差旅监管台账", index=False)
        output.seek(0)
        return (
            output,
            f"全员差旅监管台账_{timestamp}.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
