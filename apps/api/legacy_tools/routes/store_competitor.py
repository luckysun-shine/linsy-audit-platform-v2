"""门店周边竞品分析路由"""
import json
import os
import threading
import uuid
from datetime import datetime

from flask import Blueprint, jsonify, request, send_file
from flask_jwt_extended import get_jwt_identity, jwt_required
from werkzeug.utils import secure_filename

from config.store_competitor_config import (
    IMPORTS_DIR,
    REPORTS_DIR,
    STORE_COMPETITOR_MAX_FILE_SIZE,
    STORE_COMPETITOR_RADIUS_M,
    TASK_DIR,
    TASK_REDIS_PREFIX,
    TASK_TTL_SECONDS,
)
from services.amap_place_client import diagnose_amap, is_amap_configured
from services.excel_merge_split_service import ALLOWED_EXTENSIONS, inspect_table_file
from services.store_competitor_brand_service import (
    create_brand,
    delete_brand,
    list_brands,
    set_brand_enabled,
    update_brand,
)
from services.store_competitor_service import (
    build_export_from_base,
    build_preview,
    run_analyze_task,
    suggest_columns,
)
from services.store_competitor_base_service import (
    get_base_data_meta,
    get_store_detail,
    merge_and_filter_rows,
)
from utils.redis_cache import redis_cache

store_competitor_bp = Blueprint('store_competitor', __name__)

task_status = {}
task_lock = threading.Lock()
os.makedirs(TASK_DIR, exist_ok=True)
os.makedirs(REPORTS_DIR, exist_ok=True)
os.makedirs(IMPORTS_DIR, exist_ok=True)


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
    if len(raw) > STORE_COMPETITOR_MAX_FILE_SIZE:
        return b'', '', f'文件不能超过 {STORE_COMPETITOR_MAX_FILE_SIZE // 1024 // 1024}MB'
    return raw, storage.filename, ''


def _operator():
    try:
        return str(get_jwt_identity() or '')
    except Exception:
        return ''


def _task_redis_key(task_id):
    return f'{TASK_REDIS_PREFIX}{task_id}'


def _task_file_path(task_id):
    return os.path.join(TASK_DIR, f'{os.path.basename(str(task_id))}.json')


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
    with task_lock:
        task = task_status.get(task_id) or _load_task_from_store(task_id)
        if not task:
            return
        task['status'] = 'processing'
        task['progress'] = progress_data
        task['updated_at'] = datetime.now().isoformat(timespec='seconds')
        _persist_task_unlocked(task_id, task)


def _parse_mapping(raw) -> dict:
    if not raw:
        return {}
    if isinstance(raw, dict):
        return raw
    try:
        return json.loads(raw)
    except Exception:
        return {}


# ========== 品牌白名单 ==========

@store_competitor_bp.route('/brands', methods=['GET'])
@jwt_required()
def brands_list():
    try:
        enabled_only = str(request.args.get('enabled_only', '')).lower() in ('1', 'true', 'yes')
        data = list_brands(enabled_only=enabled_only)
        return jsonify({'code': 200, 'message': 'ok', 'data': data})
    except Exception as e:
        return jsonify({'code': 500, 'message': f'获取品牌列表失败: {e}'}), 500


@store_competitor_bp.route('/brands', methods=['POST'])
@jwt_required()
def brands_create():
    try:
        payload = request.get_json(silent=True) or {}
        brand = create_brand(payload, operator=_operator())
        return jsonify({'code': 200, 'message': '创建成功', 'data': brand})
    except ValueError as e:
        return jsonify({'code': 400, 'message': str(e)}), 400
    except Exception as e:
        return jsonify({'code': 500, 'message': f'创建品牌失败: {e}'}), 500


@store_competitor_bp.route('/brands/<int:brand_id>', methods=['PUT'])
@jwt_required()
def brands_update(brand_id):
    try:
        payload = request.get_json(silent=True) or {}
        brand = update_brand(brand_id, payload, operator=_operator())
        return jsonify({'code': 200, 'message': '更新成功', 'data': brand})
    except ValueError as e:
        return jsonify({'code': 400, 'message': str(e)}), 400
    except Exception as e:
        return jsonify({'code': 500, 'message': f'更新品牌失败: {e}'}), 500


