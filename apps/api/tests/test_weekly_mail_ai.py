import imaplib
import io
import json
import socket
import ssl
import urllib.error
import urllib.request as http_client
import zipfile
from datetime import datetime
from email.message import EmailMessage, Message

import pytest
from openpyxl import Workbook

from app.services import weekly_ai_analysis as ai
from app.services import weekly_mail_connector as mail

MAIL_CONFIG = {"host": "imap.example.com", "account": "audit@example.com", "password": "secret"}
AI_CONFIG = {"baseUrl": "https://ai.example.com/v1/", "apiKey": "key", "model": "demo"}

REPORT_HTML = """
<html><head><style>p{}</style></head><body>
<p style="color:red;position:absolute;background-color:url(x)">一、本周完成</p>
<ul><li>完成采购审计</li><li>完成采购审计</li></ul>
<table>
  <tr><th colspan="2">指标</th><th>完成率</th><th rowspan="3">备注</th></tr>
  <tr><td rowspan="2">审计</td><td>项目<br>数</td><td>80%</td></tr>
  <tr><td rowspan="x">整改</td></tr>
</table>
<table><tr><td></td></tr></table>
<script>alert(1)</script><img src="x"><br/>
<p style="position:fixed">风险事项：整改逾期</p>
<p>下周计划：推进复盘</p>
<p>需协调事项：申请数据权限</p>
</body></html>
"""


def _docx() -> bytes:
    buffer = io.BytesIO()
    xml = (
        '<w:document xmlns:w="urn:w"><w:body><w:p><w:r><w:t>附件正文</w:t><w:tab/><w:br/></w:r></w:p>'
        "<w:tbl><w:tr><w:tc><w:p><w:r><w:t>单元格</w:t></w:r></w:p></w:tc></w:tr></w:tbl></w:body></w:document>"
    )
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("word/document.xml", xml)
    return buffer.getvalue()


def _xlsx() -> bytes:
    book = Workbook()
    book.active.append(["项目", 3, True])
    book.active.append([None])
    book.create_sheet("二").append(["共享"])
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def _message(subject="审计组第12周周报", message_id="<a@example.com>", date="Mon, 23 Mar 2026 10:00:00 +0800") -> bytes:
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = "张三 <zhang@example.com>"
    message["To"] = "boss@example.com"
    if date:
        message["Date"] = date
    if message_id:
        message["Message-ID"] = message_id
    message.set_content("降级正文")
    message.add_alternative(REPORT_HTML, subtype="html")
    message.add_attachment("文本附件".encode("gb18030"), maintype="text", subtype="plain", filename="note.txt")
    message.add_attachment(_docx(), maintype="application", subtype="octet-stream", filename="a.docx")
    message.add_attachment(b"\x00\x01", maintype="application", subtype="pdf", filename="a.pdf")
    return message.as_bytes()


class FakeImap:
    def __init__(self, folders=None, messages=None, select_status="OK", search_status="OK"):
        self.folders = folders if folders is not None else [
            b'(\\HasNoChildren) "/" "INBOX"',
            b'(\\Sent) "/" "Sent Items"',
            b'(\\Noselect) NIL Archive',
            b"garbage",
            None,
        ]
        self.messages = messages or {}
        self.select_status = select_status
        self.search_status = search_status

    def list(self):
        return "OK", self.folders

    def select(self, name, readonly=False):
        assert readonly
        return self.select_status, [b"1"]

    def search(self, *_):
        return self.search_status, [b" ".join(self.messages)]

    def fetch(self, message_id, query):
        raw = self.messages[message_id]
        if query == "(RFC822.SIZE)":
            return "OK", [b"1 (RFC822.SIZE %d)" % len(raw)]
        return "OK", [(b"1 (BODY[]", raw), b")"]


def test_mail_config_and_errors(monkeypatch):
    config = mail.validate_config(MAIL_CONFIG)
    assert config["port"] == 993
    for override in ({"port": "x"}, {"host": ""}, {"port": 70000}, {"security": "none"}):
        with pytest.raises(mail.WeeklyMailError):
            mail.validate_config({**MAIL_CONFIG, **override})

    assert mail.decode_header_text(None) == ""
    assert mail.decode_header_text("=?utf-8?b?5ZGo5oql?=") == "周报"
    assert mail.decode_header_text("=?nope?b?YQ==?") == "=?nope?b?YQ==?"
    assert mail.mask_account("audit@example.com") == "au***@example.com"
    assert mail.mask_account("ab@example.com") == "a***@example.com"
    assert mail.mask_account("audit") == "au***"

    calls = []

    class Client:
        def __init__(self, *args, **kwargs):
            calls.append(args)

        def starttls(self, **_):
            calls.append("starttls")

        def login(self, *args):
            calls.append(args)

        def logout(self):
            raise OSError

    monkeypatch.setattr(imaplib, "IMAP4_SSL", Client)
    monkeypatch.setattr(imaplib, "IMAP4", Client)
    mail.connect(config)
    client = mail.connect(mail.validate_config({**MAIL_CONFIG, "security": "starttls"}))
    assert "starttls" in calls
    monkeypatch.undo()
    mail.safe_close(None)
    mail.safe_close(client)

    assert mail.error_message(mail.WeeklyMailError("x")) == (400, "x")
    assert mail.error_message(imaplib.IMAP4.error("x"))[0] == 422
    assert mail.error_message(socket.gaierror())[0] == 422
    assert mail.error_message(TimeoutError())[0] == 504
    assert mail.error_message(ssl.SSLError())[0] == 422
    assert mail.error_message(RuntimeError())[0] == 500


