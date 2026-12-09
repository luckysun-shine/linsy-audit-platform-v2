"""发票 OCR 图像预处理：多裁剪/缩放，适配手机预览截图等场景"""
from PIL import Image, ImageEnhance, ImageOps


def _upscale(img, factor=2.0):
    w, h = img.size
    return img.resize((int(w * factor), int(h * factor)), Image.Resampling.LANCZOS)


def _enhance(img):
    img = ImageOps.autocontrast(img, cutoff=1)
    return ImageEnhance.Contrast(img).enhance(1.3)


def iter_ocr_image_variants(img):
    """生成多种待识别图像（原图、裁剪、放大）"""
    if img.mode != 'RGB':
        img = img.convert('RGB')
    w, h = img.size

    yield img

    # 手机预览截图：发票在上半部，下方多为灰色空白
    if h > w * 1.15:
        for ratio in (0.58, 0.48, 0.68):
            ch = max(120, int(h * ratio))
            cropped = img.crop((0, 0, w, ch))
            yield cropped
            yield _upscale(cropped, 1.8)

    # 横版/常规：中心区域
    if w > 400 and h > 400:
        mx, my = int(w * 0.04), int(h * 0.04)
        yield img.crop((mx, my, w - mx, h - my))

    enhanced = _enhance(img)
    yield enhanced
    yield _upscale(enhanced, 2.0)

    if h > w * 1.15:
        top = img.crop((0, 0, w, int(h * 0.58)))
        yield _upscale(_enhance(top), 2.2)


def iter_ocr_image_variants_from_file(file_path):
    from utils.pdf_to_image import load_image_for_ocr

    base = load_image_for_ocr(file_path)
    yield from iter_ocr_image_variants(base)
