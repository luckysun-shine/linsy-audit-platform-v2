"""发票真伪与红冲查验路由"""
import os
import json
import threading
import uuid
from datetime import datetime

from flask import Blueprint, request, jsonify, send_file
from flask_jwt_extended import jwt_required, get_jwt_identity
from werkzeug.utils import secure_filename

from config.invoice_verify_config import (
    MAX_SINGLE_FILE_SIZE, MAX_TOTAL_SIZE, MAX_FILE_COUNT, BATCH_SIZE,
    ALLOWED_EXTENSIONS, ALLOWED_MIME_TYPES,
    UPLOAD_DIR, TASK_DIR, TASK_REDIS_PREFIX, TASK_TTL_SECONDS,
    PREVIEWS_DIR, EVIDENCE_DIR, REPORTS_DIR, JISUAPI_APPKEY,
)
from services.invoice_batch_service import run_batch_task
from utils.redis_cache import redis_cache
from utils.client_local_path import join_client_local_path

invoice_verify_bp = Blueprint('invoice_verify', __name__)

task_status = {}
task_lock = threading.Lock()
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


def validate_file(file):
    if not file or file.filename == '':
        return None, '文件名为空'
    file_ext = os.path.splitext(file.filename.lower())[1]
    if file_ext not in ALLOWED_EXTENSIONS:
        return None, f'不支持的格式 {file_ext}，支持 {", ".join(sorted(ALLOWED_EXTENSIONS))}'
    if file.content_type and file.content_type not in ALLOWED_MIME_TYPES:
        if file_ext != '.pdf':
            return None, f'不支持的文件类型: {file.content_type}'
    file.seek(0, os.SEEK_END)
    file_size = file.tell()
    file.seek(0)
    if file_size > MAX_SINGLE_FILE_SIZE:
        return None, f'文件超过 {MAX_SINGLE_FILE_SIZE // 1024 // 1024}MB 限制'
    if file_size == 0:
        return None, '文件为空'
    return file_size, None


def _current_user_id():
    try:
        uid = get_jwt_identity()
        return str(uid) if uid is not None else ''
    except Exception:
        return ''


def _task_owned_by_user(task, user_id):
    if not task:
        return False
    owner = str(task.get('operator') or '')
    if not owner:
        # 历史任务无 operator 时仍允许访问（兼容升级前数据）
        return True
    return owner == str(user_id or '')


def _public_task_summary(task_id, task):
    results = task.get('results') or {}
    return {
        'task_id': task_id,
        'status': task.get('status'),
        'progress': task.get('progress', 0),
        'message': task.get('message', ''),
        'total_files': task.get('total_files', 0),
        'uploaded_files': task.get('uploaded_files', 0),
        'processed_files': task.get('processed_files', 0),
        'created_at': task.get('created_at'),
        'client_local_root': task.get('client_local_root', ''),
        'report_filename': results.get('report_filename'),
        'stats': results.get('stats'),
        'error': task.get('error'),
    }


def _list_user_tasks(user_id, *, limit=50):
    items = []
    if not os.path.isdir(TASK_DIR):
        return items
    for name in os.listdir(TASK_DIR):
        if not name.endswith('.json'):
            continue
        task_id = name[:-5]
        task = _load_task_from_store(task_id)
        if not task:
            continue
        owner = str(task.get('operator') or '')
        if owner and owner != str(user_id):
            continue
        items.append(_public_task_summary(task_id, task))
    items.sort(key=lambda x: x.get('created_at') or '', reverse=True)
    return items[:limit]


def _require_task_access(task_id):
    task = _get_task(task_id)
    if not task:
        return None, (jsonify({'code': 404, 'message': '任务不存在', 'data': None}), 404)
    user_id = _current_user_id()
    if not _task_owned_by_user(task, user_id):
        return None, (jsonify({'code': 403, 'message': '无权访问该任务', 'data': None}), 403)
    return task, None


def _serialize_row(row):
    """返回给前端的结果（去掉服务端/本地绝对路径）"""
    skip = ('original_path', 'client_local_path')
    return {k: v for k, v in row.items() if k not in skip}


