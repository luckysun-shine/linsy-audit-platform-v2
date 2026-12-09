"""
图片PS篡改验证路由
"""
from flask import Blueprint, request, jsonify, send_file
from flask_jwt_extended import jwt_required, get_jwt_identity
from werkzeug.utils import secure_filename
import os
import json
from pathlib import Path
from datetime import datetime
import shutil
import threading
import uuid

from detectors.photo_tampering_detector import PhotoTamperingDetector
from utils.excel_generator_photo import generate_photo_check_excel_report
from config.exiftool_config import ExifToolConfig
from config.photo_check_config import ELA_HEATMAP_SUBDIR, ORIGINAL_PREVIEW_SUBDIR
from utils.redis_cache import redis_cache

photo_ps_check_bp = Blueprint('photo_ps_check', __name__)

# 配置常量
MAX_SINGLE_FILE_SIZE = 50 * 1024 * 1024  # 50MB
MAX_TOTAL_SIZE = 500 * 1024 * 1024  # 500MB
MAX_FILE_COUNT = 1000
BATCH_SIZE = 50  # 每批处理的文件数量
ALLOWED_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.tiff', '.tif', '.bmp'}
ALLOWED_MIME_TYPES = {
    'image/jpeg', 'image/jpg', 'image/png', 
    'image/tiff', 'image/bmp'
}

# 初始化检测器（自动从配置获取ExifTool路径）
try:
    exiftool_path = ExifToolConfig.get_exiftool_path()
    is_available, version, error = ExifToolConfig.verify_exiftool(exiftool_path)
    if is_available:
        detector = PhotoTamperingDetector(exiftool_path)
        print(f"ExifTool初始化成功: {exiftool_path} (版本: {version})")
    else:
        print(f"警告: ExifTool未找到或不可用: {error}")
        print(f"尝试使用路径: {exiftool_path}")
        detector = PhotoTamperingDetector(exiftool_path)  # 仍然创建，让运行时错误提示更明确
except Exception as e:
    print(f"ExifTool初始化失败: {str(e)}")
    detector = PhotoTamperingDetector()  # 使用默认路径

# 上传目录
UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'uploads', 'photo_check')
ELA_HEATMAP_DIR = os.path.join(UPLOAD_DIR, ELA_HEATMAP_SUBDIR)
ORIGINAL_PREVIEW_DIR = os.path.join(UPLOAD_DIR, ORIGINAL_PREVIEW_SUBDIR)
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(ELA_HEATMAP_DIR, exist_ok=True)
os.makedirs(ORIGINAL_PREVIEW_DIR, exist_ok=True)

# 任务状态：内存缓存 + Redis + 本地文件（大批量任务防重启丢失）
task_status = {}
task_lock = threading.Lock()
TASK_DIR = os.path.join(UPLOAD_DIR, 'tasks')
TASK_REDIS_PREFIX = 'photo_ps_check:task:'
TASK_TTL_SECONDS = 24 * 3600
os.makedirs(TASK_DIR, exist_ok=True)


def _task_redis_key(task_id):
    return f'{TASK_REDIS_PREFIX}{task_id}'


def _task_file_path(task_id):
    safe_id = os.path.basename(str(task_id))
    return os.path.join(TASK_DIR, f'{safe_id}.json')


def _load_task_from_store(task_id):
    try:
        cached = redis_cache.get(_task_redis_key(task_id))
        if cached:
            return cached
    except Exception as e:
        print(f'任务读取Redis失败 {task_id}: {e}')

    path = _task_file_path(task_id)
    if os.path.isfile(path):
        try:
            with open(path, encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f'任务读取文件失败 {task_id}: {e}')
    return None


def _persist_task_unlocked(task_id, task):
    task_status[task_id] = task
    try:
        redis_cache.set(_task_redis_key(task_id), task, expire=TASK_TTL_SECONDS)
    except Exception as e:
        print(f'任务写入Redis失败 {task_id}: {e}')
    try:
        with open(_task_file_path(task_id), 'w', encoding='utf-8') as f:
            json.dump(task, f, ensure_ascii=False, default=str)
    except Exception as e:
        print(f'任务写入文件失败 {task_id}: {e}')


