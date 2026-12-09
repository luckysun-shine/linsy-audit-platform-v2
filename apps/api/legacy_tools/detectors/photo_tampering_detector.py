import subprocess
import json
import os
import sys
from pathlib import Path
from datetime import datetime
from detectors.ela_detector import ELADetector
from detectors.seal_detector import SealDetector
from config.exiftool_config import ExifToolConfig
from config.photo_check_config import (
    PS_STRONG_KEYWORDS,
    PS_MEDIUM_KEYWORDS,
    RISK_THRESHOLDS,
    METADATA_STRIPPED_MIN_FILE_SIZE,
    METADATA_STRIPPED_MAX_TAGS,
    METADATA_SYSTEM_PREFIXES,
    SENSITIVITY_MODES,
    DEFAULT_SENSITIVITY,
    DEFAULT_ELA_MODE,
    ELA_MODES,
)
from utils.ela_heatmap import build_heatmap_id, save_heatmap, save_original_preview
from utils.image_type_classifier import classify_image_type

if sys.platform == 'win32':
    if hasattr(sys.stdout, 'reconfigure'):
        try:
            sys.stdout.reconfigure(encoding='utf-8', errors='replace')
            sys.stderr.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass


class PhotoTamperingDetector:
    def __init__(self, exiftool_path=None, sensitivity=DEFAULT_SENSITIVITY, ela_mode=DEFAULT_ELA_MODE):
        if exiftool_path is None:
            exiftool_path = ExifToolConfig.get_exiftool_path()
        self.exiftool = exiftool_path
        self.sensitivity = sensitivity if sensitivity in SENSITIVITY_MODES else DEFAULT_SENSITIVITY
        self.ela_mode = ela_mode if (ela_mode in ELA_MODES or ela_mode == 'auto') else DEFAULT_ELA_MODE
        self.ela_detector = ELADetector(sensitivity=self.sensitivity, ela_mode=self.ela_mode)
        self.seal_detector = SealDetector()

    def set_sensitivity(self, sensitivity):
        if sensitivity in SENSITIVITY_MODES:
            self.sensitivity = sensitivity
            self.ela_detector.set_sensitivity(sensitivity)

    def set_ela_mode(self, ela_mode):
        if ela_mode in ELA_MODES:
            self.ela_mode = ela_mode
            self.ela_detector.set_ela_mode(ela_mode)

    def _resolve_ela_mode(self, file_path, metadata, ela_mode=None):
        """自动或手动解析每张图应使用的 ELA 模式"""
        requested = ela_mode or self.ela_mode or DEFAULT_ELA_MODE
        if requested == 'auto':
            type_info = classify_image_type(file_path, metadata)
            return type_info, type_info['ela_mode'], True
        if requested in ELA_MODES:
            manual_type = 'photo' if requested == 'general' else 'screenshot'
            type_info = {
                'image_type': manual_type,
                'image_type_resolved': manual_type,
                'image_type_label': '拍照' if manual_type == 'photo' else '截图/回单',
                'image_type_confidence': 100,
                'ela_mode': requested,
                'image_type_signals': ['手动指定ELA模式'],
            }
            return type_info, requested, False
        type_info = classify_image_type(file_path, metadata)
        return type_info, type_info['ela_mode'], True

    def _sensitivity_config(self):
        return SENSITIVITY_MODES.get(self.sensitivity, SENSITIVITY_MODES[DEFAULT_SENSITIVITY])

    def _effective_risk_thresholds(self):
        offset = self._sensitivity_config()['risk_offset']
        return {k: max(0, v + offset) for k, v in RISK_THRESHOLDS.items()}

    def extract_metadata(self, file_path):
        """提取 ExifTool 全量元数据（-a -G1）"""
        file_path_str = str(file_path)
        cmd = [self.exiftool, '-charset', 'utf8', '-j', '-a', '-G1', file_path_str]

        try:
            env = os.environ.copy()
            if sys.platform == 'win32':
                env['PYTHONIOENCODING'] = 'utf-8'

            result = subprocess.run(
                cmd, capture_output=True, timeout=15, shell=False, env=env,
            )

            if result.returncode == 0 and result.stdout:
                decoded_output = self._decode_exiftool_output(result.stdout)
                if decoded_output:
                    json_data = json.loads(decoded_output)
                    if isinstance(json_data, list) and json_data:
                        return json_data[0]
                    if isinstance(json_data, dict):
                        return json_data
        except subprocess.TimeoutExpired:
            pass
        except Exception:
            pass
        return None

    def _decode_exiftool_output(self, raw_bytes):
        encodings = ['utf-8', 'gbk', 'gb2312', 'latin-1', 'cp1252', 'utf-8-sig']
        for encoding in encodings:
            try:
                decoded = raw_bytes.decode(encoding, errors='replace').strip()
                if decoded.startswith('[') or decoded.startswith('{'):
                    if decoded.startswith('\ufeff'):
                        decoded = decoded[1:]
                    return decoded
            except (UnicodeDecodeError, AttributeError):
                continue
        return raw_bytes.decode('utf-8', errors='replace').strip()

    def detect_ps_editing(self, metadata):
        """检测 PS / 后期软件编辑痕迹"""
        evidence = []
        confidence = 0
        risk = 'none'
        ps_threshold = self._sensitivity_config()['ps_confidence_threshold']

        photoshop_tags = self._get_photoshop_tags(metadata)
        if photoshop_tags:
            for key, value in photoshop_tags.items():
                short_key = key.split(':', 1)[-1]
                evidence.append(self._make_evidence(
                    'photoshop_tag', 'high',
                    f'Photoshop 图像资源: {short_key}={value}',
                    key,
                ))
            confidence += 70
            risk = 'high'

        software = self._get_field(metadata, ['Software', 'EXIF:Software', 'IFD0:Software'])
        creator_tool = self._get_field(metadata, ['CreatorTool', 'XMP:CreatorTool'])
        history = self._get_field(metadata, [
            'History', 'XMP:History', 'XMP:Photoshop:History',
        ])
        derived_from = self._get_field(metadata, [
            'DerivedFrom', 'XMP:DerivedFrom', 'XMP:DocumentAncestors',
        ])

        if software:
            sw_lower = software.lower()
            if any(kw in sw_lower for kw in PS_STRONG_KEYWORDS):
                evidence.append(self._make_evidence(
                    'ps_software', 'high', f'编辑软件: {software}', 'Software',
                ))
                confidence += 50
                risk = 'high'
            elif any(kw in sw_lower for kw in PS_MEDIUM_KEYWORDS):
                evidence.append(self._make_evidence(
                    'post_processing', 'low', f'后期软件: {software}', 'Software',
                ))
                confidence += 25
                if risk == 'none':
                    risk = 'low'

        if creator_tool:
            tool_lower = creator_tool.lower()
            if any(kw in tool_lower for kw in PS_STRONG_KEYWORDS):
                evidence.append(self._make_evidence(
                    'ps_creator_tool', 'high', f'创建工具: {creator_tool}', 'CreatorTool',
                ))
                confidence += 45
                risk = 'high'
            elif any(kw in tool_lower for kw in PS_MEDIUM_KEYWORDS):
                evidence.append(self._make_evidence(
                    'post_processing', 'low', f'创建工具: {creator_tool}', 'CreatorTool',
                ))
                confidence += 20
                if risk == 'none':
                    risk = 'low'

        if history:
            evidence.append(self._make_evidence(
                'edit_history', 'high', '存在 Photoshop 编辑历史记录', 'History',
            ))
            confidence += 40
            risk = 'high'

        if derived_from:
            evidence.append(self._make_evidence(
                'derived_from', 'medium', f'文档来源链: {derived_from}', 'DerivedFrom',
            ))
            confidence += 30
            if risk in ('none', 'low'):
                risk = 'medium'

        iptc_digest = self._get_field(metadata, [
            'CurrentIPTCDigest', 'File:CurrentIPTCDigest',
        ])
        if iptc_digest and not photoshop_tags:
            evidence.append(self._make_evidence(
                'iptc_digest', 'medium', f'IPTC 摘要块: {iptc_digest}', 'CurrentIPTCDigest',
            ))
            confidence += 35
            if risk in ('none', 'low'):
                risk = 'medium'

        confidence = min(confidence, 100)
        is_ps_edited = risk in ('medium', 'high') or confidence > ps_threshold

        return {
            'is_ps_edited': is_ps_edited,
            'confidence': confidence,
            'risk': risk,
            'evidence': evidence,
        }

    def detect_metadata_stripped(self, metadata, file_size):
        if not metadata or file_size < METADATA_STRIPPED_MIN_FILE_SIZE:
            return False, []

        meaningful_tags = []
        for key, value in metadata.items():
            if not value or key == 'SourceFile':
                continue
            if any(key.startswith(prefix) for prefix in METADATA_SYSTEM_PREFIXES):
                continue
            if key.startswith('File:File') or key in ('File:FileName', 'File:Directory'):
                continue
            meaningful_tags.append(key)

        if len(meaningful_tags) <= METADATA_STRIPPED_MAX_TAGS:
            evidence = [self._make_evidence(
                'metadata_stripped', 'medium',
                f'元数据极少（仅 {len(meaningful_tags)} 个有效标签），无法排除篡改',
                'metadata',
            )]
            return True, evidence
        return False, []

    def _compute_overall_risk(
        self, ps_result, ela_anomaly, ela_confidence, extra_flags, seal_result=None, multi_quality=None,
    ):
        thresholds = self._effective_risk_thresholds()
        ps_score = ps_result.get('confidence', 0)
        ela_scores = {'high': 60, 'medium': 40, 'low': 20}
        ela_score = ela_scores.get(ela_confidence, 0) if ela_anomaly else 0
        mq = multi_quality or {}
        if mq.get('multi_quality_anomaly'):
            mq_scores = {'high': 35, 'medium': 22, 'low': 12}
            ela_score = max(ela_score, mq_scores.get(mq.get('multi_quality_confidence', 'low'), 0))
        seal_paste_score = 0
        seal_paste_risk = 'none'
        if seal_result and seal_result.get('has_seal'):
            seal_paste_score = seal_result.get('seal_ps_paste_confidence', 0)
            seal_paste_risk = seal_result.get('seal_ps_paste_risk', 'none')

        base_score = max(ps_score, ela_score, seal_paste_score)
        hit_count = sum([
            ps_result.get('is_ps_edited', False),
            ela_anomaly,
            mq.get('multi_quality_anomaly', False),
            extra_flags,
            seal_paste_risk in ('high', 'medium'),
        ])
        stacking = min(10, max(0, hit_count - 1) * 5)
        overall_score = min(100, base_score + stacking)

        ps_risk = ps_result.get('risk', 'none')
        if (
            ps_risk == 'high' or ela_confidence == 'high' or seal_paste_risk == 'high'
            or overall_score >= thresholds['high']
        ):
            overall_risk = 'high'
        elif (
            ps_risk == 'medium' or ela_confidence == 'medium' or seal_paste_risk == 'medium'
            or extra_flags or overall_score >= thresholds['medium']
        ):
            overall_risk = 'medium'
        elif ps_risk == 'low' or ela_anomaly or seal_paste_risk == 'low' or overall_score >= thresholds['low']:
            overall_risk = 'low'
        else:
            overall_risk = 'none'

        if extra_flags and overall_risk == 'none':
            overall_risk = 'medium'

        return overall_risk, overall_score

    def _is_jpeg_content(self, file_path, metadata=None):
        if metadata:
            file_type = self._get_field(metadata, ['FileType', 'File:FileType', 'MIMEType', 'File:MIMEType'])
            if file_type:
                ft_lower = file_type.lower()
                if 'jpeg' in ft_lower or 'jpg' in ft_lower:
                    return True

        try:
            with open(file_path, 'rb') as f:
                return f.read(3) == b'\xff\xd8\xff'
        except Exception:
            return False

    def _extension_mismatch(self, file_path, metadata):
        if not metadata:
            return False, None
        ext = Path(file_path).suffix.lower().lstrip('.')
        file_type = self._get_field(metadata, ['FileType', 'File:FileType']) or ''
        mime = self._get_field(metadata, ['MIMEType', 'File:MIMEType']) or ''
        actual = (file_type + ' ' + mime).lower()

        ext_map = {
            'jpg': 'jpeg', 'jpeg': 'jpeg',
            'png': 'png', 'tiff': 'tiff', 'tif': 'tiff', 'bmp': 'bmp',
        }
        expected = ext_map.get(ext)
        if not expected:
            return False, None
        if expected == 'png' and 'jpeg' in actual:
            return True, f'扩展名 .{ext} 但实际为 JPEG'
        if expected == 'jpeg' and 'png' in actual:
            return True, f'扩展名 .{ext} 但实际为 PNG'
        if expected in actual and ext not in actual:
            return True, f'扩展名 .{ext} 与实际类型 {file_type or mime} 不一致'
        return False, None

    def _empty_result_shell(self, display_name, display_path, file_size=0):
        return {
            'file_name': display_name,
            'file_path': display_path,
            'file_size': file_size,
            'software': '',
            'check_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'sensitivity': self.sensitivity,
            'ps_edited': False,
            'ps_confidence': 0,
            'ps_risk': 'none',
            'ela_anomaly': False,
            'ela_score': 0.0,
            'ela_anomaly_percentage': 0.0,
            'ela_applicable': False,
            'ela_quality_used': None,
            'ela_region_count': 0,
            'ela_largest_region_pct': 0.0,
            'ela_mode': self.ela_mode if self.ela_mode in ELA_MODES else 'document',
            'ela_mode_auto': True,
            'image_type': '',
            'image_type_resolved': '',
            'image_type_label': '',
            'image_type_confidence': 0,
            'ela_regional_anomaly': False,
            'ela_regional_ratio': 0.0,
            'ela_hotspot_count': 0,
            'ela_hotspot_positions': [],
            'multi_quality_anomaly': False,
            'multi_quality_score': 0.0,
            'multi_quality_confidence': 'low',
            'multi_quality_suspicious_pct': 0.0,
            'multi_quality_regional_ratio': 0.0,
            'ela_heatmap_id': None,
            'original_preview_id': None,
            'has_seal': False,
            'seal_count': 0,
            'seal_confidence': 0,
            'seal_positions': [],
            'seal_ps_paste_confidence': 0,
            'seal_ps_paste_risk': 'none',
            'metadata_stripped': False,
            'extension_mismatch': False,
            'overall_risk': 'none',
            'overall_score': 0,
            'evidence': '',
            'evidence_list': [],
        }

    def analyze_file(
        self, file_path, detect_ps=True, detect_ela=True, detect_seal=True,
        original_name=None, original_path=None, sensitivity=None, ela_mode=None,
        heatmap_dir=None, preview_dir=None,
    ):
        if sensitivity:
            self.set_sensitivity(sensitivity)

        try:
            file_path_obj = Path(file_path)
            display_name = original_name if original_name else file_path_obj.name
            display_path = original_path if original_path else str(file_path_obj)
            file_size = file_path_obj.stat().st_size
            result = self._empty_result_shell(display_name, display_path, file_size)

            metadata = self.extract_metadata(file_path)
            all_evidence = []

            type_info, resolved_ela_mode, is_auto = self._resolve_ela_mode(
                file_path, metadata, ela_mode=ela_mode,
            )
            self.set_ela_mode(resolved_ela_mode)
            result['image_type'] = type_info.get('image_type', '')
            result['image_type_resolved'] = type_info.get('image_type_resolved', '')
            result['image_type_label'] = type_info.get('image_type_label', '')
            result['image_type_confidence'] = type_info.get('image_type_confidence', 0)
            result['ela_mode'] = resolved_ela_mode
            result['ela_mode_auto'] = is_auto

            if not metadata:
                all_evidence.append(self._make_evidence(
                    'metadata_error', 'medium', '无法读取元数据，建议人工复核', 'metadata',
                ))
                result['evidence_list'] = all_evidence
                result['evidence'] = self._format_evidence(all_evidence)
                result['overall_risk'] = 'medium'
                result['overall_score'] = 30
                return result

            result['software'] = self._get_field(metadata, ['Software', 'EXIF:Software', 'IFD0:Software']) or ''

            metadata_stripped, strip_evidence = self.detect_metadata_stripped(metadata, file_size)
            result['metadata_stripped'] = metadata_stripped
            all_evidence.extend(strip_evidence)

            mismatch, mismatch_msg = self._extension_mismatch(file_path, metadata)
            result['extension_mismatch'] = mismatch
            if mismatch:
                all_evidence.append(self._make_evidence(
                    'extension_mismatch', 'medium', mismatch_msg, 'FileType',
                ))

            ps_result = {'is_ps_edited': False, 'confidence': 0, 'risk': 'none', 'evidence': []}
            if detect_ps:
                try:
                    ps_result = self.detect_ps_editing(metadata)
                    result['ps_edited'] = ps_result['is_ps_edited']
                    result['ps_confidence'] = ps_result['confidence']
                    result['ps_risk'] = ps_result['risk']
                    all_evidence.extend(ps_result['evidence'])
                except Exception as e:
                    print(f'PS检测错误 {file_path}: {e}')

            ela_anomaly = False
            ela_confidence_level = 'low'
            multi_quality_info = {}
            is_jpeg = self._is_jpeg_content(file_path, metadata)
            result['ela_applicable'] = is_jpeg
            ela_analysis = None

            if is_jpeg and (detect_ela or detect_seal):
                try:
                    ela_analysis = self.ela_detector.prepare_analysis(file_path)
                except Exception as e:
                    print(f'ELA预处理错误 {file_path}: {e}')

            if detect_ela and is_jpeg and ela_analysis:
                try:
                    ela_result = self.ela_detector.evaluate_analysis(ela_analysis)
                    ela_anomaly = ela_result.get('has_anomaly', False)
                    ela_confidence_level = ela_result.get('confidence', 'low')
                    result['ela_anomaly'] = ela_anomaly
                    result['ela_score'] = round(
                        ela_result.get('anomaly_score_percent', ela_result.get('anomaly_score', 0.0) * 100), 2,
                    )
                    result['ela_confidence'] = ela_confidence_level
                    result['ela_anomaly_percentage'] = round(ela_result.get('anomaly_percentage', 0.0), 2)
                    result['ela_quality_used'] = ela_result.get('ela_quality_used')
                    result['ela_estimated_quality'] = ela_result.get('estimated_jpeg_quality')
                    result['ela_region_count'] = ela_result.get('significant_region_count', 0)
                    result['ela_largest_region_pct'] = ela_result.get('largest_region_ratio', 0.0)
                    result['ela_mode'] = ela_result.get('ela_mode', self.ela_mode)
                    result['ela_regional_anomaly'] = ela_result.get('ela_regional_anomaly', False)
                    result['ela_regional_ratio'] = ela_result.get('ela_regional_ratio', 0.0)
                    result['ela_hotspot_count'] = ela_result.get('ela_hotspot_count', 0)
                    result['ela_hotspot_positions'] = ela_result.get('ela_hotspot_positions', [])
                    result['multi_quality_anomaly'] = ela_result.get('multi_quality_anomaly', False)
                    result['multi_quality_score'] = ela_result.get('multi_quality_score', 0.0)
                    result['multi_quality_confidence'] = ela_result.get('multi_quality_confidence', 'low')
                    result['multi_quality_suspicious_pct'] = ela_result.get('multi_quality_suspicious_pct', 0.0)
                    result['multi_quality_regional_ratio'] = ela_result.get('multi_quality_regional_ratio', 0.0)
                    multi_quality_info = {
                        'multi_quality_anomaly': result['multi_quality_anomaly'],
                        'multi_quality_confidence': result['multi_quality_confidence'],
                        'multi_quality_score': result['multi_quality_score'],
                    }

                    if ela_anomaly:
                        confidence_text = {'high': '高', 'medium': '中', 'low': '低'}.get(ela_confidence_level, '未知')
                        region_info = (
                            f', 显著区域:{result["ela_region_count"]}个'
                            f', 最大区域:{result["ela_largest_region_pct"]}%'
                        )
                        quality_info = f', ELA质量:{result["ela_quality_used"]}'
                        regional_info = ''
                        if result['ela_regional_anomaly']:
                            pos_text = '、'.join(result['ela_hotspot_positions']) or '未知'
                            regional_info = (
                                f', 局部异常:是, 区域比:{result["ela_regional_ratio"]}'
                                f', 热点:{result["ela_hotspot_count"]}处({pos_text})'
                            )
                        mode_label = '单据' if result['ela_mode'] == 'document' else '通用'
                        all_evidence.append(self._make_evidence(
                            'ela_anomaly',
                            ela_confidence_level if ela_confidence_level in ('high', 'medium') else 'low',
                            f'ELA异常[{mode_label}](分数:{result["ela_score"]}%, 置信度:{confidence_text}'
                            f', 异常像素:{result["ela_anomaly_percentage"]}%'
                            f'{region_info}{regional_info}{quality_info})',
                            'ELA',
                        ))
                    if result.get('multi_quality_anomaly'):
                        mq_conf = result.get('multi_quality_confidence', 'low')
                        conf_text = {'high': '高', 'medium': '中', 'low': '低'}.get(mq_conf, '低')
                        all_evidence.append(self._make_evidence(
                            'ela_multi_quality',
                            mq_conf if mq_conf in ('high', 'medium') else 'low',
                            (
                                f'多质量ELA交叉异常(分数:{result["multi_quality_score"]}, 置信度:{conf_text}'
                                f', 可疑像素:{result["multi_quality_suspicious_pct"]}%'
                                f', 区域比:{result["multi_quality_regional_ratio"]})'
                            ),
                            'ELA',
                        ))
                except Exception as e:
                    print(f'ELA检测错误 {file_path}: {e}')

            seal_result = None
            if detect_seal:
                try:
                    seal_result = self.seal_detector.detect(
                        file_path,
                        ps_edited=result['ps_edited'],
                        ps_confidence=result['ps_confidence'],
                        ela_analysis=ela_analysis,
                        is_jpeg=is_jpeg,
                    )
                    result['has_seal'] = seal_result.get('has_seal', False)
                    result['seal_count'] = seal_result.get('seal_count', 0)
                    result['seal_confidence'] = seal_result.get('seal_confidence', 0)
                    result['seal_positions'] = seal_result.get('seal_positions', [])
                    result['seal_ps_paste_confidence'] = seal_result.get('seal_ps_paste_confidence', 0)
                    result['seal_ps_paste_risk'] = seal_result.get('seal_ps_paste_risk', 'none')

                    if seal_result.get('has_seal'):
                        pos_text = '、'.join(seal_result.get('seal_positions', [])) or '未知'
                        paste_conf = seal_result.get('seal_ps_paste_confidence', 0)
                        paste_risk = seal_result.get('seal_ps_paste_risk', 'none')
                        risk_text = {'high': '高', 'medium': '中', 'low': '低', 'none': '低'}.get(paste_risk, '低')
                        all_evidence.append(self._make_evidence(
                            'seal_detected',
                            'low',
                            f'检测到{seal_result.get("seal_count", 0)}处印章(位置:{pos_text}, 置信度:{seal_result.get("seal_confidence", 0)})',
                            'Seal',
                        ))
                        if paste_conf >= 25:
                            all_evidence.append(self._make_evidence(
                                'seal_ps_paste',
                                paste_risk if paste_risk in ('high', 'medium') else 'low',
                                f'疑似PS贴章(置信度:{paste_conf}, 等级:{risk_text})',
                                'Seal',
                            ))
                except Exception as e:
                    print(f'印章检测错误 {file_path}: {e}')

            preview_id = build_heatmap_id(display_name, display_path)
            if preview_dir:
                try:
                    save_original_preview(str(file_path), preview_dir, preview_id)
                    result['original_preview_id'] = preview_id
                except Exception as e:
                    print(f'原始图预览保存失败 {file_path}: {e}')

            if detect_ela and heatmap_dir:
                try:
                    save_heatmap(str(file_path), heatmap_dir, preview_id)
                    result['ela_heatmap_id'] = preview_id
                except Exception as e:
                    print(f'ELA热力图保存失败 {file_path}: {e}')

            extra_flags = metadata_stripped or mismatch
            overall_risk, overall_score = self._compute_overall_risk(
                ps_result, ela_anomaly, ela_confidence_level, extra_flags, seal_result, multi_quality_info,
            )
            result['overall_risk'] = overall_risk
            result['overall_score'] = overall_score
            result['evidence_list'] = all_evidence
            result['evidence'] = self._format_evidence(all_evidence)
            return result

        except Exception as e:
            print(f'分析文件失败 {file_path}: {e}')
            try:
                file_path_obj = Path(file_path)
                result = self._empty_result_shell(
                    original_name or file_path_obj.name,
                    original_path or str(file_path_obj),
                )
                result['overall_risk'] = 'medium'
                result['evidence'] = f'处理错误: {str(e)}'
                return result
            except Exception:
                return None

    def batch_analyze(
        self, file_paths, detect_ps=True, detect_ela=True, detect_seal=True,
        file_mapping=None, sensitivity=None, ela_mode=None, heatmap_dir=None, preview_dir=None,
    ):
        if sensitivity:
            self.set_sensitivity(sensitivity)

        results = []
        if file_mapping is None:
            file_mapping = {}

        task_ela_mode = ela_mode or self.ela_mode or DEFAULT_ELA_MODE

        for file_path in file_paths:
            try:
                mapping_info = file_mapping.get(file_path, {})
                result = self.analyze_file(
                    file_path,
                    detect_ps=detect_ps,
                    detect_ela=detect_ela,
                    detect_seal=detect_seal,
                    original_name=mapping_info.get('original_name'),
                    original_path=mapping_info.get('original_path'),
                    ela_mode=task_ela_mode,
                    heatmap_dir=heatmap_dir,
                    preview_dir=preview_dir,
                )
                if result:
                    results.append(result)
            except Exception as e:
                try:
                    print(f'跳过文件 {file_path}: {e}')
                except UnicodeEncodeError:
                    print(f'Skipped file: {str(e)}')
                continue

        return results

    def _get_field(self, metadata, field_names):
        for field in field_names:
            if field in metadata and metadata[field]:
                return str(metadata[field])
            for key, value in metadata.items():
                if not value:
                    continue
                if key == field or key.endswith(':' + field):
                    return str(value)
        return None

    def _get_photoshop_tags(self, metadata):
        tags = {}
        for key, value in metadata.items():
            if not value:
                continue
            if key.startswith('Photoshop:') or ':Photoshop:' in key:
                tags[key] = str(value)
        return tags

    def _make_evidence(self, evidence_type, level, message, source):
        return {
            'type': evidence_type,
            'level': level,
            'message': message,
            'source': source,
        }

    def _format_evidence(self, evidence_list):
        if not evidence_list:
            return ''
        return ' | '.join(item['message'] for item in evidence_list)
