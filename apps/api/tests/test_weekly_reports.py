from app.extensions import db
from app.models import WeeklyAnalysisRevision, WeeklyMailSetting, WeeklyReport, WeeklySyncBatch
from app.services.weekly_mail_connector import _infer_department


def _mail_settings():
    return {
        "mail": {
            "host": "imap.example.com", "port": 993, "security": "ssl",
            "account": "weekly@example.com", "password": "mail-secret",
            "folder": "INBOX", "includeSent": True,
            "subjectKeywords": "周报 | Weekly Report", "limit": 20,
        },
        "ai": {
            "baseUrl": "https://ai.example.com/v1", "model": "test-model",
            "apiKey": "ai-secret", "timeout": 60,
        },
    }


def _report(message_key="message-1", department="数字化支持组", subject="第45周周报"):
    return {
        "id": message_key, "messageKey": message_key, "week": "2026年第45周",
        "department": department, "sender": "阿元", "senderEmail": "yuan@example.com",
        "recipients": ["manager@example.com"], "receivedAt": "11月09日 09:00",
        "subject": subject, "folder": "INBOX", "folderLabel": "收件箱", "direction": "incoming",
        "body": "本周完成平台接口开发。下周推进管理看板。需要业务部门确认指标。",
        "bodyHtml": "<p>本周完成平台接口开发。</p>", "attachments": [],
        "summary": "规则摘要", "metrics": [], "completed": ["完成平台接口开发"],
        "nextPlan": ["推进管理看板"], "risks": [], "coordination": ["业务部门确认指标"],
        "riskCount": 0, "riskLevel": "low", "analysisSource": "rules", "analysisModel": "",
    }


def test_weekly_settings_encrypt_secrets(client, auth_headers, app):
    response = client.put("/api/v2/weekly-reports/settings", headers=auth_headers, json=_mail_settings())
    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["mail"]["hasPassword"] is True and data["ai"]["hasApiKey"] is True
    assert "mail-secret" not in str(data) and "ai-secret" not in str(data)
    with app.app_context():
        item = db.session.scalar(db.select(WeeklyMailSetting))
        assert item.mail_password_payload != "mail-secret"
        assert item.ai_key_payload != "ai-secret"


def test_weekly_sync_persists_all_messages_and_is_idempotent(client, auth_headers, app, monkeypatch):
    client.put("/api/v2/weekly-reports/settings", headers=auth_headers, json=_mail_settings())
    import app.api.v2.weekly_reports as weekly_api
    monkeypatch.setattr(weekly_api, "connect", lambda config: object())
    monkeypatch.setattr(weekly_api, "safe_close", lambda client: None)
    monkeypatch.setattr(weekly_api, "sync_weekly_messages", lambda *args: {
        "reports": [_report(), _report("message-2", "审计组", "审计组第45周周报")],
        "matchedCount": 2, "scannedCount": 8,
        "folders": [{"name": "INBOX", "label": "收件箱", "kind": "inbox", "scanned": 8, "matched": 2}],
        "warnings": [],
    })
    first = client.post("/api/v2/weekly-reports/sync", headers=auth_headers)
    second = client.post("/api/v2/weekly-reports/sync", headers=auth_headers)
    assert first.status_code == 200 and first.get_json()["data"]["createdCount"] == 2
    assert second.get_json()["data"]["createdCount"] == 0
    rows = client.get("/api/v2/weekly-reports?week=2026年第45周", headers=auth_headers).get_json()["data"]
    assert len(rows) == 2
    summary = client.get("/api/v2/weekly-reports/summary?week=2026年第45周", headers=auth_headers).get_json()["data"]
    assert summary["received"] == 2 and summary["coordinationCount"] == 2
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(WeeklyReport)) == 2
        assert db.session.scalar(db.select(db.func.count()).select_from(WeeklySyncBatch)) == 2


def test_weekly_batch_ai_analyzes_every_report_and_manual_review(client, auth_headers, app, monkeypatch):
    client.put("/api/v2/weekly-reports/settings", headers=auth_headers, json=_mail_settings())
    import app.api.v2.weekly_reports as weekly_api
    monkeypatch.setattr(weekly_api, "connect", lambda config: object())
    monkeypatch.setattr(weekly_api, "safe_close", lambda client: None)
    monkeypatch.setattr(weekly_api, "sync_weekly_messages", lambda *args: {
        "reports": [_report(), _report("message-2", "监察组", "监察组第45周周报")],
        "matchedCount": 2, "scannedCount": 2, "folders": [], "warnings": [],
    })
    client.post("/api/v2/weekly-reports/sync", headers=auth_headers)
    monkeypatch.setattr(weekly_api, "analyse_weekly_report", lambda payload: {
        "summary": f"AI 分析：{payload['report']['subject']}", "metrics": ["完成2项"],
        "completed": ["完成接口"], "nextPlan": ["推进看板"],
        "risks": [{"title": "口径待确认", "description": "可能影响进度", "owner": "业务部门", "level": "medium"}],
        "coordination": ["业务部门｜确认指标口径｜本周｜待确认"],
        "riskCount": 1, "riskLevel": "medium", "analysisSource": "ai", "analysisModel": "test-model",
    })
    batch = client.post("/api/v2/weekly-reports/analyze-batch", headers=auth_headers, json={"week": "2026年第45周"})
    assert batch.status_code == 200
    assert batch.get_json()["data"]["successCount"] == 2
    reports = client.get("/api/v2/weekly-reports?week=2026年第45周", headers=auth_headers).get_json()["data"]
    assert all(item["analysisSource"] == "ai" for item in reports)
    target = reports[0]
    reviewed = client.put(f"/api/v2/weekly-reports/{target['id']}/review", headers=auth_headers, json={
        "version": target["version"], "department": "数字化支持组", "reviewStatus": "approved",
        "summary": "人工复核后的管理摘要",
    })
    assert reviewed.status_code == 200
    assert reviewed.get_json()["data"]["analysisSource"] == "manual"
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(WeeklyAnalysisRevision)) == 3


def test_department_alias_recognizes_digital_support_team():
    assert _infer_department("2026年第45周周报", "数字化支持组工作总结") == "数字化支持组"
    assert _infer_department("数智化支持组第45周周报", "") == "数字化支持组"
