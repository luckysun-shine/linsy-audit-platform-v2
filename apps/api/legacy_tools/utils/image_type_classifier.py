"""图像类型识别：自动区分拍照与截图/回单，并映射 ELA 策略"""
from pathlib import Path

import numpy as np
from PIL import Image

from config.photo_check_config import IMAGE_TYPE_ELA_MODE_MAP, SCREENSHOT_SOFTWARE_KEYWORDS

IMAGE_TYPE_LABELS = {
    'screenshot': '截图/回单',
    'photo': '拍照',
    'uncertain': '不确定',
}


def _get_metadata_field(metadata, field_names):
    if not metadata:
        return ''
    for field in field_names:
        if field in metadata and metadata[field]:
            return str(metadata[field])
        for key, value in metadata.items():
            if not value:
                continue
            if key == field or key.endswith(':' + field):
                return str(value)
    return ''


def classify_image_type(file_path, metadata=None):
    """
    综合视觉特征 + 元数据，判断图像更接近拍照还是截图/回单。
    返回 image_type、展示标签、置信度及应使用的 ela_mode。
    """
    metadata = metadata or {}
    signals = []
    screenshot_score = 0
    photo_score = 0

    try:
        with Image.open(file_path) as img:
            rgb = np.array(img.convert('RGB'))
    except Exception:
        return _fallback_result('uncertain', 40, ['无法读取图像'])

    h, w = rgb.shape[:2]
    gray = np.mean(rgb, axis=2)
    total_pixels = max(1, h * w)

    flat_ratio = float(np.sum(gray > 242) / total_pixels)
    if flat_ratio >= 0.45:
        screenshot_score += 35
        signals.append(f'大面积浅色背景({flat_ratio:.0%})')
    elif flat_ratio >= 0.28:
        screenshot_score += 22
        signals.append(f'较多浅色背景({flat_ratio:.0%})')
    elif flat_ratio < 0.12:
        photo_score += 28
        signals.append(f'复杂背景({flat_ratio:.0%})')

    channel_std = float(np.std(rgb))
    if channel_std >= 50:
        photo_score += 18
        signals.append('色彩层次丰富')
    elif channel_std <= 28:
        screenshot_score += 12
        signals.append('色彩层次单一')

    has_make = _get_metadata_field(metadata, ['Make', 'EXIF:Make', 'IFD0:Make'])
    has_model = _get_metadata_field(metadata, [
        'Model', 'EXIF:Model', 'IFD0:Model', 'Camera Model Name',
    ])
    has_iso = _get_metadata_field(metadata, ['ISO', 'EXIF:ISO'])
    has_focal = _get_metadata_field(metadata, ['FocalLength', 'EXIF:FocalLength'])

    if has_make and has_model:
        photo_score += 48
        signals.append(f'相机设备:{has_make} {has_model}')
    elif has_make or has_model:
        photo_score += 28
        signals.append(f'相机信息:{has_make or has_model}')
    if has_iso or has_focal:
        photo_score += 16
        signals.append('含拍摄参数(ISO/焦距)')

    software = (
        _get_metadata_field(metadata, ['Software', 'EXIF:Software', 'IFD0:Software'])
        + ' '
        + _get_metadata_field(metadata, ['CreatorTool', 'XMP:CreatorTool'])
    ).lower()

    for kw in SCREENSHOT_SOFTWARE_KEYWORDS:
        if kw.lower() in software:
            screenshot_score += 32
            signals.append(f'截图/办公软件:{kw}')
            break

    camera_sw_keywords = (
        'iphone', 'camera', 'canon', 'nikon', 'sony', 'huawei', 'xiaomi',
        'oppo', 'vivo', 'samsung', 'dsc', 'eos', 'pixel',
    )
    if any(kw in software for kw in camera_sw_keywords):
        photo_score += 18
        signals.append('拍摄类软件标识')

    file_type = _get_metadata_field(metadata, ['FileType', 'File:MIMEType', 'MIMEType']).lower()
    ext = Path(file_path).suffix.lower()
    if ext == '.png' or 'png' in file_type:
        screenshot_score += 14
        if flat_ratio > 0.2:
            screenshot_score += 8
            signals.append('PNG且偏文档背景')
    if ext in ('.jpg', '.jpeg', 'jpeg' in file_type) and photo_score > screenshot_score:
        photo_score += 6

    edge_rows = 0
    sample_step = max(1, h // 80)
    sampled_rows = max(1, h // sample_step)
    for y in range(0, h, sample_step):
        diffs = np.abs(np.diff(gray[y, :]))
        if np.sum(diffs > 8) > w * 0.12:
            edge_rows += 1
    if edge_rows > sampled_rows * 0.08:
        screenshot_score += 14
        signals.append('规则UI线条较多')

    margin = abs(screenshot_score - photo_score)
    if screenshot_score > photo_score + 12:
        image_type = 'screenshot'
        confidence = min(96, 56 + margin)
    elif photo_score > screenshot_score + 12:
        image_type = 'photo'
        confidence = min(96, 56 + margin)
    else:
        image_type = 'uncertain'
        confidence = max(42, 48 + margin // 2)

    resolved_type = image_type
    if image_type == 'uncertain':
        resolved_type = 'screenshot' if screenshot_score >= photo_score else 'photo'
        signals.append(f'按{"截图" if resolved_type == "screenshot" else "拍照"}策略执行')

    ela_mode = IMAGE_TYPE_ELA_MODE_MAP.get(resolved_type, 'document')
    label = IMAGE_TYPE_LABELS.get(image_type, '不确定')
    if image_type == 'uncertain':
        label = f'{label}→{IMAGE_TYPE_LABELS.get(resolved_type, "")}'

    return {
        'image_type': image_type,
        'image_type_resolved': resolved_type,
        'image_type_label': label,
        'image_type_confidence': int(confidence),
        'ela_mode': ela_mode,
        'image_type_signals': signals[:6],
    }


def _fallback_result(image_type, confidence, signals):
    resolved = 'screenshot' if image_type == 'uncertain' else image_type
    return {
        'image_type': image_type,
        'image_type_resolved': resolved,
        'image_type_label': IMAGE_TYPE_LABELS.get(image_type, '不确定'),
        'image_type_confidence': confidence,
        'ela_mode': IMAGE_TYPE_ELA_MODE_MAP.get(resolved, 'document'),
        'image_type_signals': signals,
    }