def process_task(task_id, file_paths, file_mapping, operator=''):
    try:
        task = _get_task(task_id) or {}
        if task.get('cancel_requested'):
            _patch_task(task_id, status='cancelled', message='任务已停止')
            return
        _patch_task(task_id, status='processing', progress=10, message='开始 OCR 识别与查验...')

        def patch_fn(tid, **kw):
            _patch_task(tid, **kw)

        def should_cancel_fn(tid):
            current = _get_task(tid) or {}
            return bool(
                current.get('cancel_requested')
                or current.get('status') in ('cancelling', 'cancelled')
            )

        outcome = run_batch_task(
            task_id,
            file_paths,
            file_mapping,
            operator=operator,
            patch_task_fn=patch_fn,
            should_cancel_fn=should_cancel_fn,
        )
        rows = outcome['rows']
        stats = outcome['stats']

        serializable_rows = []
        for r in rows:
            sr = _serialize_row(r)
            if r.get('evidence_path'):
                sr['evidence_url'] = f"/api/invoice-verify/evidence/{r.get('row_id')}?task_id={task_id}"
            serializable_rows.append(sr)
        if outcome.get('cancelled'):
            _patch_task(
                task_id,
                status='cancelled',
                message=f'任务已停止，已完成 {len(rows)}/{len(file_paths)}',
                processed_files=len(rows),
                results={
                    'rows': serializable_rows,
                    'stats': stats,
                    'report_filename': None,
                    'report_path': None,
                },
            )
            return
        _patch_task(
            task_id,
            status='completed',
            progress=100,
            message='查验完成',
            processed_files=len(rows),
            results={
                'rows': serializable_rows,
                'stats': stats,
                'report_filename': outcome['report_filename'],
                'report_path': outcome['report_path'],
            },
        )
    except Exception as e:
        import traceback
        traceback.print_exc()
        _patch_task(task_id, status='failed', message=f'任务失败: {e}', error=str(e))


