"""从文本 / 二维码 payload 中提取发票字段"""
import re


def normalize_date(raw):
    if not raw:
        return ''
    s = str(raw).strip()
    if re.match(r'^\d{8}$', s):
        return f'{s[0:4]}-{s[4:6]}-{s[6:8]}'
    s = s.replace('年', '-').replace('月', '-').replace('日', '')
    s = re.sub(r'[^\d\-]', '', s)
    m = re.match(r'(\d{4})-?(\d{1,2})-?(\d{1,2})', s)
    if m:
        y, mo, d = m.groups()
        return f'{y}-{int(mo):02d}-{int(d):02d}'
    return s[:10] if len(s) >= 8 else s


def normalize_amount(raw):
    if raw is None or raw == '':
        return ''
    s = str(raw).replace(',', '').replace('，', '').strip()
    s = re.sub(r'[^\d.\-]', '', s)
    return s


def is_plausible_amount(value):
    try:
        v = float(value)
        return 0 < v < 1_000_000_000
    except (TypeError, ValueError):
        return False


def is_likely_invoice_number(value):
    s = str(value or '').strip()
    if not s.isdigit():
        return False
    return len(s) in (8, 20)


# 二维码第 5 段金额含义（国税总局票面 QR 规范）
# 专票类 → 不含税金额；普票类 → 价税合计
QR_EXTAX_AMOUNT_TYPES = {'01', '02', '08', '20', '31'}
QR_TOTAL_AMOUNT_TYPES = {'04', '10', '11', '14', '32'}
SPECIAL_INVOICE_TYPES = QR_EXTAX_AMOUNT_TYPES | QR_TOTAL_AMOUNT_TYPES


def _first_group(patterns, text, flags=re.MULTILINE | re.IGNORECASE):
    for pat in patterns:
        m = re.search(pat, text, flags)
        if m:
            if m.lastindex and m.lastindex >= 3:
                return normalize_date(f'{m.group(1)}-{m.group(2)}-{m.group(3)}')
            return (m.group(1) or '').strip()
    return ''


def _extract_from_standalone_lines(text):
    """全电/电子发票 PDF 常见：号码、日期单独成行，金额带 CNY 前缀"""
    fields = {}
    lines = [ln.strip() for ln in text.splitlines() if ln and ln.strip()]

    for line in lines:
        if re.fullmatch(r'\d{20}', line):
            fields.setdefault('number', line)
        elif re.fullmatch(r'\d{8}', line) and 'number' not in fields:
            fields['number'] = line
        elif re.fullmatch(r'\d{10,12}', line) and 'code' not in fields:
            fields['code'] = line

        dm = re.fullmatch(r'(\d{4})年(\d{1,2})月(\d{1,2})日', line)
        if dm:
            fields.setdefault(
                'date',
                normalize_date(f'{dm.group(1)}-{dm.group(2)}-{dm.group(3)}'),
            )

    # 文件名/预览标题：dzfp_256520000000260295
    dzfp_m = re.search(r'dzfp[_\s-]*(\d{20})', text, re.IGNORECASE)
    if dzfp_m and 'number' not in fields:
        fields['number'] = dzfp_m.group(1)

    # OCR 噪声文本中散落 20 位全电票号码
    if 'number' not in fields:
        for m in re.finditer(r'(?<!\d)(\d{20})(?!\d)', text):
            candidate = m.group(1)
            if candidate.startswith(('24', '25', '26', '20', '21', '22', '23')):
                fields['number'] = candidate
                break

    cny_amounts = []
    for m in re.finditer(r'CNY\s*([\d,，]+\.\d{2})', text, re.IGNORECASE):
        amt = normalize_amount(m.group(1))
        if is_plausible_amount(amt):
            cny_amounts.append(amt)

    if cny_amounts:
        fields['totalfee'] = cny_amounts[-1]
        if len(cny_amounts) >= 2:
            fields['extaxtotalfee'] = cny_amounts[0]

    # 小写金额 ¥11200.00
    if 'totalfee' not in fields:
        lower_amounts = []
        for m in re.finditer(r'[（(]?小写[）)]?\s*[¥￥]?\s*([\d,，]+\.\d{2})', text):
            amt = normalize_amount(m.group(1))
            if is_plausible_amount(amt):
                lower_amounts.append(amt)
        if lower_amounts:
            fields['totalfee'] = lower_amounts[-1]

    return fields