@store_competitor_bp.route('/brands/<int:brand_id>/enabled', methods=['PATCH'])
@jwt_required()
def brands_enabled(brand_id):
    try:
        payload = request.get_json(silent=True) or {}
        enabled = bool(payload.get('enabled', True))
        brand = set_brand_enabled(brand_id, enabled, operator=_operator())
        return jsonify({'code': 200, 'message': '已更新启停状态', 'data': brand})
    except ValueError as e:
        return jsonify({'code': 400, 'message': str(e)}), 400
    except Exception as e:
        return jsonify({'code': 500, 'message': f'更新启停失败: {e}'}), 500


@store_competitor_bp.route('/brands/<int:brand_id>', methods=['DELETE'])
@jwt_required()
def brands_delete(brand_id):
    try:
        delete_brand(brand_id, operator=_operator())
        return jsonify({'code': 200, 'message': '已删除', 'data': None})
    except ValueError as e:
        return jsonify({'code': 400, 'message': str(e)}), 400
    except Exception as e:
        return jsonify({'code': 500, 'message': f'删除失败: {e}'}), 500


# ========== Meta / Health ==========

@store_competitor_bp.route('/meta', methods=['GET'])
@jwt_required()
def meta():
    brands = list_brands(enabled_only=True)
    base_meta = get_base_data_meta()
    return jsonify({
        'code': 200,
        'message': 'ok',
        'data': {
            'radius_m': STORE_COMPETITOR_RADIUS_M,
            'amap_configured': is_amap_configured(),
            'enabled_brands': brands,
            'coord_system_hint': 'GCJ-02（高德坐标系）',
            'base_data': base_meta,
        },
    })


@store_competitor_bp.route('/health', methods=['GET'])
@jwt_required()
def health():
    diag = diagnose_amap()
    try:
        brands = list_brands(enabled_only=False)
        brand_ok = True
        brand_msg = f'品牌表可用，共 {len(brands)} 条'
    except Exception as e:
        brand_ok = False
        brand_msg = str(e)
    return jsonify({
        'code': 200,
        'message': 'ok',
        'data': {
            'amap': diag,
            'brands': {'ok': brand_ok, 'message': brand_msg},
            'radius_m': STORE_COMPETITOR_RADIUS_M,
            'base_data': get_base_data_meta(),
        },
    })


# ========== 底表展示 ==========

@store_competitor_bp.route('/base-data', methods=['GET'])
@jwt_required()
def base_data():
    try:
        city = (request.args.get('city') or '').strip()
        shop_keyword = (request.args.get('shop_keyword') or '').strip()
        brand_codes_raw = (request.args.get('brand_codes') or '').strip()
        brand_codes = [x.strip() for x in brand_codes_raw.split(',') if x.strip()] if brand_codes_raw else None
        has_competitor_raw = request.args.get('has_competitor')
        has_competitor = None
        if has_competitor_raw in ('1', 'true', 'yes'):
            has_competitor = True
        elif has_competitor_raw in ('0', 'false', 'no'):
            has_competitor = False

        stores, meta = merge_and_filter_rows(
            enabled_only=True,
            city=city,
            shop_keyword=shop_keyword,
            brand_codes=brand_codes,
            has_competitor=has_competitor,
        )
        slim_stores = []
        for s in stores:
            slim_stores.append({
                'store_key': s.get('store_key'),
                'store_code': s.get('store_code'),
                'store_name': s.get('store_name'),
                'province': s.get('province'),
                'city': s.get('city'),
                'district': s.get('district'),
                'city_display': s.get('city_display') or s.get('city') or '',
                'address': s.get('address'),
                'longitude': s.get('longitude'),
                'latitude': s.get('latitude'),
                'summary': s.get('summary'),
                'poi_count': len(s.get('pois') or []),
            })
        return jsonify({
            'code': 200,
            'message': 'ok',
            'data': {
                'radius_m': meta.get('radius_m'),
                'brands_snapshot': meta.get('brands'),
                'stores': slim_stores,
                'meta': meta,
            },
        })
    except Exception as e:
        return jsonify({'code': 500, 'message': f'读取底表失败: {e}'}), 500