@invoice_verify_bp.route('/detect', methods=['POST'])
@jwt_required()
def detect_invoices():
    try:
        if 'files' not in request.files:
            return jsonify({'code': 400, 'message': '请选择发票文件', 'data': None}), 400

        files = request.files.getlist('files')
        batch_index = int(request.form.get('batch_index', 0))
        task_id = request.form.get('task_id', '')
        is_first_batch = request.form.get('is_first_batch', 'false').lower() == 'true'
        is_last_batch = request.form.get('is_last_batch', 'false').lower() == 'true'

        if not files:
            return jsonify({'code': 400, 'message': '请选择要查验的文件', 'data': None}), 400

        if is_first_batch:
            task_id = str(uuid.uuid4())
            total_files = int(request.form.get('total_files', len(files)))
            client_local_root = (request.form.get('client_local_root') or '').strip()
            if total_files > MAX_FILE_COUNT:
                return jsonify({'code': 400, 'message': f'最多 {MAX_FILE_COUNT} 个文件', 'data': None}), 400
            _save_task(task_id, {
                'status': 'uploading',
                'progress': 0,
                'message': '正在上传...',
                'total_files': total_files,
                'uploaded_files': 0,
                'uploaded_bytes': 0,
                'processed_files': 0,
                'file_paths': [],
                'file_mapping': {},
                'client_local_root': client_local_root,
                'operator': _current_user_id(),
                'cancel_requested': False,
                'results': None,
                'error': None,
                'created_at': datetime.now().isoformat(),
            })

        if not task_id or not _task_exists(task_id):
            return jsonify({'code': 400, 'message': '无效的任务ID', 'data': None}), 400

        task_ref, err = _require_task_access(task_id)
        if err:
            return err
        if task_ref.get('cancel_requested') or task_ref.get('status') in ('cancelling', 'cancelled'):
            return jsonify({'code': 409, 'message': '任务已停止', 'data': None}), 409

        saved_paths = []
        task_snapshot = _get_task(task_id) or {}
        cumulative_bytes = int(task_snapshot.get('uploaded_bytes', 0))
        task_dir = os.path.join(UPLOAD_DIR, 'originals', task_id)
        os.makedirs(task_dir, exist_ok=True)

        for file in files:
            file_size, error = validate_file(file)
            if error:
                for p in saved_paths:
                    try:
                        os.remove(p)
                    except OSError:
                        pass
                return jsonify({'code': 400, 'message': f'{file.filename}: {error}', 'data': None}), 400

            cumulative_bytes += file_size
            if cumulative_bytes > MAX_TOTAL_SIZE:
                return jsonify({'code': 400, 'message': '总大小超过限制', 'data': None}), 400

            original_filename = file.filename
            safe_name = secure_filename(file.filename) or 'invoice'
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
            stored_name = f'{timestamp}_{safe_name}'
            file_path = os.path.join(task_dir, stored_name)
            file.save(file_path)
            saved_paths.append(file_path)

            relative_path = request.form.get(f'relative_path_{file.filename}', '') or original_filename
            task_ref = _get_task(task_id)
            if task_ref:
                client_root = task_ref.get('client_local_root') or ''
                client_local_path = join_client_local_path(client_root, relative_path.replace('\\', '/'))
                task_ref['file_mapping'][file_path] = {
                    'original_name': original_filename,
                    'original_path': relative_path.replace('/', '\\'),
                    'client_local_path': client_local_path,
                }
                _save_task(task_id, task_ref)

        task_ref = _get_task(task_id)
        if task_ref:
            task_ref['uploaded_files'] += len(saved_paths)
            task_ref['uploaded_bytes'] = cumulative_bytes
            task_ref['file_paths'].extend(saved_paths)
            total = task_ref['total_files']
            uploaded = task_ref['uploaded_files']
            task_ref['progress'] = int((uploaded / total) * 10) if total else 0
            task_ref['message'] = f'已上传 {uploaded}/{total}'
            _save_task(task_id, task_ref)

        if is_last_batch:
            task_ref = _get_task(task_id) or {}
            all_paths = list(task_ref.get('file_paths', []))
            file_mapping = dict(task_ref.get('file_mapping', {}))
            try:
                operator = get_jwt_identity() or ''
            except Exception:
                operator = ''
            if operator and not task_ref.get('operator'):
                task_ref['operator'] = str(operator)
                _save_task(task_id, task_ref)

            thread = threading.Thread(
                target=process_task,
                args=(task_id, all_paths, file_mapping, operator),
            )
            thread.daemon = True
            thread.start()

        return jsonify({
            'code': 200,
            'message': '上传成功',
            'data': {
                'task_id': task_id,
                'batch_index': batch_index,
                'uploaded_files': len(saved_paths),
                'is_last_batch': is_last_batch,
            },
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'code': 500, 'message': str(e), 'data': None}), 500


@invoice_verify_bp.route('/tasks', methods=['GET'])
@jwt_required()
def list_tasks():
    user_id = _current_user_id()
    limit = min(100, max(1, int(request.args.get('limit', 50))))
    tasks = _list_user_tasks(user_id, limit=limit)
    return jsonify({
        'code': 200,
        'message': 'success',
        'data': {'list': tasks, 'total': len(tasks)},
    })


@invoice_verify_bp.route('/task/<task_id>/status', methods=['GET'])
@jwt_required()
def get_task_status(task_id):
    task, err = _require_task_access(task_id)
    if err:
        return err
    return jsonify({
        'code': 200,
        'message': 'success',
        'data': {
            'task_id': task_id,
            'status': task.get('status'),
            'progress': task.get('progress', 0),
            'message': task.get('message', ''),
            'total_files': task.get('total_files', 0),
            'uploaded_files': task.get('uploaded_files', 0),
            'processed_files': task.get('processed_files', 0),
            'error': task.get('error'),
        },
    })


@invoice_verify_bp.route('/task/<task_id>/cancel', methods=['POST'])
@jwt_required()
def cancel_task(task_id):
    task, err = _require_task_access(task_id)
    if err:
        return err

    status = task.get('status')
    if status == 'cancelled':
        return jsonify({
            'code': 200,
            'message': '任务已停止',
            'data': _public_task_summary(task_id, task),
        })
    if status in ('completed', 'failed'):
        return jsonify({
            'code': 400,
            'message': '任务已结束，无法停止',
            'data': None,
        }), 400

    next_status = 'cancelled' if status == 'uploading' else 'cancelling'
    message = '任务已停止' if next_status == 'cancelled' else '正在停止，当前文件处理完成后结束...'
    _patch_task(
        task_id,
        cancel_requested=True,
        status=next_status,
        message=message,
    )
    updated = _get_task(task_id) or task
    return jsonify({
        'code': 200,
        'message': message,
        'data': _public_task_summary(task_id, updated),
    })


