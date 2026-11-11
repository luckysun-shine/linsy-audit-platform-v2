from __future__ import annotations

from app.common.errors import AppError


DEFAULT_DIMENSIONS = [
    ("D01", "长期外派", "行为风险"), ("D02", "出差走访", "行为风险"),
    ("D03", "频繁对接外部", "行为风险"), ("D04", "引入合作", "行为风险"),
    ("D05", "价格商定", "财务风险"), ("D06", "合作商管理", "关联风险"),
    ("D07", "客户服务", "关联风险"), ("D08", "员工岗位绩效", "岗位风险"),
    ("D09", "管理权限", "岗位风险"), ("D10", "公司战略决议", "岗位风险"),
    ("D11", "敏感数据录入/审核", "操作风险"), ("D12", "敏感数据修改", "操作风险"),
    ("D13", "敏感数据外发", "操作风险"), ("D14", "机密数据查阅", "操作风险"),
    ("D15", "机密数据外发", "操作风险"), ("D16", "机密数据修改", "操作风险"),
    ("D17", "员工信息", "背景风险"), ("D18", "客户信息", "背景风险"),
    ("D19", "资产相关", "背景风险"), ("D20", "资金相关", "财务风险"),
    ("D21", "掌握特殊技能", "背景风险"),
]

DEFAULT_RULES = [
    ("R01", "行受贿风险", ["D05", "D06", "D07", "D04"], 2, 4, 1, 2),
    ("R02", "信息泄露风险", ["D13", "D15", "D14", "D11", "D12", "D16"], 2, 4, 1, 2),
    ("R03", "接受宴请风险", ["D01", "D02", "D03"], 2, 3, 1, 2),
    ("R04", "虚假报销风险", ["D01", "D02", "D03"], 2, 3, 1, 2),
    ("R05", "资金挪用风险", ["D20", "D09", "D10"], 2, 3, 1, 2),
    ("R06", "兼职谋利风险", ["D21", "D01", "D07", "D03"], 2, 4, 1, 2),
    ("R07", "侵占资产风险", ["D19", "D20", "D09"], 2, 3, 1, 2),
    ("R08", "隐私泄露风险", ["D17", "D18", "D11"], 2, 3, 1, 2),
]


def normalize_level(value) -> str:
    text = str(value or "").strip()
    if text in {"3", "高", "高风险", "high"}:
        return "高风险"
    if text in {"2", "中", "中风险", "medium"}:
        return "中风险"
    return "低风险"


def validate_version_config(version) -> dict:
    enabled_dimensions = [item for item in version.dimensions if item.enabled]
    enabled_rules = [item for item in version.rules if item.enabled]
    dimension_codes = {item.code for item in enabled_dimensions}
    errors = []
    if not enabled_dimensions:
        errors.append("至少需要启用一个风险指标")
    if not enabled_rules:
        errors.append("至少需要启用一条评估规则")
    for rule in enabled_rules:
        missing = [code for code in (rule.dimension_codes or []) if code not in dimension_codes]
        if missing:
            errors.append(f"规则 {rule.code} 引用了未启用或不存在的指标：{','.join(missing)}")
        count = len(rule.dimension_codes or [])
        thresholds = [rule.high_count, rule.high_medium_count, rule.medium_count, rule.medium_medium_count]
        if count == 0:
            errors.append(f"规则 {rule.code} 未配置指标")
        elif any(value < 1 or value > count for value in thresholds):
            errors.append(f"规则 {rule.code} 的阈值必须在 1 到 {count} 之间")
    return {
        "valid": not errors, "errors": errors,
        "dimensionCount": len(enabled_dimensions), "ruleCount": len(enabled_rules),
        "legacyBaseline": len(enabled_dimensions) == 21 and len(enabled_rules) == 8,
    }


def _final_result(rule_results: list[dict]) -> dict:
    high = sum(item["level"] == "高风险" for item in rule_results)
    medium = sum(item["level"] == "中风险" for item in rule_results)
    low = len(rule_results) - high - medium
    average = sum(item["score"] for item in rule_results) / len(rule_results) if rule_results else 0
    if high >= 2:
        level, score = "高风险", 85 + high * 3 + medium
    elif high >= 1 and medium >= 2:
        level, score = "高风险", 80 + high * 5 + medium * 2
    elif high >= 1:
        level, score = "中风险", 65 + high * 10 + medium * 3
    elif medium >= 3:
        level, score = "中风险", 55 + medium * 5
    elif medium >= 1:
        level, score = "低风险", 30 + medium * 8
    else:
        level, score = "低风险", min(average, 25)
    return {
        "riskLevel": level, "totalScore": round(min(max(score, 0), 100), 1),
        "breakdown": {"highRiskCount": high, "mediumRiskCount": medium,
                      "lowRiskCount": low, "averageRuleScore": round(average, 1)},
    }


def evaluate_record(version, record: dict) -> dict:
    validation = validate_version_config(version)
    if not validation["valid"]:
        raise AppError("POSITION_CONFIG_INVALID", "岗位风险配置未通过校验", 422, validation["errors"])
    raw = record.get("dimensions") or record.get("riskData") or {}
    if not isinstance(raw, dict):
        raise AppError("VALIDATION_ERROR", "岗位风险指标数据必须是对象", 422)
    by_code = {item.code: normalize_level(raw.get(item.code, raw.get(item.name))) for item in version.dimensions}
    results = []
    for rule in (item for item in version.rules if item.enabled):
        values = {code: by_code.get(code, "低风险") for code in rule.dimension_codes}
        high = sum(value == "高风险" for value in values.values())
        medium = sum(value == "中风险" for value in values.values())
        if high >= rule.high_count or medium >= rule.high_medium_count:
            level, score = "高风险", min(80 + high * 10 + medium * 5, 100)
        elif high >= rule.medium_count or medium >= rule.medium_medium_count:
            level, score = "中风险", min(50 + high * 15 + medium * 8, 100)
        else:
            level, score = "低风险", min(high * 20 + medium * 10, 100)
        results.append({
            "code": rule.code, "name": rule.name, "level": level, "score": score,
            "highCount": high, "mediumCount": medium, "dimensionValues": values,
        })
    final = _final_result(results)
    return {
        "recordId": record.get("id"), "positionName": record.get("positionName") or record.get("岗位"),
        "department": record.get("department") or record.get("部门"),
        **final, "ruleResults": results,
    }


def evaluate_records(version, records: list[dict]) -> dict:
    if not isinstance(records, list) or not records or len(records) > 500:
        raise AppError("VALIDATION_ERROR", "试算数据应为 1 至 500 条岗位记录", 422)
    results = [evaluate_record(version, item) for item in records]
    high = sum(item["riskLevel"] == "高风险" for item in results)
    medium = sum(item["riskLevel"] == "中风险" for item in results)
    low = len(results) - high - medium
    return {
        "summary": {"total": len(results), "high": high, "medium": medium, "low": low},
        "results": results,
    }
