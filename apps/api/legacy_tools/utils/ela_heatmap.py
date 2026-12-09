"""ELA 热力图：原图分辨率 + 单据格子同级对比 + FotoForensics 风格显示"""
import hashlib
import io
import re
from pathlib import Path

import numpy as np
from PIL import Image

from config.photo_check_config import (
    ORIGINAL_PREVIEW_MAX_EDGE,
    ELA_HEATMAP_DISPLAY_STYLE,
    ELA_HEATMAP_MAX_EDGE,
    ELA_HEATMAP_SAFETY_MAX_EDGE,
    ELA_HEATMAP_RESAVE_QUALITY,
    ELA_HEATMAP_AMPLIFY,
    ELA_HEATMAP_NOISE_FLOOR_PERCENTILE,
    ELA_HEATMAP_BACKGROUND_WHITE_THRESHOLD,
    ELA_HEATMAP_HOTSPOT_CELL_RATIO,
    ELA_HEATMAP_HOTSPOT_BOOST_MAX,
    ELA_HEATMAP_TAIL_SATURATE_PERCENTILE,
    ELA_HEATMAP_BLACK_PERCENTILE,
    ELA_HEATMAP_STRETCH_PERCENTILE,
    ELA_HEATMAP_GAMMA,
    ELA_HEATMAP_BLOCK_SIZE,
    ELA_HEATMAP_DOCUMENT_GRID_ROWS,
    ELA_HEATMAP_DOCUMENT_GRID_COLS,
    ELA_HEATMAP_CELL_RATIO_FAINT,
    ELA_HEATMAP_CELL_RATIO_STRONG,
    ELA_HEATMAP_MULTI_QUALITY_LEVELS,
    ELA_HEATMAP_TABLE_HEADER_SKIP_RATIO,
    ELA_HEATMAP_CELL_ERROR_PERCENTILE,
    ELA_HEATMAP_CELL_BOOST_MEDIUM,
    ELA_HEATMAP_CELL_BOOST_MAX,
    ELA_HEATMAP_CELL_BOOST_SLOPE,
    ELA_HEATMAP_BLOCK_BOOST_MAX,
    ELA_HEATMAP_EMPHASIS_BLEND,
    ELA_HEATMAP_BASE_FLOOR_RATIO,
)


def _resave_jpeg_rgb(image, quality):
    buffer = io.BytesIO()
    image.convert('RGB').save(
        buffer, format='JPEG', quality=quality, subsampling=0, optimize=False,
    )
    buffer.seek(0)
    return np.array(Image.open(buffer), dtype=np.float32)


def load_image_for_heatmap(image_path):
    image = Image.open(image_path)
    if image.mode != 'RGB':
        image = image.convert('RGB')
    return image


def compute_fotoforensics_error_array(analysis_image, resave_quality=None):
    quality = resave_quality or ELA_HEATMAP_RESAVE_QUALITY
    rgb = analysis_image.convert('RGB')
    original = np.array(rgb, dtype=np.float32)
    resaved = _resave_jpeg_rgb(rgb, quality)
    return np.abs(original - resaved)


def compute_multi_quality_scalar(analysis_image, qualities=None):
    """多质量 ELA 标量图：跨质量波动大的区域更可能为后贴内容"""
    qualities = qualities or ELA_HEATMAP_MULTI_QUALITY_LEVELS
    rgb = analysis_image.convert('RGB')
    base = np.array(rgb, dtype=np.float32)
    maps = [
        np.max(np.abs(base - _resave_jpeg_rgb(rgb, q)), axis=2)
        for q in qualities
    ]
    stack = np.stack(maps, axis=0)
    mean_map = np.mean(stack, axis=0)
    std_map = np.std(stack, axis=0)
    return std_map / (mean_map + 1e-3)


