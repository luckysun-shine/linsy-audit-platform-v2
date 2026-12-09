"""PaddleOCR 本地识别（免费，兼容 2.x / 3.x）"""
import os
import tempfile

from utils.invoice_field_parser import extract_fields_from_text
from utils.pdf_to_image import load_image_for_ocr

_ocr_engine = None
_ocr_unavailable_reason = None


def _create_paddle_engine():
    from paddleocr import PaddleOCR

    os.environ.setdefault('PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK', 'True')

    errors = []
    for kwargs in (
        {'lang': 'ch'},
        {'use_angle_cls': True, 'lang': 'ch'},
    ):
        try:
            return PaddleOCR(**kwargs)
        except (TypeError, ValueError) as e:
            errors.append(str(e))
    raise RuntimeError('; '.join(errors) or 'PaddleOCR 初始化失败')


def _get_paddle_ocr():
    global _ocr_engine, _ocr_unavailable_reason
    if _ocr_engine is not None:
        return _ocr_engine
    if _ocr_unavailable_reason:
        raise RuntimeError(_ocr_unavailable_reason)
    try:
        _ocr_engine = _create_paddle_engine()
        return _ocr_engine
    except Exception as e:
        _ocr_unavailable_reason = f'PaddleOCR 不可用: {e}'
        raise RuntimeError(_ocr_unavailable_reason) from e


def _parse_paddle_result(result):
    lines = []

    def _append_text(val):
        if val and str(val).strip():
            lines.append(str(val).strip())

    if result is None:
        return ''

    # PaddleOCR 2.x: [[[box], (text, score)], ...]
    if isinstance(result, list):
        for block in result:
            if isinstance(block, list):
                for line in block:
                    if isinstance(line, (list, tuple)) and len(line) >= 2:
                        item = line[1]
                        if isinstance(item, (list, tuple)) and item:
                            _append_text(item[0])
                        else:
                            _append_text(item)
            elif isinstance(block, dict):
                _append_text(block.get('rec_text') or block.get('text'))

    # PaddleOCR 3.x predict 可能返回 dict / list[dict]
    if isinstance(result, dict):
        for key in ('rec_text', 'text', 'ocr_text'):
            if key in result:
                _append_text(result[key])
        for item in result.get('ocr_result') or result.get('result') or []:
            if isinstance(item, dict):
                _append_text(item.get('rec_text') or item.get('text'))
            elif isinstance(item, (list, tuple)) and len(item) >= 2:
                _append_text(item[1][0] if isinstance(item[1], (list, tuple)) else item[1])

    return '\n'.join(lines)


def _run_paddle_on_path(ocr, img_path):
    if hasattr(ocr, 'predict'):
        try:
            return ocr.predict(img_path)
        except TypeError:
            pass

    if hasattr(ocr, 'ocr'):
        try:
            return ocr.ocr(img_path, cls=True)
        except TypeError:
            return ocr.ocr(img_path)
    raise RuntimeError('PaddleOCR 无可用识别方法')


def _ocr_image_to_text(file_path):
    ocr = _get_paddle_ocr()
    img = load_image_for_ocr(file_path)
    with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
        tmp_path = tmp.name
        img.save(tmp_path, format='PNG')
    try:
        raw = _run_paddle_on_path(ocr, tmp_path)
        return _parse_paddle_result(raw)
    finally:
        try:
            os.remove(tmp_path)
        except OSError:
            pass


def paddle_ocr_extract_fields(file_path):
    text = _ocr_image_to_text(file_path)
    if not text.strip():
        return {}, text
    fields = extract_fields_from_text(text)
    if fields:
        fields['ocr_source'] = 'paddleocr'
    return fields, text
