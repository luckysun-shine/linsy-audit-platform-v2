"""发票查验汇总 Excel 报告（嵌入原图 + 凭证）"""
import os
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.drawing.image import Image as XLImage
from openpyxl.utils import get_column_letter

from services.invoice_verify_service import format_risk_tags, format_invoice_type, format_post_issue_red_flush
from utils.client_local_path import (
    client_path_to_uri, excel_formula_escape, should_use_excel_hyperlink_formula,
)

OCR_SOURCE_LABELS = {
    'pdf_text': 'PDF文本',
    'qr': '二维码',
    'paddleocr': 'PaddleOCR',
    'easyocr': 'EasyOCR',
    'jisuapi': '极速OCR',
}

RISK_LEVEL_LABELS = {'high': '高', 'medium': '中', 'low': '低'}
LINK_FONT = Font(color='0563C1', underline='single')

EVIDENCE_COL = 'X'
RELATIVE_PATH_COL = 3
ORIGINAL_FILE_COL = 23
DATA_SOURCE_COL = 22


def _data_source_label(verify):
    if not verify:
        return '—'
    if verify.get('from_cache'):
        at = verify.get('cached_at', '')
        return f'资产库({at})' if at else '资产库'
    if verify.get('data_source') == 'api':
        return '实时API'
    return '—'


def _file_uri(file_path, *, require_exists=False):
    """路径 → Excel file:// 链接；用户本地路径不要求服务端存在"""
    if not file_path:
        return None
    if require_exists and not os.path.isfile(file_path):
        return None
    if require_exists:
        try:
            return Path(file_path).resolve().as_uri()
        except (OSError, ValueError):
            return None
    return client_path_to_uri(file_path)


def _set_file_link_cell(cell, display_text, link_path, *, require_exists=False, link_label=None):
    """显示文本 + 点击打开用户电脑上的原文件（HYPERLINK 公式兼容中文、①、/ 等）"""
    text = str(display_text or link_label or '').strip()
    path = str(link_path or '').strip()
    show_text = text or str(link_label or '').strip() or '—'
    cell.value = show_text
    if not path:
        return

    if require_exists and not os.path.isfile(path):
        return

    uri = _file_uri(path, require_exists=require_exists)
    if not uri:
        return

    label = show_text if show_text != '—' else (link_label or path)
    if should_use_excel_hyperlink_formula(path, label):
        safe_uri = excel_formula_escape(uri)
        safe_text = excel_formula_escape(label)
        cell.value = f'=HYPERLINK("{safe_uri}","{safe_text}")'
    else:
        cell.hyperlink = uri
        cell.value = label
    cell.font = LINK_FONT


def _embed_row_image(ws, row_num, image_path, column_letter, width=120, height=90):
    if not image_path or not os.path.isfile(image_path):
        return False
    try:
        ws.row_dimensions[row_num].height = max(ws.row_dimensions[row_num].height or 0, height * 0.75)
        img = XLImage(image_path)
        img.width = width
        img.height = height
        ws.add_image(img, f'{column_letter}{row_num}')
        return True
    except Exception:
        return False


def generate_invoice_verify_excel_report(rows, output_path):
    wb = Workbook()
    ws = wb.active
    ws.title = '发票查验报告'

    headers = [
        '序号', '文件名', '相对路径', '识别来源', '开票日期', '发票代码', '发票号码',
        '价税合计(OCR)', '价税合计(查验)', '金额一致', '销方名称', '购方名称',
        '查验结果', '发票状态', '红冲日期', '开票后红冲', '风险等级', '风险标签',
        '查验次数', '数据来源', '失败原因', '票种',
        '原发票', '查验凭证',
    ]

    header_fill = PatternFill(start_color='4472C4', end_color='4472C4', fill_type='solid')
    header_font = Font(bold=True, color='FFFFFF', size=11)
    border = Border(
        left=Side(style='thin'), right=Side(style='thin'),
        top=Side(style='thin'), bottom=Side(style='thin'),
    )
    high_fill = PatternFill(start_color='F4CCCC', end_color='F4CCCC', fill_type='solid')

    for col_num, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_num)
        cell.value = header
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        cell.border = border

    col_widths = [6, 22, 24, 12, 12, 16, 14, 14, 14, 10, 20, 20, 10, 12, 12, 12, 10, 24, 10, 18, 24, 12, 14, 14]
    for i, w in enumerate(col_widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w

    for row_num, row in enumerate(rows, 2):
        ocr = row.get('ocr') or {}
        verify = row.get('verify') or {}
        tags = row.get('risk_tags') or verify.get('risk_tags') or []

        amount_match = '—'
        try:
            ot = ocr.get('totalfee')
            vt = verify.get('totalfee')
            if ot and vt:
                amount_match = '是' if abs(float(ot) - float(vt)) <= 0.01 else '否'
        except (TypeError, ValueError):
            pass

        verify_ok = verify.get('success') is True or verify.get('state') is not None
        post_red = format_post_issue_red_flush(
            verify.get('state'), tags, verify.get('red_flush_date', ''),
        )

        values = [
            row_num - 1,
            row.get('filename', ''),
            row.get('relative_path', ''),
            OCR_SOURCE_LABELS.get(ocr.get('ocr_source', ''), ocr.get('ocr_source', '')),
            ocr.get('date', ''),
            ocr.get('code', ''),
            ocr.get('number', ''),
            ocr.get('totalfee', ''),
            verify.get('totalfee', ''),
            amount_match,
            verify.get('seller') or ocr.get('seller', ''),
            verify.get('buyer') or ocr.get('buyer', ''),
            '成功' if verify_ok and not row.get('error') else '失败',
            verify.get('state_label', ''),
            verify.get('red_flush_date', ''),
            post_red,
            RISK_LEVEL_LABELS.get(row.get('risk_level', ''), row.get('risk_level', '')),
            format_risk_tags(tags),
            verify.get('verifynum', ''),
            _data_source_label(verify),
            row.get('error', ''),
            format_invoice_type(ocr, verify),
            '',
            '',
        ]

        row_fill = high_fill if row.get('risk_level') == 'high' else None
        relative_display = row.get('relative_path', '')
        link_path = row.get('client_local_path') or row.get('original_path', '')

        for col_num, val in enumerate(values, 1):
            cell = ws.cell(row=row_num, column=col_num)
            if col_num == RELATIVE_PATH_COL:
                _set_file_link_cell(
                    cell, relative_display, link_path,
                    require_exists=not bool(row.get('client_local_path')),
                )
            elif col_num == ORIGINAL_FILE_COL:
                _set_file_link_cell(
                    cell, relative_display, link_path,
                    require_exists=not bool(row.get('client_local_path')),
                    link_label='打开原文件',
                )
            else:
                cell.value = val
            cell.border = border
            cell.alignment = Alignment(vertical='center', wrap_text=True)
            if row_fill and col_num <= 22 and col_num != RELATIVE_PATH_COL:
                cell.fill = row_fill
            elif row_fill and col_num in (RELATIVE_PATH_COL, ORIGINAL_FILE_COL):
                is_formula = str(cell.value or '').startswith('=HYPERLINK')
                if not cell.hyperlink and not is_formula:
                    cell.fill = row_fill

        _embed_row_image(ws, row_num, row.get('evidence_path'), EVIDENCE_COL)

    ws.cell(row=1, column=1).comment = None
    os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
    wb.save(output_path)
    return output_path
