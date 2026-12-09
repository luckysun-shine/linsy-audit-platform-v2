"""发票批量查验任务流水线"""
import json
import os
import threading
import uuid
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime

from config.invoice_verify_config import (
    EVIDENCE_DIR, RESPONSES_DIR, REPORTS_DIR,
    MAX_CONCURRENCY, PROGRESS_UPDATE_EVERY,
)
from services.invoice_ocr_service import ocr_invoice_file
from services.invoice_verify_service import (
    build_verify_params, parse_verify_result,
)
from services.invoice_evidence_service import generate_evidence_png
from services.invoice_asset_service import get_invoice_asset_service
from services.jisuapi_client import verify_invoice, JisuApiError
from utils.excel_generator_invoice import generate_invoice_verify_excel_report


class _SeenKeys:
    """线程安全的发票去重集合"""

    def __init__(self):
        self._keys = set()
        self._lock = threading.Lock()

    def is_duplicate(self, key):
        if not key:
            return False
        with self._lock:
            if key in self._keys:
                return True
            self._keys.add(key)
            return False


def _invoice_key(ocr):
    code = ocr.get('code') or ''
    number = ocr.get('number') or ''
    return f'{code}_{number}' if number else ''


def process_single_file(file_path, file_meta, task_id, operator='', seen_keys=None):
    """处理单个发票文件，返回结果行 dict"""
    row_id = str(uuid.uuid4())
    original_name = file_meta.get('original_name') or os.path.basename(file_path)
    relative_path = file_meta.get('original_path') or original_name
    client_local_path = file_meta.get('client_local_path') or ''

    evidence_path = os.path.join(EVIDENCE_DIR, task_id, f'{row_id}.png')
    response_path = os.path.join(RESPONSES_DIR, task_id, f'{row_id}.json')

    row = {
        'row_id': row_id,
        'filename': original_name,
        'relative_path': relative_path,
        'client_local_path': client_local_path,
        'original_path': file_path,
        'evidence_path': None,
        'ocr': {},
        'verify': None,
        'risk_tags': [],
        'risk_level': 'medium',
        'error': None,
    }

    ocr, ocr_raw = ocr_invoice_file(file_path)
    row['ocr'] = ocr

    os.makedirs(os.path.dirname(response_path), exist_ok=True)
    with open(response_path, 'w', encoding='utf-8') as f:
        json.dump({'ocr_raw': ocr_raw, 'ocr': ocr}, f, ensure_ascii=False, default=str)

    if not ocr.get('success'):
        row['risk_tags'] = ['ocr_failed']
        row['risk_level'] = 'medium'
        row['error'] = ocr.get('error') or 'OCR 识别失败'
        return row

    key = _invoice_key(ocr)
    if seen_keys is not None and seen_keys.is_duplicate(key):
        row['risk_tags'].append('duplicate_invoice')

    params, param_err = build_verify_params(ocr)
    if param_err:
        row['risk_tags'] = ['ocr_failed']
        row['error'] = param_err
        return row

    try:
        asset_svc = get_invoice_asset_service()
        cached_result, cached_at = asset_svc.lookup(params)
        from_cache = cached_result is not None

        if from_cache:
            api_result = cached_result
        else:
            api_result = verify_invoice(params)
            asset_svc.save(params, api_result, task_id=task_id, operator=operator)

        verify = parse_verify_result(ocr, api_result)
        verify['from_cache'] = from_cache
        verify['data_source'] = 'asset' if from_cache else 'api'
        if from_cache and cached_at:
            verify['cached_at'] = cached_at.strftime('%Y-%m-%d %H:%M:%S')

        row['verify'] = verify
        merged_tags = list(verify.get('risk_tags', []))
        if from_cache and 'from_cache' not in merged_tags:
            merged_tags.append('from_cache')
        for t in row.get('risk_tags', []):
            if t not in merged_tags:
                merged_tags.append(t)
        row['risk_tags'] = merged_tags
        row['risk_level'] = verify.get('risk_level', 'medium')

        with open(response_path, 'w', encoding='utf-8') as f:
            json.dump({
                'ocr_raw': ocr_raw, 'ocr': ocr, 'verify_params': params,
                'verify_result': api_result, 'from_cache': from_cache,
            }, f, ensure_ascii=False, default=str)

        generate_evidence_png(row, task_id, operator=operator, output_path=evidence_path)
        row['evidence_path'] = evidence_path

    except JisuApiError as e:
        row['verify'] = {'success': False, 'error_code': e.status, 'message': e.message}
        row['risk_tags'] = ['verify_failed']
        row['risk_level'] = 'medium'
        row['error'] = e.message
        with open(response_path, 'w', encoding='utf-8') as f:
            json.dump({'ocr_raw': ocr_raw, 'ocr': ocr, 'verify_params': params, 'error': e.message, 'error_code': e.status}, f, ensure_ascii=False)

    except Exception as e:
        row['risk_tags'] = ['verify_failed']
        row['error'] = str(e)
        row['risk_level'] = 'medium'

    return row