def _get_task(task_id):
    with task_lock:
        if task_id in task_status:
            return task_status[task_id]
        stored = _load_task_from_store(task_id)
        if stored:
            task_status[task_id] = stored
        return stored


def _task_exists(task_id):
    return _get_task(task_id) is not None


def _save_task(task_id, task):
    with task_lock:
        _persist_task_unlocked(task_id, task)


def _patch_task(task_id, **fields):
    with task_lock:
        task = task_status.get(task_id) or _load_task_from_store(task_id)
        if task is None:
            return False
        task.update(fields)
        _persist_task_unlocked(task_id, task)
        return True


def is_safe_path(path):
    """检查路径是否安全"""
    if not path:
        return False
    
    # 禁止路径遍历
    if '..' in path or path.startswith('~'):
        return False
    
    # 禁止访问系统目录（Windows）
    forbidden_dirs = ['C:\\Windows', 'C:\\System32', 'C:\\Program Files', 'C:\\ProgramData']
    path_normalized = os.path.normpath(path)
    for forbidden in forbidden_dirs:
        if path_normalized.startswith(os.path.normpath(forbidden)):
            return False
    
    # 禁止访问系统目录（Linux）
    forbidden_dirs = ['/etc', '/sys', '/proc', '/dev', '/root', '/boot']
    for forbidden in forbidden_dirs:
        if path_normalized.startswith(forbidden):
            return False
    
    return True


def validate_file(file):
    """验证单个文件"""
    if not file or file.filename == '':
        return None, '文件名为空'
    
    filename = file.filename.lower()
    file_ext = os.path.splitext(filename)[1]
    
    # 检查文件扩展名
    if file_ext not in ALLOWED_EXTENSIONS:
        return None, f'不支持的文件格式: {file_ext}，仅支持 {", ".join(ALLOWED_EXTENSIONS)}'
    
    # 检查MIME类型
    if file.content_type and file.content_type not in ALLOWED_MIME_TYPES:
        return None, f'不支持的文件类型: {file.content_type}'
    
    # 检查文件大小
    file.seek(0, os.SEEK_END)
    file_size = file.tell()
    file.seek(0)
    
    if file_size > MAX_SINGLE_FILE_SIZE:
        return None, f'文件大小超过限制（{MAX_SINGLE_FILE_SIZE//1024//1024}MB）'
    
    if file_size == 0:
        return None, '文件为空'
    
    return file_size, None


def _parse_sensitivity(value):
    allowed = {'normal', 'strict', 'sensitive'}
    if not value:
        return 'normal'
    value = str(value).strip().lower()
    return value if value in allowed else 'normal'


def _parse_ela_mode(value):
    allowed = {'auto', 'general', 'document'}
    if not value:
        return 'auto'
    value = str(value).strip().lower()
    return value if value in allowed else 'auto'


