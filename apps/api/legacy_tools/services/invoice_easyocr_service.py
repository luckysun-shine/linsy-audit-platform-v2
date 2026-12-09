"""EasyOCR 兜底（PaddleOCR 不可用时）"""
import os
import tempfile

from utils.invoice_field_parser import extract_fields_from_text, merge_fields
from utils.invoice_image_preprocess import iter_ocr_image_variants_from_file

_reader = None
_unavailable = None


def _get_reader():
    global _reader, _unavailable
    if _reader is not None:
        return _reader
    if _unavailable:
        raise RuntimeError(_unavailable)
    try:
        import easyocr
        _reader = easyocr.Reader(['ch_sim', 'en'], gpu=False, verbose=False)
        return _reader
    except Exception as e:
        _unavailable = f'EasyOCR 不可用: {e}'
        raise RuntimeError(_unavailable) from e


def _read_variant(reader, pil_img):
    with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
        path = tmp.name
        pil_img.save(path, format='PNG')
    try:
        lines = reader.readtext(path, detail=0, paragraph=True)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
    return '\n'.join(lines or [])


def easyocr_extract_fields(file_path):
    reader = _get_reader()
    merged = {}
    texts = []

    for variant in iter_ocr_image_variants_from_file(file_path):
        text = _read_variant(reader, variant)
        if text.strip():
            texts.append(text)
        fields = extract_fields_from_text(text)
        if fields:
            fields['ocr_source'] = 'easyocr'
            merged = merge_fields(merged, fields)

    combined = '\n'.join(texts)
    if merged:
        return merged, combined
    return {}, combined