def test_mail_content_extraction():
    from email import message_from_bytes

    body, attachments, body_html, tables = mail.extract_content(message_from_bytes(_message()))
    assert "完成采购审计" in body and "附件正文" in body and "文本附件" in body
    assert [item["parsed"] for item in attachments] == [True, True, False]
    assert "alert(1)" not in body_html and "url(x)" not in body_html
    assert 'style="color:red"' in body_html
    assert tables[0][2] == ["审计", "整改", "", "备注"]

    assert "工作表2" in mail._attachment_text("a.xlsx", "application/octet-stream", _xlsx())
    assert mail._attachment_text("a.docx", "application/octet-stream", b"bad") == ""
    assert mail._attachment_text("a.txt", "text/plain", b"\xff\xff\xff") == ""

    part = Message()
    part["Content-Type"] = "text/plain; charset=nope"
    part.set_payload("ok")
    assert mail._part_text(part) == "ok"
    assert mail._part_text(Message()) == ""

    plain = EmailMessage()
    plain.set_content("纯文本")
    assert mail.extract_content(plain)[0] == "纯文本"


def test_mail_parser_fallbacks(monkeypatch):
    def boom(*_):
        raise ValueError

    monkeypatch.setattr(mail._MailHTMLTextParser, "feed", boom)
    monkeypatch.setattr(mail._SafeEmailHTMLParser, "feed", boom)
    monkeypatch.setattr(mail._HTMLTableParser, "feed", boom)
    assert mail._html_to_text("<p>a</p><script>b</script>") == "a"
    assert "<pre>a</pre>" in mail._safe_email_html("<p>a</p>")
    assert mail._extract_html_tables("<table></table>") == []


def test_mail_analysis_rules():
    assert mail._formatted_date(None) == ("", None)
    assert mail._formatted_date("bad") == ("bad", None)
    assert mail._formatted_date("Mon, 23 Mar 2026 10:00:00 -0000")[1] is not None
    assert mail._infer_department("财务部周报", "") == "财务部"
    assert mail._infer_department("周报", "") == "未识别部门"
    assert mail._infer_week("第3周", datetime(2026, 1, 1)) == "2026年第3周"
    assert mail._infer_week("周报", datetime(2026, 1, 5)) == "2026年第2周"
    assert mail._clean_analysis_items(["无", "事项：无", "总结", "12%", "a\tb", "完成审计", "完成审计"]) == ["完成审计"]
    assert mail._section_items("\n本周工作：完成审计\n- x")["completed"] == ["完成审计"]
    assert mail._table_insights([[["单行"]], [["指标", "值"], ["审计"], ["", "3"]]]) == ["审计", "3"]
    assert mail._management_summary([], [], [], []).startswith("邮件中暂未识别")


def test_mail_sync():
    client = FakeImap(messages={
        b"1": _message(),
        b"2": _message(subject="通知", message_id=None, date=None),
        b"3": _message(subject="财务部周报", message_id=None, date="bad"),
    })
    result = mail.sync_weekly_messages(client, "INBOX", True, ["周报"], 5)
    assert result["matchedCount"] == 2
    assert [folder["kind"] for folder in result["folders"]] == ["inbox", "sent"]
    report = result["reports"][0]
    assert report["department"] == "审计组"
    assert report["riskLevel"] == "high"
    assert report["metrics"]
    assert "_parsedDate" not in report

    limited = mail.sync_weekly_messages(FakeImap(folders=[], messages={b"1": _message(), b"2": _message()}), "INBOX", True, [], 1)
    assert limited["folders"][0]["matched"] == 1
    assert limited["warnings"]
    assert mail.sync_weekly_messages(FakeImap(select_status="NO"), "INBOX", False, [], 1)["warnings"]
    assert mail.sync_weekly_messages(FakeImap(search_status="NO"), "INBOX", False, [], 1)["warnings"]


