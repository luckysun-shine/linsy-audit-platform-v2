"""部门周报邮箱同步服务（仅使用标准库，IMAP 全程只读）。"""

from __future__ import annotations

import hashlib
import html
import imaplib
import io
import re
import socket
import ssl
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime
from email import message_from_bytes
from email.header import decode_header, make_header
from email.message import Message
from email.utils import getaddresses, parseaddr, parsedate_to_datetime
from html.parser import HTMLParser


MAX_SCAN_PER_FOLDER = 120
MAX_MESSAGE_BYTES = 8 * 1024 * 1024
DEFAULT_SENT_NAMES = {
    'sent', 'sent messages', 'sent items', 'sent mail',
    'inbox.sent', 'inbox.sent messages', '已发送', '已发送邮件', '&xfjt0zab-',
}


class WeeklyMailError(Exception):
    """可安全展示给前端的邮箱业务异常。"""


@dataclass(frozen=True)
class MailFolder:
    name: str
    display_name: str
    kind: str
    selectable: bool = True


def decode_header_text(value: str | None) -> str:
    if not value:
        return ''
    try:
        return str(make_header(decode_header(value)))
    except (LookupError, UnicodeDecodeError):
        return value


def mask_account(account: str) -> str:
    local, separator, domain = account.partition('@')
    if not separator:
        return f'{local[:2]}***'
    visible = local[:2] if len(local) > 2 else local[:1]
    return f'{visible}***@{domain}'


def validate_config(payload: dict) -> dict:
    security = str(payload.get('security') or 'ssl').lower()
    config = {
        'host': str(payload.get('host') or '').strip(),
        'account': str(payload.get('account') or '').strip(),
        'password': str(payload.get('password') or ''),
        'folder': str(payload.get('folder') or 'INBOX').strip() or 'INBOX',
        'security': security,
    }
    try:
        config['port'] = int(payload.get('port') or (993 if security == 'ssl' else 143))
    except (TypeError, ValueError) as exc:
        raise WeeklyMailError('端口必须为有效数字') from exc
    if not config['host'] or not config['account'] or not config['password']:
        raise WeeklyMailError('请完整填写 IMAP 服务器、邮箱账号和授权码')
    if not 1 <= config['port'] <= 65535:
        raise WeeklyMailError('IMAP 端口范围应为 1—65535')
    if security not in {'ssl', 'starttls'}:
        raise WeeklyMailError('连接安全方式仅支持 SSL/TLS 或 STARTTLS')
    return config


def connect(config: dict) -> imaplib.IMAP4:
    if config['security'] == 'ssl':
        client = imaplib.IMAP4_SSL(config['host'], config['port'], timeout=15)
    else:
        client = imaplib.IMAP4(config['host'], config['port'], timeout=15)
        client.starttls(ssl_context=ssl.create_default_context())
    client.login(config['account'], config['password'])
    return client


def safe_close(client: imaplib.IMAP4 | None) -> None:
    if not client:
        return
    try:
        client.logout()
    except (imaplib.IMAP4.error, OSError):
        pass


def error_message(exc: Exception) -> tuple[int, str]:
    if isinstance(exc, WeeklyMailError):
        return 400, str(exc)
    if isinstance(exc, imaplib.IMAP4.error):
        return 422, '邮箱认证或读取失败，请检查授权码、IMAP权限和第三方客户端访问策略'
    if isinstance(exc, socket.gaierror):
        return 422, '无法解析 IMAP 服务器地址，请检查服务器域名'
    if isinstance(exc, (socket.timeout, TimeoutError)):
        return 504, '连接 IMAP 服务器超时，请检查网络、端口或防火墙策略'
    if isinstance(exc, ssl.SSLError):
        return 422, 'IMAP 服务器 SSL 证书校验失败'
    return 500, '邮箱同步失败，请检查服务器配置或联系邮箱管理员'


def _unquote_mailbox(value: str) -> str:
    value = value.strip()
    if value.startswith('"') and value.endswith('"'):
        return value[1:-1].replace(r'\"', '"').replace(r'\\', '\\')
    return value


