# -*- coding: utf-8 -*-
"""全员差旅合规监管看板：基于 ADS 异常结果缓存做聚合、下钻与分页。"""
from __future__ import annotations

import logging
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from app.services.travel_compliance.store import (
    CATEGORY_LABELS,
    RULE_META,
    RULE_ORDER,
    TravelComplianceStore,
    emp_key,
)

logger = logging.getLogger(__name__)

RISK_RANK = {"高": 0, "中": 1}
LIST_FIELDS = [
    "findingId", "category", "ruleCode", "ruleName", "riskLevel", "eventDate", "eventEnd",
    "eventTime", "empK", "empName", "deptName", "applyNo", "applyNos", "city", "place",
    "amount", "keyword", "metric", "remark", "linkStrength",
]


def _parse_date(value: str) -> Optional[date]:
    try:
        return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


class TravelComplianceAnalysisService:
    def __init__(self):
        self.store = TravelComplianceStore()

    # ----------------------------------------------------------------- filters

    @staticmethod
    def _default_range(data_range: List[str]) -> Tuple[str, str]:
        end = _parse_date(data_range[1]) if data_range and data_range[1] else None
        if not end:
            return "", ""
        month = end.month - 2
        year = end.year
        while month <= 0:
            month += 12
            year -= 1
        return date(year, month, 1).strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")

    def _resolve_range(self, filters: Dict[str, Any], cache: Dict[str, Any]) -> Tuple[str, str]:
        if (filters.get("range") or "") == "all":
            return "", ""
        start = (filters.get("dateStart") or "").strip()
        end = (filters.get("dateEnd") or "").strip()
        if start or end:
            return start, end
        return self._default_range(cache["dataRange"])

    @staticmethod
    def _match_global(f: Dict[str, Any], start: str, end: str, filters: Dict[str, Any]) -> bool:
        ev = f.get("eventDate") or ""
        if start and (not ev or ev < start):
            return False
        if end and (not ev or ev > end):
            return False
        dept = (filters.get("deptName") or "").strip()
        if dept and dept not in (f.get("deptName") or ""):
            return False
        risk = (filters.get("riskLevel") or "").strip()
        if risk and f.get("riskLevel") != risk:
            return False
        category = (filters.get("category") or "").strip()
        if category and f.get("category") != category:
            return False
        return True

    @staticmethod
    def _match_drill(f: Dict[str, Any], filters: Dict[str, Any]) -> bool:
        rule = (filters.get("ruleCode") or "").strip().upper()
        if rule and f.get("ruleCode") != rule:
            return False
        month = (filters.get("month") or "").strip()
        if month and f.get("month") != month:
            return False
        drill_dept = (filters.get("drillDept") or "").strip()
        if drill_dept and f.get("deptName") != drill_dept:
            return False
        ek = emp_key(filters.get("empK"))
        if ek and ek not in (f.get("empKeys") or []):
            return False
        kw = (filters.get("keyword") or "").strip()
        if kw:
            haystack = " ".join(
                str(f.get(k) or "")
                for k in ("findingId", "empName", "applyNo", "place", "keyword", "remark", "city", "metric")
            )
            if kw not in haystack:
                return False
        return True

    # ------------------------------------------------------------------- board

    def get_board(self, filters: Optional[Dict[str, Any]] = None, force: bool = False) -> Dict[str, Any]:
        filters = filters or {}
        cache = self.store.get(force=force)
        start, end = self._resolve_range(filters, cache)
        scoped = [f for f in cache["findings"] if self._match_global(f, start, end, filters)]

        summary = self._summary(scoped)
        summary.update(self._compare_prev(cache["findings"], start, end, filters, summary))

        return {
            "meta": {
                "batchMeta": cache["batchMeta"],
                "dataRange": cache["dataRange"],
                "loadedAt": cache["loadedAt"],
                "appliedRange": [start, end],
            },
            "summary": summary,
            "rules": self._rules(scoped, filters.get("category")),
            "trend": self._trend(scoped),
            "departments": self._departments(scoped),
            "employees": self._employees(scoped),
            "insight": self._insight(scoped, (filters.get("category") or "").strip()),
        }

    @staticmethod
    def _top(items: List[Dict[str, Any]], getter, limit: int = 8) -> List[Dict[str, Any]]:
        count: Counter = Counter()
        high: Counter = Counter()
        for f in items:
            key = getter(f)
            if not key:
                continue
            count[key] += 1
            if f["riskLevel"] == "高":
                high[key] += 1
        return [{"name": k, "count": n, "high": high[k]} for k, n in count.most_common(limit)]

    def _insight(self, items: List[Dict[str, Any]], category: str) -> Optional[Dict[str, Any]]:
        if category not in CATEGORY_LABELS:
            return None
        amounts = [float(f.get("amount") or 0) for f in items if f.get("amount")]
        total_amount = round(sum(amounts), 2)
        avg_amount = round(total_amount / len(amounts), 2) if amounts else 0
        stats = [{"label": "涉及金额", "value": f"¥{total_amount:,.0f}"}]
        if category == "share":
            stats += [
                {"label": "涉及城市", "value": len({f["city"] for f in items if f.get("city")})},
                {"label": "单笔均价", "value": f"¥{avg_amount:,.0f}"},
            ]
            lists = [
                {"title": "高发城市", "items": self._top(items, lambda f: f.get("city"))},
                {"title": "订房情况", "items": self._top(items, lambda f: f.get("metric"), 6)},
            ]
        elif category == "other":
            stats += [
                {"label": "涉及酒店", "value": len({f["place"] for f in items if f.get("place")})},
                {"label": "间夜均价", "value": f"¥{avg_amount:,.0f}"},
            ]
            lists = [
                {"title": "高频酒店", "items": self._top(items, lambda f: f.get("place"))},
                {"title": "高发城市", "items": self._top(items, lambda f: f.get("city"), 6)},
            ]
        else:
            linked = sum(1 for f in items if f.get("linkStrength") == "申请单")
            stats += [
                {"label": "命中关键词", "value": len({f["keyword"] for f in items if f.get("keyword")})},
                {"label": "关联申请单", "value": f"{linked} 条"},
            ]
            lists = [
                {"title": "命中场所关键词", "items": self._top(items, lambda f: f.get("keyword"))},
                {
                    "title": "出行方式",
                    "items": self._top(items, lambda f: (f.get("metric") or "").split("·")[0], 6),
                },
            ]
        latest = sorted(
            (f for f in items if f["riskLevel"] == "高"),
            key=lambda x: x.get("eventTime") or x.get("eventDate") or "",
            reverse=True,
        )[:6]
        return {
            "category": category,
            "label": CATEGORY_LABELS[category],
            "stats": stats,
            "lists": lists,
            "latest": [
                {k: f.get(k) for k in ("findingId", "ruleCode", "ruleName", "eventDate", "empName", "place")}
                for f in latest
            ],
        }

    @staticmethod
    def _summary(items: List[Dict[str, Any]]) -> Dict[str, Any]:
        by_cat = {k: {"count": 0, "high": 0, "label": v} for k, v in CATEGORY_LABELS.items()}
        emps, trips, depts = set(), set(), set()
        high = 0
        for f in items:
            cat = by_cat.setdefault(f["category"], {"count": 0, "high": 0, "label": f["category"]})
            cat["count"] += 1
            if f["riskLevel"] == "高":
                cat["high"] += 1
                high += 1
            emps.update(f.get("empKeys") or [])
            trips.update(f.get("applyNos") or [])
            if f.get("deptName") and f["deptName"] != "未知部门":
                depts.add(f["deptName"])
        multi_rule_emps = 0
        rules_by_emp: Dict[str, set] = defaultdict(set)
        for f in items:
            for ek in f.get("empKeys") or []:
                rules_by_emp[ek].add(f["ruleCode"])
        multi_rule_emps = sum(1 for v in rules_by_emp.values() if len(v) >= 2)
        return {
            "total": len(items),
            "high": high,
            "medium": len(items) - high,
            "employees": len(emps),
            "trips": len(trips),
            "departments": len(depts),
            "multiRuleEmployees": multi_rule_emps,
            "byCategory": by_cat,
        }

    def _compare_prev(
        self,
        all_items: List[Dict[str, Any]],
        start: str,
        end: str,
        filters: Dict[str, Any],
        summary: Dict[str, Any],
    ) -> Dict[str, Any]:
        s, e = _parse_date(start), _parse_date(end)
        if not s or not e or e < s:
            return {"prevRange": [], "prevTotal": None, "prevHigh": None}
        span = (e - s).days + 1
        ps, pe = s - timedelta(days=span), s - timedelta(days=1)
        ps_s, pe_s = ps.strftime("%Y-%m-%d"), pe.strftime("%Y-%m-%d")
        prev = [f for f in all_items if self._match_global(f, ps_s, pe_s, filters)]
        return {
            "prevRange": [ps_s, pe_s],
            "prevTotal": len(prev),
            "prevHigh": sum(1 for f in prev if f["riskLevel"] == "高"),
        }

    @staticmethod
    def _rules(items: List[Dict[str, Any]], category: Optional[str]) -> List[Dict[str, Any]]:
        stats: Dict[str, Dict[str, Any]] = {}
        for code in RULE_ORDER:
            name, cat = RULE_META[code]
            if category and cat != category:
                continue
            stats[code] = {
                "ruleCode": code, "ruleName": name, "category": cat,
                "count": 0, "high": 0, "employees": 0, "_emps": set(),
            }
        for f in items:
            row = stats.get(f["ruleCode"])
            if not row:
                continue
            row["count"] += 1
            if f["riskLevel"] == "高":
                row["high"] += 1
            row["_emps"].update(f.get("empKeys") or [])
        result = []
        for row in stats.values():
            row["employees"] = len(row.pop("_emps"))
            result.append(row)
        return result

    @staticmethod
    def _trend(items: List[Dict[str, Any]]) -> Dict[str, Any]:
        months = sorted({f["month"] for f in items if f.get("month")})
        series = {cat: [0] * len(months) for cat in CATEGORY_LABELS}
        high = [0] * len(months)
        idx = {m: i for i, m in enumerate(months)}
        for f in items:
            i = idx.get(f.get("month"))
            if i is None:
                continue
            series.setdefault(f["category"], [0] * len(months))[i] += 1
            if f["riskLevel"] == "高":
                high[i] += 1
        return {
            "months": months,
            "series": [
                {"category": cat, "name": CATEGORY_LABELS.get(cat, cat), "data": data}
                for cat, data in series.items()
            ],
            "high": high,
        }

    @staticmethod
    def _departments(items: List[Dict[str, Any]], limit: int = 12) -> List[Dict[str, Any]]:
        stats: Dict[str, Dict[str, Any]] = {}
        for f in items:
            dept = f.get("deptName") or "未知部门"
            row = stats.setdefault(
                dept, {"deptName": dept, "count": 0, "high": 0, "_emps": set(), "_rules": Counter()}
            )
            row["count"] += 1
            if f["riskLevel"] == "高":
                row["high"] += 1
            row["_emps"].update(f.get("empKeys") or [])
            row["_rules"][f["ruleCode"]] += 1
        result = []
        for row in stats.values():
            top_rule = row["_rules"].most_common(1)
            result.append({
                "deptName": row["deptName"],
                "count": row["count"],
                "high": row["high"],
                "employees": len(row["_emps"]),
                "topRule": top_rule[0][0] if top_rule else "",
                "topRuleName": RULE_META.get(top_rule[0][0], ("",))[0] if top_rule else "",
            })
        result.sort(key=lambda x: (-x["high"], -x["count"]))
        return result[:limit]

    def _employees(self, items: List[Dict[str, Any]], limit: int = 15) -> List[Dict[str, Any]]:
        people = self.store.get()["people"]
        stats: Dict[str, Dict[str, Any]] = {}
        for f in items:
            for ek in f.get("empKeys") or []:
                row = stats.setdefault(
                    ek, {"empK": ek, "count": 0, "high": 0, "rules": Counter(), "latest": "", "dept": ""}
                )
                row["count"] += 1
                if f["riskLevel"] == "高":
                    row["high"] += 1
                row["rules"][f["ruleCode"]] += 1
                if (f.get("eventDate") or "") > row["latest"]:
                    row["latest"] = f.get("eventDate") or ""
                if not row["dept"] and f.get("deptName") != "未知部门":
                    row["dept"] = f.get("deptName") or ""
        result = []
        for ek, row in stats.items():
            person = people.get(ek) or {}
            result.append({
                "empK": ek,
                "empNo": person.get("empNo") or ek,
                "empName": person.get("empName") or "",
                "deptName": person.get("deptName") or row["dept"] or "未知部门",
                "count": row["count"],
                "high": row["high"],
                "ruleCount": len(row["rules"]),
                "rules": [
                    {"ruleCode": c, "count": n}
                    for c, n in sorted(
                        row["rules"].items(),
                        key=lambda kv: RULE_ORDER.index(kv[0]) if kv[0] in RULE_ORDER else 99,
                    )
                ],
                "latest": row["latest"],
            })
        result.sort(key=lambda x: (-x["high"], -x["ruleCount"], -x["count"]))
        return result[:limit]

    # ---------------------------------------------------------------- findings

    def list_findings(self, filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        filters = filters or {}
        cache = self.store.get()
        start, end = self._resolve_range(filters, cache)
        items = [
            f for f in cache["findings"]
            if self._match_global(f, start, end, filters) and self._match_drill(f, filters)
        ]

        sort = (filters.get("sort") or "risk").strip()
        if sort == "date":
            items.sort(key=lambda x: x.get("eventDate") or "", reverse=True)
        elif sort == "amount":
            items.sort(key=lambda x: float(x.get("amount") or 0), reverse=True)
        else:
            items.sort(key=lambda x: x.get("eventDate") or "", reverse=True)
            items.sort(key=lambda x: RISK_RANK.get(x.get("riskLevel"), 9))

        try:
            page = max(int(filters.get("page") or 1), 1)
            page_size = min(max(int(filters.get("pageSize") or 20), 1), 200)
        except (TypeError, ValueError):
            page, page_size = 1, 20
        begin = (page - 1) * page_size
        page_items = [
            {k: f.get(k) for k in LIST_FIELDS} for f in items[begin:begin + page_size]
        ]
        return {
            "total": len(items),
            "page": page,
            "pageSize": page_size,
            "list": page_items,
            "appliedRange": [start, end],
        }

    def finding_detail(self, finding_id: str) -> Optional[Dict[str, Any]]:
        return self.store.finding_detail(finding_id)

    def employee_profile(self, emp_k: str) -> Optional[Dict[str, Any]]:
        return self.store.employee_profile(emp_k)