def process_detection_task(task_id, file_paths, file_mapping, detect_ps, detect_ela, detect_seal, sensitivity='normal', ela_mode='auto'):
    """后台处理检测任务"""
    try:
        total_files = len(file_paths)
        all_results = []
        
        # 分批处理
        for batch_idx in range(0, total_files, BATCH_SIZE):
            batch_files = file_paths[batch_idx:batch_idx + BATCH_SIZE]
            
            # 更新进度：上传完成，开始检测
            _patch_task(
                task_id,
                status='processing',
                current_batch=batch_idx // BATCH_SIZE + 1,
                total_batches=(total_files + BATCH_SIZE - 1) // BATCH_SIZE,
                progress=int((batch_idx / total_files) * 80),
                message=f'正在检测第 {batch_idx // BATCH_SIZE + 1} 批文件...',
            )
            
            # 处理当前批次，传递文件映射信息
            batch_results = detector.batch_analyze(
                batch_files, detect_ps, detect_ela, detect_seal, file_mapping,
                sensitivity=sensitivity, ela_mode=ela_mode,
                heatmap_dir=ELA_HEATMAP_DIR if detect_ela else None,
                preview_dir=ORIGINAL_PREVIEW_DIR,
            )
            all_results.extend(batch_results)
            
            # 更新进度
            processed = min(batch_idx + len(batch_files), total_files)
            _patch_task(
                task_id,
                progress=int((processed / total_files) * 80),
                processed_files=processed,
            )
        
        # 统计信息
        total_files = len(all_results)
        ps_count = sum(1 for r in all_results if r.get('ps_edited', False))
        ela_count = sum(1 for r in all_results if r.get('ela_anomaly', False))
        seal_count = sum(1 for r in all_results if r.get('has_seal', False))
        seal_paste_count = sum(1 for r in all_results if r.get('seal_ps_paste_risk') in ('high', 'medium'))
        ela_regional_count = sum(1 for r in all_results if r.get('ela_regional_anomaly', False))
        multi_quality_count = sum(1 for r in all_results if r.get('multi_quality_anomaly', False))
        heatmap_count = sum(1 for r in all_results if r.get('ela_heatmap_id'))
        screenshot_count = sum(
            1 for r in all_results
            if r.get('image_type_resolved') == 'screenshot' or r.get('image_type') == 'screenshot'
        )
        photo_count = sum(
            1 for r in all_results
            if r.get('image_type_resolved') == 'photo' or r.get('image_type') == 'photo'
        )
        uncertain_type_count = sum(1 for r in all_results if r.get('image_type') == 'uncertain')
        high_risk_count = sum(1 for r in all_results if r.get('overall_risk') == 'high')
        medium_risk_count = sum(1 for r in all_results if r.get('overall_risk') == 'medium')
        low_risk_count = sum(1 for r in all_results if r.get('overall_risk') == 'low')
        none_risk_count = sum(1 for r in all_results if r.get('overall_risk', 'none') == 'none')
        
        # 更新最终状态
        _patch_task(
            task_id,
            status='completed',
            progress=100,
            message='检测完成！',
            results={
                'total_files': total_files,
                'ps_edited_count': ps_count,
                'ela_anomaly_count': ela_count,
                'seal_count': seal_count,
                'seal_paste_suspicious_count': seal_paste_count,
                'ela_regional_count': ela_regional_count,
                'multi_quality_count': multi_quality_count,
                'heatmap_count': heatmap_count,
                'screenshot_count': screenshot_count,
                'photo_count': photo_count,
                'uncertain_type_count': uncertain_type_count,
                'ela_mode': ela_mode,
                'high_risk_count': high_risk_count,
                'medium_risk_count': medium_risk_count,
                'low_risk_count': low_risk_count,
                'none_risk_count': none_risk_count,
                'sensitivity': sensitivity,
                'results': all_results,
            },
        )
        
        # 清理临时文件
        for path in file_paths:
            try:
                if os.path.exists(path):
                    os.remove(path)
            except:
                pass
                
    except Exception as e:
        import traceback
        traceback.print_exc()
        _patch_task(
            task_id,
            status='failed',
            message=f'检测失败: {str(e)}',
            error=str(e),
        )
        
        # 清理临时文件
        for path in file_paths:
            try:
                if os.path.exists(path):
                    os.remove(path)
            except:
                pass


