"""门店周边竞品分析：导入、预检、编排检索、汇总"""
from __future__ import annotations

import hashlib
import json
import re
import time
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Tuple

import pandas as pd

from config.store_competitor_config import (
    CACHE_TTL_SECONDS,
    POI_REDIS_PREFIX,
    STORE_COMPETITOR_API_INTERVAL_MS,
    STORE_COMPETITOR_MAX_STORES,
    STORE_COMPETITOR_RADIUS_M,
)
from services.amap_place_client import AmapPlaceError, is_amap_configured, search_around
from services.excel_merge_split_service import inspect_table_file, read_table
from services.store_competitor_brand_service import (
    keyword_request_count,
    list_brands,
    snapshot_enabled_brands,
)
from services.store_competitor_base_service import (
    fetch_ods_rows,
    get_latest_ods_load_time,
    make_store_key,
    upsert_local_rows,
)
from utils.excel_generator_store_competitor import generate_store_competitor_excel
from utils.geo_utils import haversine_m, normalize_coord, parse_location
from utils.redis_cache import redis_cache

COLUMN_HINTS = {
    'store_code': re.compile(r'编码|code|编号|店号', re.I),
    'store_name': re.compile(r'门店|店名|名称|name', re.I),
    'longitude': re.compile(r'经度|longitude|lng|lon', re.I),
    'latitude': re.compile(r'纬度|latitude|lat', re.I),
    'city': re.compile(r'城市|city', re.I),
    'region': re.compile(r'大区|片区|区域|region|area', re.I),
}


def _normalize_df_columns(df: pd.DataFrame) -> pd.DataFrame:
    new_cols = []
    for i, c in enumerate(df.columns):
        if pd.isna(c):
            new_cols.append(f'Unnamed_{i}')
        else:
            new_cols.append(str(c).strip())
    df = df.copy()
    df.columns = new_cols
    return df


def suggest_columns(columns: List[str]) -> Dict[str, Optional[str]]:
    suggested = {k: None for k in COLUMN_HINTS}
    used = set()
    for key, pattern in COLUMN_HINTS.items():
        for col in columns:
            if col in used:
                continue
            if pattern.search(str(col)):
                # 经纬度避免互相误匹配：longitude 优先匹配「经度」
                if key == 'longitude' and re.search(r'纬度|latitude|^lat$', str(col), re.I):
                    continue
                if key == 'latitude' and re.search(r'经度|longitude|lng|lon', str(col), re.I):
                    continue
                suggested[key] = col
                used.add(col)
                break
    return suggested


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
    target = sheet_name or sheets[0]['name']
    sheet_key: Any = target
    if info.get('format') == 'csv':
        sheet_key = 0
    else:
        names = [s['name'] for s in sheets]
        if target not in names:
            target = names[0]
            sheet_key = names[0]
    df = read_table(file_bytes, filename, sheet_key, header_row)
    df = _normalize_df_columns(df)
    if len(df) > STORE_COMPETITOR_MAX_STORES:
        raise ValueError(f'门店行数超过上限 {STORE_COMPETITOR_MAX_STORES}')
    return df, str(target)


def _cell_str(val) -> str:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return ''
    if isinstance(val, float) and val == int(val):
        return str(int(val))
    return str(val).strip()