@store_competitor_bp.route('/base-data/store/<path:store_key>', methods=['GET'])
@jwt_required()
def base_data_store(store_key):
    try:
        brand_codes_raw = (request.args.get('brand_codes') or '').strip()
        brand_codes = [x.strip() for x in brand_codes_raw.split(',') if x.strip()] if brand_codes_raw else None
        shop_name = (request.args.get('shop_name') or '').strip()
        store = get_store_detail(
            store_key,
            brand_codes=brand_codes,
            shop_name=shop_name,
        )
        if not store:
            return jsonify({'code': 404, 'message': '门店不存在'}), 404
        return jsonify({
            'code': 200,
            'message': 'ok',
            'data': {
                'store': store,
                'radius_m': STORE_COMPETITOR_RADIUS_M,
            },
        })
    except Exception as e:
        return jsonify({'code': 500, 'message': f'读取门店明细失败: {e}'}), 500


@store_competitor_bp.route('/download/base-data', methods=['GET'])
@jwt_required()
def download_base_data():
    try:
        city = (request.args.get('city') or '').strip()
        shop_keyword = (request.args.get('shop_keyword') or '').strip()
        brand_codes_raw = (request.args.get('brand_codes') or '').strip()
        brand_codes = [x.strip() for x in brand_codes_raw.split(',') if x.strip()] if brand_codes_raw else None
        has_competitor_raw = request.args.get('has_competitor')
        has_competitor = None
        if has_competitor_raw in ('1', 'true', 'yes'):
            has_competitor = True
        elif has_competitor_raw in ('0', 'false', 'no'):
            has_competitor = False

        stores, meta = merge_and_filter_rows(
            enabled_only=True,
            city=city,
            shop_keyword=shop_keyword,
            brand_codes=brand_codes,
            has_competitor=has_competitor,
        )
        excel_bytes = build_export_from_base(stores, meta.get('brands') or [], meta)
        from io import BytesIO
        bio = BytesIO(excel_bytes)
        bio.seek(0)
        filename = f'门店周边竞品分析_底表_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
        return send_file(
            bio,
            as_attachment=True,
            download_name=filename,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
    except Exception as e:
        return jsonify({'code': 500, 'message': f'导出失败: {e}'}), 500


# ========== 导入 / 预检 / 分析 ==========

@store_competitor_bp.route('/inspect', methods=['POST'])
@jwt_required()
def inspect():
    try:
        raw, filename, err = _validate_file(request.files.get('file'))
        if err:
            return jsonify({'code': 400, 'message': err}), 400
        header_row = int(request.form.get('headerRow', 0) or 0)
        info = inspect_table_file(raw, filename, preview_rows=5, header_row=header_row)
        sheets = info.get('sheets') or []
        for sheet in sheets:
            cols = sheet.get('columns') or []
            sheet['suggestedColumns'] = suggest_columns(cols)
        return jsonify({
            'code': 200,
            'message': 'ok',
            'data': {
                'filename': filename,
                'format': info.get('format'),
                'sheets': sheets,
                'radius_m': STORE_COMPETITOR_RADIUS_M,
            },
        })
    except Exception as e:
        return jsonify({'code': 500, 'message': f'解析文件失败: {e}'}), 500


@store_competitor_bp.route('/preview', methods=['POST'])
@jwt_required()
def preview():
    try:
        raw, filename, err = _validate_file(request.files.get('file'))
        if err:
            return jsonify({'code': 400, 'message': err}), 400
        header_row = int(request.form.get('headerRow', 0) or 0)
        sheet_name = request.form.get('sheetName') or None
        mapping = _parse_mapping(request.form.get('mapping'))
        data = build_preview(raw, filename, mapping, sheet_name, header_row)
        return jsonify({'code': 200, 'message': 'ok', 'data': data})
    except ValueError as e:
        return jsonify({'code': 400, 'message': str(e)}), 400
    except Exception as e:
        return jsonify({'code': 500, 'message': f'预检失败: {e}'}), 500


def _run_async_analyze(task_id, file_bytes, filename, mapping, sheet_name, header_row, force_refresh):
    def on_progress(data):
        _update_task_progress(task_id, data)

    try:
        _update_task_progress(task_id, {
            'phase': 'starting',
            'phase_label': '任务启动',
            'percent': 1,
            'message': '任务已启动…',
            'stores_done': 0,
            'stores_total': 0,
        })
        result, excel_bytes = run_analyze_task(
            file_bytes,
            filename,
            mapping,
            sheet_name,
            header_row,
            force_refresh=force_refresh,
            progress_callback=on_progress,
            batch_id=task_id,
        )
        report_name = f'门店周边竞品分析_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
        report_path = os.path.join(REPORTS_DIR, f'{task_id}.xlsx')
        with open(report_path, 'wb') as f:
            f.write(excel_bytes)

        status = result.get('status') or 'completed'
        _persist_task(task_id, {
            'task_id': task_id,
            'status': status,
            'result': result,
            'report_path': report_path,
            'report_name': report_name,
            'progress': {
                'phase': 'done',
                'phase_label': '已完成' if status == 'completed' else '部分完成',
                'percent': 100,
                'message': '分析完成，可查看地图与导出 Excel',
                'stores_done': (result.get('stats') or {}).get('stores_done', 0),
                'stores_total': (result.get('stats') or {}).get('stores_total', 0),
                'api_calls': (result.get('stats') or {}).get('api_calls', 0),
                'cache_hits': (result.get('stats') or {}).get('cache_hits', 0),
            },
            'stats': result.get('stats'),
            'error': result.get('error'),
            'updated_at': datetime.now().isoformat(timespec='seconds'),
        })
    except Exception as e:
        print(f'store-competitor 任务失败 {task_id}: {e}')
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


@store_competitor_bp.route('/analyze', methods=['POST'])
@jwt_required()
def analyze():
    try:
        raw, filename, err = _validate_file(request.files.get('file'))
        if err:
            return jsonify({'code': 400, 'message': err}), 400
        if not is_amap_configured():
            return jsonify({'code': 400, 'message': '未配置 AMAP_WEB_KEY，无法分析'}), 400

        header_row = int(request.form.get('headerRow', 0) or 0)
        sheet_name = request.form.get('sheetName') or None
        mapping = _parse_mapping(request.form.get('mapping'))
        force_refresh = str(request.form.get('forceRefresh', '')).lower() in ('1', 'true', 'yes')

        # 预检一遍，避免空任务
        preview = build_preview(raw, filename, mapping, sheet_name, header_row)
        if not preview.get('can_analyze'):
            return jsonify({
                'code': 400,
                'message': '无法开始分析：请检查合法门店数、启用品牌与高德 Key',
                'data': preview,
            }), 400

        task_id = f'sc_{datetime.now().strftime("%Y%m%d%H%M%S")}_{uuid.uuid4().hex[:8]}'
        # 保存上传副本
        safe_name = secure_filename(filename) or 'upload.xlsx'
        import_path = os.path.join(IMPORTS_DIR, f'{task_id}_{safe_name}')
        with open(import_path, 'wb') as f:
            f.write(raw)

        _persist_task(task_id, {
            'task_id': task_id,
            'status': 'processing',
            'filename': filename,
            'import_path': import_path,
            'mapping': mapping,
            'preview': preview,
            'progress': {
                'phase': 'queued',
                'phase_label': '排队中',
                'percent': 0,
                'message': '任务已创建',
                'stores_done': 0,
                'stores_total': preview.get('valid_stores', 0),
            },
            'created_at': datetime.now().isoformat(timespec='seconds'),
            'updated_at': datetime.now().isoformat(timespec='seconds'),
            'created_by': _operator(),
        })

        t = threading.Thread(
            target=_run_async_analyze,
            args=(task_id, raw, filename, mapping, sheet_name, header_row, force_refresh),
            daemon=True,
        )
        t.start()

        return jsonify({
            'code': 200,
            'message': '分析任务已启动',
            'data': {'task_id': task_id, 'preview': preview},
        })
    except ValueError as e:
        return jsonify({'code': 400, 'message': str(e)}), 400
    except Exception as e:
        return jsonify({'code': 500, 'message': f'启动分析失败: {e}'}), 500


@store_competitor_bp.route('/task/<task_id>/status', methods=['GET'])
@jwt_required()
def task_status_api(task_id):
    task = _get_task(task_id)
    if not task:
        return jsonify({'code': 404, 'message': '任务不存在'}), 404
    return jsonify({
        'code': 200,
        'message': 'ok',
        'data': {
            'task_id': task_id,
            'status': task.get('status'),
            'progress': task.get('progress'),
            'stats': task.get('stats'),
            'error': task.get('error'),
            'report_name': task.get('report_name'),
            'updated_at': task.get('updated_at'),
        },
    })


@store_competitor_bp.route('/task/<task_id>/result', methods=['GET'])
@jwt_required()
def task_result(task_id):
    task = _get_task(task_id)
    if not task:
        return jsonify({'code': 404, 'message': '任务不存在'}), 404
    if task.get('status') not in ('completed', 'partial'):
        return jsonify({
            'code': 400,
            'message': f'任务尚未完成（当前状态：{task.get("status")}）',
            'data': {
                'task_id': task_id,
                'status': task.get('status'),
                'progress': task.get('progress'),
            },
        }), 400

    result = task.get('result') or {}
    # 可选：只返回摘要列表，减小体积；完整 pois 在单店接口
    slim_stores = []
    for s in result.get('stores') or []:
        slim_stores.append({
            'store_key': s.get('store_key'),
            'store_code': s.get('store_code'),
            'store_name': s.get('store_name'),
            'longitude': s.get('longitude'),
            'latitude': s.get('latitude'),
            'city': s.get('city'),
            'region': s.get('region'),
            'summary': s.get('summary'),
            'poi_count': len(s.get('pois') or []),
        })

    return jsonify({
        'code': 200,
        'message': 'ok',
        'data': {
            'task_id': task_id,
            'status': task.get('status'),
            'radius_m': result.get('radius_m'),
            'brands_snapshot': result.get('brands_snapshot'),
            'stores': slim_stores,
            'stats': result.get('stats'),
            'analyzed_at': result.get('analyzed_at'),
            'report_name': task.get('report_name'),
            'error': task.get('error'),
        },
    })


@store_competitor_bp.route('/task/<task_id>/store/<path:store_key>', methods=['GET'])
@jwt_required()
def task_store_detail(task_id, store_key):
    task = _get_task(task_id)
    if not task:
        return jsonify({'code': 404, 'message': '任务不存在'}), 404
    result = task.get('result') or {}
    for s in result.get('stores') or []:
        if str(s.get('store_key')) == str(store_key):
            return jsonify({
                'code': 200,
                'message': 'ok',
                'data': {
                    'store': s,
                    'radius_m': result.get('radius_m'),
                    'brands_snapshot': result.get('brands_snapshot'),
                },
            })
    return jsonify({'code': 404, 'message': '门店不存在'}), 404


@store_competitor_bp.route('/download/<task_id>', methods=['GET'])
@jwt_required()
def download(task_id):
    task = _get_task(task_id)
    if not task:
        return jsonify({'code': 404, 'message': '任务不存在'}), 404
    path = task.get('report_path')
    if not path or not os.path.isfile(path):
        return jsonify({'code': 404, 'message': '报告文件不存在'}), 404
    name = task.get('report_name') or f'{task_id}.xlsx'
    return send_file(
        path,
        as_attachment=True,
        download_name=name,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
