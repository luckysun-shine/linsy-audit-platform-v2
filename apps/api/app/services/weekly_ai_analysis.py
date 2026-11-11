"""使用用户配置的 OpenAI 兼容模型分析部门周报。"""

from __future__ import annotations

import ast
import json
import re
import socket
import ssl
import urllib.error
import urllib.request


class WeeklyAIError(Exception):
    """可安全返回给页面的模型调用错误。"""


SYSTEM_PROMPT = """你是审计监察部门的周报分析助手。请准确阅读邮件原文，禁止臆测或补写原文没有的事实。
你必须只输出一个 JSON 对象，不要输出 Markdown、代码围栏或解释。JSON 结构固定为：
{
  "summary": "面向管理者的简洁摘要",
  "metrics": ["关键指标，保留原始数字、单位和口径"],
  "completed": ["本周已经完成或取得进展的事项"],
  "nextPlan": ["下周或后续明确计划开展的事项"],
  "risks": [{"title":"风险标题","description":"原文依据与影响","owner":"责任人或责任部门，没有则为空字符串","level":"high|medium|low"}],
  "coordination": ["需要跨部门协调、管理者支持或决策的事项"]
}

识别规则：
1. completed 只放已完成、已推进、已产出的工作，不能放章节标题、表头、单独数字或未来计划。
2. nextPlan 只放将要开展、计划推进、待完成的工作。
3. risks 仅提取原文明示的风险、阻塞、延期、异常、待确认口径等；没有就返回空数组。严重影响目标或已逾期为 high，可能影响进度为 medium，一般提醒为 low。
4. coordination 仅提取需要他人、其他部门或管理者提供支持/确认/决策的事项；普通工作安排不能放入。
5. 表格里的年度目标、当前累计、完成率、本周/月度/年度数据优先进入 metrics，数字不得改写。
6. 每个数组去重，单项应保留业务对象、动作、状态和必要数字。没有内容必须返回 []。
7. summary 应综合完成情况、关键指标、风险和下一步，不超过 180 个汉字。
"""


def validate_ai_config(payload: dict) -> dict:
    source = payload.get('aiConfig') if isinstance(payload.get('aiConfig'), dict) else payload
    base_url = str(source.get('baseUrl') or '').strip().rstrip('/')
    api_key = str(source.get('apiKey') or '').strip()
    model = str(source.get('model') or '').strip()
    if not base_url or not api_key or not model:
        raise WeeklyAIError('请完整填写模型 API 地址、API Key 和模型名称')
    if not re.match(r'^https?://', base_url, re.I):
        raise WeeklyAIError('模型 API 地址必须以 http:// 或 https:// 开头')
    try:
        timeout = min(max(int(source.get('timeout') or 60), 10), 180)
    except (TypeError, ValueError) as exc:
        raise WeeklyAIError('模型超时时间必须为数字') from exc
    endpoint = base_url if base_url.endswith('/chat/completions') else f'{base_url}/chat/completions'
    return {'baseUrl': base_url, 'endpoint': endpoint, 'apiKey': api_key, 'model': model, 'timeout': timeout}


