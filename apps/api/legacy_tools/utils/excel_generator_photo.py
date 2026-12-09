from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.drawing.image import Image as XLImage
from datetime import datetime
import os

from utils.ela_heatmap import resolve_preview_image, resolve_heatmap_image

RISK_LABELS = {
    'high': '高',
    'medium': '中',
    'low': '低',
    'none': '无',
}

SENSITIVITY_LABELS = {
    'normal': '标准',
    'strict': '严格',
    'sensitive': '敏感',
}

ELA_MODE_LABELS = {
    'general': '通用(拍照)',
    'document': '单据(截图)',
    'auto': '自动',
}


def _embed_row_image(ws, row_num, image_path, column_letter, width=96, height=72):
    if not image_path or not os.path.isfile(image_path):
        return False
    try:
        ws.row_dimensions[row_num].height = max(ws.row_dimensions[row_num].height or 0, height)
        img = XLImage(image_path)
        img.width = width
        img.height = height
        ws.add_image(img, f'{column_letter}{row_num}')
        return True
    except Exception:
        return False


def generate_photo_check_excel_report(
    results, output_dir=None, sensitivity='normal', heatmap_dir=None, preview_dir=None,
):
    """生成图片检测Excel报告"""
    wb = Workbook()
    ws = wb.active
    ws.title = "检测报告"

    headers = [
        '序号', '文件名', '文件路径', '文件大小(KB)',
        '图像类型', '类型置信度', 'ELA策略',
        '综合风险', '综合分数', '检测灵敏度',
        'PS编辑', 'PS风险', 'PS置信度',
        'ELA异常', 'ELA分数', 'ELA置信度', 'ELA异常像素%',
        'ELA适用', 'ELA模式', 'ELA使用质量', 'ELA估计质量', 'ELA显著区域数', 'ELA最大区域%',
        'ELA局部异常', 'ELA区域比', 'ELA热点数', 'ELA热点位置',
        '多质量ELA异常', '多质量分数', '多质量置信度', '多质量可疑像素%', '多质量区域比',
        '原始图片', 'ELA热力图',
        '有印章', '印章数量', '印章位置', '印章置信度', '疑似PS贴章', '贴章置信度', '贴章风险',
        '元数据剥离', '扩展名不一致', '编辑软件', '检测证据', '检测时间',
    ]

    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF", size=11)
    border = Border(
        left=Side(style='thin'), right=Side(style='thin'),
        top=Side(style='thin'), bottom=Side(style='thin'),
    )

    for col_num, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_num)
        cell.value = header
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center', vertical='center')
        cell.border = border

    risk_fills = {
        'high': PatternFill(start_color="F4CCCC", end_color="F4CCCC", fill_type="solid"),
        'medium': PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid"),
        'low': PatternFill(start_color="D9EAD3", end_color="D9EAD3", fill_type="solid"),
    }

    task_sensitivity = sensitivity
    if results:
        task_sensitivity = results[0].get('sensitivity', sensitivity)

    for row_num, result in enumerate(results, 2):
        overall_risk = result.get('overall_risk', 'none')
        ps_edited = result.get('ps_edited', False)
        ela_anomaly = result.get('ela_anomaly', False)
        ela_confidence = result.get('ela_confidence', 'low')
        row_sensitivity = result.get('sensitivity', task_sensitivity)

        row_values = [
            row_num - 1,
            result.get('file_name', ''),
            result.get('file_path', ''),
            round(result.get('file_size', 0) / 1024, 2),
            result.get('image_type_label', ''),
            result.get('image_type_confidence', 0),
            ELA_MODE_LABELS.get(result.get('ela_mode', 'general'), '通用'),
            RISK_LABELS.get(overall_risk, '无'),
            result.get('overall_score', 0),
            SENSITIVITY_LABELS.get(row_sensitivity, '标准'),
            '是' if ps_edited else '否',
            RISK_LABELS.get(result.get('ps_risk', 'none'), '无'),
            result.get('ps_confidence', 0),
            '是' if ela_anomaly else '否',
            result.get('ela_score', 0.0),
            {'high': '高', 'medium': '中', 'low': '低'}.get(ela_confidence, '未知'),
            result.get('ela_anomaly_percentage', 0.0),
            '是' if result.get('ela_applicable', False) else '否',
            ELA_MODE_LABELS.get(result.get('ela_mode', 'general'), '通用'),
            result.get('ela_quality_used', ''),
            result.get('ela_estimated_quality', ''),
            result.get('ela_region_count', 0),
            result.get('ela_largest_region_pct', 0.0),
            '是' if result.get('ela_regional_anomaly', False) else '否',
            result.get('ela_regional_ratio', 0.0),
            result.get('ela_hotspot_count', 0),
            '、'.join(result.get('ela_hotspot_positions', []) or []),
            '是' if result.get('multi_quality_anomaly', False) else '否',
            result.get('multi_quality_score', 0.0),
            {'high': '高', 'medium': '中', 'low': '低'}.get(result.get('multi_quality_confidence', 'low'), '低'),
            result.get('multi_quality_suspicious_pct', 0.0),
            result.get('multi_quality_regional_ratio', 0.0),
            '',
            '',
            '是' if result.get('has_seal', False) else '否',
            result.get('seal_count', 0),
            '、'.join(result.get('seal_positions', []) or []),
            result.get('seal_confidence', 0),
            '是' if result.get('seal_ps_paste_confidence', 0) >= 45 else '否',
            result.get('seal_ps_paste_confidence', 0),
            RISK_LABELS.get(result.get('seal_ps_paste_risk', 'none'), '无'),
            '是' if result.get('metadata_stripped', False) else '否',
            '是' if result.get('extension_mismatch', False) else '否',
            result.get('software', ''),
            result.get('evidence', ''),
            result.get('check_time', ''),
        ]

        for col_num, value in enumerate(row_values, 1):
            cell = ws.cell(row=row_num, column=col_num, value=value)
            cell.border = border
            if col_num == 8 and overall_risk in risk_fills:
                cell.fill = risk_fills[overall_risk]
            if col_num == 11 and ps_edited:
                cell.fill = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")
            if col_num == 14 and ela_anomaly:
                cell.fill = PatternFill(start_color="E1D5E7", end_color="E1D5E7", fill_type="solid")
            if col_num == 28 and result.get('multi_quality_anomaly', False):
                cell.fill = PatternFill(start_color="E1D5E7", end_color="E1D5E7", fill_type="solid")

        preview_id = result.get('original_preview_id') or result.get('ela_heatmap_id')
        original_path = resolve_preview_image(preview_dir, preview_id)
        heatmap_path = resolve_heatmap_image(heatmap_dir, result.get('ela_heatmap_id'))
        _embed_row_image(ws, row_num, original_path, get_column_letter(33))
        _embed_row_image(ws, row_num, heatmap_path, get_column_letter(34))

    column_widths = [
        8, 30, 50, 12, 14, 10, 14,
        10, 10, 10, 10, 10, 10,
        10, 10, 10, 12, 10, 10, 12, 12, 12, 12,
        10, 10, 10, 16, 12, 12, 10, 12, 10,
        14, 14,
        10, 12, 12, 10, 12, 12, 10, 12, 12, 20, 50, 20,
    ]
    for col_num, width in enumerate(column_widths, 1):
        ws.column_dimensions[get_column_letter(col_num)].width = width

    evidence_ws = wb.create_sheet("证据明细")
    evidence_headers = ['序号', '文件名', '证据类型', '风险等级', '来源字段', '证据描述']
    for col_num, header in enumerate(evidence_headers, 1):
        cell = evidence_ws.cell(row=1, column=col_num, value=header)
        cell.fill = header_fill
        cell.font = header_font
        cell.border = border

    evidence_row = 2
    for idx, result in enumerate(results, 1):
        evidence_list = result.get('evidence_list') or []
        if not evidence_list and result.get('evidence'):
            evidence_list = [{'type': 'summary', 'level': 'none', 'source': '', 'message': result.get('evidence')}]
        for item in evidence_list:
            evidence_ws.cell(row=evidence_row, column=1, value=idx).border = border
            evidence_ws.cell(row=evidence_row, column=2, value=result.get('file_name', '')).border = border
            evidence_ws.cell(row=evidence_row, column=3, value=item.get('type', '')).border = border
            evidence_ws.cell(row=evidence_row, column=4, value=RISK_LABELS.get(item.get('level', 'none'), '无')).border = border
            evidence_ws.cell(row=evidence_row, column=5, value=item.get('source', '')).border = border
            evidence_ws.cell(row=evidence_row, column=6, value=item.get('message', '')).border = border
            evidence_row += 1

    evidence_ws.column_dimensions['A'].width = 8
    evidence_ws.column_dimensions['B'].width = 30
    evidence_ws.column_dimensions['C'].width = 18
    evidence_ws.column_dimensions['D'].width = 10
    evidence_ws.column_dimensions['E'].width = 22
    evidence_ws.column_dimensions['F'].width = 60

    stats_ws = wb.create_sheet("统计信息")
    total_files = len(results)
    ps_count = sum(1 for r in results if r.get('ps_edited', False))
    ela_count = sum(1 for r in results if r.get('ela_anomaly', False))
    ela_regional_count = sum(1 for r in results if r.get('ela_regional_anomaly', False))
    multi_quality_count = sum(1 for r in results if r.get('multi_quality_anomaly', False))
    preview_count = sum(1 for r in results if r.get('original_preview_id') or r.get('ela_heatmap_id'))
    heatmap_count = sum(1 for r in results if r.get('ela_heatmap_id'))
    screenshot_count = sum(
        1 for r in results
        if r.get('image_type_resolved') == 'screenshot' or r.get('image_type') == 'screenshot'
    )
    photo_count = sum(
        1 for r in results
        if r.get('image_type_resolved') == 'photo' or r.get('image_type') == 'photo'
    )
    uncertain_type_count = sum(1 for r in results if r.get('image_type') == 'uncertain')
    seal_count = sum(1 for r in results if r.get('has_seal', False))
    seal_paste_count = sum(1 for r in results if r.get('seal_ps_paste_risk') in ('high', 'medium'))
    high_count = sum(1 for r in results if r.get('overall_risk') == 'high')
    medium_count = sum(1 for r in results if r.get('overall_risk') == 'medium')
    low_count = sum(1 for r in results if r.get('overall_risk') == 'low')
    none_count = sum(1 for r in results if r.get('overall_risk', 'none') == 'none')

    stats_data = [
        ['检测项目', '数量', '占比'],
        ['总文件数', total_files, '100%'],
        ['检测灵敏度', SENSITIVITY_LABELS.get(task_sensitivity, '标准'), ''],
        ['ELA策略', '自动识别', ''],
        ['截图/回单', screenshot_count, f'{screenshot_count / total_files * 100:.2f}%' if total_files > 0 else '0%'],
        ['拍照', photo_count, f'{photo_count / total_files * 100:.2f}%' if total_files > 0 else '0%'],
        ['类型不确定', uncertain_type_count, f'{uncertain_type_count / total_files * 100:.2f}%' if total_files > 0 else '0%'],
        ['综合高风险', high_count, f'{high_count / total_files * 100:.2f}%' if total_files > 0 else '0%'],
        ['综合中风险', medium_count, f'{medium_count / total_files * 100:.2f}%' if total_files > 0 else '0%'],
        ['综合低风险', low_count, f'{low_count / total_files * 100:.2f}%' if total_files > 0 else '0%'],
        ['无风险', none_count, f'{none_count / total_files * 100:.2f}%' if total_files > 0 else '0%'],
        ['PS编辑', ps_count, f'{ps_count / total_files * 100:.2f}%' if total_files > 0 else '0%'],
        ['ELA异常', ela_count, f'{ela_count / total_files * 100:.2f}%' if total_files > 0 else '0%'],
        ['ELA局部异常', ela_regional_count, f'{ela_regional_count / total_files * 100:.2f}%' if total_files > 0 else '0%'],
        ['多质量ELA异常', multi_quality_count, f'{multi_quality_count / total_files * 100:.2f}%' if total_files > 0 else '0%'],
        ['原始图预览', preview_count, f'{preview_count / total_files * 100:.2f}%' if total_files > 0 else '0%'],
        ['ELA热力图', heatmap_count, f'{heatmap_count / total_files * 100:.2f}%' if total_files > 0 else '0%'],
        ['有印章', seal_count, f'{seal_count / total_files * 100:.2f}%' if total_files > 0 else '0%'],
        ['疑似PS贴章', seal_paste_count, f'{seal_paste_count / total_files * 100:.2f}%' if total_files > 0 else '0%'],
        ['', '', ''],
        ['生成时间', datetime.now().strftime('%Y-%m-%d %H:%M:%S'), ''],
    ]

    for row_num, row_data in enumerate(stats_data, 1):
        for col_num, value in enumerate(row_data, 1):
            cell = stats_ws.cell(row=row_num, column=col_num, value=value)
            if row_num == 1:
                cell.fill = header_fill
                cell.font = header_font

    stats_ws.column_dimensions['A'].width = 20
    stats_ws.column_dimensions['B'].width = 15
    stats_ws.column_dimensions['C'].width = 15

    if output_dir is None:
        output_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'uploads', 'photo_check')
    os.makedirs(output_dir, exist_ok=True)

    output_path = os.path.join(output_dir, f"图片检测报告_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx")
    wb.save(output_path)
    return output_path
