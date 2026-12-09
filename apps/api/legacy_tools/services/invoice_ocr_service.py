"""发票 OCR 编排：PDF 文本 → 二维码 → PaddleOCR（均免费，结果合并）"""
import os
import threading

from config.invoice_verify_config import OCR_USE_PADDLE, OCR_USE_PDF_TEXT, OCR_USE_QR
from services.invoice_pdf_text_service import extract_pdf_text_fields
from services.invoice_qr_service import decode_qr_from_file
from services.invoice_paddle_ocr_service import paddle_ocr_extract_fields
from utils.invoice_field_parser import (
    finalize_ocr_fields,
    merge_fields,
    is_verify_ready,
)


_heavy_ocr_lock = threading.Lock()


def _jisuapi_ocr_fallback(file_path):
    from services.jisuapi_client import recognize_invoice
    from utils.pdf_to_image import image_to_ocr_base64
    from utils.invoice_field_parser import normalize_date, normalize_amount

    pic_b64 = image_to_ocr_base64(file_path)
    raw = recognize_invoice(pic_b64, typeid='auto')
    number = str(raw.get('number') or raw.get('fullinvoiceno') or '').strip()
    return finalize_ocr_fields({
        'code': raw.get('code'),
        'number': number,
        'date': normalize_date(raw.get('date')),
        'totalfee': normalize_amount(raw.get('totalfee')),
        'extaxtotalfee': normalize_amount(raw.get('extaxtotalfee')),
        'checkcode': raw.get('checkcode'),
        'sellercreditno': raw.get('sellercreditno') or raw.get('sellertaxno'),
        'seller': raw.get('seller') or raw.get('sellername'),
        'buyer': raw.get('buyer'),
        'type': raw.get('type'),
        'title': raw.get('title'),
        'remark': raw.get('remark'),
        'ocr_source': 'jisuapi',
    }), raw


def ocr_invoice_file(file_path):
    """对单个文件执行 OCR，多源合并后返回"""
    engine = os.environ.get('INVOICE_OCR_ENGINE', 'free').strip().lower()
    if engine == 'jisuapi':
        try:
            ocr, raw = _jisuapi_ocr_fallback(file_path)
            ocr['success'] = is_verify_ready(ocr)
            ocr['error'] = None if ocr['success'] else '未能识别发票号码、开票日期或金额'
            return ocr, {'engine': 'jisuapi', 'raw': raw}
        except Exception as e:
            return {'success': False, 'error': str(e), 'ocr_source': 'jisuapi'}, None

    merged = {}
    debug = {'steps': []}

    # 始终跑完全部识别源再合并（提高完整率）
    if OCR_USE_PDF_TEXT and file_path.lower().endswith('.pdf'):
        pdf_fields = extract_pdf_text_fields(file_path)
        debug['steps'].append({'pdf_text': pdf_fields})
        merged = merge_fields(merged, pdf_fields)

    if OCR_USE_QR:
        qr_fields = decode_qr_from_file(file_path)
        debug['steps'].append({'qr': qr_fields})
        merged = merge_fields(merged, qr_fields)
        # 二维码已含查验三要素时直接返回（与手动扫码一致，且避免 Paddle/EasyOCR 拖慢）
        if is_verify_ready(finalize_ocr_fields(merged)):
            ocr = finalize_ocr_fields(merged)
            ocr['success'] = True
            ocr['error'] = None
            return ocr, debug

    if OCR_USE_PADDLE:
        try:
            with _heavy_ocr_lock:
                paddle_fields, raw_text = paddle_ocr_extract_fields(file_path)
            debug['steps'].append({
                'paddle': {
                    'fields': paddle_fields,
                    'text_preview': (raw_text or '')[:800],
                },
            })
            merged = merge_fields(merged, paddle_fields)
        except Exception as e:
            debug['paddle_error'] = str(e)
            try:
                with _heavy_ocr_lock:
                    from services.invoice_easyocr_service import easyocr_extract_fields
                    easy_fields, easy_text = easyocr_extract_fields(file_path)
                debug['steps'].append({
                    'easyocr': {
                        'fields': easy_fields,
                        'text_preview': (easy_text or '')[:800],
                    },
                })
                merged = merge_fields(merged, easy_fields)
            except Exception as e2:
                debug['easyocr_error'] = str(e2)

    # Paddle 失败且仍缺字段时，再试 EasyOCR（即使 Paddle 未抛异常但无结果）
    if OCR_USE_PADDLE and not is_verify_ready(finalize_ocr_fields(merged)):
        if not any(
            step.get('easyocr', {}).get('fields')
            for step in debug.get('steps', [])
            if isinstance(step, dict)
        ):
            try:
                with _heavy_ocr_lock:
                    from services.invoice_easyocr_service import easyocr_extract_fields
                    easy_fields, easy_text = easyocr_extract_fields(file_path)
                debug['steps'].append({
                    'easyocr_fallback': {
                        'fields': easy_fields,
                        'text_preview': (easy_text or '')[:800],
                    },
                })
                merged = merge_fields(merged, easy_fields)
            except Exception as e:
                debug.setdefault('easyocr_error', str(e))

    ocr = finalize_ocr_fields(merged)
    ocr['success'] = is_verify_ready(ocr)
    if ocr['success']:
        ocr['error'] = None
    else:
        missing = []
        if not ocr.get('number'):
            missing.append('发票号码')
        if not ocr.get('date'):
            missing.append('开票日期')
        if not (ocr.get('totalfee') or ocr.get('extaxtotalfee')):
            missing.append('金额')
        ocr['error'] = f'未能识别: {"、".join(missing) or "关键字段"}'
    return ocr, debug
