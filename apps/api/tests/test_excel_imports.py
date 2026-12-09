from io import BytesIO

from openpyxl import Workbook

from app.extensions import db
from app.models import ImportBatch, PositionRiskDimension, PositionRiskRule, PositionRiskSourceRecord, PositionRiskVersion, SysUser
from app.services.position_risk import DEFAULT_DIMENSIONS, DEFAULT_RULES


def _xlsx(headers, rows, formula_cell=None):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "岗位风险明细"
    sheet.append(headers)
    for row in rows:
        sheet.append(row)
    if formula_cell:
        sheet[formula_cell] = "=1+1"
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def _headers():
    return ["姓名", "所属部门", "岗位名称", *[name for _code, name, _category in DEFAULT_DIMENSIONS]]


def _row(name="张三", department="审计监察部", position="审计专员", level="中风险"):
    return [name, department, position, *[level for _item in DEFAULT_DIMENSIONS]]


def _preflight(client, auth_headers, content, filename="岗位风险.xlsx", context=None):
    data = {"file": (BytesIO(content), filename), "templateCode": "position-risk-detail"}
    if context:
        import json
        data["context"] = json.dumps(context)
    return client.post("/api/v2/imports/preflight", data=data, headers=auth_headers)


def _published_version(app):
    with app.app_context():
        user = db.session.scalar(db.select(SysUser).where(SysUser.username == "admin"))
        version = PositionRiskVersion(
            version_code="V-IMPORT-TEST", name="导入测试版本", status="published",
            created_by=user.id, published_by=user.id,
        )
        db.session.add(version)
        db.session.flush()
        for index, (code, name, category) in enumerate(DEFAULT_DIMENSIONS):
            db.session.add(PositionRiskDimension(
                version_id=version.id, code=code, name=name, category=category,
                sort_order=index, enabled=True,
            ))
        for index, (code, name, dimensions, high, high_medium, medium, medium_medium) in enumerate(DEFAULT_RULES):
            db.session.add(PositionRiskRule(
                version_id=version.id, code=code, name=name, dimension_codes=dimensions,
                high_count=high, high_medium_count=high_medium,
                medium_count=medium, medium_medium_count=medium_medium,
                sort_order=index, enabled=True,
            ))
        db.session.commit()
        return version.id


def test_template_catalog(client, auth_headers):
    response = client.get("/api/v2/imports/templates", headers=auth_headers)
    assert response.status_code == 200
    template = response.get_json()["data"][0]
    assert template["code"] == "position-risk-detail"
    assert len(template["fields"]) == 24