@photo_ps_check_bp.route('/detect', methods=['POST'])
@jwt_required()
def detect_images():
    """检测图片接口（支持分批上传）"""
    try:
        # 检查请求方式
        if 'files' in request.files:
            # 文件上传方式
            files = request.files.getlist('files')
            batch_index = int(request.form.get('batch_index', 0))
            task_id = request.form.get('task_id', '')
            is_first_batch = request.form.get('is_first_batch', 'false').lower() == 'true'
            is_last_batch = request.form.get('is_last_batch', 'false').lower() == 'true'
            
            if not files or len(files) == 0:
                return jsonify({
                    'code': 400,
                    'message': '请选择要检测的文件',
                    'data': None
                }), 400
            
            # 如果是第一批，创建新任务
            if is_first_batch:
                task_id = str(uuid.uuid4())
                total_files = int(request.form.get('total_files', len(files)))
                
                _save_task(task_id, {
                    'status': 'uploading',
                    'progress': 0,
                    'message': '正在上传文件...',
                    'total_files': total_files,
                    'uploaded_files': 0,
                    'uploaded_bytes': 0,
                    'processed_files': 0,
                    'current_batch': 0,
                    'total_batches': (total_files + BATCH_SIZE - 1) // BATCH_SIZE,
                    'file_paths': [],
                    'file_mapping': {},
                    'results': None,
                    'error': None,
                })
            
            if not task_id or not _task_exists(task_id):
                return jsonify({
                    'code': 400,
                    'message': '无效的任务ID',
                    'data': None
                }), 400
            
            # 验证并保存文件
            valid_files = []
            saved_paths = []
            task_snapshot = _get_task(task_id) or {}
            cumulative_bytes = int(task_snapshot.get('uploaded_bytes', 0))
            
            for file in files:
                file_size, error = validate_file(file)
                if error:
                    # 清理已保存的文件
                    for path in saved_paths:
                        try:
                            os.remove(path)
                        except:
                            pass
                    _patch_task(
                        task_id,
                        status='failed',
                        message=f'文件 {file.filename}: {error}',
                    )
                    return jsonify({
                        'code': 400,
                        'message': f'文件 {file.filename}: {error}',
                        'data': None
                    }), 400
                
                cumulative_bytes += file_size
                
                # 检查任务累计总大小
                if cumulative_bytes > MAX_TOTAL_SIZE:
                    # 清理已保存的文件
                    for path in saved_paths:
                        try:
                            os.remove(path)
                        except:
                            pass
                    _patch_task(
                        task_id,
                        status='failed',
                        message=f'总文件大小超过限制（{MAX_TOTAL_SIZE//1024//1024}MB）',
                    )
                    return jsonify({
                        'code': 400,
                        'message': f'总文件大小超过限制（{MAX_TOTAL_SIZE//1024//1024}MB）',
                        'data': None
                    }), 400
                
                # 保存文件到临时目录
                original_filename = file.filename  # 保存原始文件名
                filename = secure_filename(file.filename)
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
                filename = f"{timestamp}_{filename}"
                file_path = os.path.join(UPLOAD_DIR, filename)
                file.save(file_path)
                saved_paths.append(file_path)
                valid_files.append(file_path)
                
                # 保存原始文件名和路径信息到映射
                # 尝试从表单获取相对路径（文件夹选择时会有）
                # 使用文件名作为key查找相对路径
                relative_path = request.form.get(f'relative_path_{file.filename}', '')
                if relative_path:
                    # 文件夹选择模式，使用相对路径作为显示路径
                    # webkitRelativePath格式：folder/subfolder/filename.jpg
                    original_path = relative_path.replace('/', '\\')  # 统一使用反斜杠（Windows风格）
                else:
                    # 文件上传模式，只使用文件名作为路径
                    original_path = original_filename
                
                task_ref = _get_task(task_id)
                if task_ref:
                    task_ref['file_mapping'][file_path] = {
                        'original_name': original_filename,
                        'original_path': original_path,
                    }
                    _save_task(task_id, task_ref)
            
            # 更新上传进度并保存文件路径
            task_ref = _get_task(task_id)
            if task_ref:
                task_ref['uploaded_files'] += len(valid_files)
                task_ref['uploaded_bytes'] = cumulative_bytes
                task_ref['file_paths'].extend(valid_files)
                uploaded = task_ref['uploaded_files']
                total = task_ref['total_files']
                task_ref['progress'] = int((uploaded / total) * 20) if total > 0 else 0
                task_ref['message'] = f'已上传 {uploaded}/{total} 个文件...'
                _save_task(task_id, task_ref)
            
            # 如果是最后一批，开始检测
            if is_last_batch:
                detect_ps = request.form.get('detect_ps', 'true').lower() == 'true'
                detect_ela = request.form.get('detect_ela', 'true').lower() == 'true'
                detect_seal = request.form.get('detect_seal', 'true').lower() == 'true'
                sensitivity = _parse_sensitivity(request.form.get('sensitivity', 'normal'))
                ela_mode = _parse_ela_mode(request.form.get('ela_mode', 'auto'))
                
                # 从任务状态中获取所有文件路径和映射
                task_ref = _get_task(task_id)
                if task_ref:
                    all_file_paths = list(task_ref.get('file_paths', []))
                    file_mapping = dict(task_ref.get('file_mapping', {}))
                else:
                    all_file_paths = valid_files
                    file_mapping = {}
                
                # 在后台线程中处理检测
                thread = threading.Thread(
                    target=process_detection_task,
                    args=(task_id, all_file_paths, file_mapping, detect_ps, detect_ela, detect_seal, sensitivity, ela_mode)
                )
                thread.daemon = True
                thread.start()
            
            return jsonify({
                'code': 200,
                'message': '文件上传成功',
                'data': {
                    'task_id': task_id,
                    'batch_index': batch_index,
                    'uploaded_files': len(valid_files),
                    'is_last_batch': is_last_batch
                }
            })
            
        elif request.is_json and 'folder_path' in request.json:
            # 文件夹路径方式（保持原有逻辑）
            data = request.json
            folder_path = data.get('folder_path', '').strip()
            include_subdirs = data.get('include_subdirs', True)
            detect_ps = data.get('detect_ps', True)
            detect_ela = data.get('detect_ela', True)
            detect_seal = data.get('detect_seal', True)
            sensitivity = _parse_sensitivity(data.get('sensitivity', 'normal'))
            ela_mode = _parse_ela_mode(data.get('ela_mode', 'auto'))
            
            if not folder_path:
                return jsonify({
                    'code': 400,
                    'message': '文件夹路径不能为空',
                    'data': None
                }), 400
            
            # 路径安全检查
            if not is_safe_path(folder_path):
                return jsonify({
                    'code': 400,
                    'message': '路径不安全，禁止访问',
                    'data': None
                }), 400
            
            # 检查文件夹是否存在
            if not os.path.exists(folder_path):
                return jsonify({
                    'code': 400,
                    'message': f'文件夹路径不存在: {folder_path}',
                    'data': None
                }), 400
            
            if not os.path.isdir(folder_path):
                return jsonify({
                    'code': 400,
                    'message': f'路径不是文件夹: {folder_path}',
                    'data': None
                }), 400
            
            # 收集图片文件
            image_files = []
            total_size = 0
            
            if include_subdirs:
                for root, dirs, files in os.walk(folder_path):
                    for file in files:
                        file_ext = os.path.splitext(file)[1].lower()
                        if file_ext in ALLOWED_EXTENSIONS:
                            file_path = os.path.join(root, file)
                            try:
                                file_size = os.path.getsize(file_path)
                                if file_size > MAX_SINGLE_FILE_SIZE:
                                    continue  # 跳过超大文件
                                
                                total_size += file_size
                                image_files.append(file_path)
                                
                                # 检查数量限制
                                if len(image_files) >= MAX_FILE_COUNT:
                                    return jsonify({
                                        'code': 400,
                                        'message': f'文件夹中图片数量超过限制（最多{MAX_FILE_COUNT}个）',
                                        'data': None
                                    }), 400
                                
                                # 检查总大小限制
                                if total_size > MAX_TOTAL_SIZE:
                                    return jsonify({
                                        'code': 400,
                                        'message': f'文件夹总大小超过限制（{MAX_TOTAL_SIZE//1024//1024}MB）',
                                        'data': None
                                    }), 400
                            except Exception as e:
                                continue
            else:
                folder_path_obj = Path(folder_path)
                for ext in ALLOWED_EXTENSIONS:
                    for file_path in folder_path_obj.glob(f'*{ext}'):
                        try:
                            file_size = file_path.stat().st_size
                            if file_size > MAX_SINGLE_FILE_SIZE:
                                continue
                            
                            total_size += file_size
                            image_files.append(str(file_path))
                            
                            if len(image_files) >= MAX_FILE_COUNT:
                                return jsonify({
                                    'code': 400,
                                    'message': f'文件夹中图片数量超过限制（最多{MAX_FILE_COUNT}个）',
                                    'data': None
                                }), 400
                            
                            if total_size > MAX_TOTAL_SIZE:
                                return jsonify({
                                    'code': 400,
                                    'message': f'文件夹总大小超过限制（{MAX_TOTAL_SIZE//1024//1024}MB）',
                                    'data': None
                                }), 400
                        except:
                            continue
            
            if len(image_files) == 0:
                return jsonify({
                    'code': 400,
                    'message': '文件夹中没有找到支持的图片文件',
                    'data': None
                }), 400
            
            # 创建任务
            task_id = str(uuid.uuid4())
            _save_task(task_id, {
                'status': 'processing',
                'progress': 0,
                'message': '正在检测图片...',
                'total_files': len(image_files),
                'uploaded_files': len(image_files),
                'uploaded_bytes': 0,
                'processed_files': 0,
                'current_batch': 0,
                'total_batches': (len(image_files) + BATCH_SIZE - 1) // BATCH_SIZE,
                'file_paths': list(image_files),
                'file_mapping': {},
                'results': None,
                'error': None,
            })
            
            # 为服务器路径文件创建映射（使用原始路径）
            file_mapping = {}
            for file_path in image_files:
                file_mapping[file_path] = {
                    'original_name': os.path.basename(file_path),
                    'original_path': file_path  # 服务器路径本身就是原始路径
                }
            
            # 在后台线程中处理检测
            thread = threading.Thread(
                target=process_detection_task,
                args=(task_id, image_files, file_mapping, detect_ps, detect_ela, detect_seal, sensitivity, ela_mode)
            )
            thread.daemon = True
            thread.start()
            
            return jsonify({
                'code': 200,
                'message': '检测任务已创建',
                'data': {
                    'task_id': task_id,
                    'total_files': len(image_files)
                }
            })
        else:
            return jsonify({
                'code': 400,
                'message': '请提供文件上传或文件夹路径',
                'data': None
            }), 400
            
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({
            'code': 500,
            'message': f'检测失败: {str(e)}',
            'data': None
        }), 500


