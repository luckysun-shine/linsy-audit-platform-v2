"""查验凭证 PNG 生成（Pillow，无需 Playwright）"""
import os
from datetime import datetime

from PIL import Image, ImageDraw, ImageFont

from config.invoice_verify_config import STATE_LABELS
from services.invoice_verify_service import format_risk_tags

WIDTH = 1200
PADDING = 40
LINE_HEIGHT = 36


def _get_font(size=22):
    for name in ('msyh.ttc', 'simhei.ttf', 'arial.ttf'):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _wrap_text(text, font, max_width, draw):
    lines = []
    for paragraph in str(text or '').split('\n'):
        if not paragraph:
            lines.append('')
            continue
        current = ''
        for ch in paragraph:
            test = current + ch
            bbox = draw.textbbox((0, 0), test, font=font)
            if bbox[2] - bbox[0] <= max_width:
                current = test
            else:
                if current:
                    lines.append(current)
                current = ch
        if current:
            lines.append(current)
    return lines or ['']


def generate_evidence_png(row, task_id, operator='', output_path=None):
    """生成单张查验凭证 PNG"""
    ocr = row.get('ocr') or {}
    verify = row.get('verify') or {}
    state = verify.get('state')
    state_label = verify.get('state_label') or STATE_LABELS.get(state, '未知')

    lines = [
        '发票查验结果凭证',
        '',
        f'任务ID: {task_id}',
        f'操作人: {operator or "—"}',
        f'查验时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}',
        f'源文件: {row.get("filename", "")}',
        '',
        '—— 发票信息 ——',
        f'发票代码: {ocr.get("code") or "—"}',
        f'发票号码: {ocr.get("number") or "—"}',
        f'开票日期: {ocr.get("date") or "—"}',
        f'价税合计(OCR): {ocr.get("totalfee") or "—"}',
        f'销方: {verify.get("seller") or ocr.get("seller") or "—"}',
        f'购方: {verify.get("buyer") or ocr.get("buyer") or "—"}',
        '',
        '—— 查验结果 ——',
        f'发票状态: {state_label}',
        f'查验价税合计: {verify.get("totalfee") or "—"}',
        f'查验次数: {verify.get("verifynum") or "—"}',
    ]

    if verify.get('red_flush_date'):
        lines.append(f'红冲日期: {verify.get("red_flush_date")}')

    tags = verify.get('risk_tags') or row.get('risk_tags') or []
    if tags:
        lines.extend(['', f'风险标签: {format_risk_tags(tags)}'])

    credit = verify.get('creditnoteinfo') or []
    if credit:
        lines.extend(['', '—— 红冲明细 ——'])
        for i, item in enumerate(credit[:3], 1):
            if isinstance(item, dict):
                lines.append(
                    f'{i}. 红字票号 {item.get("HZ_FPHM") or item.get("hz_fphm") or "—"} '
                    f'日期 {item.get("HZ_KPRQ") or item.get("hz_kprq") or "—"}'
                )

    lines.extend(['', '数据来源: 极速数据发票查验 API'])

    font_title = _get_font(28)
    font_body = _get_font(20)
    dummy = Image.new('RGB', (WIDTH, 100))
    draw = ImageDraw.Draw(dummy)
    wrapped = []
    for idx, line in enumerate(lines):
        f = font_title if idx == 0 else font_body
        if line.startswith('——'):
            wrapped.append((line, f))
        elif idx == 0:
            wrapped.append((line, f))
        else:
            for wl in _wrap_text(line, f, WIDTH - 2 * PADDING, draw):
                wrapped.append((wl, f))

    height = PADDING * 2 + len(wrapped) * LINE_HEIGHT + 20
    img = Image.new('RGB', (WIDTH, height), '#FFFFFF')
    draw = ImageDraw.Draw(img)

    if state in (2, 3, 7, 8):
        draw.rectangle([0, 0, WIDTH, 8], fill='#DC2626')
    elif state == 1:
        draw.rectangle([0, 0, WIDTH, 8], fill='#16A34A')

    y = PADDING
    for text, font in wrapped:
        color = '#111827'
        if text.startswith('发票状态') and state in (2, 3, 7, 8):
            color = '#DC2626'
        if text == '发票查验结果凭证':
            color = '#1D4ED8'
        draw.text((PADDING, y), text, fill=color, font=font)
        y += LINE_HEIGHT

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    img.save(output_path, format='PNG')
    return output_path
