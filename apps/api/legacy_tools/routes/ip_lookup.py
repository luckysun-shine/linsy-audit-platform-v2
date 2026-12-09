"""IP 归属地查询路由"""
import json
import os
import threading
import uuid
from datetime import datetime

from flask import Blueprint, jsonify, request, send_file
from flask_jwt_extended import get_jwt_identity, jwt_required
from werkzeug.utils import secure_filename

from config.ip_lookup_config import (
    ALICLOUD_IP_APPCODE,
    ALICLOUD_IP_API_URL,
    IP_LOOKUP_MAX_FILE_SIZE,
    REPORTS_DIR,
    TASK_DIR,
    TASK_REDIS_PREFIX,
    TASK_TTL_SECONDS,
)
from services.excel_merge_split_service import ALLOWED_EXTENSIONS
from services.alicloud_ip_client import diagnose_alicloud_ip_api
from services.ip_geo_resolver import (
    clear_ip_lookup_cache,
    count_ip_lookup_cache,
    hybrid_lookup,
)
from services.ip_lookup_service import (
    build_preview,
    load_dataframe,
    run_query,
    suggest_ip_column,
)
from services.excel_merge_split_service import inspect_table_file
from utils.redis_cache import redis_cache

ip_lookup_bp = Blueprint('ip_lookup', __name__)

task_status = {}
task_lock = threading.Lock()
os.makedirs(TASK_DIR, exist_ok=True)
os.makedirs(REPORTS_DIR, exist_ok=True)


def _ext_ok(name: str) -> bool:
    if not name:
        return False
    low = name.lower()
    return any(low.endswith(ext) for ext in ALLOWED_EXTENSIONS)


def _validate_file(storage):
    if not storage or not storage.filename:
        return b'', '', '文件名为空'
    if not _ext_ok(storage.filename):
        return b'', '', '仅支持 .xlsx 或 .csv 格式'
    raw = storage.read()
    if len(raw) == 0:
        return b'', '', '文件为空'
    if len(raw) > IP_LOOKUP_MAX_FILE_SIZE:
        return b'', '', f'文件不能超过 {IP_LOOKUP_MAX_FILE_SIZE // 1024 // 1024}MB'
    return raw, storage.filename, ''


def _task_redis_key(task_id):
    return f'{TASK_REDIS_PREFIX}{task_id}'


def _task_file_path(task_id):
    return os.path.join(TASK_DIR, f'{os.path.basename(str(task_id))}.json')


def _patch_task(task_id, **fields):
    with task_lock:
        task = task_status.get(task_id) or _load_task_from_store(task_id)
        if task is None:
            task = {'task_id': task_id}
        task.update(fields)
        task['updated_at'] = datetime.now().isoformat(timespec='seconds')
        _persist_task_unlocked(task_id, task)


