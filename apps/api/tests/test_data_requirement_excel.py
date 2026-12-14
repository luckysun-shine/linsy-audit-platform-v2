from io import BytesIO

from openpyxl import load_workbook

from app.services.data_requirement_excel import build_data_requirement_template


def test_data_requirement_template_download_and_import(client, auth_headers, app):
    template = client.get("/api/v2/data-requirements/import-template", headers=auth_headers)
    assert template.status_code == 200
    assert "spreadsheetml" in template.headers.get("Content-Type", "")

    workbook = load_workbook(BytesIO(template.data))
    assert "数据需求台账" in workbook.sheetnames
    sheet = workbook["数据需求台账"]
    headers = [cell.value for cell in next(sheet.iter_rows(min_row=1, max_row=1))]
    assert headers[:5] == ["需求编号", "需求内容", "数据范围", "申请人", "申请部门"]
    assert "SQL代码" in headers and "SQL名称" in headers
    sheet.delete_rows(2)
    sheet.append([
        "", "模板导入需求A", "2026年订单明细", "王敏", "财经中心", "阿元",
        "紧急", "2026-12-01", "2026-12-20", "核对订单口径", "待确认", 10, "",
        "订单口径提取", "SELECT order_id FROM ads_order WHERE biz_year = 2026",
    ])
    sheet.append([
        "DR-IMPORT-1", "模板导入需求B", "费用报销明细", "李华", "审计监察部", "小林",
        "高", "2026-12-02", "2026-12-18", "", "处理中", 40, "",
        "", "",
    ])
    payload = BytesIO()
    workbook.save(payload)
    payload.seek(0)

    imported = client.post(
        "/api/v2/data-requirements/import",
        headers=auth_headers,
        data={"file": (payload, "data-requirements.xlsx")},
        content_type="multipart/form-data",
    )
    assert imported.status_code == 200, imported.get_json()
    report = imported.get_json()["data"]
    assert report["inserted"] == 2 and report["updated"] == 0

    listed = client.get("/api/v2/data-requirements", headers=auth_headers).get_json()["data"]
    by_title = {row["title"]: row for row in listed}
    assert by_title["模板导入需求A"]["priority"] == "urgent"
    assert by_title["模板导入需求B"]["code"] == "DR-IMPORT-1"
    assert by_title["模板导入需求B"]["status"] == "processing"
    detail_a = client.get(
        f"/api/v2/data-requirements/{by_title['模板导入需求A']['id']}", headers=auth_headers,
    ).get_json()["data"]
    assert "ads_order" in detail_a["sql"]
    assert any(row["type"] == "sql" and row["title"] == "订单口径提取" for row in detail_a["deliveries"])

    update_book = load_workbook(BytesIO(build_data_requirement_template()[0].getvalue()))
    update_sheet = update_book["数据需求台账"]
    update_sheet.delete_rows(2)
    update_sheet.append([
        "DR-IMPORT-1", "模板导入需求B-已更新", "费用报销明细-更新", "李华", "审计监察部", "小林",
        "普通", "2026-12-02", "2026-12-25", "补充说明", "处理中", 55, "等待业务确认",
        "费用报销提取", "SELECT expense_id FROM ads_expense",
    ])
    update_payload = BytesIO()
    update_book.save(update_payload)
    update_payload.seek(0)
    updated = client.post(
        "/api/v2/data-requirements/import",
        headers=auth_headers,
        data={"file": (update_payload, "data-requirements-update.xlsx")},
        content_type="multipart/form-data",
    )
    assert updated.status_code == 200
    assert updated.get_json()["data"]["updated"] == 1
    detail = client.get(
        f"/api/v2/data-requirements/{by_title['模板导入需求B']['id']}", headers=auth_headers,
    ).get_json()["data"]
    assert detail["title"] == "模板导入需求B-已更新"
    assert detail["progress"] == 55
    assert detail["blockReason"] == "等待业务确认"
    assert "ads_expense" in detail["sql"]
    assert any(row["type"] == "sql" and "费用报销提取" in row["title"] for row in detail["deliveries"])


def test_model_project_import_template_download(client, auth_headers):
    response = client.get("/api/v2/model-projects/import-template", headers=auth_headers)
    assert response.status_code == 200
    workbook = load_workbook(BytesIO(response.data))
    assert "项目总台账" in workbook.sheetnames
    headers = [cell.value for cell in next(workbook["项目总台账"].iter_rows(min_row=1, max_row=1))]
    assert "项目编号" in headers and "项目名称" in headers
