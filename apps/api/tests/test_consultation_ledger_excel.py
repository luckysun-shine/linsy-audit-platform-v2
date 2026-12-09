from io import BytesIO
from pathlib import Path

from openpyxl import Workbook

from app.services.consultation_ledger_excel import (
    build_consultation_monthly_template,
    parse_consultation_monthly_workbook,
)


def test_build_consultation_monthly_template_has_twelve_month_sheets():
    buffer, name = build_consultation_monthly_template(2026)
    assert "咨询类工作登记表" in name
    from openpyxl import load_workbook
    workbook = load_workbook(buffer)
    assert "填写说明" in workbook.sheetnames
    assert [f"{month}月" for month in range(1, 13)] == [sheet for sheet in workbook.sheetnames if sheet.endswith("月")]


def test_parse_user_style_monthly_workbook():
    workbook = Workbook()
    default = workbook.active
    workbook.remove(default)
    for month in (1, 10):
        sheet = workbook.create_sheet(f"{month}月")
        sheet.append(["咨询类工作登记表"])
        sheet.append(["序号", "模块", "咨询一级部门", "咨询月份", "咨询人", "咨询内容", "咨询类型", "处理状态", "备注"])
        sheet.append([1, "监察", "产品中心", f"{month}月", "小朱", f"{month}月咨询事项", "需求介入型", "进行中", "跟进中备注"])
        sheet.append([2, "审计", "财经中心", f"2026-{month:02d}", "小林", f"{month}月审计咨询", "专业指导型", "完结", ""])
    output = BytesIO()
    workbook.save(output)
    parsed = parse_consultation_monthly_workbook(output.getvalue(), {"year": 2026})
    assert len(parsed["rows"]) == 4
    periods = sorted({item[2]["period"] for item in parsed["rows"]})
    assert periods == ["2026-01", "2026-10"]
    processing = next(item[2] for item in parsed["rows"] if item[2]["status"] == "processing")
    assert processing["category"] == "需求介入型"
    completed = next(item[2] for item in parsed["rows"] if item[2]["status"] == "completed")
    assert completed["module"] == "审计"


def test_parse_real_desktop_workbook_if_present():
    path = Path(r"C:\Users\11575\Desktop\审计监察部10月咨询类工作登记表（10.29).xlsx")
    if not path.exists():
        return
    parsed = parse_consultation_monthly_workbook(path.read_bytes(), {"year": 2026})
    assert len(parsed["rows"]) >= 50
    assert "10月" in parsed["sheetName"]
    october = [item[2] for item in parsed["rows"] if item[2]["period"] == "2026-10"]
    assert october
    assert any(item["requester"] == "玲零零" for item in october)
