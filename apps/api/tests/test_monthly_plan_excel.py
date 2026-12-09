import json
from io import BytesIO
from pathlib import Path

from openpyxl import Workbook

from app.extensions import db
from app.models import ManagementMonthlyPlan
from app.services.monthly_plan_excel import build_monthly_plan_template, parse_monthly_plan_workbook


def test_build_monthly_plan_template_has_twelve_month_sheets():
    buffer, name = build_monthly_plan_template(2026, "2026-11")
    assert "重点工作计划" in name
    from openpyxl import load_workbook
    workbook = load_workbook(buffer)
    assert "填写说明" in workbook.sheetnames
    assert "2026年11月重点工作计划" in workbook.sheetnames
    sheet = workbook["2026年11月重点工作计划"]
    assert sheet["A2"].value == "序号"
    assert sheet["L2"].value == "需要的支持"


def test_parse_user_style_monthly_plan_workbook_with_carry_forward():
    workbook = Workbook()
    default = workbook.active
    workbook.remove(default)
    sheet = workbook.create_sheet("2026年11月重点工作计划")
    sheet.append(["审计监察部2026年11月重点工作计划"])
    sheet.append(["序号", "模块", "一级项目", "二级计划", "交付标准", "担责人", "协助人", "开始时间", "结束时间", "状态", "备注", "需要的支持"])
    sheet.append([1, "数字化", "经销商监管", "经销商模型", "报表优化", "阿元", "老凯", "2026-11-01", "2026-11-28", "进行中", "", ""])
    sheet.append([2, None, None, "数据核对", "核对清单", "阿元", "", "2026-11-05", "2026-11-20", "未完成", "延期", ""])
    sheet.append([3, "审计", "穿行测试", None, "审监岗位技能发布", "行歌", "", "2026-11-01", "2026-11-15", "完成", "", ""])
    output = BytesIO()
    workbook.save(output)
    parsed = parse_monthly_plan_workbook(output.getvalue(), {"period": "2026-11"})
    assert len(parsed["rows"]) == 3
    rows = [item[2] for item in parsed["rows"]]
    assert rows[0]["module"] == "数字化" and rows[0]["status"] == "active" and rows[0]["progress"] == 40
    assert rows[1]["module"] == "数字化" and rows[1]["primaryProject"] == "经销商监管" and rows[1]["status"] == "overdue"
    assert rows[2]["secondaryPlan"] == "审监岗位技能发布" and rows[2]["status"] == "completed" and rows[2]["progress"] == 100


def _monthly_plan_workbook(rows):
    workbook = Workbook()
    default = workbook.active
    workbook.remove(default)
    sheet = workbook.create_sheet("2026年11月重点工作计划")
    sheet.append(["审计监察部2026年11月重点工作计划"])
    sheet.append(["序号", "模块", "一级项目", "二级计划", "交付标准", "担责人", "协助人", "开始时间", "结束时间", "状态", "备注", "需要的支持"])
    for row in rows:
        sheet.append(row)
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def test_monthly_plan_workbook_import_replaces_period(client, auth_headers, app):
    client.post("/api/v2/management/monthly-plans", headers=auth_headers, json={
        "month": "2026-11", "module": "审计", "primaryProject": "旧项目", "secondaryPlan": "旧计划",
        "deliverable": "旧交付", "owner": "行歌", "status": "active", "progress": 20,
    })
    content = _monthly_plan_workbook([
        [1, "监察", "案件调查", "材料商案件", "监察报告", "生豪", "嘲风", "2026-11-01", "2026-11-30", "进行中", "", ""],
    ])
    preflight = client.post("/api/v2/imports/preflight", headers=auth_headers, data={
        "file": (BytesIO(content), "重点工作计划.xlsx"),
        "templateCode": "monthly-priority-plan",
        "context": json.dumps({"period": "2026-11", "year": 2026}),
    })
    batch = preflight.get_json()["data"]
    assert batch["status"] == "ready"
    assert batch["totalCount"] == 1
    client.post(f"/api/v2/imports/batches/{batch['id']}/commit", headers=auth_headers)
    rows = client.get("/api/v2/management/monthly-plans?period=2026-11", headers=auth_headers).get_json()["data"]
    assert len(rows) == 1
    assert rows[0]["secondaryPlan"] == "材料商案件" and rows[0]["status"] == "active"
    with app.app_context():
        active = db.session.scalars(db.select(ManagementMonthlyPlan).where(
            ManagementMonthlyPlan.period == "2026-11", ManagementMonthlyPlan.deleted_at.is_(None))).all()
        assert len(active) == 1


def test_monthly_plan_reimport_does_not_collide_on_soft_deleted_codes(client, auth_headers, app):
    first = _monthly_plan_workbook([
        [1, "数字化", "经销商监管", "经销商模型", "报表优化", "阿元", "老凯", "2026-11-01", "2026-11-30", "完成", "", ""],
    ])
    first_batch = client.post("/api/v2/imports/preflight", headers=auth_headers, data={
        "file": (BytesIO(first), "重点工作计划.xlsx"),
        "templateCode": "monthly-priority-plan",
        "context": json.dumps({"period": "2026-11", "year": 2026}),
    }).get_json()["data"]
    assert client.post(f"/api/v2/imports/batches/{first_batch['id']}/commit", headers=auth_headers).status_code == 200

    second = _monthly_plan_workbook([
        [1, "数字化", "经销商监管", "经销商模型", "报表优化V2", "阿元", "老凯", "2026-11-01", "2026-11-30", "进行中", "重导", ""],
        [2, "审计", "穿行测试", "技能发布", "审监岗位技能", "行歌", "", "2026-11-01", "2026-11-15", "完成", "", ""],
    ])
    second_batch = client.post("/api/v2/imports/preflight", headers=auth_headers, data={
        "file": (BytesIO(second), "重点工作计划.xlsx"),
        "templateCode": "monthly-priority-plan",
        "context": json.dumps({"period": "2026-11", "year": 2026}),
    }).get_json()["data"]
    commit = client.post(f"/api/v2/imports/batches/{second_batch['id']}/commit", headers=auth_headers)
    assert commit.status_code == 200, commit.get_json()
    rows = client.get("/api/v2/management/monthly-plans?period=2026-11", headers=auth_headers).get_json()["data"]
    assert len(rows) == 2
    assert {item["secondaryPlan"] for item in rows} == {"经销商模型", "技能发布"}
    with app.app_context():
        active = db.session.scalars(db.select(ManagementMonthlyPlan).where(
            ManagementMonthlyPlan.period == "2026-11", ManagementMonthlyPlan.deleted_at.is_(None))).all()
        assert len(active) == 2


def test_parse_real_desktop_plan_workbook_if_present():
    path = Path(r"C:\Users\11575\Desktop\审计监察部2026年11月重点工作计划10.26.xlsx")
    if not path.exists():
        return
    parsed = parse_monthly_plan_workbook(path.read_bytes(), {"period": "2026-11", "year": 2026})
    assert len(parsed["rows"]) >= 10
    periods = {item[2]["period"] for item in parsed["rows"]}
    assert "2026-11" in periods or "2026-10" in periods
    november = [item[2] for item in parsed["rows"] if item[2]["period"] == "2026-11"]
    if november:
        assert any(item.get("module") for item in november)
        assert any(item.get("owner") for item in november)