def parse_stores(
    df: pd.DataFrame,
    mapping: Dict[str, str],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """返回 (合法门店列表, 非法行列表)。"""
    df = _normalize_df_columns(df)
    name_col = (mapping.get('store_name') or '').strip()
    lng_col = (mapping.get('longitude') or '').strip()
    lat_col = (mapping.get('latitude') or '').strip()
    if not name_col or name_col not in df.columns:
        raise ValueError('请正确映射门店名称列')
    if not lng_col or lng_col not in df.columns:
        raise ValueError('请正确映射经度列')
    if not lat_col or lat_col not in df.columns:
        raise ValueError('请正确映射纬度列')

    code_col = (mapping.get('store_code') or '').strip() or None
    city_col = (mapping.get('city') or '').strip() or None
    region_col = (mapping.get('region') or '').strip() or None
    if code_col and code_col not in df.columns:
        code_col = None
    if city_col and city_col not in df.columns:
        city_col = None
    if region_col and region_col not in df.columns:
        region_col = None

    valid: List[Dict[str, Any]] = []
    invalid: List[Dict[str, Any]] = []

    for idx, row in df.iterrows():
        store_name = _cell_str(row.get(name_col))
        coord = normalize_coord(row.get(lng_col), row.get(lat_col))
        row_no = int(idx) + 1 if isinstance(idx, (int, float)) else idx
        if not store_name:
            invalid.append({'row': row_no, 'reason': '门店名称为空'})
            continue
        if not coord:
            invalid.append({'row': row_no, 'reason': '经纬度无效', 'store_name': store_name})
            continue
        lng, lat = coord
        store_code = _cell_str(row.get(code_col)) if code_col else ''
        store_key = make_store_key(store_name, store_code)
        valid.append({
            'store_key': store_key,
            'store_code': store_code,
            'store_name': store_name,
            'longitude': lng,
            'latitude': lat,
            'city': _cell_str(row.get(city_col)) if city_col else '',
            'region': _cell_str(row.get(region_col)) if region_col else '',
            'row_index': row_no,
        })
    return valid, invalid


def _distance_range_label(distance_m: Optional[int]) -> str:
    if distance_m is None:
        return ''
    if distance_m <= 1000:
        return '0-1km'
    if distance_m <= 2000:
        return '1-2km'
    if distance_m <= 4000:
        return '2-4km'
    if distance_m <= 6000:
        return '4-6km'
    if distance_m <= 8000:
        return '6-8km'
    return '8-10km'


def _existing_shop_names() -> set:
    names = set()
    load_time = get_latest_ods_load_time()
    if load_time:
        for row in fetch_ods_rows(load_time=load_time, radius_m=999999):
            if row.get('shop_name'):
                names.add(row['shop_name'])
    return names


def build_preview(
    file_bytes: bytes,
    filename: str,
    mapping: Dict[str, str],
    sheet_name: Optional[str],
    header_row: int,
) -> Dict[str, Any]:
    df, _ = load_dataframe(file_bytes, filename, sheet_name, header_row)
    stores, invalid = parse_stores(df, mapping)
    brands = list_brands(enabled_only=True)
    kw_count = keyword_request_count(brands)
    existing = _existing_shop_names()
    new_count = sum(1 for s in stores if s['store_name'] not in existing)
    update_count = len(stores) - new_count
    return {
        'total_rows': int(len(df)),
        'valid_stores': len(stores),
        'invalid_rows': len(invalid),
        'invalid_samples': invalid[:20],
        'brand_count': len(brands),
        'keyword_request_count': kw_count,
        'new_store_count': new_count,
        'update_store_count': update_count,
        'estimated_api_calls': len(stores) * kw_count,
        'radius_m': STORE_COMPETITOR_RADIUS_M,
        'brands': brands,
        'amap_configured': is_amap_configured(),
        'can_analyze': bool(stores) and bool(brands) and is_amap_configured(),
        'ods_load_time': get_latest_ods_load_time().isoformat() if get_latest_ods_load_time() else None,
    }


def _pois_to_local_rows(store: Dict[str, Any], pois: List[Dict[str, Any]], batch_id: str) -> List[Dict[str, Any]]:
    rows = []
    today = datetime.now().date()
    for p in pois:
        parsed = parse_location(str(p.get('location') or ''))
        cmptv_lng, cmptv_lat = parsed if parsed else (None, None)
        dist = p.get('distance_m')
        rows.append({
            'province': store.get('province') or '',
            'city': store.get('city') or '',
            'district': store.get('district') or '',
            'shop_name': store['store_name'],
            'shop_code': store.get('store_code') or '',
            'address': store.get('address') or '',
            'longitude': store['longitude'],
            'latitude': store['latitude'],
            'cmptv_store_type': p.get('brand_name') or '',
            'cmptv_store': p.get('name') or '',
            'cmptv_address': p.get('address') or '',
            'cmptv_province': '',
            'cmptv_city': store.get('city') or '',
            'cmptv_district': '',
            'cmptv_longitude': cmptv_lng,
            'cmptv_latitude': cmptv_lat,
            'distance': dist,
            'distance_range': _distance_range_label(dist),
            'load_time': today,
            'brand_code': p.get('brand_code'),
            'brand_name': p.get('brand_name'),
            'poi_id': p.get('poi_id') or '',
            'matched_keyword': p.get('matched_keyword') or '',
            'data_source': 'import_amap',
            'batch_id': batch_id,
        })
    return rows


def _poi_cache_key(lng: float, lat: float, brand_code: str, keyword: str, radius: int) -> str:
    raw = f'{lng:.6f},{lat:.6f}|{brand_code}|{keyword}|{radius}'
    digest = hashlib.md5(raw.encode('utf-8')).hexdigest()
    return f'{POI_REDIS_PREFIX}{digest}'


def _get_cached_pois(cache_key: str) -> Optional[List[Dict[str, Any]]]:
    try:
        data = redis_cache.get(cache_key)
        if isinstance(data, list):
            return data
        if isinstance(data, str):
            return json.loads(data)
    except Exception:
        pass
    return None


def _set_cached_pois(cache_key: str, pois: List[Dict[str, Any]]):
    try:
        redis_cache.set(cache_key, pois, expire=CACHE_TTL_SECONDS)
    except Exception as e:
        print(f'POI 缓存写入失败: {e}')


def _filter_pois_by_keyword(
    raw_pois: List[Dict[str, Any]],
    keyword: str,
    store_lng: float,
    store_lat: float,
    brand: Dict[str, Any],
) -> List[Dict[str, Any]]:
    filtered = []
    for poi in raw_pois:
        name = str(poi.get('name') or '')
        if keyword not in name:
            continue
        location = poi.get('location') or ''
        if isinstance(location, list):
            location = ','.join(str(x) for x in location[:2])
        dist = poi.get('distance')
        try:
            distance_m = int(float(dist)) if dist not in (None, '', []) else None
        except (TypeError, ValueError):
            distance_m = None
        if distance_m is None:
            parsed = parse_location(str(location))
            if parsed:
                distance_m = int(round(haversine_m(store_lng, store_lat, parsed[0], parsed[1])))
        tel = poi.get('tel') or ''
        if isinstance(tel, list):
            tel = ';'.join(str(x) for x in tel if x)

        filtered.append({
            'brand_code': brand['brand_code'],
            'brand_name': brand['brand_name'],
            'poi_id': str(poi.get('id') or ''),
            'name': name,
            'address': str(poi.get('address') or '') if not isinstance(poi.get('address'), list) else '',
            'location': str(location),
            'distance_m': distance_m,
            'tel': str(tel) if tel else '',
            'matched_keyword': keyword,
        })
    return filtered


def _merge_brand_pois(pois: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """同品牌内按 poi_id 去重，保留更近的。"""
    best: Dict[str, Dict[str, Any]] = {}
    no_id: List[Dict[str, Any]] = []
    for p in pois:
        pid = p.get('poi_id') or ''
        if not pid:
            no_id.append(p)
            continue
        prev = best.get(pid)
        if prev is None:
            best[pid] = p
            continue
        d1 = prev.get('distance_m')
        d2 = p.get('distance_m')
        if d2 is not None and (d1 is None or d2 < d1):
            best[pid] = p
    merged = list(best.values()) + no_id
    merged.sort(key=lambda x: (x.get('distance_m') is None, x.get('distance_m') or 10**9))
    return merged


def _assign_cross_brand(all_pois: List[Dict[str, Any]], brands_snapshot: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """跨品牌同 poi_id：按品牌 sort_order 优先归属。"""
    order = {b['brand_code']: i for i, b in enumerate(brands_snapshot)}
    best: Dict[str, Dict[str, Any]] = {}
    no_id: List[Dict[str, Any]] = []
    for p in all_pois:
        pid = p.get('poi_id') or ''
        if not pid:
            no_id.append(p)
            continue
        prev = best.get(pid)
        if prev is None:
            best[pid] = p
            continue
        o1 = order.get(prev.get('brand_code'), 999)
        o2 = order.get(p.get('brand_code'), 999)
        if o2 < o1:
            best[pid] = p
        elif o2 == o1:
            d1 = prev.get('distance_m')
            d2 = p.get('distance_m')
            if d2 is not None and (d1 is None or d2 < d1):
                best[pid] = p
    result = list(best.values()) + no_id
    result.sort(key=lambda x: (x.get('distance_m') is None, x.get('distance_m') or 10**9))
    return result


def _summarize_store(pois: List[Dict[str, Any]], brands_snapshot: List[Dict[str, Any]]) -> Dict[str, Any]:
    brand_counts = {b['brand_code']: 0 for b in brands_snapshot}
    for p in pois:
        code = p.get('brand_code')
        if code in brand_counts:
            brand_counts[code] += 1
    nearest = pois[0] if pois else None
    return {
        'brand_counts': brand_counts,
        'total_count': len(pois),
        'nearest_distance_m': nearest.get('distance_m') if nearest else None,
        'nearest_name': nearest.get('name') if nearest else '',
        'nearest_brand': nearest.get('brand_name') if nearest else '',
        'nearest_brand_code': nearest.get('brand_code') if nearest else '',
    }


def analyze_stores(
    stores: List[Dict[str, Any]],
    brands_snapshot: List[Dict[str, Any]],
    radius_m: int = None,
    force_refresh: bool = False,
    progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> Dict[str, Any]:
    radius_m = int(radius_m if radius_m is not None else STORE_COMPETITOR_RADIUS_M)
    interval = max(0, STORE_COMPETITOR_API_INTERVAL_MS) / 1000.0
    total = len(stores)
    api_calls = 0
    cache_hits = 0
    errors: List[str] = []
    store_results: List[Dict[str, Any]] = []

    def emit(**kwargs):
        if progress_callback:
            progress_callback(kwargs)

    for i, store in enumerate(stores):
        emit(
            stores_done=i,
            stores_total=total,
            api_calls=api_calls,
            cache_hits=cache_hits,
            current_store=store.get('store_name'),
            percent=round(i / max(total, 1) * 100, 1),
            phase='analyzing',
            phase_label='检索竞品',
            message=f'正在分析：{store.get("store_name")}（{i + 1}/{total}）',
        )

        lng = store['longitude']
        lat = store['latitude']
        brand_pois_raw: List[Dict[str, Any]] = []

        for brand in brands_snapshot:
            keywords = brand.get('keywords') or [brand.get('brand_name')]
            collected: List[Dict[str, Any]] = []
            for kw in keywords:
                cache_key = _poi_cache_key(lng, lat, brand['brand_code'], kw, radius_m)
                cached = None if force_refresh else _get_cached_pois(cache_key)
                if cached is not None:
                    cache_hits += 1
                    collected.extend(cached)
                    continue
                try:
                    raw = search_around(lng, lat, kw, radius=radius_m)
                    api_calls += 1
                    filtered = _filter_pois_by_keyword(raw, kw, lng, lat, brand)
                    _set_cached_pois(cache_key, filtered)
                    collected.extend(filtered)
                except AmapPlaceError as e:
                    info = str(e.info or e)
                    errors.append(f'{store.get("store_name")}/{brand.get("brand_name")}/{kw}: {info}')
                    # 配额类错误：中断后续
                    if 'OVER_LIMIT' in info.upper() or 'DAILY_QUERY' in info.upper():
                        emit(
                            stores_done=i,
                            stores_total=total,
                            api_calls=api_calls,
                            cache_hits=cache_hits,
                            percent=round(i / max(total, 1) * 100, 1),
                            phase='quota',
                            phase_label='额度不足',
                            message=info,
                        )
                        result_payload = {
                            'radius_m': radius_m,
                            'brands_snapshot': brands_snapshot,
                            'stores': store_results,
                            'stats': {
                                'stores_total': total,
                                'stores_done': len(store_results),
                                'api_calls': api_calls,
                                'cache_hits': cache_hits,
                                'errors': errors,
                            },
                            'status': 'partial',
                            'error': info,
                            'analyzed_at': datetime.now().isoformat(timespec='seconds'),
                        }
                        return result_payload
                if interval > 0:
                    time.sleep(interval)

            brand_pois_raw.extend(_merge_brand_pois(collected))

        pois = _assign_cross_brand(brand_pois_raw, brands_snapshot)
        summary = _summarize_store(pois, brands_snapshot)
        store_results.append({
            **store,
            'summary': summary,
            'pois': pois,
        })

    emit(
        stores_done=total,
        stores_total=total,
        api_calls=api_calls,
        cache_hits=cache_hits,
        percent=100,
        phase='done',
        phase_label='已完成',
        message='分析完成',
    )

    return {
        'radius_m': radius_m,
        'brands_snapshot': brands_snapshot,
        'stores': store_results,
        'stats': {
            'stores_total': total,
            'stores_done': len(store_results),
            'api_calls': api_calls,
            'cache_hits': cache_hits,
            'errors': errors[:50],
            'with_competitor': sum(1 for s in store_results if s['summary']['total_count'] > 0),
        },
        'status': 'completed' if not errors else ('partial' if store_results else 'failed'),
        'analyzed_at': datetime.now().isoformat(timespec='seconds'),
    }


def run_analyze_task(
    file_bytes: bytes,
    filename: str,
    mapping: Dict[str, str],
    sheet_name: Optional[str],
    header_row: int,
    force_refresh: bool = False,
    progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
    batch_id: Optional[str] = None,
) -> Tuple[Dict[str, Any], bytes]:
    brands_snapshot = snapshot_enabled_brands()
    if not brands_snapshot:
        raise ValueError('没有启用的竞品品牌，请先在白名单中启用至少一个品牌')
    if not is_amap_configured():
        raise ValueError('未配置 AMAP_WEB_KEY')

    batch_id = batch_id or datetime.now().strftime('sc_%Y%m%d%H%M%S')

    df, _ = load_dataframe(file_bytes, filename, sheet_name, header_row)
    stores, invalid = parse_stores(df, mapping)
    if not stores:
        raise ValueError('没有可分析的合法门店（请检查经纬度）')

    result = analyze_stores(
        stores,
        brands_snapshot,
        force_refresh=force_refresh,
        progress_callback=progress_callback,
    )

    local_rows: List[Dict[str, Any]] = []
    for store in result.get('stores') or []:
        local_rows.extend(_pois_to_local_rows(store, store.get('pois') or [], batch_id))
    upserted = upsert_local_rows(local_rows, batch_id)

    result['invalid_rows'] = len(invalid)
    result['invalid_samples'] = invalid[:20]
    result['source_filename'] = filename
    result['batch_id'] = batch_id
    result['stats']['upserted_rows'] = upserted

    excel_bytes = generate_store_competitor_excel(result)
    return result, excel_bytes


def build_export_from_base(stores: List[Dict[str, Any]], brands: List[Dict[str, Any]], meta: Dict[str, Any]) -> bytes:
    payload = {
        'radius_m': meta.get('radius_m') or STORE_COMPETITOR_RADIUS_M,
        'brands_snapshot': [
            {
                'brand_code': b.get('brand_code'),
                'brand_name': b.get('brand_name'),
                'keywords': b.get('keywords') or [],
                'color': b.get('color'),
            }
            for b in brands
        ],
        'stores': stores,
        'analyzed_at': datetime.now().isoformat(timespec='seconds'),
        'source_filename': meta.get('source_table') or 'ods_bi.fact_ofl_shop_cmptv_store_d',
        'batch_info': {
            'batch_id': meta.get('ods_load_time'),
            'source_table': meta.get('source_table'),
            'loaded_at': meta.get('ods_load_time'),
        },
    }
    return generate_store_competitor_excel(payload)