@photo_ps_check_bp.route('/task/<task_id>/status', methods=['GET'])
@jwt_required()
def get_task_status(task_id):
    """获取任务状态"""
    task = _get_task(task_id)
    if not task:
        return jsonify({
            'code': 404,
            'message': '任务不存在或已过期，请重新提交检测',
            'data': None
        }), 404

    status = task.copy()
    status.pop('file_paths', None)
    status.pop('file_mapping', None)

    return jsonify({
        'code': 200,
        'message': '获取状态成功',
        'data': status
    })


@photo_ps_check_bp.route('/task/<task_id>/result', methods=['GET'])
@jwt_required()
def get_task_result(task_id):
    """获取任务结果"""
    task = _get_task(task_id)
    if not task:
        return jsonify({
            'code': 404,
            'message': '任务不存在或已过期，请重新提交检测',
            'data': None
        }), 404

    if task.get('status') != 'completed':
        return jsonify({
            'code': 400,
            'message': f'任务尚未完成，当前状态: {task.get("status")}',
            'data': None
        }), 400

    return jsonify({
        'code': 200,
        'message': '获取结果成功',
        'data': task.get('results')
    })


@photo_ps_check_bp.route('/download-excel', methods=['POST'])
@jwt_required()
def download_excel():
    """生成并下载Excel报告"""
    try:
        data = request.json
        results = data.get('results', [])
        
        if not results:
            return jsonify({
                'code': 400,
                'message': '没有检测结果',
                'data': None
            }), 400
        
        # 生成Excel文件
        excel_path = generate_photo_check_excel_report(
            results,
            UPLOAD_DIR,
            heatmap_dir=ELA_HEATMAP_DIR,
            preview_dir=ORIGINAL_PREVIEW_DIR,
        )
        
        return send_file(
            excel_path,
            as_attachment=True,
            download_name=os.path.basename(excel_path),
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({
            'code': 500,
            'message': f'生成Excel失败: {str(e)}',
            'data': None
        }), 500


@photo_ps_check_bp.route('/original-preview/<preview_id>', methods=['GET'])
@jwt_required()
def get_original_preview(preview_id):
    """下载/预览原始图片（检测时保存的预览图）"""
    try:
        safe_id = os.path.basename(str(preview_id))
        if not safe_id or safe_id != preview_id:
            return jsonify({'code': 400, 'message': '无效的预览图ID', 'data': None}), 400

        preview_path = os.path.join(ORIGINAL_PREVIEW_DIR, f'{safe_id}.png')
        if not os.path.isfile(preview_path):
            preview_path = os.path.join(ORIGINAL_PREVIEW_DIR, f'{safe_id}.jpg')
        if not os.path.isfile(preview_path):
            preview_path = os.path.join(ORIGINAL_PREVIEW_DIR, f'{safe_id}.jpeg')
        if not os.path.isfile(preview_path):
            return jsonify({'code': 404, 'message': '原始图预览不存在', 'data': None}), 404

        mimetype = 'image/png' if preview_path.endswith('.png') else 'image/jpeg'
        return send_file(
            preview_path,
            mimetype=mimetype,
            download_name=os.path.basename(preview_path),
        )
    except Exception as e:
        return jsonify({'code': 500, 'message': f'获取原始图预览失败: {str(e)}', 'data': None}), 500


@photo_ps_check_bp.route('/ela-heatmap/<heatmap_id>', methods=['GET'])
@jwt_required()
def get_ela_heatmap(heatmap_id):
    """下载/预览 ELA 热力图"""
    try:
        safe_id = os.path.basename(str(heatmap_id))
        if not safe_id or safe_id != heatmap_id:
            return jsonify({'code': 400, 'message': '无效的热力图ID', 'data': None}), 400

        heatmap_path = os.path.join(ELA_HEATMAP_DIR, f'{safe_id}.png')
        if not os.path.isfile(heatmap_path):
            heatmap_path = os.path.join(ELA_HEATMAP_DIR, f'{safe_id}.jpg')
        if not os.path.isfile(heatmap_path):
            return jsonify({'code': 404, 'message': '热力图不存在', 'data': None}), 404

        mimetype = 'image/png' if heatmap_path.endswith('.png') else 'image/jpeg'
        return send_file(
            heatmap_path,
            mimetype=mimetype,
            download_name=os.path.basename(heatmap_path),
        )
    except Exception as e:
        return jsonify({'code': 500, 'message': f'获取热力图失败: {str(e)}', 'data': None}), 500


@photo_ps_check_bp.route('/health', methods=['GET'])
@jwt_required()
def health():
    """健康检查"""
    # 检查ExifTool状态
    exiftool_path = ExifToolConfig.get_exiftool_path()
    is_available, version, error = ExifToolConfig.verify_exiftool(exiftool_path)
    
    return jsonify({
        'code': 200,
        'message': '服务运行正常',
        'data': {
            'status': 'ok',
            'exiftool': {
                'available': is_available,
                'version': version,
                'path': exiftool_path,
                'error': error if not is_available else None
            },
            'limits': {
                'max_single_file_size_mb': MAX_SINGLE_FILE_SIZE // 1024 // 1024,
                'max_total_size_mb': MAX_TOTAL_SIZE // 1024 // 1024,
                'max_file_count': MAX_FILE_COUNT,
                'batch_size': BATCH_SIZE,
                'allowed_extensions': list(ALLOWED_EXTENSIONS)
            }
        }
    })
