"""
ELA (Error Level Analysis) 检测模块
支持 JPEG 质量自适应、连通域分析、区域差异性分析（单据模式）
"""
import io
import numpy as np
from PIL import Image

from config.photo_check_config import (
    ELA_DEFAULT_QUALITY,
    ELA_QUALITY_SEARCH_MIN,
    ELA_QUALITY_SEARCH_MAX,
    ELA_MAX_ANALYSIS_EDGE,
    ELA_RELATIVE_THRESHOLD,
    ELA_ABSOLUTE_THRESHOLD,
    ELA_SCORE_HIGH_MIN,
    ELA_SCORE_HIGH_MAX,
    ELA_SCORE_OVERCOMPRESSED,
    ELA_CONNECTED_REGION_MIN_RATIO,
    ELA_MODES,
    DEFAULT_ELA_MODE,
    ELA_AUTO_FALLBACK_MODE,
    SENSITIVITY_MODES,
    DEFAULT_SENSITIVITY,
    ELA_MULTI_QUALITY_LEVELS,
    ELA_MULTI_QUALITY_CV_PERCENTILE,
    ELA_MULTI_QUALITY_DIVERGENCE_RATIO,
    ELA_MULTI_QUALITY_REGIONAL_HIGH,
    ELA_MULTI_QUALITY_REGIONAL_MEDIUM,
)