def test_mail_fetch_skips_invalid():
    folder = mail.MailFolder("INBOX", "收件箱", "inbox")

    class Client:
        def __init__(self, *responses):
            self.responses = list(responses)

        def fetch(self, *_):
            return self.responses.pop(0)

    size = ("OK", [b"RFC822.SIZE 10"])
    for responses in (
        [("NO", [])],
        [("OK", [b"RFC822.SIZE %d" % (mail.MAX_MESSAGE_BYTES + 1)])],
        [size, ("NO", [])],
        [size, ("OK", [b")"])],
    ):
        assert mail._fetch_message(Client(*responses), b"1", folder) is None
    assert mail.sync_weekly_messages(FakeImap(messages={b"1": b""}), "INBOX", False, [], 1)["matchedCount"] == 0


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


def _reply(*contents):
    queue = list(contents)

    def urlopen(request, timeout):
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        if isinstance(item, bytes):
            return FakeResponse(item)
        if isinstance(item, dict):
            return FakeResponse(json.dumps(item).encode())
        return FakeResponse(json.dumps({"choices": [{"message": {"content": item}}]}).encode())

    return urlopen


def test_ai_config():
    assert ai.validate_ai_config({"aiConfig": AI_CONFIG})["endpoint"] == "https://ai.example.com/v1/chat/completions"
    for override in ({"apiKey": ""}, {"baseUrl": "ftp://x"}, {"timeout": "x"}):
        with pytest.raises(ai.WeeklyAIError):
            ai.validate_ai_config({**AI_CONFIG, **override})


def test_ai_request_errors(monkeypatch):
    config = ai.validate_ai_config(AI_CONFIG)
    http = lambda body: urllib.error.HTTPError("https://x", 401, "no", {}, io.BytesIO(body))
    cases = [
        (http(b'{"error": {"message": "bad key"}}'), "bad key"),
        (http(b"oops"), "HTTP 401"),
        (urllib.error.URLError(TimeoutError()), "连接超时"),
        (urllib.error.URLError(ssl.SSLError()), "SSL"),
        (urllib.error.URLError("down"), "无法连接"),
        (TimeoutError(), "分析超时"),
        (b"not json", "无法解析"),
        ({"choices": []}, "没有返回"),
        ("   ", "为空"),
    ]
    for response, expected in cases:
        monkeypatch.setattr(http_client, "urlopen", _reply(response))
        with pytest.raises(ai.WeeklyAIError, match=expected):
            ai._request_completion(config, [])

    monkeypatch.setattr(http_client, "urlopen", _reply([{"text": "连接成功"}, "x"]))
    assert ai.test_ai_connection(AI_CONFIG)["reply"] == "连接成功"


def test_ai_json_parsing():
    assert ai._extract_json('<think>x</think>结果：{"a": "q\\"}"} 结束') == {"a": 'q"}'}
    assert ai._extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert ai._extract_json('{"a": "x\r\n\ty\\"",}') == {"a": 'x\n\ty"'}
    assert ai._extract_json("{'a': True}") == {"a": True}
    assert ai._balanced_json_object("{open") == ""
    for bad in ("没有结构", "{oops}", '[{oops}]'):
        with pytest.raises(ai.WeeklyAIError):
            ai._extract_json(bad)


def test_ai_normalise():
    assert ai._strings("x", 3) == []
    assert ai._strings([{"owner": "甲", "action": "审计", "deadline": "周五"}, {"k": 1}, "a", "A", "b", "c"], 3) == [
        "甲｜审计｜周五", '{"k": 1}', "a",
    ]
    result = ai._normalise_analysis({"risks": ["x", {}, {"description": "逾期", "level": "?"}]}, "m")
    assert result["summary"] == "模型未生成管理摘要"
    assert result["risks"][0]["title"] == "逾期" and result["riskLevel"] == "medium"
    many = ai._normalise_analysis({"risks": [{"title": str(i), "level": "high"} for i in range(10)]}, "m")
    assert many["riskCount"] == 8 and many["riskLevel"] == "high"


def test_ai_analyse_report(monkeypatch):
    payload = {"aiConfig": AI_CONFIG, "report": {"subject": "周报", "body": "完成审计"}}
    with pytest.raises(ai.WeeklyAIError):
        ai.analyse_weekly_report({"aiConfig": AI_CONFIG})

    monkeypatch.setattr(http_client, "urlopen", _reply('{"summary": "完成", "completed": ["审计"]}'))
    assert ai.analyse_weekly_report(payload)["completed"] == ["审计"]

    monkeypatch.setattr(http_client, "urlopen", _reply("坏输出", '{"summary": "修复后"}'))
    assert ai.analyse_weekly_report(payload)["summary"] == "修复后"

    monkeypatch.setattr(http_client, "urlopen", _reply("坏输出", "仍坏"))
    with pytest.raises(ai.WeeklyAIError, match="两次"):
        ai.analyse_weekly_report(payload)