def summarize_results(rows):
    """统计任务结果"""
    stats = {
        'total': len(rows),
        'normal': 0,
        'void': 0,
        'red_flush': 0,
        'verify_failed': 0,
        'ocr_failed': 0,
        'high_risk': 0,
        'cache_hits': 0,
        'api_calls': 0,
    }
    for r in rows:
        v = r.get('verify') or {}
        state = v.get('state')
        if v.get('from_cache'):
            stats['cache_hits'] += 1
        elif v.get('data_source') == 'api' and v.get('success'):
            stats['api_calls'] += 1
        if state == 1:
            stats['normal'] += 1
        elif state == 2:
            stats['void'] += 1
        elif state in (3, 7, 8):
            stats['red_flush'] += 1
        if 'ocr_failed' in r.get('risk_tags', []):
            stats['ocr_failed'] += 1
        if 'verify_failed' in r.get('risk_tags', []):
            stats['verify_failed'] += 1
        if r.get('risk_level') == 'high':
            stats['high_risk'] += 1
    return stats


def _process_one(idx, file_path, file_mapping, task_id, operator, seen_keys):
    meta = file_mapping.get(file_path, {})
    row = process_single_file(file_path, meta, task_id, operator=operator, seen_keys=seen_keys)
    return idx, row


def run_batch_task(
    task_id,
    file_paths,
    file_mapping,
    operator='',
    patch_task_fn=None,
    should_cancel_fn=None,
):
    """执行批量查验（并发 OCR + 限流 API）"""
    total = len(file_paths)
    seen_keys = _SeenKeys()
    rows = [None] * total
    workers = max(1, min(MAX_CONCURRENCY, total))
    completed = 0
    progress_lock = threading.Lock()

    def _report_progress(done):
        if not patch_task_fn:
            return
        progress = int(10 + done / max(total, 1) * 80)
        patch_task_fn(
            task_id,
            progress=progress,
            processed_files=done,
            message=f'正在查验 {done}/{total}（并发 {workers}）...',
        )

    executor = ThreadPoolExecutor(max_workers=workers)
    pending = {}
    next_idx = 0
    cancelled = False

    def _submit_next():
        nonlocal next_idx
        while next_idx < total and len(pending) < workers:
            idx = next_idx
            fp = file_paths[idx]
            future = executor.submit(
                _process_one, idx, fp, file_mapping, task_id, operator, seen_keys,
            )
            pending[future] = idx
            next_idx += 1

    try:
        _submit_next()
        while pending:
            if should_cancel_fn and should_cancel_fn(task_id):
                cancelled = True
                break

            done, _ = wait(
                tuple(pending),
                timeout=0.5,
                return_when=FIRST_COMPLETED,
            )
            if not done:
                continue

            for future in done:
                pending.pop(future, None)
                idx, row = future.result()
                rows[idx] = row
                with progress_lock:
                    completed += 1
                    if completed == total or completed % PROGRESS_UPDATE_EVERY == 0:
                        _report_progress(completed)
            _submit_next()
    finally:
        if cancelled:
            for future in pending:
                future.cancel()
            # 正在执行的单文件不会被强杀；它会完成当前 OCR/API 后退出。
            executor.shutdown(wait=False, cancel_futures=True)
        else:
            executor.shutdown(wait=True)

    completed_rows = [row for row in rows if row is not None]
    if cancelled:
        return {
            'rows': completed_rows,
            'stats': summarize_results(completed_rows),
            'report_path': None,
            'report_filename': None,
            'cancelled': True,
        }

    if should_cancel_fn and should_cancel_fn(task_id):
        return {
            'rows': completed_rows,
            'stats': summarize_results(completed_rows),
            'report_path': None,
            'report_filename': None,
            'cancelled': True,
        }

    if patch_task_fn:
        patch_task_fn(task_id, progress=92, message='正在生成 Excel 报告...')

    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    report_path = os.path.join(REPORTS_DIR, f'发票查验汇总报告_{task_id[:8]}_{ts}.xlsx')
    generate_invoice_verify_excel_report(rows, report_path)

    stats = summarize_results(rows)
    return {
        'rows': rows,
        'stats': stats,
        'report_path': report_path,
        'report_filename': os.path.basename(report_path),
        'cancelled': False,
    }
