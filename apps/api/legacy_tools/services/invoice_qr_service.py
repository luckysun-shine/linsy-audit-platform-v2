"""发票二维码识别（快速路径 + 深度扫描）"""
import numpy as np

from utils.invoice_field_parser import parse_qr_payload
from utils.invoice_image_preprocess import iter_ocr_image_variants
from utils.pdf_to_image import load_image_for_ocr

_cv2 = None
_pyzbar_ok = None


def _get_cv2():
    global _cv2
    if _cv2 is None:
        import cv2
        _cv2 = cv2
    return _cv2


def _pyzbar_available():
    global _pyzbar_ok
    if _pyzbar_ok is not None:
        return _pyzbar_ok
    try:
        from pyzbar.pyzbar import decode  # noqa: F401
        _pyzbar_ok = True
    except Exception:
        _pyzbar_ok = False
    return _pyzbar_ok


def _decode_with_pyzbar(arr):
    if not _pyzbar_available():
        return ''
    try:
        from pyzbar.pyzbar import decode as zbar_decode
        for obj in zbar_decode(arr):
            text = obj.data.decode('utf-8', errors='ignore').strip()
            if text:
                return text
    except Exception:
        pass
    return ''


def _decode_with_opencv(img_bgr):
    cv2 = _get_cv2()
    detector = cv2.QRCodeDetector()

    data, _, _ = detector.detectAndDecode(img_bgr)
    if data:
        return data.strip()

    try:
        retval, decoded_info, _, _ = detector.detectAndDecodeMulti(img_bgr)
        if retval and decoded_info:
            for item in decoded_info:
                if item and str(item).strip():
                    return str(item).strip()
    except Exception:
        pass
    return ''


def _decode_qr_from_array(img_bgr, *, deep=False):
    cv2 = _get_cv2()
    if len(img_bgr.shape) == 2:
        gray = img_bgr
        bgr = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    else:
        gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
        bgr = img_bgr

    for arr in (gray, bgr[:, :, ::-1]):
        text = _decode_with_pyzbar(arr)
        if text:
            return text

    text = _decode_with_opencv(bgr)
    if text:
        return text

    if not deep:
        return ''

    clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
    for src in (gray, clahe.apply(gray)):
        _, otsu = cv2.threshold(src, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        for variant in (otsu, 255 - otsu):
            text = _decode_with_pyzbar(variant) or _decode_with_opencv(
                cv2.cvtColor(variant, cv2.COLOR_GRAY2BGR),
            )
            if text:
                return text

        adaptive = cv2.adaptiveThreshold(
            src, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 8,
        )
        text = _decode_with_pyzbar(adaptive) or _decode_with_opencv(
            cv2.cvtColor(adaptive, cv2.COLOR_GRAY2BGR),
        )
        if text:
            return text

    return ''


def _iter_qr_candidates_fast(img_bgr):
    """快速：整图 + 左上典型区域"""
    yield img_bgr
    h, w = img_bgr.shape[:2]
    for wr, hr in ((0.35, 0.28), (0.45, 0.35)):
        cw, ch = int(w * wr), int(h * hr)
        if cw >= 100 and ch >= 100:
            yield img_bgr[0:ch, 0:cw]


def _iter_qr_candidates_deep(img_bgr):
    """深度：多尺度与增强（仅在快速路径失败时使用）"""
    cv2 = _get_cv2()
    h, w = img_bgr.shape[:2]

    for wr, hr in ((0.28, 0.22), (0.50, 0.40), (0.55, 0.45)):
        cw, ch = int(w * wr), int(h * hr)
        if cw >= 100 and ch >= 100:
            yield img_bgr[0:ch, 0:cw]

    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY) if len(img_bgr.shape) == 3 else img_bgr
    for scale in (1.5, 2.0, 2.5):
        scaled = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        yield cv2.cvtColor(scaled, cv2.COLOR_GRAY2BGR)

    clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
    yield cv2.cvtColor(clahe.apply(gray), cv2.COLOR_GRAY2BGR)


def _parse_qr_payload(payload):
    fields = parse_qr_payload(payload)
    if fields:
        return fields
    cleaned = payload.strip().replace('\n', ',')
    if cleaned != payload:
        return parse_qr_payload(cleaned)
    return {}


def _scan_pil_for_qr(pil_img, *, fast=True):
    arr = np.array(pil_img.convert('RGB'))
    bgr = arr[:, :, ::-1].copy()
    candidates = _iter_qr_candidates_fast(bgr) if fast else _iter_qr_candidates_deep(bgr)
    deep = not fast
    for candidate in candidates:
        payload = _decode_qr_from_array(candidate, deep=deep)
        if not payload:
            continue
        fields = _parse_qr_payload(payload)
        if fields:
            fields['qr_raw'] = payload[:200]
            return fields
    return {}


def decode_qr_from_file(file_path):
    """从发票文件解析二维码（先快速路径，失败再深度扫描）"""
    try:
        base = load_image_for_ocr(file_path)
        fields = _scan_pil_for_qr(base, fast=True)
        if fields:
            return fields

        first = True
        for variant in iter_ocr_image_variants(base):
            if first:
                first = False
                continue
            fields = _scan_pil_for_qr(variant, fast=False)
            if fields:
                return fields
        return {}
    except Exception:
        return {}