def test_download_department_ledger_template(client, auth_headers):
    from openpyxl import load_workbook

    response = client.get(
        "/api/v2/imports/templates/department-management-ledger/download?year=2026",
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert "attachment" in response.headers.get("Content-Disposition", "")
    workbook = load_workbook(BytesIO(response.data))
    assert "填写说明" in workbook.sheetnames
    assert set(workbook.sheetnames) >= {"填写说明", "监察", "审计", "数字化"}
    headers = [cell.value for cell in workbook["审计"][3]]
    assert headers[:6] == ["模块", "指标名称", "年度目标", "单位", "统计方式", "维度"]
    assert headers[6:18] == [f"{month}月" for month in range(1, 13)]


def test_department_matrix_preflight_accepts_audit_style(client, auth_headers):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "审计"
    sheet["A1"] = "2026年审计工作完成情况"
    sheet.append([])
    sheet.append(["模块", "目标对齐", "维度", *[f"{month}月" for month in range(1, 13)]])
    sheet.append(["审计", "一级事业部审计覆盖率100%", "计划数量", 20, 30, 40, 50, 60, 70, 80, 84.6, 90, 95, 100, 100])
    sheet.append([None, None, "实际数量", 25, 58, 58, 58, 69, 76.9, 76.9, 84.6, 85, 85, None, None])
    output = BytesIO()
    workbook.save(output)
    response = client.post(
        "/api/v2/imports/preflight",
        data={
            "file": (BytesIO(output.getvalue()), "审计台账.xlsx"),
            "templateCode": "department-management-ledger",
            "context": '{"year":2026}',
        },
        headers=auth_headers,
    )
    assert response.status_code == 201
    batch = response.get_json()["data"]
    assert batch["status"] == "ready"
    assert batch["validCount"] >= 10
    assert batch["summary"]["format"] == "department-matrix"


def test_preflight_recognizes_headers_and_preserves_zero_semantics(client, auth_headers, app):
    values = _row(level="低风险")
    values[3] = 1
    response = _preflight(client, auth_headers, _xlsx(_headers(), [values]))
    assert response.status_code == 201
    batch = response.get_json()["data"]
    assert batch["status"] == "ready"
    assert batch["sheetName"] == "岗位风险明细"
    assert batch["headerRow"] == 1
    assert batch["totalCount"] == batch["validCount"] == 1
    detail = client.get(f"/api/v2/imports/batches/{batch['id']}", headers=auth_headers).get_json()["data"]
    assert detail["rows"][0]["normalized"]["D01"] == "低风险"
    with app.app_context():
        stored = db.session.get(ImportBatch, batch["id"])
        assert stored.attachment_id


def test_preflight_reports_missing_required_headers(client, auth_headers):
    response = _preflight(client, auth_headers, _xlsx(["姓名", "部门"], [["张三", "审计监察部"]]))
    batch = response.get_json()["data"]
    assert batch["status"] == "preflight_failed"
    assert "缺少必填列" in batch["failureMessage"]
    assert "岗位" in batch["summary"]["missingHeaders"]


def test_preflight_reports_invalid_value_duplicate_and_formula(client, auth_headers):
    invalid = _row(level="中风险")
    invalid[3] = "未知"
    duplicate = _row(level="中风险")
    response = _preflight(client, auth_headers, _xlsx(_headers(), [invalid, duplicate, duplicate], "E3"))
    batch = response.get_json()["data"]
    assert batch["status"] == "preflight_failed"
    assert batch["errorCount"] == 3
    messages = [item["message"] for item in batch["summary"]["errorSamples"]]
    assert any("仅支持" in message for message in messages)
    assert any("公式" in message for message in messages)
    assert any("重复" in message for message in messages)


def test_commit_is_idempotent_and_batch_rollback_is_scoped(client, auth_headers, app):
    version_id = _published_version(app)
    first = _preflight(client, auth_headers, _xlsx(_headers(), [_row("张三")]), context={"targetVersionId": version_id}).get_json()["data"]
    second = _preflight(client, auth_headers, _xlsx(_headers(), [_row("李四", position="监察专员")]), context={"targetVersionId": version_id}).get_json()["data"]
    for batch in (first, second):
        response = client.post(f"/api/v2/imports/batches/{batch['id']}/commit", headers=auth_headers)
        assert response.status_code == 200
        assert response.get_json()["data"]["status"] == "committed"
    again = client.post(f"/api/v2/imports/batches/{first['id']}/commit", headers=auth_headers)
    assert again.status_code == 200
    rolled_back = client.post(f"/api/v2/imports/batches/{first['id']}/rollback", headers=auth_headers)
    assert rolled_back.get_json()["data"]["status"] == "rolled_back"
    with app.app_context():
        first_target = db.session.scalar(db.select(PositionRiskSourceRecord).where(PositionRiskSourceRecord.batch_id == first["id"]))
        second_target = db.session.scalar(db.select(PositionRiskSourceRecord).where(PositionRiskSourceRecord.batch_id == second["id"]))
        assert first_target.status == "rolled_back"
        assert second_target.status == "active"


def test_failed_preflight_cannot_commit(client, auth_headers):
    response = _preflight(client, auth_headers, _xlsx(_headers(), [_row(level="无效")]))
    batch = response.get_json()["data"]
    commit = client.post(f"/api/v2/imports/batches/{batch['id']}/commit", headers=auth_headers)
    assert commit.status_code == 409
    assert commit.get_json()["code"] == "IMPORT_NOT_READY"
