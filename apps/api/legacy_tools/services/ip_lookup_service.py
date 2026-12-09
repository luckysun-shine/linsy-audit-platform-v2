"""IP 归属地批量查询：文件解析、预检、查询编排"""
from __future__ import annotations

import io
import re
from typing import Any, Dict, List, Optional, Set, Tuple

import pandas as pd

from config.ip_lookup_config import IP_LOOKUP_MAX_ROWS, SOURCE_LABELS
from services.excel_merge_split_service import (
    CSV_VIRTUAL_SHEET_NAME,
    inspect_table_file,
    read_table,
)
from services.ip_geo_resolver import (
    HybridIpLookup,
    _get_cached_result,
    hybrid_lookup,
    is_private_ip,
    is_valid_ipv4,
    normalize_ip,
)
from utils.excel_generator_ip import generate_ip_lookup_excel


IP_COLUMN_HINTS = re.compile(r'ip|地址|address', re.I)


def _normalize_df_columns(df: pd.DataFrame) -> pd.DataFrame:
    """统一列名为字符串并去除首尾空格，避免前后端列名不一致。"""
    new_cols = []
    for i, c in enumerate(df.columns):
        if pd.isna(c):
            new_cols.append(f'Unnamed_{i}')
        else:
            new_cols.append(str(c).strip())
    df = df.copy()
    df.columns = new_cols
    return df


def resolve_ip_column(df: pd.DataFrame, ip_column: str) -> str:
    """解析 IP 列名，支持去空格与大小写不敏感匹配。"""
    df = _normalize_df_columns(df)
    target = (ip_column or '').strip()
    if not target:
        raise ValueError('请选择 IP 列')

    if target in df.columns:
        return target

    lower_map = {str(c).lower(): c for c in df.columns}
    if target.lower() in lower_map:
        return lower_map[target.lower()]

    available = list(df.columns)
    raise ValueError(f'未找到列「{ip_column}」，可用列：{available}')


def suggest_ip_column(columns: List[str]) -> Optional[str]:
    for col in columns:
        if IP_COLUMN_HINTS.search(str(col)):
            return str(col)
    return columns[0] if columns else None


def load_dataframe(
    file_bytes: bytes,
    filename: str,
    sheet_name: Optional[str],
    header_row: int,
) -> Tuple[pd.DataFrame, str]:
    info = inspect_table_file(file_bytes, filename, preview_rows=0, header_row=header_row)
    sheets = info.get('sheets') or []
    if not sheets:
        raise ValueError('文件无有效工作表')
    target = sheet_name
    if not target:
        target = sheets[0]['name']
    sheet_key: Any = target
    if info.get('format') == 'csv':
        sheet_key = 0
    else:
        names = [s['name'] for s in sheets]
        if target not in names:
            sheet_key = names[0]
            target = names[0]
    df = read_table(file_bytes, filename, sheet_key, header_row)
    df = _normalize_df_columns(df)
    if len(df) > IP_LOOKUP_MAX_ROWS:
        raise ValueError(f'行数超过上限 {IP_LOOKUP_MAX_ROWS}')
    return df, str(target)


def collect_unique_public_ips(df: pd.DataFrame, ip_column: str) -> Tuple[List[str], Dict[str, int], pd.DataFrame]:
    """返回唯一公网 IP 列表、统计，以及列名规范化后的 DataFrame。"""
    df = _normalize_df_columns(df)
    col = resolve_ip_column(df, ip_column)

    seen: Set[str] = set()
    stats = {'invalid': 0, 'private': 0}
    ordered: List[str] = []

    for val in df[col].tolist():
        ip, _, _ = normalize_ip(val)
        if not ip:
            stats['invalid'] += 1
            continue
        if not is_valid_ipv4(ip):
            stats['invalid'] += 1
            continue
        if is_private_ip(ip):
            stats['private'] += 1
            continue
        if ip not in seen:
            seen.add(ip)
            ordered.append(ip)
    return ordered, stats, df


