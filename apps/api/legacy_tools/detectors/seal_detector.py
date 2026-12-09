"""
印章检测模块：识别红色公章，并评估疑似 PS 贴章置信度
"""
import numpy as np
from PIL import Image

from config.photo_check_config import (
    SEAL_MAX_ANALYSIS_EDGE,
    SEAL_MIN_AREA_RATIO,
    SEAL_MAX_AREA_RATIO,
    SEAL_MIN_FILL_RATIO,
    SEAL_MIN_ASPECT,
    SEAL_MAX_ASPECT,
    SEAL_PASTE_RISK_THRESHOLDS,
    SEAL_TEXT_MAX_AREA_RATIO,
    SEAL_TEXT_MAX_EDGE_RATIO,
    SEAL_TEXT_FALLBACK_EDGE_RATIO,
    SEAL_MIN_TEXT_SIZE_MULTIPLIER,
    SEAL_MIN_AREA_VS_TEXT_MULTIPLIER,
)


class SealDetector:
    def detect(self, image_path, ps_edited=False, ps_confidence=0, ela_analysis=None, is_jpeg=False):
        """
        Args:
            image_path: 图片路径
            ps_edited: 元数据是否检出 PS 编辑
            ps_confidence: PS 元数据置信度
            ela_analysis: ELADetector.prepare_analysis() 的返回值（JPEG 时可传入复用）
            is_jpeg: 是否为 JPEG 内容
        """
        try:
            image = Image.open(image_path).convert('RGB')
            scale_factor = 1.0
            if max(image.size) > SEAL_MAX_ANALYSIS_EDGE:
                scale_factor = SEAL_MAX_ANALYSIS_EDGE / max(image.size)
                image = image.resize(
                    (int(image.size[0] * scale_factor), int(image.size[1] * scale_factor)),
                    Image.Resampling.LANCZOS,
                )

            rgb = np.array(image, dtype=np.float32)
            h, w = rgb.shape[:2]
            total_pixels = h * w

            red_mask = self._build_red_mask(rgb)
            regions = self._find_seal_regions(red_mask, total_pixels)

            if not regions:
                return self._empty_result()

            seals = []
            for region in regions:
                position = self._position_label(region['cx'], region['cy'], w, h)
                seals.append({
                    'position': position,
                    'area_ratio': round(region['area'] / total_pixels * 100, 3),
                    'bbox': region['bbox'],
                    'fill_ratio': round(region['fill_ratio'], 3),
                })

            has_seal = True
            seal_count = len(seals)
            seal_confidence = min(100, int(55 + max(r['fill_ratio'] for r in regions) * 30 + min(seal_count, 3) * 5))

            paste_result = self._assess_paste_confidence(
                rgb, red_mask, regions, ps_edited, ps_confidence, ela_analysis, is_jpeg, total_pixels,
            )

            positions = [s['position'] for s in seals]
            return {
                'has_seal': has_seal,
                'seal_count': seal_count,
                'seal_confidence': seal_confidence,
                'seal_positions': positions,
                'seal_ps_paste_confidence': paste_result['confidence'],
                'seal_ps_paste_risk': paste_result['risk'],
                'seal_ps_paste_factors': paste_result['factors'],
                'seals': seals,
            }
        except Exception as e:
            result = self._empty_result()
            result['error'] = str(e)
            return result

    def _empty_result(self):
        return {
            'has_seal': False,
            'seal_count': 0,
            'seal_confidence': 0,
            'seal_positions': [],
            'seal_ps_paste_confidence': 0,
            'seal_ps_paste_risk': 'none',
            'seal_ps_paste_factors': [],
            'seals': [],
        }

    def _build_red_mask(self, rgb):
        r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
        maxc = np.maximum(np.maximum(r, g), b)
        minc = np.minimum(np.minimum(r, g), b)
        delta = maxc - minc

        s = np.where(maxc > 0, delta / (maxc + 1e-6), 0)
        rc = ((maxc - r) / (delta + 1e-6)) % 6
        gc = (maxc - g) / (delta + 1e-6)
        bc = (maxc - b) / (delta + 1e-6)
        h = np.select(
            [maxc == r, maxc == g, maxc == b],
            [(bc - gc) % 6, (rc - bc) + 2, (gc - rc) + 4],
            default=0,
        ) / 6.0

        hsv_red = ((h < 0.06) | (h > 0.94)) & (s > 0.3) & (maxc > 70)
        rgb_red = (r > 110) & (r > g * 1.25) & (r > b * 1.25) & ((r - g) > 25)
        return hsv_red | rgb_red

    def _find_seal_regions(self, mask, total_pixels):
        h, w = mask.shape
        all_regions = self._enumerate_red_regions(mask, total_pixels)
        text_ref_size = self._estimate_text_reference_size(all_regions, w, h, total_pixels)
        regions = []

        for region in all_regions:
            area_ratio = region['area'] / total_pixels
            if area_ratio < SEAL_MIN_AREA_RATIO or area_ratio > SEAL_MAX_AREA_RATIO:
                continue

            bw, bh = region['bbox'][2], region['bbox'][3]
            aspect = bw / bh if bh else 0
            if aspect < SEAL_MIN_ASPECT or aspect > SEAL_MAX_ASPECT:
                continue

            if region['fill_ratio'] < SEAL_MIN_FILL_RATIO:
                continue

            if not self._passes_text_size_gate(region, text_ref_size):
                continue

            regions.append(region)

        regions.sort(key=lambda item: item['area'], reverse=True)
        return regions[:5]

    def _enumerate_red_regions(self, mask, total_pixels, min_pixels=16):
        """枚举所有红色连通域（含小文字块，用于估算文字尺寸）"""
        h, w = mask.shape
        visited = np.zeros((h, w), dtype=bool)
        regions = []

        for y in range(h):
            for x in range(w):
                if not mask[y, x] or visited[y, x]:
                    continue
                stack = [(y, x)]
                pixels = []
                minx = maxx = x
                miny = maxy = y
                while stack:
                    cy, cx = stack.pop()
                    if cy < 0 or cy >= h or cx < 0 or cx >= w:
                        continue
                    if visited[cy, cx] or not mask[cy, cx]:
                        continue
                    visited[cy, cx] = True
                    pixels.append((cy, cx))
                    minx, maxx = min(minx, cx), max(maxx, cx)
                    miny, maxy = min(miny, cy), max(maxy, cy)
                    stack.extend([(cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)])

                area = len(pixels)
                if area < min_pixels:
                    continue

                bw = maxx - minx + 1
                bh = maxy - miny + 1
                fill_ratio = area / (bw * bh)
                cy_mean = sum(p[0] for p in pixels) / area
                cx_mean = sum(p[1] for p in pixels) / area
                regions.append({
                    'area': area,
                    'bbox': (minx, miny, bw, bh),
                    'fill_ratio': fill_ratio,
                    'cx': cx_mean,
                    'cy': cy_mean,
                    'pixel_mask': self._region_mask(h, w, pixels),
                })

        return regions

    def _estimate_text_reference_size(self, regions, width, height, total_pixels):
        """从同图小红色块估算文字/标签尺寸"""
        short_edge = min(width, height)
        text_dims = []

        for region in regions:
            bw, bh = region['bbox'][2], region['bbox'][3]
            max_dim = max(bw, bh)
            area_ratio = region['area'] / total_pixels
            if (
                area_ratio <= SEAL_TEXT_MAX_AREA_RATIO
                or max_dim <= short_edge * SEAL_TEXT_MAX_EDGE_RATIO
            ):
                text_dims.append(max_dim)

        if text_dims:
            return float(np.median(text_dims))

        return short_edge * SEAL_TEXT_FALLBACK_EDGE_RATIO

    def _passes_text_size_gate(self, region, text_ref_size):
        """印章必须明显大于文字参考尺寸"""
        bw, bh = region['bbox'][2], region['bbox'][3]
        min_dim = min(bw, bh)
        text_area = text_ref_size ** 2

        if min_dim < text_ref_size * SEAL_MIN_TEXT_SIZE_MULTIPLIER:
            return False
        if region['area'] < text_area * SEAL_MIN_AREA_VS_TEXT_MULTIPLIER:
            return False
        return True

    def _region_mask(self, h, w, pixels):
        mask = np.zeros((h, w), dtype=bool)
        for y, x in pixels:
            mask[y, x] = True
        return mask

    def _position_label(self, cx, cy, width, height):
        x_pos = '左' if cx < width * 0.4 else ('右' if cx > width * 0.6 else '中')
        y_pos = '上' if cy < height * 0.4 else ('下' if cy > height * 0.6 else '中')
        if x_pos == '中' and y_pos == '中':
            return '中部'
        return f'{y_pos}{x_pos}'.replace('中', '')

    def _assess_paste_confidence(self, rgb, red_mask, regions, ps_edited, ps_confidence, ela_analysis, is_jpeg, total_pixels):
        factors = []
        score = 0.0

        if ps_edited and ps_confidence > 0:
            meta_score = min(25, ps_confidence * 0.3)
            score += meta_score
            factors.append(f'元数据PS痕迹(+{meta_score:.0f})')

        gray = np.mean(rgb, axis=2)
        error_map = ela_analysis['error_map'] if ela_analysis else None
        global_ela = float(np.mean(error_map)) if error_map is not None else 0.0

        best_boundary = 0.0
        best_inside = 0.0
        best_edge = 0.0
        best_uniformity = 0.0

        for region in regions:
            mask = region['pixel_mask']
            boundary, inside_ela, edge_grad, uniformity = self._region_paste_signals(
                mask, gray, error_map, global_ela, is_jpeg,
            )
            best_boundary = max(best_boundary, boundary)
            best_inside = max(best_inside, inside_ela)
            best_edge = max(best_edge, edge_grad)
            best_uniformity = max(best_uniformity, uniformity)

        if is_jpeg and error_map is not None:
            boundary_score = min(35, best_boundary * 35)
            inside_score = min(25, best_inside * 25)
            score += boundary_score + inside_score
            if boundary_score >= 10:
                factors.append(f'章缘ELA断层(+{boundary_score:.0f})')
            if inside_score >= 8:
                factors.append(f'章内ELA异常(+{inside_score:.0f})')

        edge_score = min(15, best_edge * 15)
        uniform_score = min(15, best_uniformity * 15)
        score += edge_score + uniform_score
        if edge_score >= 6:
            factors.append(f'章缘锐化边界(+{edge_score:.0f})')
        if uniform_score >= 6:
            factors.append(f'章面过于平整(+{uniform_score:.0f})')

        confidence = min(100, int(round(score)))
        risk = 'none'
        if confidence >= SEAL_PASTE_RISK_THRESHOLDS['high']:
            risk = 'high'
        elif confidence >= SEAL_PASTE_RISK_THRESHOLDS['medium']:
            risk = 'medium'
        elif confidence >= SEAL_PASTE_RISK_THRESHOLDS['low']:
            risk = 'low'

        return {'confidence': confidence, 'risk': risk, 'factors': factors}

    def _region_paste_signals(self, mask, gray, error_map, global_ela, is_jpeg):
        boundary_score = 0.0
        inside_score = 0.0
        edge_score = 0.0
        uniformity_score = 0.0

        if is_jpeg and error_map is not None:
            ring = self._boundary_ring(mask, radius=3)
            inside_vals = error_map[mask]
            ring_vals = error_map[ring] if np.any(ring) else np.array([])
            if inside_vals.size and ring_vals.size:
                inside_mean = float(np.mean(inside_vals))
                ring_mean = float(np.mean(ring_vals))
                ratio = inside_mean / (ring_mean + 1e-6)
                diff = abs(inside_mean - ring_mean)
                if ratio > 1.6 or ratio < 0.55:
                    boundary_score = min(1.0, diff / 12.0)
                if inside_mean > max(global_ela * 1.4, 8.0):
                    inside_score = min(1.0, (inside_mean - global_ela) / 15.0)

        edge_mask = self._boundary_ring(mask, radius=1)
        if np.any(edge_mask):
            gy, gx = np.gradient(gray)
            grad = np.sqrt(gx ** 2 + gy ** 2)
            edge_mean = float(np.mean(grad[edge_mask]))
            surround = self._boundary_ring(mask, radius=5) & ~mask
            surround_mean = float(np.mean(grad[surround])) if np.any(surround) else edge_mean
            if surround_mean > 0 and edge_mean / surround_mean > 1.35:
                edge_score = min(1.0, (edge_mean / surround_mean - 1.0) / 0.8)

        if np.any(mask):
            local_std = float(np.std(gray[mask]))
            if local_std < 12:
                uniformity_score = min(1.0, (12 - local_std) / 12.0)

        return boundary_score, inside_score, edge_score, uniformity_score

    def _boundary_ring(self, mask, radius=2):
        h, w = mask.shape
        ring = np.zeros_like(mask, dtype=bool)
        coords = np.argwhere(mask)
        if coords.size == 0:
            return ring
        for y, x in coords:
            for dy in range(-radius, radius + 1):
                for dx in range(-radius, radius + 1):
                    if dy == 0 and dx == 0:
                        continue
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < h and 0 <= nx < w and not mask[ny, nx]:
                        ring[ny, nx] = True
        return ring