def extract_fields_from_text(text):
    """从 OCR / PDF 全文中抽取发票要素"""
    if not text or not str(text).strip():
        return {}

    t = str(text)
    fields = dict(_extract_from_standalone_lines(t))

    date = _first_group([
        r'开票日期[：:\s]*(\d{4})\s*[年\-/.]\s*(\d{1,2})\s*[月\-/.]\s*(\d{1,2})',
        r'开票日期[：:\s]*(\d{4})(\d{2})(\d{2})',
        r'(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日',
    ], t)
    if date:
        fields['date'] = date

    code = _first_group([
        r'发票代码[：:\s]*(\d{10,12})',
        r'(?:代码|Invoice Code)[：:\s]*(\d{10,12})',
    ], t)
    if code:
        fields['code'] = code

    number = _first_group([
        r'发票号码[：:\s]*(\d{8,20})',
        r'(?:号码|Invoice Number)[：:\s]*(\d{8,20})',
        r'全电发票号码[：:\s]*(\d{20})',
        r'数电票号码[：:\s]*(\d{20})',
    ], t)
    if number and not is_likely_invoice_number(fields.get('number')):
        fields['number'] = number

    checkcode = _first_group([
        r'校验码[：:\s]*([0-9]{6,30})',
        r'校\s*验\s*码[：:\s]*([0-9]{6,30})',
    ], t)
    if checkcode:
        fields['checkcode'] = checkcode[-6:] if len(checkcode) > 6 else checkcode

    if 'totalfee' not in fields:
        total_m = re.search(
            r'价税合计[^0-9¥￥CNY\n]{0,20}[¥￥]?\s*([\d,，]+\.\d{2})',
            t,
        )
        if total_m:
            amt = normalize_amount(total_m.group(1))
            if is_plausible_amount(amt):
                fields['totalfee'] = amt

    if 'totalfee' not in fields:
        for m in re.finditer(r'[¥￥]\s*([\d,，]+\.\d{2})', t):
            amt = normalize_amount(m.group(1))
            if is_plausible_amount(amt) and float(amt) >= 1:
                fields['totalfee'] = amt
                break

    if 'extaxtotalfee' not in fields:
        extax_m = re.search(
            r'(?:合\s*计|金额合计|不含税)[^0-9¥￥CNY\n]{0,20}[¥￥]?\s*([\d,，]+\.\d{2})',
            t,
        )
        if extax_m:
            amt = normalize_amount(extax_m.group(1))
            if is_plausible_amount(amt):
                fields['extaxtotalfee'] = amt

    seller_m = re.search(r'(?:销售方|销方)(?:名称)?[：:\s]*([^\n\r]{2,80})', t)
    if seller_m:
        fields['seller'] = seller_m.group(1).strip()[:80]

    buyer_m = re.search(r'(?:购买方|购方)(?:名称)?[：:\s]*([^\n\r]{2,80})', t)
    if buyer_m:
        fields['buyer'] = buyer_m.group(1).strip()[:80]

    tax_no_m = re.search(r'(?:销售方)?(?:纳税人识别号|统一社会信用代码)[：:\s]*([A-Z0-9]{15,20})', t)
    if tax_no_m:
        fields['sellercreditno'] = tax_no_m.group(1)

    # 清理：金额字段误识别为长整数（发票号码）
    for key in ('totalfee', 'extaxtotalfee'):
        val = fields.get(key, '')
        if val and (not is_plausible_amount(val) or (val.isdigit() and len(val) > 12)):
            fields.pop(key, None)

    return {k: v for k, v in fields.items() if v}


def parse_qr_payload(payload):
    """解析增值税发票二维码（逗号分隔）"""
    if not payload or ',' not in payload:
        return {}

    parts = [p.strip() for p in payload.strip().split(',')]
    if len(parts) < 6:
        return {}

    inv_type = parts[1] if len(parts) > 1 else ''
    code = parts[2] if len(parts) > 2 else ''
    number = parts[3] if len(parts) > 3 else ''
    amount = normalize_amount(parts[4] if len(parts) > 4 else '')
    date = normalize_date(parts[5] if len(parts) > 5 else '')
    checkcode = parts[6] if len(parts) > 6 else ''

    if len(code) == 20 and not number:
        number, code = code, ''

    fields = {
        'number': number,
        'code': code,
        'date': date,
        'checkcode': checkcode[-6:] if len(checkcode) > 6 else checkcode,
        'type': inv_type,
        'ocr_source': 'qr',
    }
    if inv_type in QR_EXTAX_AMOUNT_TYPES:
        fields['extaxtotalfee'] = amount
    else:
        fields['totalfee'] = amount

    return {k: v for k, v in fields.items() if v}


def merge_fields(*dicts):
    """合并多源识别结果，后者覆盖前者（ocr_source 单独处理）"""
    out = {}
    source = ''
    for d in dicts:
        if not d:
            continue
        if d.get('ocr_source'):
            source = d['ocr_source']
        for k, v in d.items():
            if k == 'ocr_source':
                continue
            if v:
                out[k] = v
    if source:
        out['ocr_source'] = source
    return out


def finalize_ocr_fields(fields, source='paddleocr'):
    """标准化输出结构"""
    number = str(fields.get('number') or '').strip()
    code = str(fields.get('code') or '').strip()
    totalfee = normalize_amount(fields.get('totalfee'))
    extax = normalize_amount(fields.get('extaxtotalfee'))

    if totalfee and not is_plausible_amount(totalfee):
        totalfee = ''
    if extax and not is_plausible_amount(extax):
        extax = ''

    return {
        'code': code,
        'number': number,
        'date': normalize_date(fields.get('date')),
        'totalfee': totalfee,
        'extaxtotalfee': extax,
        'checkcode': str(fields.get('checkcode') or '').strip(),
        'sellercreditno': str(fields.get('sellercreditno') or '').strip(),
        'seller': str(fields.get('seller') or '').strip(),
        'buyer': str(fields.get('buyer') or '').strip(),
        'type': str(fields.get('type') or '').strip(),
        'title': str(fields.get('title') or '').strip(),
        'remark': str(fields.get('remark') or '').strip(),
        'ocr_source': fields.get('ocr_source') or source,
    }


def is_verify_ready(ocr):
    if not ocr.get('number') or not ocr.get('date'):
        return False
    return bool(ocr.get('totalfee') or ocr.get('extaxtotalfee'))