def build_preview(
    file_bytes: bytes,
    filename: str,
    ip_column: str,
    sheet_name: Optional[str],
    header_row: int,
    lookup: HybridIpLookup = hybrid_lookup,
) -> Dict[str, Any]:
    df, _ = load_dataframe(file_bytes, filename, sheet_name, header_row)
    unique_ips, row_stats, df = collect_unique_public_ips(df, ip_column)

    cache_hit = 0
    for ip in unique_ips:
        if _get_cached_result(ip):
            cache_hit += 1

    online_ok = lookup.online_configured
    need_api = max(0, len(unique_ips) - cache_hit) if online_ok else 0

    return {
        'total_rows': int(len(df)),
        'unique_ips': len(unique_ips),
        'invalid_count': row_stats['invalid'],
        'private_count': row_stats['private'],
        'cache_hit_count': cache_hit,
        'need_api_calls': need_api,
        'online_configured': online_ok,
        'alicloud_configured': online_ok,
        'can_process': online_ok or lookup.offline_available,
        'offline_available': lookup.offline_available,
    }


def run_query(
    file_bytes: bytes,
    filename: str,
    ip_column: str,
    sheet_name: Optional[str],
    header_row: int,
    keep_original_columns: bool = True,
    lookup: HybridIpLookup = hybrid_lookup,
    progress_callback: Optional[Any] = None,
) -> Tuple[bytes, Dict[str, Any], List[Dict[str, Any]]]:
    def _emit(phase: str, phase_label: str, percent: int, message: str, **extra):
        if not progress_callback:
            return
        progress_callback({
            'phase': phase,
            'phase_label': phase_label,
            'percent': min(99, max(0, percent)),
            'message': message,
            **extra,
        })

    _emit('loading', '解析文件', 2, '正在读取表格…')

    df, _ = load_dataframe(file_bytes, filename, sheet_name, header_row)
    col = resolve_ip_column(df, ip_column)

    unique_ips, _, df = collect_unique_public_ips(df, ip_column)
    total_rows = int(len(df))
    total_unique = len(unique_ips)

    _emit(
        'lookup_ips',
        '查询唯一 IP',
        5,
        f'共 {total_rows} 行，{total_unique} 个唯一公网 IP 待查询',
        total_rows=total_rows,
        total_unique_ips=total_unique,
        processed_unique_ips=0,
        processed_rows=0,
        api_calls_done=0,
    )

    ip_results: Dict[str, Any] = {}
    api_counter = [0]
    live_stats = {
        'offline': 0, 'alicloud': 0, 'api': 0, 'cached': 0, 'success': 0,
        'not_found': 0, 'failed': 0,
    }
    recent_items: List[Dict[str, Any]] = []

    for idx, ip in enumerate(unique_ips):
        if ip in ip_results:
            continue
        geo = lookup.lookup(
            ip,
            use_api=True,
            api_calls_counter=api_counter,
        )
        geo_dict = geo.to_dict()
        ip_results[ip] = geo_dict

        st = geo_dict.get('status', '')
        src = geo_dict.get('source', '')
        if st == 'success' and src == 'alicloud':
            live_stats['success'] += 1
            live_stats['alicloud'] = live_stats.get('alicloud', 0) + 1
        elif st == 'success':
            live_stats['success'] += 1
            live_stats['api'] += 1
        elif st in live_stats:
            live_stats[st] += 1
        elif st == 'offline_fallback':
            live_stats['offline'] = live_stats.get('offline', 0) + 1

        recent_items.insert(0, {
            'ip': ip,
            'country': geo_dict.get('country', ''),
            'province': geo_dict.get('province', ''),
            'city': geo_dict.get('city', ''),
            'status_label': geo_dict.get('status_label', ''),
            'source_label': SOURCE_LABELS.get(geo_dict.get('source', ''), ''),
        })
        recent_items = recent_items[:20]

        if total_unique > 0:
            pct = 5 + int((idx + 1) / total_unique * 75)
        else:
            pct = 80

        should_emit = (
            idx == 0
            or idx == total_unique - 1
            or (idx + 1) % max(1, total_unique // 50) == 0
        )
        if should_emit:
            _emit(
                'lookup_ips',
                '查询唯一 IP',
                pct,
                f'已查询 {idx + 1}/{total_unique} 个唯一 IP，API 调用 {api_counter[0]} 次',
                total_rows=total_rows,
                total_unique_ips=total_unique,
                processed_unique_ips=idx + 1,
                processed_rows=0,
                api_calls_done=api_counter[0],
                live_stats={**live_stats},
                recent_items=recent_items,
            )

    _emit(
        'map_rows',
        '映射到各行',
        85,
        f'正在将 {total_unique} 个 IP 结果映射到 {total_rows} 行…',
        total_rows=total_rows,
        total_unique_ips=total_unique,
        processed_unique_ips=total_unique,
        processed_rows=0,
        api_calls_done=api_counter[0],
        live_stats={**live_stats},
    )

    rows_out: List[Dict[str, Any]] = []
    stats = {
        'total': total_rows,
        'offline': 0,
        'alicloud': 0,
        'api': 0,
        'cached': 0,
        'private': 0,
        'invalid': 0,
        'not_found': 0,
        'failed': 0,
        'api_calls_used': api_counter[0],
    }

    row_values = df[col].tolist()
    for idx, val in enumerate(row_values):
        ip_norm, ip_raw, note = normalize_ip(val)
        row_index = idx + header_row + 2

        if not ip_norm or not is_valid_ipv4(ip_norm):
            geo_dict = {
                'ip': ip_norm or ip_raw,
                'status': 'invalid',
                'status_label': '无效 IP',
                'source': '',
            }
            stats['invalid'] += 1
        elif is_private_ip(ip_norm):
            geo_dict = lookup.lookup(ip_norm).to_dict()
            stats['private'] += 1
        else:
            geo_dict = ip_results.get(ip_norm) or lookup.lookup(ip_norm).to_dict()
            st = geo_dict.get('status', '')
            src = geo_dict.get('source', '')
            if st in stats:
                stats[st] += 1
            elif st == 'offline_fallback':
                stats['offline'] += 1
            elif st == 'success' and src == 'alicloud':
                stats['alicloud'] += 1
            elif st == 'success':
                stats['api'] += 1

        src = geo_dict.get('source', '')
        rows_out.append({
            'row_index': row_index,
            'ip_raw': ip_raw,
            'ip_normalized': ip_norm,
            'country': geo_dict.get('country', ''),
            'province': geo_dict.get('province', ''),
            'city': geo_dict.get('city', ''),
            'area': geo_dict.get('area', ''),
            'isp': geo_dict.get('isp', ''),
            'source': src,
            'source_label': SOURCE_LABELS.get(src, src),
            'status': geo_dict.get('status', ''),
            'status_label': geo_dict.get('status_label', ''),
            'queried_at': geo_dict.get('queried_at', ''),
            'note': note or geo_dict.get('message') or '',
        })

        if total_rows > 0 and (idx == 0 or idx == total_rows - 1 or (idx + 1) % max(1, total_rows // 20) == 0):
            map_pct = 85 + int((idx + 1) / total_rows * 10)
            _emit(
                'map_rows',
                '映射到各行',
                map_pct,
                f'已处理 {idx + 1}/{total_rows} 行',
                total_rows=total_rows,
                total_unique_ips=total_unique,
                processed_unique_ips=total_unique,
                processed_rows=idx + 1,
                api_calls_done=api_counter[0],
                live_stats={**stats},
            )

    _emit(
        'generate_excel',
        '生成 Excel',
        96,
        '正在生成结果 Excel…',
        total_rows=total_rows,
        processed_rows=total_rows,
        api_calls_done=api_counter[0],
        live_stats={**stats},
    )

    excel_bytes = generate_ip_lookup_excel(
        df if keep_original_columns else pd.DataFrame({ip_column: df[col]}),
        rows_out,
        ip_column=ip_column,
        stats=stats,
    )
    return excel_bytes, stats, rows_out
