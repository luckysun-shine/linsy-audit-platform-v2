"""PDF 文本层抽取（免费，适用于电子发票 PDF）"""
import os

try:
    import fitz
except ImportError:
    fitz = None

from utils.invoice_field_parser import extract_fields_from_text


def extract_pdf_text_fields(file_path):
    """从 PDF 文本层提取发票字段，失败返回 {}"""
    if fitz is None or os.path.splitext(file_path)[1].lower() != '.pdf':
        return {}

    try:
        doc = fitz.open(file_path)
        try:
            chunks = []
            for page in doc[: min(3, len(doc))]:
                chunks.append(page.get_text('text') or '')
            text = '\n'.join(chunks)
        finally:
            doc.close()

        if len(text.strip()) < 20:
            return {}

        fields = extract_fields_from_text(text)
        if fields:
            fields['ocr_source'] = 'pdf_text'
            fields['pdf_text_len'] = len(text)
        return fields
    except Exception:
        return {}