def list_folders(client: imaplib.IMAP4, inbox_name: str = 'INBOX') -> list[MailFolder]:
    status, rows = client.list()
    folders: list[MailFolder] = []
    if status == 'OK':
        for row in rows or []:
            if not row:
                continue
            text = row.decode('utf-8', errors='replace') if isinstance(row, bytes) else str(row)
            match = re.match(r'^\((?P<flags>[^)]*)\)\s+(?:NIL|"[^"]*")\s+(?P<name>.+)$', text)
            if not match:
                continue
            flags = match.group('flags').lower()
            name = _unquote_mailbox(match.group('name'))
            lower_name = name.casefold()
            kind = 'sent' if '\\sent' in flags or lower_name in DEFAULT_SENT_NAMES else 'other'
            if lower_name == inbox_name.casefold() or '\\inbox' in flags:
                kind = 'inbox'
            folders.append(MailFolder(name=name, display_name=name, kind=kind,
                                      selectable='\\noselect' not in flags))
    if not any(folder.name.casefold() == inbox_name.casefold() for folder in folders):
        folders.insert(0, MailFolder(inbox_name, '收件箱', 'inbox'))
    return folders


def resolve_sync_folders(client: imaplib.IMAP4, inbox_name: str, include_sent: bool) -> list[MailFolder]:
    folders = list_folders(client, inbox_name)
    selected: list[MailFolder] = []
    inbox = next((item for item in folders if item.name.casefold() == inbox_name.casefold()), None)
    if inbox:
        selected.append(MailFolder(inbox.name, '收件箱', 'inbox'))
    if include_sent:
        sent = next((item for item in folders if item.kind == 'sent' and item.selectable), None)
        if sent:
            selected.append(MailFolder(sent.name, '已发送', 'sent'))
    return selected


def _formatted_date(value: str | None) -> tuple[str, datetime | None]:
    if not value:
        return '', None
    try:
        parsed = parsedate_to_datetime(value)
        if parsed.tzinfo:
            parsed = parsed.astimezone()
        return parsed.strftime('%Y-%m-%d %H:%M'), parsed
    except (TypeError, ValueError, OverflowError):
        return value, None


