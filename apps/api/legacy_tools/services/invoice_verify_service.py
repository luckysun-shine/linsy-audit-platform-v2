"""发票查验参数组装、结果解析与风险判定"""
import json
import re
from datetime import datetime

from config.invoice_verify_config import STATE_LABELS, RISK_TAG_LABELS, INVOICE_TYPE_LABELS
from utils.invoice_field_parser import QR_EXTAX_AMOUNT_TYPES


def build_verify_params(ocr):
    """根据 OCR 结果组装查验 API 参数"""
    number = ocr.get('number', '')
    date = ocr.get('date', '')
    if not number or not date:
        return None, '缺少发票号码或开票日期'

    params = {'number': number, 'date': date}
    code = ocr.get('code', '')
    if code:
        params['code'] = code

    inv_type = ocr.get('type', '')
    extax = ocr.get('extaxtotalfee', '')
    total = ocr.get('totalfee', '')
    if inv_type in QR_EXTAX_AMOUNT_TYPES and extax:
        params['extaxtotalfee'] = extax
    elif total:
        params['totalfee'] = total
    elif extax:
        params['extaxtotalfee'] = extax
    else:
        return None, '缺少价税合计或不含税金额'

    checkcode = ocr.get('checkcode', '')
    if checkcode:
        params['checkcode'] = checkcode[-6:] if len(checkcode) > 6 else checkcode

    sellercreditno = ocr.get('sellercreditno', '')
    if sellercreditno:
        params['sellercreditno'] = sellercreditno

    return params, None


def _parse_date(value):
    if not value:
        return None
    s = str(value).strip()[:10]
    for fmt in ('%Y-%m-%d', '%Y/%m/%d', '%Y%m%d'):
        try:
            return datetime.strptime(s.replace('/', '-'), fmt.replace('/', '-')).date()
        except ValueError:
            continue
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})', s)
    if m:
        try:
            return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3))).date()
        except ValueError:
            pass
    return None


def _normalize_red_date(value):
    """红冲日期：支持 YYYYMMDD、YYYY-MM-DD、带时间的字符串"""
    if not value:
        return ''
    s = str(value).strip()
    if re.fullmatch(r'\d{8}', s):
        return f'{s[:4]}-{s[4:6]}-{s[6:8]}'
    if ' ' in s:
        s = s.split(' ')[0]
    s = s.replace('/', '-')
    m = re.match(r'(\d{4})-(\d{1,2})-(\d{1,2})', s)
    if m:
        return f'{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}'
    return s[:10]


def parse_creditnoteinfo(raw):
    """解析红字信息，返回 (明细列表, 红冲日期字符串)"""
    if not raw:
        return [], ''
    data = raw
    if isinstance(raw, str):
        raw = raw.strip()
        if not raw:
            return [], ''
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            # 极速 API 偶发在 JSON 数组后拼接 ",代码,号码"，截取数组部分再解析
            m = re.search(r'\[\s*\{.*?\}\s*\]', raw, re.DOTALL)
            if not m:
                return [], ''
            try:
                data = json.loads(m.group(0))
            except json.JSONDecodeError:
                return [], ''

    items = data if isinstance(data, list) else [data]
    red_date = ''
    for item in items:
        if not isinstance(item, dict):
            continue
        for key in ('HZ_KPRQ', 'HZ_YWSJ', 'hz_kprq', 'hz_ywsj', 'KPRQ', 'kprq'):
            if item.get(key):
                red_date = _normalize_red_date(item[key])
                break
        if red_date:
            break
    return items, red_date


def format_invoice_type(ocr=None, verify=None):
    """票种显示：优先 API title，其次 type 代码映射"""
    ocr = ocr or {}
    verify = verify or {}
    title = str(verify.get('title') or ocr.get('title') or '').strip()
    if title and not title.isdigit():
        return title.replace(',', '，')
    type_code = str(verify.get('type') or ocr.get('type') or '').strip()
    if type_code in INVOICE_TYPE_LABELS:
        return INVOICE_TYPE_LABELS[type_code]
    return type_code or '—'


def format_post_issue_red_flush(state, tags, red_flush_date=''):
    """开票后红冲：需红冲日期且晚于开票日；无日期时标待确认"""
    if 'post_issue_red_flush' in (tags or []):
        return '是'
    if state in (3, 7, 8):
        return '待确认' if not red_flush_date else '否'
    return '—'


def parse_verify_result(ocr, api_result):
    """解析查验 API 返回"""
    state_raw = api_result.get('state')
    try:
        state = int(state_raw)
    except (TypeError, ValueError):
        state = None

    credit_items, red_flush_date = parse_creditnoteinfo(api_result.get('creditnoteinfo'))
    verify_totalfee = str(api_result.get('totalfee') or '')
    ocr_total = ocr.get('totalfee') or ''

    tags = []
    if state is not None:
        if state == 1:
            tags.append('verify_ok')
        elif state == 2:
            tags.append('void_invoice')
        elif state == 3:
            tags.append('red_flush')
        elif state == 7:
            tags.append('partial_red_flush')
        elif state == 8:
            tags.append('full_red_flush')

    try:
        if ocr_total and verify_totalfee:
            if abs(float(ocr_total) - float(verify_totalfee)) > 0.01:
                tags.append('amount_mismatch')
    except (TypeError, ValueError):
        pass

    invoice_date = _parse_date(ocr.get('date'))
    red_date = _parse_date(red_flush_date)
    if state in (3, 7, 8) and invoice_date and red_date and red_date > invoice_date:
        tags.append('post_issue_red_flush')

    if state in (2, 3, 7, 8):
        risk_level = 'high'
    elif 'amount_mismatch' in tags:
        risk_level = 'medium'
    elif state == 1:
        risk_level = 'low'
    else:
        risk_level = 'medium'

    return {
        'success': True,
        'state': state,
        'state_label': STATE_LABELS.get(state, str(state_raw)),
        'totalfee': verify_totalfee,
        'extaxtotalfee': str(api_result.get('extaxtotalfee') or ''),
        'seller': str(api_result.get('seller') or ''),
        'buyer': str(api_result.get('buyer') or ''),
        'verifynum': str(api_result.get('verifynum') or ''),
        'creditnoteinfo': credit_items,
        'red_flush_date': red_flush_date,
        'type': str(api_result.get('type') or ''),
        'title': str(api_result.get('title') or ''),
        'risk_tags': tags,
        'risk_level': risk_level,
    }


def format_risk_tags(tags):
    return '、'.join(RISK_TAG_LABELS.get(t, t) for t in (tags or []))