def _request_completion(config: dict, messages: list[dict], max_tokens: int = 4000) -> tuple[str, str]:
    body = json.dumps({
        'model': config['model'],
        'messages': messages,
        'temperature': 0.1,
        'max_tokens': max_tokens,
    }, ensure_ascii=False).encode('utf-8')
    request = urllib.request.Request(
        config['endpoint'], data=body, method='POST',
        headers={
            'Authorization': f'Bearer {config["apiKey"]}',
            'Content-Type': 'application/json; charset=utf-8',
            'Accept': 'application/json',
            'User-Agent': 'Linsy-Audit-Weekly-Analyzer/1.0',
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=config['timeout']) as response:
            response_data = json.loads(response.read().decode('utf-8', errors='replace'))
    except urllib.error.HTTPError as exc:
        detail = ''
        try:
            error_data = json.loads(exc.read().decode('utf-8', errors='replace'))
            detail = str(error_data.get('error', {}).get('message') or error_data.get('message') or '')
        except Exception:
            pass
        suffix = f'：{detail[:180]}' if detail else ''
        raise WeeklyAIError(f'模型服务返回 HTTP {exc.code}{suffix}') from exc
    except urllib.error.URLError as exc:
        reason = exc.reason
        if isinstance(reason, (socket.timeout, TimeoutError)):
            raise WeeklyAIError('模型服务连接超时，请检查地址、网络或超时设置') from exc
        if isinstance(reason, ssl.SSLError):
            raise WeeklyAIError('模型服务 SSL 证书校验失败') from exc
        raise WeeklyAIError('无法连接模型服务，请检查 API 地址和网络') from exc
    except (socket.timeout, TimeoutError) as exc:
        raise WeeklyAIError('模型分析超时，请稍后重试或增大超时时间') from exc
    except json.JSONDecodeError as exc:
        raise WeeklyAIError('模型服务返回了无法解析的响应') from exc

    choices = response_data.get('choices') or []
    if not choices:
        raise WeeklyAIError('模型服务没有返回分析内容')
    message = choices[0].get('message') or {}
    content = message.get('content')
    if isinstance(content, list):
        content = ''.join(str(item.get('text') or '') for item in content if isinstance(item, dict))
    if not isinstance(content, str) or not content.strip():
        raise WeeklyAIError('模型服务返回的分析内容为空')
    return content.strip(), str(response_data.get('model') or config['model'])


def _balanced_json_object(text: str) -> str:
    """从带解释或思考过程的回复中找出首个完整 JSON 对象。"""
    start = text.find('{')
    while start >= 0:
        depth, in_string, escaped = 0, False, False
        for index in range(start, len(text)):
            char = text[index]
            if in_string:
                if escaped:
                    escaped = False
                elif char == '\\':
                    escaped = True
                elif char == '"':
                    in_string = False
                continue
            if char == '"':
                in_string = True
            elif char == '{':
                depth += 1
            elif char == '}':
                depth -= 1
                if depth == 0:
                    return text[start:index + 1]
        start = text.find('{', start + 1)
    return ''


def _escape_string_newlines(text: str) -> str:
    """修复模型在 JSON 字符串内部输出的裸换行和制表符。"""
    result: list[str] = []
    in_string, escaped = False, False
    for char in text:
        if in_string:
            if escaped:
                result.append(char)
                escaped = False
                continue
            if char == '\\':
                result.append(char)
                escaped = True
            elif char == '"':
                result.append(char)
                in_string = False
            elif char == '\n':
                result.append('\\n')
            elif char == '\r':
                continue
            elif char == '\t':
                result.append('\\t')
            else:
                result.append(char)
        else:
            result.append(char)
            if char == '"':
                in_string = True
    return ''.join(result)


def _json_candidates(content: str) -> list[str]:
    cleaned = content.strip().lstrip('\ufeff')
    # 部分推理模型会在最终答案前附带 <think>...</think>。
    cleaned = re.sub(r'<think\b[^>]*>.*?</think>', '', cleaned, flags=re.I | re.S).strip()
    candidates = [cleaned]
    candidates.extend(match.strip() for match in re.findall(r'```(?:json)?\s*(.*?)```', cleaned, flags=re.I | re.S))
    balanced = _balanced_json_object(cleaned)
    if balanced:
        candidates.append(balanced)
    result: list[str] = []
    for candidate in candidates:
        candidate = re.sub(r'^\s*```(?:json)?\s*|\s*```\s*$', '', candidate, flags=re.I)
        if candidate and candidate not in result:
            result.append(candidate)
    return result


def _extract_json(content: str) -> dict:
    candidates = _json_candidates(content)
    if not any('{' in candidate for candidate in candidates):
        raise WeeklyAIError('模型没有按要求返回结构化分析结果')
    last_error: Exception | None = None
    for candidate in candidates:
        repaired_variants = [candidate]
        repaired = re.sub(r',\s*([}\]])', r'\1', candidate)
        repaired = _escape_string_newlines(repaired)
        repaired = repaired.replace('“', '"').replace('”', '"')
        if repaired != candidate:
            repaired_variants.append(repaired)
        for variant in repaired_variants:
            try:
                value = json.loads(variant)
                if isinstance(value, dict):
                    return value
            except json.JSONDecodeError as exc:
                last_error = exc
            # 兼容模型偶尔返回的 Python 字典格式（单引号、True/False/None）。
            try:
                value = ast.literal_eval(variant)
                if isinstance(value, dict):
                    return value
            except (ValueError, SyntaxError) as exc:
                last_error = exc
    raise WeeklyAIError('模型返回内容接近 JSON，但存在格式错误，自动修复未成功') from last_error


def _strings(value, limit: int, length: int = 500) -> list[str]:
    if not isinstance(value, list):
        return []
    result, seen = [], set()
    for item in value:
        if isinstance(item, dict):
            # 兼容模型把事项返回为 {owner, action, deadline, status} 等结构。
            action = next((str(item.get(key) or '').strip() for key in
                           ('action', 'item', 'content', 'description', 'task', 'title', 'name')
                           if item.get(key)), '')
            owner = str(item.get('owner') or item.get('department') or item.get('responsible') or '').strip()
            deadline = str(item.get('deadline') or item.get('date') or item.get('time') or '').strip()
            status = str(item.get('status') or item.get('progress') or '').strip()
            parts = [part for part in (owner, action, deadline, status) if part]
            text = '｜'.join(parts) if parts else json.dumps(item, ensure_ascii=False)
        else:
            text = str(item or '')
        text = re.sub(r'\s+', ' ', text).strip(' -•\t\r\n')[:length]
        if text and text.casefold() not in seen:
            result.append(text)
            seen.add(text.casefold())
        if len(result) >= limit:
            break
    return result


def _normalise_analysis(value: dict, model: str) -> dict:
    risk_rows = []
    for item in value.get('risks') or []:
        if not isinstance(item, dict):
            continue
        title = re.sub(r'\s+', ' ', str(item.get('title') or '')).strip()[:80]
        description = re.sub(r'\s+', ' ', str(item.get('description') or title)).strip()[:500]
        if not title and description:
            title = description[:50]
        if not title:
            continue
        level = str(item.get('level') or 'medium').lower()
        if level not in {'high', 'medium', 'low'}:
            level = 'medium'
        risk_rows.append({
            'title': title,
            'description': description,
            'owner': re.sub(r'\s+', ' ', str(item.get('owner') or '')).strip()[:80],
            'level': level,
        })
        if len(risk_rows) >= 8:
            break
    summary = re.sub(r'\s+', ' ', str(value.get('summary') or '')).strip()[:500]
    result = {
        'summary': summary or '模型未生成管理摘要',
        'metrics': _strings(value.get('metrics'), 10, 300),
        'completed': _strings(value.get('completed'), 12),
        'nextPlan': _strings(value.get('nextPlan'), 10),
        'risks': risk_rows,
        'coordination': _strings(value.get('coordination'), 8),
        'riskCount': len(risk_rows),
        'riskLevel': 'high' if any(row['level'] == 'high' for row in risk_rows) else ('medium' if risk_rows else 'low'),
        'analysisSource': 'ai',
        'analysisModel': model,
    }
    return result


def test_ai_connection(payload: dict) -> dict:
    config = validate_ai_config(payload)
    content, model = _request_completion(config, [
        {'role': 'system', 'content': '只回复“连接成功”，不要输出其他内容。'},
        {'role': 'user', 'content': '请确认模型服务可以正常响应。'},
    ], max_tokens=20)
    return {'model': model, 'reply': re.sub(r'\s+', ' ', content)[:80], 'endpoint': config['baseUrl']}


def analyse_weekly_report(payload: dict) -> dict:
    config = validate_ai_config(payload)
    report = payload.get('report') if isinstance(payload.get('report'), dict) else {}
    body = str(report.get('body') or '').strip()
    if not body:
        raise WeeklyAIError('当前邮件没有可供模型分析的正文')
    email_context = {
        'subject': str(report.get('subject') or ''),
        'sender': str(report.get('sender') or ''),
        'department': str(report.get('department') or ''),
        'receivedAt': str(report.get('receivedAt') or ''),
        'body': body[:50000],
    }
    content, model = _request_completion(config, [
        {'role': 'system', 'content': SYSTEM_PROMPT},
        {'role': 'user', 'content': '请分析以下周报邮件并严格按指定 JSON 返回：\n' + json.dumps(email_context, ensure_ascii=False)},
    ])
    try:
        structured = _extract_json(content)
    except WeeklyAIError as first_error:
        # 不把邮件再次提交，只让同一模型把它刚才的输出整理成合法 JSON。
        repair_prompt = """把下面内容整理为合法 JSON。只修复格式，不增加、删减或改写业务事实。
必须保留字段 summary、metrics、completed、nextPlan、risks、coordination；数组没有内容时使用 []。
只输出 JSON 对象，不要 Markdown 和说明：
""" + content[:30000]
        try:
            repaired_content, repaired_model = _request_completion(config, [
                {'role': 'system', 'content': '你是 JSON 格式修复器，只输出一个严格合法的 JSON 对象。'},
                {'role': 'user', 'content': repair_prompt},
            ])
            structured = _extract_json(repaired_content)
            model = repaired_model or model
        except WeeklyAIError as repair_error:
            raise WeeklyAIError(
                f'模型已返回分析内容，但两次均未生成有效 JSON。请尝试关闭模型的深度思考模式，或改用指令遵循能力更强的模型。最后错误：{repair_error}'
            ) from first_error
    return _normalise_analysis(structured, model)