class _MailHTMLTextParser(HTMLParser):
    """保留邮件段落、列表和表格结构的安全纯文本转换器。"""

    BLOCK_END = {'p', 'div', 'section', 'article', 'header', 'footer', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.ignored_depth = 0

    def handle_starttag(self, tag: str, _attrs) -> None:
        tag = tag.lower()
        if tag in {'script', 'style', 'head'}:
            self.ignored_depth += 1
        elif not self.ignored_depth and tag == 'br':
            self.parts.append('\n')
        elif not self.ignored_depth and tag == 'li':
            self.parts.append('\n• ')
        elif not self.ignored_depth and tag == 'tr':
            self.parts.append('\n')

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in {'script', 'style', 'head'} and self.ignored_depth:
            self.ignored_depth -= 1
        elif not self.ignored_depth and tag in self.BLOCK_END | {'li', 'tr', 'ul', 'ol', 'table'}:
            self.parts.append('\n')
        elif not self.ignored_depth and tag in {'td', 'th'}:
            self.parts.append('\t')

    def handle_data(self, data: str) -> None:
        if not self.ignored_depth:
            self.parts.append(data)


def _html_to_text(value: str) -> str:
    parser = _MailHTMLTextParser()
    try:
        parser.feed(value)
        return _clean_text(''.join(parser.parts))
    except Exception:
        fallback = re.sub(r'(?is)<(script|style).*?>.*?</\1>', ' ', value)
        fallback = re.sub(r'(?i)<br\s*/?>|</p>|</div>|</li>|</tr>', '\n', fallback)
        return _clean_text(html.unescape(re.sub(r'(?s)<[^>]+>', ' ', fallback)))


class _SafeEmailHTMLParser(HTMLParser):
    """保留业务邮件表格结构，同时移除脚本、表单、远程资源和事件属性。"""

    ALLOWED_TAGS = {
        'div', 'span', 'p', 'br', 'hr', 'strong', 'b', 'em', 'i', 'u', 's',
        'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'ul', 'ol', 'li', 'blockquote', 'pre',
        'table', 'thead', 'tbody', 'tfoot', 'tr', 'th', 'td', 'colgroup', 'col', 'a',
    }
    VOID_TAGS = {'br', 'hr', 'col'}
    DROP_WITH_CONTENT = {'script', 'style', 'head', 'iframe', 'object', 'embed', 'form', 'button', 'textarea', 'select'}
    ALLOWED_ATTRS = {'colspan', 'rowspan', 'align', 'valign', 'width', 'height', 'border', 'cellpadding', 'cellspacing', 'style', 'title'}
    ALLOWED_STYLE_PREFIXES = (
        'color', 'background-color', 'font-', 'text-', 'vertical-align', 'line-height',
        'border', 'padding', 'margin', 'width', 'height', 'white-space',
    )

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.drop_depth = 0

    def _safe_style(self, value: str) -> str:
        declarations = []
        for declaration in value.split(';'):
            name, separator, raw_value = declaration.partition(':')
            name = name.strip().lower()
            raw_value = raw_value.strip()
            if not separator or not name.startswith(self.ALLOWED_STYLE_PREFIXES):
                continue
            lowered = raw_value.lower()
            if any(token in lowered for token in ('url(', 'expression', 'javascript:', 'position:fixed')):
                continue
            declarations.append(f'{name}:{raw_value}')
        return ';'.join(declarations)

    def handle_starttag(self, tag: str, attrs) -> None:
        tag = tag.lower()
        if tag in self.DROP_WITH_CONTENT:
            self.drop_depth += 1
            return
        if self.drop_depth or tag not in self.ALLOWED_TAGS:
            return
        safe_attrs = []
        for name, value in attrs:
            name = name.lower()
            if name not in self.ALLOWED_ATTRS or value is None:
                continue
            if name == 'style':
                value = self._safe_style(value)
                if not value:
                    continue
            safe_attrs.append(f' {name}="{html.escape(value, quote=True)}"')
        self.parts.append(f'<{tag}{"".join(safe_attrs)}>')

    def handle_startendtag(self, tag: str, attrs) -> None:
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in self.DROP_WITH_CONTENT and self.drop_depth:
            self.drop_depth -= 1
        elif not self.drop_depth and tag in self.ALLOWED_TAGS and tag not in self.VOID_TAGS:
            self.parts.append(f'</{tag}>')

    def handle_data(self, data: str) -> None:
        if not self.drop_depth:
            self.parts.append(html.escape(data))


def _safe_email_html(value: str) -> str:
    parser = _SafeEmailHTMLParser()
    try:
        parser.feed(value)
        content = ''.join(parser.parts)
    except Exception:
        content = f'<pre>{html.escape(_html_to_text(value))}</pre>'
    return f'''<!doctype html><html><head><meta charset="utf-8"><style>
html,body{{margin:0;padding:0;background:#fff;color:#314b53;font-family:"Microsoft YaHei UI","PingFang SC",sans-serif;font-size:14px;line-height:1.75}}
body{{padding:20px}} *{{box-sizing:border-box;max-width:100%}} p{{margin:8px 0}} h1,h2,h3,h4,h5,h6{{margin:14px 0 8px;color:#073e4c}}
table{{border-collapse:collapse!important;width:auto;min-width:520px;margin:12px 0;background:#fff!important}}
th,td{{border:1px solid #9aaeb3!important;padding:7px 14px!important;color:#243f47!important;background:#fff!important;vertical-align:middle}}
th{{font-weight:700!important;background:#f0f6f5!important}} ul,ol{{padding-left:24px}} li{{margin:5px 0}} pre{{white-space:pre-wrap;word-break:break-word}}
</style></head><body>{content}</body></html>'''


class _HTMLTableParser(HTMLParser):
    """把HTML表格展开为二维数据，并处理常见的rowspan/colspan。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables: list[list[list[str]]] = []
        self.table: list[list[str]] | None = None
        self.row_cells: list[tuple[str, int, int]] | None = None
        self.cell_parts: list[str] | None = None
        self.cell_span = (1, 1)
        self.pending: dict[int, tuple[int, str]] = {}

    def handle_starttag(self, tag: str, attrs) -> None:
        tag = tag.lower()
        if tag == 'table' and self.table is None:
            self.table, self.pending = [], {}
        elif tag == 'tr' and self.table is not None:
            self.row_cells = []
        elif tag in {'td', 'th'} and self.row_cells is not None:
            values = dict(attrs)
            try:
                rowspan = max(1, int(values.get('rowspan', 1)))
                colspan = max(1, int(values.get('colspan', 1)))
            except (TypeError, ValueError):
                rowspan, colspan = 1, 1
            self.cell_span = (rowspan, colspan)
            self.cell_parts = []
        elif tag == 'br' and self.cell_parts is not None:
            self.cell_parts.append('\n')

    def handle_data(self, data: str) -> None:
        if self.cell_parts is not None:
            self.cell_parts.append(data)

    def _consume_pending(self, row: list[str], column: int) -> int:
        while column in self.pending:
            remaining, value = self.pending[column]
            row.append(value)
            if remaining <= 1:
                del self.pending[column]
            else:
                self.pending[column] = (remaining - 1, value)
            column += 1
        return column

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in {'td', 'th'} and self.cell_parts is not None and self.row_cells is not None:
            value = _clean_text(''.join(self.cell_parts)).replace('\n', ' ')
            self.row_cells.append((value, *self.cell_span))
            self.cell_parts = None
        elif tag == 'tr' and self.row_cells is not None and self.table is not None:
            row: list[str] = []
            column = 0
            for value, rowspan, colspan in self.row_cells:
                column = self._consume_pending(row, column)
                for offset in range(colspan):
                    row.append(value)
                    if rowspan > 1:
                        self.pending[column + offset] = (rowspan - 1, value)
                column += colspan
            if self.pending:
                last_pending = max(self.pending)
                while column <= last_pending:
                    if column in self.pending:
                        column = self._consume_pending(row, column)
                    else:
                        row.append('')
                        column += 1
            if any(cell for cell in row):
                self.table.append(row)
            self.row_cells = None
        elif tag == 'table' and self.table is not None:
            if self.table:
                self.tables.append(self.table)
            self.table, self.pending = None, {}


def _extract_html_tables(value: str) -> list[list[list[str]]]:
    parser = _HTMLTableParser()
    try:
        parser.feed(value)
        return parser.tables
    except Exception:
        return []


def _clean_text(value: str) -> str:
    value = value.replace('\r\n', '\n').replace('\r', '\n').replace('\u200b', '')
    lines = ['\t'.join(re.sub(r' +', ' ', cell.strip()) for cell in line.split('\t')).strip()
             for line in value.split('\n')]
    return '\n'.join(line for line in lines if line)


def _local_name(tag: str) -> str:
    return tag.rsplit('}', 1)[-1]


def _docx_text(archive: zipfile.ZipFile) -> str:
    targets = [name for name in archive.namelist()
               if name == 'word/document.xml' or name.startswith('word/header') or name.startswith('word/footer')]
    output: list[str] = []
    for name in targets[:20]:
        root = ET.fromstring(archive.read(name))
        for element in root.iter():
            local = _local_name(element.tag)
            if local == 't' and element.text:
                output.append(element.text)
            elif local == 'tab':
                output.append('\t')
            elif local in {'br', 'cr'}:
                output.append('\n')
            elif local in {'p', 'tr'}:
                output.append('\n')
            elif local == 'tc':
                output.append('\t')
    return _clean_text(''.join(output))


def _xlsx_text(archive: zipfile.ZipFile) -> str:
    shared: list[str] = []
    if 'xl/sharedStrings.xml' in archive.namelist():
        root = ET.fromstring(archive.read('xl/sharedStrings.xml'))
        for item in root.iter():
            if _local_name(item.tag) == 'si':
                shared.append(''.join(node.text or '' for node in item.iter() if _local_name(node.tag) == 't'))
    lines: list[str] = []
    sheet_names = sorted(name for name in archive.namelist() if name.startswith('xl/worksheets/sheet') and name.endswith('.xml'))
    for sheet_index, name in enumerate(sheet_names[:20], start=1):
        root = ET.fromstring(archive.read(name))
        sheet_lines: list[str] = []
        for row in (node for node in root.iter() if _local_name(node.tag) == 'row'):
            values: list[str] = []
            for cell in (node for node in row if _local_name(node.tag) == 'c'):
                cell_type = cell.attrib.get('t', '')
                value_node = next((node for node in cell.iter() if _local_name(node.tag) == 'v'), None)
                inline_nodes = [node.text or '' for node in cell.iter() if _local_name(node.tag) == 't']
                raw_value = value_node.text if value_node is not None and value_node.text is not None else ''.join(inline_nodes)
                if cell_type == 's' and raw_value.isdigit() and int(raw_value) < len(shared):
                    raw_value = shared[int(raw_value)]
                elif cell_type == 'b':
                    raw_value = '是' if raw_value == '1' else '否'
                values.append(raw_value.strip())
            if any(values):
                sheet_lines.append('\t'.join(values).rstrip())
        if sheet_lines:
            if len(sheet_names) > 1:
                lines.append(f'工作表{sheet_index}')
            lines.extend(sheet_lines)
    return _clean_text('\n'.join(lines))


def _part_text(part: Message) -> str:
    payload = part.get_payload(decode=True)
    if not payload:
        return ''
    charset = part.get_content_charset() or 'utf-8'
    try:
        return payload.decode(charset, errors='replace')
    except LookupError:
        return payload.decode('utf-8', errors='replace')


def _attachment_text(filename: str, content_type: str, payload: bytes) -> str:
    """提取常见周报附件的可读文本；失败时静默回退为仅展示附件元数据。"""
    suffix = filename.lower().rsplit('.', 1)[-1] if '.' in filename else ''
    if suffix in {'txt', 'csv', 'md'} or content_type.startswith('text/'):
        for charset in ('utf-8-sig', 'gb18030', 'utf-8'):
            try:
                return _clean_text(payload.decode(charset))[:40000]
            except (UnicodeDecodeError, LookupError):
                continue
    if suffix in {'docx', 'xlsx'}:
        try:
            with zipfile.ZipFile(io.BytesIO(payload)) as archive:
                return (_docx_text(archive) if suffix == 'docx' else _xlsx_text(archive))[:40000]
        except (OSError, KeyError, ValueError, ET.ParseError, zipfile.BadZipFile):
            return ''
    return ''


def extract_content(message: Message) -> tuple[str, list[dict], str, list[list[list[str]]]]:
    plain_parts: list[str] = []
    html_parts: list[str] = []
    attachments: list[dict] = []
    attachment_texts: list[str] = []
    for part in message.walk():
        if part.is_multipart():
            continue
        filename = decode_header_text(part.get_filename())
        disposition = (part.get_content_disposition() or '').lower()
        payload = part.get_payload(decode=True) or b''
        if filename or disposition == 'attachment':
            extracted_text = _attachment_text(filename, part.get_content_type(), payload)
            attachments.append({
                'name': filename or '未命名附件',
                'contentType': part.get_content_type(),
                'size': len(payload),
                'parsed': bool(extracted_text),
            })
            if extracted_text:
                attachment_texts.append(f'附件：{filename or "未命名附件"}\n{extracted_text}')
            continue
        content_type = part.get_content_type()
        if content_type == 'text/plain':
            plain_parts.append(_part_text(part))
        elif content_type == 'text/html':
            html_parts.append(_part_text(part))
    raw_html = '\n'.join(html_parts)
    plain_body = _clean_text('\n'.join(plain_parts))
    html_body = _html_to_text(raw_html) if raw_html else ''
    # 许多企业邮箱的 text/plain 只是残缺降级版本；富文本明显更完整时优先用于分析。
    html_has_structure = bool(re.search(r'<(?:table|ul|ol)\b', raw_html, re.I))
    body = html_body if html_body and (html_has_structure or len(html_body) > max(80, int(len(plain_body) * 1.2))) else (plain_body or html_body)
    if attachment_texts:
        body = _clean_text(f'{body}\n\n' + '\n\n'.join(attachment_texts))
    body_html = _safe_email_html(raw_html[:200000]) if raw_html else ''
    tables = _extract_html_tables(raw_html[:200000]) if raw_html else []
    return body[:60000], attachments, body_html, tables


SECTION_PATTERNS = {
    'completed': r'^(?:一[、.]?)?\s*(?:本周(?:完成|工作|进展|总结)|完成事项|重点工作完成情况)\s*[:：]?',
    'risks': r'^(?:二[、.]?)?\s*(?:风险(?:事项|问题)?|问题(?:与风险)?|困难与问题|管理关注)\s*[:：]?',
    'nextPlan': r'^(?:三[、.]?)?\s*(?:下周(?:计划|工作)|后续计划|下阶段计划)\s*[:：]?',
    'coordination': r'^(?:四[、.]?)?\s*(?:需(?:协调|支持|决策)(?:事项)?|协调事项|资源需求)\s*[:：]?',
}


def _strip_bullet(line: str) -> str:
    return re.sub(r'^\s*(?:[-*•·]|\d+[、.)．）]|[①②③④⑤⑥⑦⑧⑨⑩])\s*', '', line).strip(' ：:')


def _section_items(body: str) -> dict[str, list[str]]:
    sections = {key: [] for key in SECTION_PATTERNS}
    current = 'completed'
    for raw_line in body.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        matched_heading = False
        for key, pattern in SECTION_PATTERNS.items():
            if re.search(pattern, line, re.I):
                current = key
                remainder = re.sub(pattern, '', line, flags=re.I).strip(' ：:')
                if remainder:
                    sections[current].append(remainder)
                matched_heading = True
                break
        if matched_heading:
            continue
        cleaned = _strip_bullet(line)
        if cleaned and len(cleaned) >= 2:
            sections[current].append(cleaned[:500])
    return {key: items[:12] for key, items in sections.items()}


def _infer_department(subject: str, body: str) -> str:
    source = f'{subject}\n{body[:10000]}'
    mappings = [
        ('数字化支持组', ('数字化支持组', '数字化支持团队', '数字化支持', '数智化支持组')),
        ('审计组', ('审计组', '审计周报', '审计工作')),
        ('监察组', ('监察组', '监察周报', '案件调查')),
        ('数字化组', ('数字化组', '数字化周报', '模型组', '数据分析组')),
    ]
    for department, keywords in mappings:
        if any(keyword in source for keyword in keywords):
            return department
    match = re.search(r'([\u4e00-\u9fffA-Za-z0-9]{2,12}(?:部|组|中心))\s*(?:第?\d+周|周报)', subject)
    return match.group(1) if match else '未识别部门'


def _infer_week(subject: str, parsed_date: datetime | None) -> str:
    match = re.search(r'第?\s*(\d{1,2})\s*周', subject)
    if match:
        year = parsed_date.year if parsed_date else datetime.now().year
        return f'{year}年第{int(match.group(1))}周'
    date_value = parsed_date or datetime.now()
    iso_year, iso_week, _ = date_value.isocalendar()
    return f'{iso_year}年第{iso_week}周'


def _risk_rows(items: list[str], owner: str) -> list[dict]:
    rows = []
    for item in items:
        level = 'high' if re.search(r'重大|严重|紧急|逾期|高风险', item) else 'medium'
        rows.append({'title': item[:50], 'description': item, 'owner': owner, 'level': level})
    return rows


NOISE_HEADING_PATTERN = re.compile(
    r'^(?:(?:[一二三四五六七八九十]+|\d+)[、.)．）]?\s*)?'
    r'(?:本周工作总结|工作总结|年度/月度重大项目进展|年度关键目标完成情况|年度重大专项|'
    r'数字化支持组工作总结|数字化组工作总结|专项类|协同类|常规协助工作|总结|计划)\s*[:：]?$',
    re.I,
)


def _clean_analysis_items(items: list[str]) -> list[str]:
    cleaned_items: list[str] = []
    seen: set[str] = set()
    for item in items:
        value = _strip_bullet(item).strip()
        if not value or '\t' in value or value in {'/', '／', '-', '—', '无', '暂无', '无。'}:
            continue
        if re.search(r'[:：]\s*(?:[／/\-—]|无|暂无)\s*[。.]?$', value):
            continue
        if NOISE_HEADING_PATTERN.match(value) or re.fullmatch(r'[\d.,%％万]+', value):
            continue
        if value.endswith(('：', ':')) and len(value) <= 24:
            continue
        value = re.sub(r'\s+', ' ', value)[:300]
        key = value.casefold()
        if key not in seen:
            cleaned_items.append(value)
            seen.add(key)
    return cleaned_items


def _table_insights(tables: list[list[list[str]]]) -> list[str]:
    """把周报中的指标表转换为可读的“指标：维度值”管理表述。"""
    insights: list[str] = []
    for table in tables:
        if len(table) < 2 or not table[0]:
            continue
        header = [cell.strip() for cell in table[0]]
        metric_start = 1
        while metric_start < len(header) and header[metric_start] == header[0]:
            metric_start += 1
        metric_start = min(metric_start, max(1, len(header) - 1))
        for raw_row in table[1:]:
            row = [cell.strip() for cell in raw_row]
            if len(row) < len(header):
                row.extend([''] * (len(header) - len(row)))
            labels: list[str] = []
            for value in row[:metric_start]:
                if value and (not labels or labels[-1] != value):
                    labels.append(value)
            pairs = []
            for index in range(metric_start, min(len(row), len(header))):
                if row[index] and header[index]:
                    pairs.append(f'{header[index]} {row[index]}')
            if labels and pairs:
                insights.append(f'{" · ".join(labels)}：{"，".join(pairs)}')
            elif any(row):
                compact = '；'.join(value for value in row if value)
                if compact:
                    insights.append(compact)
    result: list[str] = []
    seen: set[str] = set()
    for insight in insights:
        if insight not in seen:
            result.append(insight[:300])
            seen.add(insight)
    return result[:10]


def _management_summary(completed: list[str], metrics: list[str], next_plan: list[str], risks: list[dict]) -> str:
    metric_items = [item for item in metrics if re.search(r'年度目标|完成率|当前累计|本周数据|月度累计|年度累计', item)] or metrics
    segments = []
    if completed:
        segments.append(f'本周重点推进：{"；".join(completed[:3])}')
    if metric_items:
        segments.append(f'关键指标：{"；".join(metric_items[:2])}')
    if risks:
        segments.append(f'需关注：{"；".join(item["title"] for item in risks[:2])}')
    if next_plan:
        segments.append(f'下周重点：{"；".join(next_plan[:2])}')
    return ('。'.join(segments) or '邮件中暂未识别到可提炼的工作事项')[:500]


def analyse_message(record: dict) -> dict:
    parsed_date = record.get('_parsedDate')
    clean_record = {key: value for key, value in record.items() if not key.startswith('_')}
    sections = _section_items(record['body'])
    narrative_completed = _clean_analysis_items(sections['completed'])
    table_insights = _table_insights(record.get('_tables') or [])
    completed = narrative_completed[:12]
    metrics = table_insights[:10]
    next_plan = _clean_analysis_items(sections['nextPlan'])[:10]
    risk_items = _clean_analysis_items(sections['risks'])[:8]
    coordination = _clean_analysis_items(sections['coordination'])[:8]
    risks = _risk_rows(risk_items, record['sender'])
    summary = _management_summary(completed, metrics, next_plan, risks)
    return {
        **clean_record,
        'week': _infer_week(record['subject'], parsed_date),
        'department': _infer_department(record['subject'], record['body']),
        'summary': summary,
        'metrics': metrics,
        'completed': completed,
        'nextPlan': next_plan,
        'risks': risks,
        'coordination': coordination,
        'riskCount': len(risks),
        'riskLevel': 'high' if any(item['level'] == 'high' for item in risks) else ('medium' if risks else 'low'),
        'analysisSource': 'rules',
        'analysisModel': '',
    }


def _fetch_message(client: imaplib.IMAP4, message_id: bytes, folder: MailFolder) -> dict | None:
    status, size_data = client.fetch(message_id, '(RFC822.SIZE)')
    if status != 'OK' or not size_data:
        return None
    size_match = re.search(rb'RFC822\.SIZE\s+(\d+)', size_data[0] if isinstance(size_data[0], bytes) else b'')
    if size_match and int(size_match.group(1)) > MAX_MESSAGE_BYTES:
        return None
    status, fetched = client.fetch(message_id, '(BODY.PEEK[])')
    if status != 'OK' or not fetched:
        return None
    raw = next((item[1] for item in fetched if isinstance(item, tuple) and isinstance(item[1], bytes)), None)
    if not raw:
        return None
    message = message_from_bytes(raw)
    subject = decode_header_text(message.get('Subject')) or '(无主题)'
    sender_name, sender_email = parseaddr(decode_header_text(message.get('From')))
    recipients = [address for _, address in getaddresses(message.get_all('To', [])) if address]
    received_at, parsed_date = _formatted_date(message.get('Date'))
    body, attachments, body_html, tables = extract_content(message)
    message_key = (message.get('Message-ID') or '').strip()
    if not message_key:
        message_key = hashlib.sha256(f'{subject}|{sender_email}|{received_at}'.encode('utf-8')).hexdigest()
    return {
        'id': hashlib.sha1(f'{folder.name}|{message_id.decode(errors="ignore")}'.encode()).hexdigest()[:16],
        'messageKey': message_key,
        'folder': folder.name,
        'folderLabel': folder.display_name,
        'direction': 'outgoing' if folder.kind == 'sent' else 'incoming',
        'subject': subject,
        'sender': sender_name or sender_email or '未知发件人',
        'senderEmail': sender_email,
        'recipients': recipients,
        'receivedAt': received_at,
        '_parsedDate': parsed_date,
        'body': body,
        'bodyHtml': body_html,
        '_tables': tables,
        'attachments': attachments,
    }


def sync_weekly_messages(client: imaplib.IMAP4, inbox_name: str, include_sent: bool,
                         keywords: list[str], limit: int) -> dict:
    folders = resolve_sync_folders(client, inbox_name, include_sent)
    if not folders:
        raise WeeklyMailError('未找到可读取的收件箱')
    messages: list[dict] = []
    scanned = 0
    folder_stats: list[dict] = []
    warnings: list[str] = []
    if include_sent and not any(folder.kind == 'sent' for folder in folders):
        warnings.append('服务器未标记“已发送”文件夹，本次仅同步收件箱；可联系邮箱管理员确认IMAP文件夹权限')
    for folder in folders:
        status, _ = client.select(folder.name, readonly=True)
        if status != 'OK':
            warnings.append(f'无法读取{folder.display_name}（{folder.name}）')
            continue
        status, search_data = client.search(None, 'ALL')
        if status != 'OK':
            warnings.append(f'{folder.display_name}索引读取失败')
            continue
        ids = (search_data[0] or b'').split()
        scan_ids = list(reversed(ids[-MAX_SCAN_PER_FOLDER:]))
        scanned += len(scan_ids)
        matched = 0
        for message_id in scan_ids:
            record = _fetch_message(client, message_id, folder)
            if not record:
                continue
            subject_lower = record['subject'].casefold()
            if keywords and not any(keyword.casefold() in subject_lower for keyword in keywords):
                continue
            messages.append(record)
            matched += 1
            if matched >= limit:
                break
        folder_stats.append({'name': folder.name, 'label': folder.display_name,
                             'kind': folder.kind, 'scanned': len(scan_ids), 'matched': matched})
    unique: dict[str, dict] = {}
    for message in messages:
        current = unique.get(message['messageKey'])
        message_time = message.get('_parsedDate').timestamp() if message.get('_parsedDate') else 0
        current_time = current.get('_parsedDate').timestamp() if current and current.get('_parsedDate') else 0
        if not current or message_time > current_time:
            unique[message['messageKey']] = message
    ordered = sorted(unique.values(), key=lambda item: item.get('_parsedDate').timestamp() if item.get('_parsedDate') else 0,
                     reverse=True)
    reports = [analyse_message(item) for item in ordered[:limit * max(1, len(folders))]]
    return {
        'reports': reports,
        'matchedCount': len(reports),
        'scannedCount': scanned,
        'folders': folder_stats,
        'warnings': warnings,
    }
