"""PDF 转图片及压缩（供 OCR 使用）"""
import io
import os

from PIL import Image

try:
    import fitz
except ImportError:
    fitz = None


def render_pdf_first_page(pdf_path, dpi=150):
    """PDF 首页渲染为 PIL Image"""
    if fitz is None:
        raise RuntimeError('请安装 PyMuPDF: pip install PyMuPDF')
    doc = fitz.open(pdf_path)
    try:
        page = doc[0]
        mat = fitz.Matrix(dpi / 72, dpi / 72)
        pix = page.get_pixmap(matrix=mat, alpha=False)
        img = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
        return img
    finally:
        doc.close()


def load_image_for_ocr(file_path):
    """加载发票文件为 PIL Image（PDF 取首页）"""
    ext = os.path.splitext(file_path)[1].lower()
    if ext == '.pdf':
        return render_pdf_first_page(file_path)
    return Image.open(file_path).convert('RGB')


def create_preview_image(file_path, output_path, max_width=400):
    """生成缩略图供 Excel 嵌入"""
    img = load_image_for_ocr(file_path)
    w, h = img.size
    if w > max_width:
        ratio = max_width / w
        img = img.resize((max_width, int(h * ratio)), Image.Resampling.LANCZOS)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    img.save(output_path, format='PNG', optimize=True)
    return output_path


def image_to_ocr_base64(file_path, max_bytes=500 * 1024, max_width=2000):
    """压缩图片为 base64 字符串（≤500KB）"""
    import base64

    img = load_image_for_ocr(file_path)
    w, h = img.size
    if w > max_width:
        ratio = max_width / w
        img = img.resize((max_width, int(h * ratio)), Image.Resampling.LANCZOS)

    for quality in (85, 75, 65, 55, 45):
        for scale in (1.0, 0.85, 0.7, 0.55):
            resized = img
            if scale < 1.0:
                resized = img.resize(
                    (max(1, int(img.width * scale)), max(1, int(img.height * scale))),
                    Image.Resampling.LANCZOS,
                )
            buf = io.BytesIO()
            resized.save(buf, format='JPEG', quality=quality, optimize=True)
            raw = buf.getvalue()
            if len(raw) <= max_bytes:
                return base64.b64encode(raw).decode('ascii')
    buf = io.BytesIO()
    img.resize((800, max(1, int(img.height * 800 / max(img.width, 1)))), Image.Resampling.LANCZOS).save(
        buf, format='JPEG', quality=40, optimize=True,
    )
    return base64.b64encode(buf.getvalue()).decode('ascii')