def _detect_table_bounds(rgb_array, header_skip_ratio=None, white_threshold=245):
    """检测单据表格区域：跳过顶部页眉/进度条，仅在表格内做格子同级对比"""
    header_skip_ratio = (
        header_skip_ratio
        if header_skip_ratio is not None
        else ELA_HEATMAP_TABLE_HEADER_SKIP_RATIO
    )
    h, w = rgb_array.shape[:2]
    gray = np.mean(rgb_array, axis=2)
    table_top = int(h * header_skip_ratio)

    mask = gray < white_threshold
    mask[:table_top, :] = False

    x_margin = max(4, int(w * 0.015))
    mask[:, :x_margin] = False
    mask[:, w - x_margin:] = False

    if not np.any(mask):
        return 0, h, 0, w

    ys, xs = np.where(mask)
    margin_y = max(2, int((ys.max() - ys.min()) * 0.01))
    return (
        max(table_top, int(ys.min()) - margin_y),
        min(h, int(ys.max()) + margin_y),
        max(0, int(xs.min()) - x_margin),
        min(w, int(xs.max()) + x_margin),
    )


def _detect_content_bounds(rgb_array, white_threshold=245):
    h, w = rgb_array.shape[:2]
    gray = np.mean(rgb_array, axis=2)
    mask = gray < white_threshold
    if not np.any(mask):
        return 0, h, 0, w

    ys, xs = np.where(mask)
    margin_y = max(4, int((ys.max() - ys.min()) * 0.02))
    margin_x = max(4, int((xs.max() - xs.min()) * 0.02))
    return (
        max(0, int(ys.min()) - margin_y),
        min(h, int(ys.max()) + margin_y),
        max(0, int(xs.min()) - margin_x),
        min(w, int(xs.max()) + margin_x),
    )


def _upsample_grid(grid, region_h, region_w, full_h, full_w, y0, x0):
    gh, gw = grid.shape
    up = np.zeros((region_h, region_w), dtype=np.float32)
    for ri in range(gh):
        y_start = ri * region_h // gh
        y_end = (ri + 1) * region_h // gh
        for ci in range(gw):
            x_start = ci * region_w // gw
            x_end = (ci + 1) * region_w // gw
            up[y_start:y_end, x_start:x_end] = grid[ri, ci]
    full = np.zeros((full_h, full_w), dtype=np.float32)
    full[y0:y0 + region_h, x0:x0 + region_w] = up
    return full