@invoice_verify_bp.route('/task/<task_id>/result', methods=['GET'])
@jwt_required()
def get_task_result(task_id):
    task, err = _require_task_access(task_id)
    if err:
        return err
    if task.get('status') != 'completed':
        return jsonify({'code': 400, 'message': '任务尚未完成', 'data': None}), 400
    return jsonify({'code': 200, 'message': 'success', 'data': task.get('results')})


def _find_row_by_id(task_id, row_id):
    task = _get_task(task_id)
    if not task or not task.get('results'):
        return None, None
    for row in task.get('results', {}).get('rows', []):
        if row.get('row_id') == row_id:
            return task, row
    return task, None


@invoice_verify_bp.route('/preview/<row_id>', methods=['GET'])
@jwt_required()
def get_preview(row_id):
    """兼容旧报告；新任务不再生成预览图"""
    task_id = request.args.get('task_id', '')
    if not task_id:
        return jsonify({'code': 400, 'message': '缺少 task_id', 'data': None}), 400
    task, err = _require_task_access(task_id)
    if err:
        return err
    for row in (task.get('results') or {}).get('rows', []):
        if row.get('row_id') == row_id:
            path = row.get('preview_path')
            if path and os.path.isfile(path):
                return send_file(path, mimetype='image/png')
    preview_glob = os.path.join(PREVIEWS_DIR, task_id, f'{row_id}.png')
    if os.path.isfile(preview_glob):
        return send_file(preview_glob, mimetype='image/png')
    return jsonify({'code': 404, 'message': '预览不存在', 'data': None}), 404


@invoice_verify_bp.route('/evidence/<row_id>', methods=['GET'])
@jwt_required()
def get_evidence(row_id):
    task_id = request.args.get('task_id', '')
    if not task_id:
        return jsonify({'code': 400, 'message': '缺少 task_id', 'data': None}), 400
    task, err = _require_task_access(task_id)
    if err:
        return err
    path = os.path.join(EVIDENCE_DIR, task_id, f'{row_id}.png')
    if os.path.isfile(path):
        return send_file(path, mimetype='image/png')
    if task:
        for row in (task.get('results') or {}).get('rows', []):
            if row.get('row_id') == row_id and row.get('evidence_path'):
                p = row['evidence_path']
                if os.path.isfile(p):
                    return send_file(p, mimetype='image/png')
    return jsonify({'code': 404, 'message': '凭证不存在', 'data': None}), 404


@invoice_verify_bp.route('/download-excel/<task_id>', methods=['GET'])
@invoice_verify_bp.route('/download-excel', methods=['POST'])
@jwt_required()
def download_excel(task_id=None):
    if request.method == 'POST':
        data = request.get_json(silent=True) or {}
        task_id = data.get('task_id') or task_id
    if not task_id:
        return jsonify({'code': 400, 'message': '缺少 task_id', 'data': None}), 400
    task, err = _require_task_access(task_id)
    if err:
        return err
    report_path = (task.get('results') or {}).get('report_path')
    if not report_path or not os.path.isfile(report_path):
        return jsonify({'code': 404, 'message': '报告尚未生成', 'data': None}), 404
    filename = os.path.basename(report_path)
    return send_file(report_path, as_attachment=True, download_name=filename)


@invoice_verify_bp.route('/health', methods=['GET'])
@jwt_required()
def health_check():
    ok = bool(JISUAPI_APPKEY)
    ocr_engine = os.environ.get('INVOICE_OCR_ENGINE', 'free')
    return jsonify({
        'code': 200,
        'message': 'ok' if ok else '未配置 JISUAPI_APPKEY（查验不可用）',
        'data': {
            'appkey_configured': ok,
            'ocr_engine': ocr_engine,
            'ocr_pipeline': 'pdf_text → qr → paddleocr（免费）',
        },
    })
