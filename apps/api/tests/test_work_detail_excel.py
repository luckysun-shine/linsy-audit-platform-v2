from io import BytesIO

from openpyxl import Workbook

from app.services.work_detail_excel import parse_work_detail_workbook


def _bytes(build):
    workbook = Workbook()
    build(workbook)
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def test_parse_inspection_case_detail_sheet():
    content = _bytes(lambda wb: (
        setattr(wb.active, "title", "1-监察工作台账"),
        wb.active.append(["2026年监察工作完成情况"]),
        wb.active.append(["表2：案件明细清单"]),
        wb.active.append(["月份", "序号", "项目属性", "案件编码", "工作内容", "是否需要挽损", "待挽损金额", "是否已追回", "已追回金额", "审批放弃金额", "案件类型", "交付内容", "负责人员", "协助人员", "受理时间", "完成状态", "涉及商/员工", "备注", "案件属性"]),
        wb.active.append(["10月", 1, "案件调查", "JC2026001", "示例案件", "是", 1000, "未追回", 0, 0, "非案件", "监察报告", "嫣嫣", "嘲风", "2026-10-01", "完成调查", "服务商", "", "服务商违约"]),
        wb.active.append(["表3：月度挽损清单"]),
        wb.active.append(["序号", "月份", "工作内容"]),
        wb.active.append([1, "10月", "不应导入"]),
    ))
    parsed = parse_work_detail_workbook(content, detail_type="inspection", year=2026)
    assert parsed["totalCount"] == 1
    assert parsed["records"][0]["businessCode"] == "JC2026001"
    assert parsed["records"][0]["period"] == "2026-10"
    assert parsed["records"][0]["owner"] == "嫣嫣"
    assert parsed["records"][0]["data"]["projectNature"] == "案件调查"
    assert parsed["records"][0]["data"]["caseType"] == "非案件"
    assert parsed["records"][0]["data"]["deliverable"] == "监察报告"
    assert parsed["records"][0]["data"]["assistants"] == "嘲风"
    assert parsed["records"][0]["data"]["acceptedDate"] == "2026-10-01"
    assert parsed["records"][0]["data"]["status"] == "completed"
    assert parsed["records"][0]["data"]["recoveryStatus"] == "未追回"
    assert parsed["records"][0]["data"]["pendingRecovery"] == 1000


def test_parse_inspection_recovery_sheet():
    content = _bytes(lambda wb: (
        setattr(wb.active, "title", "1-监察工作台账"),
        wb.active.append(["表3：月度挽损清单"]),
        wb.active.append(["序号", "月份", "项目属性", "工作内容", "事业部", "案件类型", "交付内容", "负责人员", "协助人员", "受理时间", "完成状态", "涉及商/员工", "挽损金额", "处罚金额", "审批放弃金额", "实际挽回损失金额"]),
        wb.active.append([1, "10月", "案件调查", "示例挽损案件", "产品中心", "非案件", "监察报告", "嫣嫣", "嘲风", "2026-10-01", "完成", "加工厂", 0, 10000, 0, 10000]),
    ))
    parsed = parse_work_detail_workbook(content, detail_type="inspection_recovery", year=2026)
    assert parsed["totalCount"] == 1
    record = parsed["records"][0]
    assert record["detailType"] == "inspection_recovery"
    assert record["period"] == "2026-10"
    assert record["department"] == "产品中心"
    assert record["data"]["penaltyAmount"] == 10000
    assert record["data"]["actualRecoveryAmount"] == 10000


def test_parse_audit_monthly_blocks():
    content = _bytes(lambda wb: (
        setattr(wb.active, "title", "2-审计工作台账"),
        wb.active.append(["2026年审计工作完成情况"]),
        wb.active.append(["10月", "项目", "挽损", "备注"]),
        wb.active.append([None, "定制业务结算项目", 8260.19, "直接挽损"]),
        wb.active.append([None, "合计", 8260.19, None]),
    ))
    parsed = parse_work_detail_workbook(content, detail_type="audit_recovery", year=2026)
    assert parsed["totalCount"] == 1
    assert parsed["records"][0]["amount"] == 8260.19
    assert parsed["records"][0]["period"] == "2026-10"