def emphasize_document_peer_anomalies(
    error_array,
    rgb_array,
    grid_rows=None,
    grid_cols=None,
    faint_ratio=None,
    strong_ratio=None,
):
    """
    单据格子同级对比（FotoForensics 人工读图方式自动化）：
    同一表格内，各格 mean(error) 与中位格比较，显著偏高的整格突出显示。
    """
    grid_rows = grid_rows or ELA_HEATMAP_DOCUMENT_GRID_ROWS
    grid_cols = grid_cols or ELA_HEATMAP_DOCUMENT_GRID_COLS
    faint_ratio = faint_ratio if faint_ratio is not None else ELA_HEATMAP_CELL_RATIO_FAINT
    strong_ratio = strong_ratio if strong_ratio is not None else ELA_HEATMAP_CELL_RATIO_STRONG

    err = np.array(error_array, dtype=np.float32)
    if err.ndim == 2:
        err = np.stack([err, err, err], axis=2)
    rgb = np.array(rgb_array, dtype=np.float32)
    scalar = np.max(err, axis=2)
    h, w = scalar.shape

    y0, y1, x0, x1 = _detect_table_bounds(rgb)
    region = scalar[y0:y1, x0:x1]
    rh = max(1, region.shape[0] // grid_rows)
    cw = max(1, region.shape[1] // grid_cols)

    cell_error = np.zeros((grid_rows, grid_cols), dtype=np.float32)
    cell_mq = np.zeros((grid_rows, grid_cols), dtype=np.float32)
    mq_scalar = compute_multi_quality_scalar(Image.fromarray(rgb.astype(np.uint8)))
    mq_region = mq_scalar[y0:y1, x0:x1]

    for ri in range(grid_rows):
        for ci in range(grid_cols):
            patch_e = region[ri * rh:(ri + 1) * rh, ci * cw:(ci + 1) * cw]
            patch_mq = mq_region[ri * rh:(ri + 1) * rh, ci * cw:(ci + 1) * cw]
            mean_e = float(np.mean(patch_e))
            peak_e = float(np.percentile(patch_e, ELA_HEATMAP_CELL_ERROR_PERCENTILE))
            cell_error[ri, ci] = max(mean_e, peak_e * 0.82)
            cell_mq[ri, ci] = float(np.percentile(patch_mq, 90))

    active = cell_error[cell_error > 0.04]
    if active.size == 0:
        return err

    ref_error = float(np.median(active))
    ref_mq = float(np.median(cell_mq[cell_mq > 0])) if np.any(cell_mq > 0) else 1.0
    cell_ratio = cell_error / (ref_error + 1e-6)
    mq_ratio = cell_mq / (ref_mq + 1e-6)
    combined_ratio = cell_ratio * (0.65 + 0.35 * np.clip(mq_ratio, 0.5, 2.5))

    # 仅做局部增强，不压低底图：全图默认 1.0，异常格子再放大
    cell_boost = np.ones((grid_rows, grid_cols), dtype=np.float32)
    for ri in range(grid_rows):
        for ci in range(grid_cols):
            ratio = combined_ratio[ri, ci]
            if ratio < faint_ratio:
                cell_boost[ri, ci] = 1.0
            elif ratio < strong_ratio:
                t = (ratio - faint_ratio) / max(strong_ratio - faint_ratio, 1e-6)
                cell_boost[ri, ci] = 1.0 + t * (ELA_HEATMAP_CELL_BOOST_MEDIUM - 1.0)
            else:
                cell_boost[ri, ci] = ELA_HEATMAP_CELL_BOOST_MEDIUM + min(
                    ELA_HEATMAP_CELL_BOOST_MAX - ELA_HEATMAP_CELL_BOOST_MEDIUM,
                    (ratio - strong_ratio) * ELA_HEATMAP_CELL_BOOST_SLOPE,
                )

    boost_map = _upsample_grid(cell_boost, region.shape[0], region.shape[1], h, w, y0, x0)
    boost_map = np.maximum(boost_map, 1.0)
    return err * boost_map[..., np.newaxis]


def _block_means(scalar, block_size):
    h, w = scalar.shape
    bh = (h + block_size - 1) // block_size
    bw = (w + block_size - 1) // block_size
    padded = np.zeros((bh * block_size, bw * block_size), dtype=np.float32)
    padded[:h, :w] = scalar
    blocks = padded.reshape(bh, block_size, bw, block_size)
    return blocks.mean(axis=(1, 3))


def _upsample_blocks(block_grid, block_size, height, width):
    up = np.repeat(np.repeat(block_grid, block_size, axis=0), block_size, axis=1)
    return up[:height, :width]


def emphasize_block_anomalies(error_array, block_size=None):
    block_size = block_size or ELA_HEATMAP_BLOCK_SIZE
    err = np.array(error_array, dtype=np.float32)
    if err.ndim == 2:
        err = np.stack([err, err, err], axis=2)

    scalar = np.max(err, axis=2)
    h, w = scalar.shape
    block_means = _block_means(scalar, block_size)
    positive = block_means[block_means > 0]
    ref = float(np.median(positive)) if positive.size else 1.0
    block_ratio = block_means / (ref + 1e-6)

    ratio_excess = np.clip(block_ratio - 1.2, 0.0, None)
    weight_blocks = 1.0 + np.clip(ratio_excess / 2.0, 0.0, 1.0) * ELA_HEATMAP_BLOCK_BOOST_MAX
    weight_map = _upsample_blocks(weight_blocks, block_size, h, w)
    return err * weight_map[..., np.newaxis]


def _maybe_downscale_error(err, max_edge):
    if not max_edge or max_edge <= 0:
        return err

    h, w = err.shape[:2]
    if max(h, w) <= max_edge:
        return err

    scale = max_edge / max(h, w)
    new_w = max(1, int(w * scale))
    new_h = max(1, int(h * scale))
    resized = []
    for channel in range(err.shape[2]):
        channel_img = Image.fromarray(err[:, :, channel], mode='F').resize(
            (new_w, new_h), Image.Resampling.NEAREST,
        )
        resized.append(np.array(channel_img, dtype=np.float32))
    return np.stack(resized, axis=2)


def _prepare_error_array(error_array, max_edge=None):
    err = np.array(error_array, dtype=np.float32)
    if err.ndim == 2:
        err = np.stack([err, err, err], axis=2)
    elif err.shape[2] != 3:
        err = np.repeat(np.max(err, axis=2, keepdims=True), 3, axis=2)

    safety_edge = max_edge if max_edge is not None else ELA_HEATMAP_SAFETY_MAX_EDGE
    if ELA_HEATMAP_MAX_EDGE and ELA_HEATMAP_MAX_EDGE > 0:
        safety_edge = min(safety_edge, ELA_HEATMAP_MAX_EDGE) if safety_edge else ELA_HEATMAP_MAX_EDGE
    return _maybe_downscale_error(err, safety_edge)


def _channel_noise_floor(channel, rgb_array=None, fallback_percentile=None):
    """用白底区域估背景噪点；样本不足时仅用较低全局分位，避免整图被扣黑。"""
    fallback_percentile = (
        fallback_percentile
        if fallback_percentile is not None
        else ELA_HEATMAP_NOISE_FLOOR_PERCENTILE
    )
    if rgb_array is not None:
        gray = np.mean(rgb_array, axis=2)
        bg_mask = gray >= ELA_HEATMAP_BACKGROUND_WHITE_THRESHOLD
        if int(np.sum(bg_mask)) >= 1000:
            return float(np.percentile(channel[bg_mask], 55))

    if fallback_percentile > 0:
        return float(np.percentile(channel, fallback_percentile))
    return 0.0


def _saturate_display_tails(rgb_out):
    """可选：仅当配置开启时，对顶部误差区做饱和（默认关闭）。"""
    tail_pct = ELA_HEATMAP_TAIL_SATURATE_PERCENTILE
    if not tail_pct or tail_pct <= 0:
        return rgb_out

    scalar = np.max(rgb_out, axis=2)
    tail_level = float(np.percentile(scalar, tail_pct))
    if tail_level <= 8.0:
        return rgb_out

    gain = np.ones_like(scalar, dtype=np.float32)
    hot = scalar >= tail_level
    gain[hot] = np.clip(255.0 / np.maximum(scalar[hot], tail_level), 1.0, 2.8)
    return np.clip(rgb_out * gain[..., np.newaxis], 0.0, 255.0)


def _build_hotspot_boost_map(scaled_err, rgb_array):
    """按表格格子相对误差生成局部放大图，其余区域保持 1.0。"""
    scalar = np.max(scaled_err, axis=2)
    h, w = scalar.shape
    boost = np.ones((h, w), dtype=np.float32)

    y0, y1, x0, x1 = _detect_table_bounds(rgb_array)
    region = scalar[y0:y1, x0:x1]
    if region.size == 0:
        return boost

    grid_rows = ELA_HEATMAP_DOCUMENT_GRID_ROWS
    grid_cols = ELA_HEATMAP_DOCUMENT_GRID_COLS
    rh = max(1, region.shape[0] // grid_rows)
    cw = max(1, region.shape[1] // grid_cols)
    cell_means = np.zeros((grid_rows, grid_cols), dtype=np.float32)

    for ri in range(grid_rows):
        for ci in range(grid_cols):
            patch = region[ri * rh:(ri + 1) * rh, ci * cw:(ci + 1) * cw]
            cell_means[ri, ci] = float(np.mean(patch))

    active = cell_means[cell_means > 0.5]
    if active.size == 0:
        return boost

    ref = float(np.median(active))
    ratio_threshold = ELA_HEATMAP_HOTSPOT_CELL_RATIO
    max_boost = ELA_HEATMAP_HOTSPOT_BOOST_MAX

    for ri in range(grid_rows):
        for ci in range(grid_cols):
            ratio = cell_means[ri, ci] / (ref + 1e-6)
            if ratio < ratio_threshold:
                continue
            extra = min(max_boost, 1.0 + (ratio - ratio_threshold) * 0.9)
            y_start = y0 + ri * rh
            y_end = y0 + min((ri + 1) * rh, y1 - y0)
            x_start = x0 + ci * cw
            x_end = x0 + min((ci + 1) * cw, x1 - x0)
            boost[y_start:y_end, x_start:x_end] = np.maximum(
                boost[y_start:y_end, x_start:x_end], extra,
            )

    return boost


def _render_fotoforensics_display(
    err,
    rgb_array=None,
    amplify=None,
    noise_floor_percentile=None,
):
    """
    FotoForensics 读图 + 局部热点增强：
    1. RGB 误差 × 放大 → 直接截断 255（保留全图结构）
    2. 仅对表格内显著偏高格子再放大，形成孤立亮块
    """
    amp = amplify if amplify is not None else ELA_HEATMAP_AMPLIFY
    scaled = err * amp
    if scaled.size == 0 or not np.any(scaled > 0):
        return Image.new('RGB', (scaled.shape[1], scaled.shape[0]), (0, 0, 0))

    rgb_out = np.clip(scaled, 0.0, 255.0)
    noise_pct = (
        noise_floor_percentile
        if noise_floor_percentile is not None
        else ELA_HEATMAP_NOISE_FLOOR_PERCENTILE
    )
    if noise_pct > 0:
        adjusted = np.zeros_like(rgb_out, dtype=np.float32)
        for channel in range(3):
            ch = scaled[:, :, channel]
            noise_floor = _channel_noise_floor(
                ch, rgb_array=rgb_array, fallback_percentile=noise_pct,
            )
            adjusted[:, :, channel] = np.clip(ch - noise_floor, 0.0, 255.0)
        rgb_out = adjusted

    if rgb_array is not None:
        boost_map = _build_hotspot_boost_map(scaled, rgb_array)
        rgb_out = np.clip(rgb_out * boost_map[..., np.newaxis], 0.0, 255.0)

    rgb_out = _saturate_display_tails(rgb_out)
    return Image.fromarray(rgb_out.astype(np.uint8), mode='RGB')


def _render_enhanced_display(err, rgb_array, amplify=None, black_percentile=None, stretch_percentile=None, gamma=None):
    """保留旧版增强展示（格子对比 + 底图保底），供配置切换。"""
    amp = amplify if amplify is not None else ELA_HEATMAP_AMPLIFY
    black_pct = black_percentile if black_percentile is not None else ELA_HEATMAP_BLACK_PERCENTILE
    stretch_pct = stretch_percentile if stretch_percentile is not None else ELA_HEATMAP_STRETCH_PERCENTILE
    gamma_val = gamma if gamma is not None else ELA_HEATMAP_GAMMA

    if rgb_array is None:
        rgb_array = np.zeros_like(err)

    base_err = err.copy()
    err_boosted = emphasize_document_peer_anomalies(err, rgb_array)
    err_boosted = emphasize_block_anomalies(err_boosted)
    blend = float(np.clip(ELA_HEATMAP_EMPHASIS_BLEND, 0.0, 1.0))
    err = base_err * (1.0 - blend) + err_boosted * blend
    err = err * amp

    err_scalar = np.max(err, axis=2)
    positive = err_scalar[err_scalar > 0]
    if positive.size == 0:
        return Image.new('RGB', (err.shape[1], err.shape[0]), (0, 0, 0))

    black_level = float(np.percentile(positive, black_pct)) if black_pct > 0 else 0.0
    stretch_level = float(np.percentile(err_scalar, stretch_pct))
    span = max(stretch_level - black_level, 1e-3)

    err_adj = np.clip(err - black_level, 0.0, None)
    norm = np.clip(err_adj / span, 0.0, 1.0)
    if gamma_val > 0 and gamma_val != 1.0:
        norm = np.power(norm, gamma_val)

    floor_ratio = float(np.clip(ELA_HEATMAP_BASE_FLOOR_RATIO, 0.0, 0.45))
    if floor_ratio > 0:
        floor_ref = float(np.percentile(err_scalar, 55))
        floor_span = max(stretch_level - floor_ref, 1e-3)
        base_floor = np.clip((err_scalar - floor_ref) / floor_span, 0.0, 1.0)
        norm = np.clip(norm + base_floor[..., np.newaxis] * floor_ratio, 0.0, 1.0)

    rgb = (norm * 255.0).astype(np.uint8)
    return Image.fromarray(rgb, mode='RGB')


def error_array_to_fotoforensics_image(
    error_array,
    rgb_array=None,
    amplify=None,
    max_edge=None,
    black_percentile=None,
    stretch_percentile=None,
    gamma=None,
    display_style=None,
):
    err = _prepare_error_array(error_array, max_edge=max_edge)
    style = (display_style or ELA_HEATMAP_DISPLAY_STYLE or 'fotoforensics').lower()

    if style == 'enhanced':
        return _render_enhanced_display(
            err, rgb_array,
            amplify=amplify,
            black_percentile=black_percentile,
            stretch_percentile=stretch_percentile,
            gamma=gamma,
        )

    return _render_fotoforensics_display(err, rgb_array=rgb_array, amplify=amplify)


def error_map_to_heatmap_image(error_map, max_edge=None, rgb_array=None):
    return error_array_to_fotoforensics_image(error_map, rgb_array=rgb_array, max_edge=max_edge)


def build_heatmap_id(file_name, file_path=''):
    base = Path(file_name or 'image').stem
    base = re.sub(r'[^\w\u4e00-\u9fff\-]+', '_', base)[:40]
    digest = hashlib.md5(f'{file_name}|{file_path}'.encode('utf-8', errors='ignore')).hexdigest()[:10]
    return f'{base}_{digest}'


def heatmap_file_path(output_dir, heatmap_id):
    return Path(output_dir) / f'{heatmap_id}.png'


def preview_file_path(output_dir, preview_id):
    return Path(output_dir) / f'{preview_id}.png'


def save_original_preview(image_path, output_dir, preview_id, max_edge=None):
    """保存原始图预览（检测后临时文件会删除，供 Excel 与 ELA 对比）。"""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = preview_file_path(output_dir, preview_id)

    image = load_image_for_heatmap(image_path)
    limit = max_edge if max_edge is not None else ORIGINAL_PREVIEW_MAX_EDGE
    if limit and limit > 0:
        w, h = image.size
        if max(w, h) > limit:
            scale = limit / max(w, h)
            image = image.resize(
                (max(1, int(w * scale)), max(1, int(h * scale))),
                Image.Resampling.LANCZOS,
            )

    image.save(output_path, format='PNG', optimize=True)
    return str(output_path)


def resolve_preview_image(preview_dir, preview_id):
    if not preview_dir or not preview_id:
        return None
    for name in (f'{preview_id}.png', f'{preview_id}.jpg', f'{preview_id}.jpeg'):
        path = Path(preview_dir) / name
        if path.is_file():
            return str(path)
    return None


def resolve_heatmap_image(heatmap_dir, heatmap_id):
    if not heatmap_dir or not heatmap_id:
        return None
    for name in (f'{heatmap_id}.png', f'{heatmap_id}.jpg'):
        path = Path(heatmap_dir) / name
        if path.is_file():
            return str(path)
    return None


def save_heatmap(image_path, output_dir, heatmap_id, ela_analysis=None):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = heatmap_file_path(output_dir, heatmap_id)

    if image_path:
        image = load_image_for_heatmap(image_path)
    elif isinstance(ela_analysis, dict) and ela_analysis.get('analysis_image') is not None:
        image = ela_analysis['analysis_image']
    elif isinstance(ela_analysis, dict) and 'error_array' in ela_analysis:
        rgb = np.array(ela_analysis.get('original_array', np.zeros((1, 1, 3))))
        image = error_array_to_fotoforensics_image(ela_analysis['error_array'], rgb_array=rgb)
        image.save(output_path, format='PNG', optimize=True)
        return str(output_path)
    else:
        raise ValueError('ELA 热力图需要 image_path 或 ela_analysis')

    rgb_array = np.array(image, dtype=np.float32)
    error_array = compute_fotoforensics_error_array(image)
    result = error_array_to_fotoforensics_image(error_array, rgb_array=rgb_array)
    result.save(output_path, format='PNG', optimize=True)
    return str(output_path)