class ELADetector:
    def __init__(
        self,
        quality=None,
        threshold=None,
        absolute_threshold=None,
        sensitivity=DEFAULT_SENSITIVITY,
        ela_mode=DEFAULT_ELA_MODE,
    ):
        self.base_quality = quality or ELA_DEFAULT_QUALITY
        self.sensitivity = sensitivity if sensitivity in SENSITIVITY_MODES else DEFAULT_SENSITIVITY
        self.requested_ela_mode = ela_mode if (ela_mode in ELA_MODES or ela_mode == 'auto') else DEFAULT_ELA_MODE
        self.ela_mode = self._normalize_ela_mode(self.requested_ela_mode)
        self._apply_thresholds()

    @staticmethod
    def _normalize_ela_mode(ela_mode):
        if ela_mode in ELA_MODES:
            return ela_mode
        return ELA_AUTO_FALLBACK_MODE

    def _mode_config(self):
        return ELA_MODES[self._normalize_ela_mode(self.ela_mode)]

    def _apply_thresholds(self):
        mode = SENSITIVITY_MODES[self.sensitivity]
        scale = mode['ela_threshold_scale']
        self.threshold = ELA_RELATIVE_THRESHOLD * scale
        self.absolute_threshold = ELA_ABSOLUTE_THRESHOLD * scale
        ela_cfg = self._mode_config()
        base_ratio = ela_cfg['connected_region_min_ratio']
        self.region_min_ratio = base_ratio * mode['ela_region_scale']

    def set_sensitivity(self, sensitivity):
        if sensitivity in SENSITIVITY_MODES:
            self.sensitivity = sensitivity
            self._apply_thresholds()

    def set_ela_mode(self, ela_mode):
        if ela_mode in ELA_MODES:
            self.ela_mode = ela_mode
            self._apply_thresholds()
        elif ela_mode == 'auto':
            self.requested_ela_mode = 'auto'
            self.ela_mode = ELA_AUTO_FALLBACK_MODE
            self._apply_thresholds()

    def prepare_analysis(self, image_path):
        original = Image.open(image_path)
        if original.mode != 'RGB':
            original = original.convert('RGB')

        scale_factor = 1.0
        analysis_image = original
        max_edge = max(original.size)
        if max_edge > ELA_MAX_ANALYSIS_EDGE:
            scale_factor = ELA_MAX_ANALYSIS_EDGE / max_edge
            new_size = (
                int(original.size[0] * scale_factor),
                int(original.size[1] * scale_factor),
            )
            analysis_image = original.resize(new_size, Image.Resampling.LANCZOS)

        estimated_quality = self._estimate_jpeg_quality(analysis_image)
        ela_quality = min(estimated_quality, 95)
        original_array = np.array(analysis_image, dtype=np.float32)
        resaved_array = self._resave_jpeg_array(analysis_image, ela_quality)
        error_array = np.abs(original_array - resaved_array)
        error_map = np.max(error_array, axis=2)

        return {
            'analysis_image': analysis_image,
            'original_array': original_array,
            'error_array': error_array,
            'error_map': error_map,
            'scale_factor': scale_factor,
            'ela_quality': ela_quality,
            'estimated_quality': estimated_quality,
        }

    def evaluate_analysis(self, analysis):
        original_array = analysis['original_array']
        error_array = analysis['error_array']
        error_map = analysis['error_map']
        scale_factor = analysis['scale_factor']
        ela_quality = analysis['ela_quality']
        estimated_quality = analysis['estimated_quality']
        ela_cfg = self._mode_config()

        max_error = float(np.max(error_array))
        mean_error = float(np.mean(error_array))
        error_std = float(np.std(error_array))

        anomaly_pixels = self._build_anomaly_mask(original_array, error_array, error_map)
        total_pixels = anomaly_pixels.size
        anomaly_pixel_count = int(np.sum(anomaly_pixels))
        anomaly_percentage = float(anomaly_pixel_count / total_pixels) if total_pixels > 0 else 0.0

        region_sizes = self._connected_region_sizes(anomaly_pixels)
        largest_region = max(region_sizes) if region_sizes else 0
        largest_region_ratio = largest_region / total_pixels if total_pixels > 0 else 0.0
        significant_regions = [
            s for s in region_sizes
            if s / total_pixels >= self.region_min_ratio
        ] if total_pixels > 0 else []
        has_significant_region = len(significant_regions) > 0

        regional = self._analyze_regional(error_map, original_array, ela_cfg)
        multi_quality = self._analyze_multi_quality(analysis['analysis_image'], original_array, ela_cfg)

        anomaly_score = min(1.0,
            anomaly_percentage * 3
            + (max_error / 255.0) * 0.4
            + min(1.0, error_std / 10.0) * 0.3
            + (largest_region_ratio * 2 if has_significant_region else 0)
            + (min(0.25, regional['regional_ratio'] / 30.0) if regional['has_regional_anomaly'] else 0)
            + (min(0.15, multi_quality['multi_quality_score'] / 100.0) if multi_quality['multi_quality_anomaly'] else 0)
        )
        anomaly_score_percent = anomaly_score * 100

        global_anomaly, global_confidence = self._judge_global_anomaly(
            anomaly_score_percent,
            anomaly_percentage,
            max_error,
            error_std,
            has_significant_region,
            largest_region_ratio,
        )
        has_anomaly, confidence = self._combine_judgement(
            global_anomaly, global_confidence, regional, multi_quality,
        )

        return {
            'has_anomaly': bool(has_anomaly),
            'anomaly_score': float(anomaly_score),
            'anomaly_score_percent': float(anomaly_score_percent),
            'confidence': confidence,
            'max_error': max_error,
            'mean_error': mean_error,
            'anomaly_percentage': float(anomaly_percentage * 100),
            'anomaly_pixel_count': anomaly_pixel_count,
            'total_pixel_count': int(total_pixels),
            'error_std': error_std,
            'threshold_used': float(self.threshold),
            'absolute_threshold_used': float(self.absolute_threshold),
            'adaptive_threshold_used': float(regional.get('adaptive_threshold', 0)),
            'estimated_jpeg_quality': int(estimated_quality),
            'ela_quality_used': int(ela_quality),
            'ela_mode': self.ela_mode,
            'region_count': len(region_sizes),
            'significant_region_count': len(significant_regions),
            'largest_region_ratio': round(largest_region_ratio * 100, 4),
            'ela_regional_anomaly': regional['has_regional_anomaly'],
            'ela_regional_confidence': regional['confidence'],
            'ela_regional_ratio': regional['regional_ratio'],
            'ela_hotspot_count': regional['hotspot_count'],
            'ela_hotspot_positions': regional['hotspot_positions'],
            'ela_zone_top_mean': regional['zone_top_mean'],
            'ela_zone_middle_mean': regional['zone_middle_mean'],
            'analysis_scaled': scale_factor < 1.0,
            'analysis_scale_factor': round(scale_factor, 4),
            'multi_quality_anomaly': multi_quality['multi_quality_anomaly'],
            'multi_quality_score': multi_quality['multi_quality_score'],
            'multi_quality_confidence': multi_quality['multi_quality_confidence'],
            'multi_quality_suspicious_pct': multi_quality['multi_quality_suspicious_pct'],
            'multi_quality_regional_ratio': multi_quality['multi_quality_regional_ratio'],
            'multi_quality_qualities': multi_quality['multi_quality_qualities'],
        }

    def perform_ela(self, image_path):
        try:
            analysis = self.prepare_analysis(image_path)
            return self.evaluate_analysis(analysis)
        except Exception as e:
            return self._empty_result(error=str(e))

    def _empty_result(self, error=None):
        result = {
            'has_anomaly': False,
            'anomaly_score': 0.0,
            'anomaly_score_percent': 0.0,
            'confidence': 'low',
            'max_error': 0.0,
            'mean_error': 0.0,
            'anomaly_percentage': 0.0,
            'anomaly_pixel_count': 0,
            'total_pixel_count': 0,
            'error_std': 0.0,
            'estimated_jpeg_quality': ELA_DEFAULT_QUALITY,
            'ela_quality_used': ELA_DEFAULT_QUALITY,
            'ela_mode': self.ela_mode,
            'region_count': 0,
            'significant_region_count': 0,
            'largest_region_ratio': 0.0,
            'ela_regional_anomaly': False,
            'ela_regional_confidence': 'low',
            'ela_regional_ratio': 0.0,
            'ela_hotspot_count': 0,
            'ela_hotspot_positions': [],
            'ela_zone_top_mean': 0.0,
            'ela_zone_middle_mean': 0.0,
            'adaptive_threshold_used': 0.0,
            'multi_quality_anomaly': False,
            'multi_quality_score': 0.0,
            'multi_quality_confidence': 'low',
            'multi_quality_suspicious_pct': 0.0,
            'multi_quality_regional_ratio': 0.0,
            'multi_quality_qualities': list(ELA_MULTI_QUALITY_LEVELS),
        }
        if error:
            result['error'] = error
        return result

    def _analyze_multi_quality(self, analysis_image, original_array, ela_cfg):
        """多质量 ELA 交叉：仅在部分 JPEG 质量档下突亮的区域更可疑"""
        qualities = list(ELA_MULTI_QUALITY_LEVELS)
        rgb = analysis_image.convert('RGB')
        base_array = np.array(rgb, dtype=np.float32)
        error_maps = []

        for quality in qualities:
            resaved = self._resave_jpeg_array(rgb, quality)
            error_maps.append(np.max(np.abs(base_array - resaved), axis=2))

        stack = np.stack(error_maps, axis=0)
        std_map = np.std(stack, axis=0)
        mean_map = np.mean(stack, axis=0)
        cv_map = std_map / (mean_map + 1e-3)
        max_map = np.max(stack, axis=0)
        min_map = np.min(stack, axis=0)
        ratio_map = max_map / (min_map + 1e-3)

        content_mask = self._content_mask(original_array) if ela_cfg['use_content_mask'] else np.ones(cv_map.shape, dtype=bool)
        cv_values = cv_map[content_mask] if np.any(content_mask) else cv_map.flatten()
        cv_threshold = (
            float(np.percentile(cv_values, ELA_MULTI_QUALITY_CV_PERCENTILE))
            if cv_values.size else 0.0
        )

        suspicious = (
            (cv_map > cv_threshold)
            & (ratio_map > ELA_MULTI_QUALITY_DIVERGENCE_RATIO)
            & content_mask
        )
        content_pixels = int(np.sum(content_mask))
        suspicious_count = int(np.sum(suspicious))
        suspicious_pct = float(suspicious_count / content_pixels * 100) if content_pixels > 0 else 0.0

        regional_ratio = self._grid_regional_ratio(cv_map, content_mask, ela_cfg)

        confidence = 'low'
        has_anomaly = False
        if regional_ratio >= ELA_MULTI_QUALITY_REGIONAL_HIGH and suspicious_pct >= 0.05:
            has_anomaly = True
            confidence = 'high'
        elif regional_ratio >= ELA_MULTI_QUALITY_REGIONAL_MEDIUM and suspicious_pct >= 0.02:
            has_anomaly = True
            confidence = 'medium'
        elif suspicious_pct >= 0.08 and regional_ratio >= 2.0:
            has_anomaly = True
            confidence = 'medium'

        score = min(100.0, suspicious_pct * 8 + regional_ratio * 6)

        return {
            'multi_quality_anomaly': has_anomaly,
            'multi_quality_score': round(score, 2),
            'multi_quality_confidence': confidence,
            'multi_quality_suspicious_pct': round(suspicious_pct, 4),
            'multi_quality_regional_ratio': round(regional_ratio, 2),
            'multi_quality_qualities': qualities,
        }

    def _grid_regional_ratio(self, value_map, content_mask, ela_cfg):
        h, w = value_map.shape
        rows, cols = ela_cfg['grid_rows'], ela_cfg['grid_cols']
        if content_mask is not None:
            work_map = np.where(content_mask, value_map, 0.0)
        else:
            work_map = value_map

        rh = max(1, h // rows)
        cw = max(1, w // cols)
        grid_means = []

        for ri in range(rows):
            for ci in range(cols):
                patch = work_map[ri * rh:min((ri + 1) * rh, h), ci * cw:min((ci + 1) * cw, w)]
                if patch.size == 0:
                    continue
                grid_means.append(float(np.mean(patch)))

        if not grid_means:
            return 0.0

        median_mean = float(np.median(grid_means))
        max_mean = float(np.max(grid_means))
        return max_mean / (median_mean + 1e-6)

    def _estimate_jpeg_quality(self, image):
        rgb = image.convert('RGB')
        original_array = np.array(rgb, dtype=np.float32)
        best_quality = self.base_quality
        best_error = float('inf')

        for quality in range(ELA_QUALITY_SEARCH_MIN, ELA_QUALITY_SEARCH_MAX + 1, 5):
            resaved = self._resave_jpeg_array(rgb, quality)
            mean_err = float(np.mean(np.abs(original_array - resaved)))
            if mean_err < best_error:
                best_error = mean_err
                best_quality = quality

        refine_min = max(ELA_QUALITY_SEARCH_MIN, best_quality - 4)
        refine_max = min(ELA_QUALITY_SEARCH_MAX, best_quality + 4)
        for quality in range(refine_min, refine_max + 1):
            resaved = self._resave_jpeg_array(rgb, quality)
            mean_err = float(np.mean(np.abs(original_array - resaved)))
            if mean_err < best_error:
                best_error = mean_err
                best_quality = quality

        return best_quality

    def _resave_jpeg_array(self, image, quality):
        buffer = io.BytesIO()
        image.convert('RGB').save(buffer, format='JPEG', quality=quality)
        buffer.seek(0)
        return np.array(Image.open(buffer), dtype=np.float32)

    def _content_mask(self, original_array):
        gray = np.mean(original_array, axis=2)
        return gray < 245

    def _build_anomaly_mask(self, original_array, error_array, error_map):
        ela_cfg = self._mode_config()
        content_mask = self._content_mask(original_array) if ela_cfg['use_content_mask'] else np.ones(error_map.shape, dtype=bool)

        percentile = ela_cfg['adaptive_percentile']
        content_errors = error_map[content_mask]
        if content_errors.size > 0:
            adaptive_threshold = max(2.5, float(np.percentile(content_errors, percentile)))
        else:
            adaptive_threshold = max(2.5, float(np.percentile(error_map, percentile)))

        adaptive_anomaly = (error_map > adaptive_threshold) & content_mask

        max_channel_absolute_error = np.max(error_array, axis=2)
        absolute_anomaly = (max_channel_absolute_error > self.absolute_threshold) & content_mask

        bright_mask_3d = original_array > 50
        bright_mask_2d = np.all(bright_mask_3d, axis=2)
        relative_error = np.zeros_like(error_array)

        if np.any(bright_mask_3d):
            bright_original = original_array[bright_mask_3d]
            bright_error = error_array[bright_mask_3d]
            relative_error[bright_mask_3d] = bright_error / (bright_original + 1)

        dark_mask_3d = ~bright_mask_3d
        if np.any(dark_mask_3d):
            relative_error[dark_mask_3d] = error_array[dark_mask_3d] / 255.0

        max_channel_relative_error = np.max(relative_error, axis=2)
        relative_anomaly = (max_channel_relative_error > self.threshold) & bright_mask_2d & content_mask

        if ela_cfg['use_content_mask']:
            return adaptive_anomaly | relative_anomaly
        return absolute_anomaly | relative_anomaly | adaptive_anomaly

    def _analyze_regional(self, error_map, original_array, ela_cfg):
        h, w = error_map.shape
        rows, cols = ela_cfg['grid_rows'], ela_cfg['grid_cols']
        content_mask = self._content_mask(original_array) if ela_cfg['use_content_mask'] else None

        if content_mask is not None:
            work_map = np.where(content_mask, error_map, 0.0)
        else:
            work_map = error_map

        rh = max(1, h // rows)
        cw = max(1, w // cols)
        grid_means = []
        grid_cells = []

        margin_r = max(1, int(rows * ela_cfg['edge_margin_ratio']))
        margin_c = max(1, int(cols * ela_cfg['edge_margin_ratio']))

        for ri in range(rows):
            for ci in range(cols):
                patch = work_map[ri * rh:min((ri + 1) * rh, h), ci * cw:min((ci + 1) * cw, w)]
                if patch.size == 0:
                    continue
                mean_val = float(np.mean(patch))
                is_edge = ri < margin_r or ri >= rows - margin_r or ci < margin_c or ci >= cols - margin_c
                grid_means.append(mean_val)
                grid_cells.append({
                    'mean': mean_val,
                    'row': ri,
                    'col': ci,
                    'is_edge': is_edge,
                })

        if not grid_means:
            return self._empty_regional()

        median_mean = float(np.median(grid_means))
        max_mean = float(np.max(grid_means))
        regional_ratio = max_mean / (median_mean + 1e-6)

        hotspot_multiplier = ela_cfg['hotspot_multiplier']
        hotspots = [
            cell for cell in grid_cells
            if not cell['is_edge'] and cell['mean'] > median_mean * hotspot_multiplier
        ]
        hotspot_positions = [self._grid_position(cell['row'], cell['col'], rows, cols) for cell in hotspots]
        hotspot_positions = list(dict.fromkeys(hotspot_positions))

        zone_top = work_map[:h // 4, :]
        zone_mid = work_map[h // 4:3 * h // 4, :]
        zone_top_mean = float(np.mean(zone_top)) if zone_top.size else 0.0
        zone_mid_mean = float(np.mean(zone_mid)) if zone_mid.size else 0.0
        zone_skew = zone_top_mean > zone_mid_mean * ela_cfg['zone_skew_ratio']

        content_errors = work_map[work_map > 0]
        adaptive_threshold = float(np.percentile(content_errors, ela_cfg['adaptive_percentile'])) if content_errors.size else 0.0

        confidence = 'low'
        has_regional_anomaly = False

        if regional_ratio >= ela_cfg['regional_ratio_high'] and len(hotspots) >= 1:
            has_regional_anomaly = True
            confidence = 'high'
        elif regional_ratio >= ela_cfg['regional_ratio_medium'] and len(hotspots) >= 1:
            has_regional_anomaly = True
            confidence = 'medium'
        elif regional_ratio >= ela_cfg['regional_ratio_low'] and (len(hotspots) >= 1 or zone_skew):
            has_regional_anomaly = True
            confidence = 'medium' if zone_skew and len(hotspots) >= 1 else 'low'
        elif zone_skew and len(hotspots) >= 1:
            has_regional_anomaly = True
            confidence = 'medium'

        return {
            'has_regional_anomaly': has_regional_anomaly,
            'confidence': confidence,
            'regional_ratio': round(regional_ratio, 2),
            'hotspot_count': len(hotspots),
            'hotspot_positions': hotspot_positions,
            'zone_top_mean': round(zone_top_mean, 3),
            'zone_middle_mean': round(zone_mid_mean, 3),
            'adaptive_threshold': round(adaptive_threshold, 3),
        }

    def _empty_regional(self):
        return {
            'has_regional_anomaly': False,
            'confidence': 'low',
            'regional_ratio': 0.0,
            'hotspot_count': 0,
            'hotspot_positions': [],
            'zone_top_mean': 0.0,
            'zone_middle_mean': 0.0,
            'adaptive_threshold': 0.0,
        }

    def _grid_position(self, row, col, rows, cols):
        y_label = '上' if row < rows / 3 else ('下' if row >= rows * 2 / 3 else '中')
        x_label = '左' if col < cols / 3 else ('右' if col >= cols * 2 / 3 else '中')
        if y_label == '中' and x_label == '中':
            return '中部'
        if y_label == '中':
            return x_label
        if x_label == '中':
            return y_label
        return f'{y_label}{x_label}'

    def _connected_region_sizes(self, mask):
        h, w = mask.shape
        visited = np.zeros((h, w), dtype=bool)
        sizes = []

        for y in range(h):
            for x in range(w):
                if not mask[y, x] or visited[y, x]:
                    continue
                stack = [(y, x)]
                size = 0
                while stack:
                    cy, cx = stack.pop()
                    if cy < 0 or cy >= h or cx < 0 or cx >= w:
                        continue
                    if visited[cy, cx] or not mask[cy, cx]:
                        continue
                    visited[cy, cx] = True
                    size += 1
                    stack.extend([(cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)])
                if size > 0:
                    sizes.append(size)
        return sizes

    def _judge_global_anomaly(
        self,
        score_percent,
        anomaly_ratio,
        max_error,
        error_std,
        has_significant_region,
        largest_region_ratio,
    ):
        if ELA_SCORE_HIGH_MIN <= score_percent <= ELA_SCORE_HIGH_MAX and has_significant_region:
            return True, 'high'

        if score_percent > ELA_SCORE_OVERCOMPRESSED:
            if has_significant_region and error_std > 3.0:
                return True, 'medium'
            if anomaly_ratio > 0.01 and largest_region_ratio >= self.region_min_ratio:
                return True, 'low'
            return False, 'low'

        if score_percent < ELA_SCORE_HIGH_MIN:
            if anomaly_ratio > 0.02 and has_significant_region:
                return True, 'medium'
            if max_error > (255 * self.threshold) and has_significant_region:
                return True, 'medium'
            return False, 'low'

        if has_significant_region:
            return True, 'medium'
        return False, 'low'

    def _combine_judgement(self, global_anomaly, global_confidence, regional, multi_quality=None):
        order = {'low': 1, 'medium': 2, 'high': 3}

        def pick_best(*pairs):
            best_level = 'low'
            any_true = False
            for flag, level in pairs:
                if flag:
                    any_true = True
                    if order.get(level, 0) > order.get(best_level, 0):
                        best_level = level
            return any_true, best_level

        mq = multi_quality or {}
        if global_anomaly or regional.get('has_regional_anomaly') or mq.get('multi_quality_anomaly'):
            return pick_best(
                (global_anomaly, global_confidence),
                (regional.get('has_regional_anomaly'), regional.get('confidence', 'low')),
                (mq.get('multi_quality_anomaly'), mq.get('multi_quality_confidence', 'low')),
            )
        return False, 'low'

    def detect_anomaly(self, image_path):
        result = self.perform_ela(image_path)
        return result.get('has_anomaly', False)