def _load_task_from_store(task_id):
    try:
        cached = redis_cache.get(_task_redis_key(task_id))
        if cached:
            return cached
    except Exception:
        pass
    path = _task_file_path(task_id)
    if os.path.isfile(path):
        try:
            with open(path, encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    return None


def _persist_task_unlocked(task_id, task):
    task_status[task_id] = task
    try:
        redis_cache.set(_task_redis_key(task_id), task, expire=TASK_TTL_SECONDS)
    except Exception as e:
        print(f'任务写入 Redis 失败 {task_id}: {e}')
    try:
        with open(_task_file_path(task_id), 'w', encoding='utf-8') as f:
            json.dump(task, f, ensure_ascii=False, default=str)
    except Exception as e:
        print(f'任务写入文件失败 {task_id}: {e}')


def _persist_task(task_id, task):
    with task_lock:
        _persist_task_unlocked(task_id, task)


def _get_task(task_id):
    with task_lock:
        if task_id in task_status:
            return task_status[task_id]
    stored = _load_task_from_store(task_id)
    if stored:
        task_status[task_id] = stored
    return stored


def _update_task_progress(task_id, progress_data: dict):
    """合并 progress 字段并持久化。"""
    with task_lock:
        task = task_status.get(task_id) or _load_task_from_store(task_id)
        if not task:
            return
        task['status'] = 'processing'
        task['progress'] = progress_data
        task['updated_at'] = datetime.now().isoformat(timespec='seconds')
        _persist_task_unlocked(task_id, task)


def _parse_form_int(name, default=0):
    raw = request.form.get(name, str(default))
    try:
        return int(raw)
    except ValueError:
        return default


def _run_async_task(task_id, file_bytes, filename, ip_column, sheet_name, header_row, keep_original):
    def on_progress(data):
        _update_task_progress(task_id, data)

    try:
        _update_task_progress(task_id, {
            'phase': 'starting',
            'phase_label': '任务启动',
            'percent': 1,
            'message': '任务已启动，准备查询…',
        })
        excel_bytes, stats, rows = run_query(
            file_bytes,
            filename,
            ip_column,
            sheet_name or None,
            header_row,
            keep_original_columns=keep_original,
            progress_callback=on_progress,
        )
        report_name = f'IP归属地查询结果_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
        report_path = os.path.join(REPORTS_DIR, f'{task_id}.xlsx')
        with open(report_path, 'wb') as f:
            f.write(excel_bytes)

        status = 'completed'

        _persist_task(task_id, {
            'task_id': task_id,
            'status': status,
            'stats': stats,
            'preview_rows': rows[:100],
            'report_path': report_path,
            'report_name': report_name,
            'progress': {
                'phase': 'done',
                'phase_label': '已完成',
                'percent': 100,
                'message': '查询完成，可下载 Excel',
                'total_rows': stats.get('total', 0),
                'processed_rows': stats.get('total', 0),
                'api_calls_done': stats.get('api_calls_used', 0),
                'live_stats': stats,
            },
            'updated_at': datetime.now().isoformat(timespec='seconds'),
        })
    except Exception as e:
        print(f'ip-lookup 任务失败 {task_id}: {e}')
        _persist_task(task_id, {
            'task_id': task_id,
            'status': 'failed',
            'error': str(e),
            'progress': {
                'phase': 'failed',
                'phase_label': '失败',
                'percent': 0,
                'message': str(e),
            },
            'updated_at': datetime.now().isoformat(timespec='seconds'),
        })


@ip_lookup_bp.route('/inspect', methods=['POST'])
@jwt_required()
def inspect():
    file = request.files.get('file')
    data, name, err = _validate_file(file)
    if err:
        return jsonify({'code': 400, 'message': err}), 400

    header_row = _parse_form_int('headerRow', 0)
    if header_row < 0 or header_row > 50:
        return jsonify({'code': 400, 'message': 'headerRow 应在 0～50 之间'}), 400

    try:
        info = inspect_table_file(data, name, preview_rows=8, header_row=header_row)
        for sheet in info.get('sheets', []):
            sheet['columns'] = [str(c).strip() for c in (sheet.get('columns') or [])]
            sheet['suggestedIpColumn'] = suggest_ip_column(sheet.get('columns') or [])
        return jsonify({'code': 200, 'message': 'ok', 'data': {**info, 'headerRow': header_row}})
    except Exception as e:
        print(f'ip-lookup inspect 失败: {e}')
        return jsonify({'code': 400, 'message': f'解析失败：{e}'}), 400


@ip_lookup_bp.route('/preview', methods=['POST'])
@jwt_required()
def preview():
    file = request.files.get('file')
    data, name, err = _validate_file(file)
    if err:
        return jsonify({'code': 400, 'message': err}), 400

    ip_column = (request.form.get('ipColumn') or '').strip()
    if not ip_column:
        return jsonify({'code': 400, 'message': '请选择 IP 列'}), 400

    header_row = _parse_form_int('headerRow', 0)
    sheet_name = (request.form.get('sheetName') or '').strip() or None

    try:
        result = build_preview(data, name, ip_column, sheet_name, header_row)
        return jsonify({'code': 200, 'message': 'ok', 'data': result})
    except Exception as e:
        print(f'ip-lookup preview 失败: {e}')
        return jsonify({'code': 400, 'message': str(e)}), 400


@ip_lookup_bp.route('/query', methods=['POST'])
@jwt_required()
def query():
    file = request.files.get('file')
    data, name, err = _validate_file(file)
    if err:
        return jsonify({'code': 400, 'message': err}), 400

    ip_column = (request.form.get('ipColumn') or '').strip()
    if not ip_column:
        return jsonify({'code': 400, 'message': '请选择 IP 列'}), 400

    header_row = _parse_form_int('headerRow', 0)
    sheet_name = (request.form.get('sheetName') or '').strip() or None
    keep_original = request.form.get('keepOriginalColumns', 'true').lower() != 'false'

    try:
        df, _ = load_dataframe(data, name, sheet_name, header_row)
        row_count = len(df)
    except Exception as e:
        print(f'ip-lookup query load 失败: {e}')
        return jsonify({'code': 400, 'message': str(e)}), 400

    task_id = str(uuid.uuid4())
    user = get_jwt_identity()
    row_count = len(df)

    task = {
        'task_id': task_id,
        'filename': secure_filename(name),
        'user': user,
        'status': 'processing',
        'mode': 'async',
        'created_at': datetime.now().isoformat(timespec='seconds'),
        'progress': {
            'phase': 'queued',
            'phase_label': '排队中',
            'percent': 0,
            'message': '任务已创建，等待执行…',
            'total_rows': row_count,
            'processed_rows': 0,
            'total_unique_ips': 0,
            'processed_unique_ips': 0,
            'api_calls_done': 0,
        },
    }
    _persist_task(task_id, task)

    thread = threading.Thread(
        target=_run_async_task,
        args=(task_id, data, name, ip_column, sheet_name, header_row, keep_original),
        daemon=True,
    )
    thread.start()

    return jsonify({
        'code': 200,
        'message': 'ok',
        'data': {
            'mode': 'async',
            'task_id': task_id,
            'status': 'processing',
            'total_rows': row_count,
        },
    })


@ip_lookup_bp.route('/task/<task_id>/status', methods=['GET'])
@jwt_required()
def task_status_api(task_id):
    task = _get_task(task_id)
    if not task:
        return jsonify({'code': 404, 'message': '任务不存在'}), 404
    return jsonify({'code': 200, 'message': 'ok', 'data': task})


@ip_lookup_bp.route('/task/<task_id>/result', methods=['GET'])
@jwt_required()
def task_result(task_id):
    task = _get_task(task_id)
    if not task:
        return jsonify({'code': 404, 'message': '任务不存在'}), 404
    rows = task.get('preview_rows') or []
    return jsonify({'code': 200, 'message': 'ok', 'data': {'rows': rows, 'stats': task.get('stats')}})


@ip_lookup_bp.route('/download/<task_id>', methods=['GET'])
@jwt_required()
def download(task_id):
    task = _get_task(task_id)
    if not task:
        return jsonify({'code': 404, 'message': '任务不存在'}), 404
    path = task.get('report_path')
    if not path or not os.path.isfile(path):
        return jsonify({'code': 404, 'message': '报告尚未生成'}), 404
    return send_file(
        path,
        as_attachment=True,
        download_name=task.get('report_name') or 'IP归属地查询结果.xlsx',
    )


@ip_lookup_bp.route('/quota', methods=['GET'])
@jwt_required()
def quota():
    return jsonify({
        'code': 200,
        'message': 'ok',
        'data': {
            'offline_available': hybrid_lookup.offline_available,
            'online_configured': hybrid_lookup.online_configured,
            'alicloud_configured': hybrid_lookup.online_configured,
            'cache_count': count_ip_lookup_cache(),
        },
    })


@ip_lookup_bp.route('/cache/clear', methods=['POST'])
@jwt_required()
def clear_cache():
    deleted = clear_ip_lookup_cache()
    return jsonify({
        'code': 200,
        'message': f'已清理 {deleted} 条 IP 归属地缓存',
        'data': {'deleted_count': deleted},
    })


@ip_lookup_bp.route('/diagnose', methods=['GET'])
@jwt_required()
def diagnose():
    test_ip = (request.args.get('ip') or '8.8.8.8').strip()
    data = diagnose_alicloud_ip_api(test_ip)
    ok = data.get('api_ok')
    return jsonify({
        'code': 200,
        'message': data.get('api_message') or ('ok' if ok else '诊断未通过'),
        'data': data,
    })


@ip_lookup_bp.route('/health', methods=['GET'])
@jwt_required()
def health():
    return jsonify({
        'code': 200,
        'message': 'ok',
        'data': {
            'offline_available': hybrid_lookup.offline_available,
            'xdb_path': hybrid_lookup.offline.xdb_path,
            'online_configured': hybrid_lookup.online_configured,
            'alicloud_api_url': ALICLOUD_IP_API_URL or None,
            'alicloud_appcode_set': bool(ALICLOUD_IP_APPCODE),
        },
    })
