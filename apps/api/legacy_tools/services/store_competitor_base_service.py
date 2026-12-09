"""门店周边竞品 - ODS 底表读取 + 本地增量合并"""
from __future__ import annotations

import hashlib
import re
import time
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

import pymysql

from config.database_config import MAIN_DB_CONFIG, ODS_DB_CONFIG
from config.store_competitor_ods_mapping import ODS_TABLE
from config.store_competitor_config import STORE_COMPETITOR_RADIUS_M
from services.store_competitor_brand_service import list_brands

LOCAL_TABLE = 'store_competitor_local'

# ODS 全量 1km 缓存，避免每次筛选都打库
_ODS_CACHE: Dict[str, Any] = {
    'load_time': None,
    'rows': None,
    'fetched_at': 0.0,
}
_ODS_CACHE_TTL_SECONDS = 300
_CITY_RE = re.compile(r'([\u4e00-\u9fa5]{2,12}?(?:市|州|地区|盟))')


def _ods_conn():
    return pymysql.connect(**ODS_DB_CONFIG)


def _main_conn():
    return pymysql.connect(**MAIN_DB_CONFIG)


def clear_ods_cache():
    _ODS_CACHE['load_time'] = None
    _ODS_CACHE['rows'] = None
    _ODS_CACHE['fetched_at'] = 0.0


def ensure_local_table():
    sql = """
    CREATE TABLE IF NOT EXISTS `store_competitor_local` (
      `id` BIGINT NOT NULL AUTO_INCREMENT,
      `province` VARCHAR(128) DEFAULT NULL,
      `city` VARCHAR(128) DEFAULT NULL,
      `district` VARCHAR(128) DEFAULT NULL,
      `shop_name` VARCHAR(256) NOT NULL,
      `shop_code` VARCHAR(128) DEFAULT NULL,
      `address` VARCHAR(1024) DEFAULT NULL,
      `longitude` DECIMAL(10,6) DEFAULT NULL,
      `latitude` DECIMAL(10,6) DEFAULT NULL,
      `cmptv_store_type` VARCHAR(128) DEFAULT NULL,
      `cmptv_store` VARCHAR(256) DEFAULT NULL,
      `cmptv_address` VARCHAR(1024) DEFAULT NULL,
      `cmptv_province` VARCHAR(128) DEFAULT NULL,
      `cmptv_city` VARCHAR(128) DEFAULT NULL,
      `cmptv_district` VARCHAR(128) DEFAULT NULL,
      `cmptv_longitude` DECIMAL(10,6) DEFAULT NULL,
      `cmptv_latitude` DECIMAL(10,6) DEFAULT NULL,
      `distance` BIGINT DEFAULT NULL,
      `distance_range` VARCHAR(128) DEFAULT NULL,
      `load_time` DATE DEFAULT NULL,
      `brand_code` VARCHAR(64) DEFAULT NULL,
      `brand_name` VARCHAR(64) DEFAULT NULL,
      `poi_id` VARCHAR(64) DEFAULT NULL,
      `matched_keyword` VARCHAR(64) DEFAULT NULL,
      `data_source` VARCHAR(32) NOT NULL DEFAULT 'import_amap',
      `batch_id` VARCHAR(64) DEFAULT NULL,
      `is_active` TINYINT NOT NULL DEFAULT 1,
      `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
      `updated_at` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
      PRIMARY KEY (`id`),
      UNIQUE KEY `uk_shop_competitor` (`shop_name`(200), `cmptv_store`(200), `brand_code`, `poi_id`(64)),
      KEY `idx_shop_name` (`shop_name`(200)),
      KEY `idx_brand_code` (`brand_code`),
      KEY `idx_load_time` (`load_time`),
      KEY `idx_distance` (`distance`),
      KEY `idx_is_active` (`is_active`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """
    conn = _main_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
        conn.commit()
    finally:
        conn.close()


def make_store_key(shop_name: str, shop_code: str = '') -> str:
    base = (shop_code or '').strip() or (shop_name or '').strip()
    return hashlib.md5(base.encode('utf-8')).hexdigest()[:16]


def _normalize_coord_val(val) -> Optional[float]:
    if val is None:
        return None
    try:
        f = float(val)
        if f == 0:
            return None
        if abs(f) <= 180 and f == int(f):
            return float(f)
        return round(f, 6)
    except (TypeError, ValueError):
        return None


def _clean_str(val) -> str:
    if val is None:
        return ''
    return str(val).strip()


def _guess_city_from_address(address: str) -> str:
    addr = _clean_str(address)
    if not addr:
        return ''
    m = _CITY_RE.search(addr)
    return m.group(1) if m else ''


def build_city_display(province: str = '', city: str = '', district: str = '', address: str = '') -> str:
    """省市区补全展示；缺省时尝试从地址解析城市。"""
    province = _clean_str(province)
    city = _clean_str(city) or _guess_city_from_address(address)
    district = _clean_str(district)
    parts = []
    for p in (province, city, district):
        if p and p not in parts:
            parts.append(p)
    return ''.join(parts)


def _fill_store_geo(store: Dict[str, Any], row: Dict[str, Any]):
    for field in ('province', 'city', 'district', 'address'):
        if not _clean_str(store.get(field)) and _clean_str(row.get(field)):
            store[field] = row.get(field)
    if not _clean_str(store.get('store_code')) and _clean_str(row.get('shop_code')):
        store['store_code'] = row.get('shop_code')
    if not _clean_str(store.get('city')):
        guessed = _guess_city_from_address(store.get('address') or row.get('address') or '')
        if guessed:
            store['city'] = guessed
    store['city_display'] = build_city_display(
        store.get('province') or '',
        store.get('city') or '',
        store.get('district') or '',
        store.get('address') or '',
    )


def _row_from_ods(r: Dict[str, Any]) -> Dict[str, Any]:
    province = _clean_str(r.get('PROVINCE'))
    city = _clean_str(r.get('CITY'))
    district = _clean_str(r.get('DISTRICT'))
    address = _clean_str(r.get('ADDRESS'))
    if not city:
        city = _guess_city_from_address(address)
    return {
        'province': province or None,
        'city': city or None,
        'district': district or None,
        'shop_name': r.get('SHOP_NAME'),
        'shop_code': None,
        'address': address or None,
        'longitude': _normalize_coord_val(r.get('LONGITUDE')),
        'latitude': _normalize_coord_val(r.get('LATITUDE')),
        'cmptv_store_type': r.get('CMPTV_STORE_TYPE'),
        'cmptv_store': r.get('CMPTV_STORE'),
        'cmptv_address': r.get('CMPTV_ADDRESS'),
        'cmptv_province': r.get('CMPTV_PROVINCE'),
        'cmptv_city': r.get('CMPTV_CITY'),
        'cmptv_district': r.get('CMPTV_DISTRICT'),
        'cmptv_longitude': _normalize_coord_val(r.get('CMPTV_LONGITUDE')),
        'cmptv_latitude': _normalize_coord_val(r.get('CMPTV_LATITUDE')),
        'distance': int(r.get('DISTANCE') or 0) if r.get('DISTANCE') is not None else None,
        'distance_range': r.get('DISTANCE_RANGE'),
        'load_time': r.get('LOAD_TIME'),
        'data_source': 'ods',
        'poi_id': None,
        'brand_code': None,
        'brand_name': None,
        'matched_keyword': None,
    }


def _row_from_local(r: Dict[str, Any]) -> Dict[str, Any]:
    province = _clean_str(r.get('province'))
    city = _clean_str(r.get('city'))
    district = _clean_str(r.get('district'))
    address = _clean_str(r.get('address'))
    if not city:
        city = _guess_city_from_address(address)
    return {
        'province': province or None,
        'city': city or None,
        'district': district or None,
        'shop_name': r.get('shop_name'),
        'shop_code': r.get('shop_code'),
        'address': address or None,
        'longitude': _normalize_coord_val(r.get('longitude')),
        'latitude': _normalize_coord_val(r.get('latitude')),
        'cmptv_store_type': r.get('cmptv_store_type'),
        'cmptv_store': r.get('cmptv_store'),
        'cmptv_address': r.get('cmptv_address'),
        'cmptv_province': r.get('cmptv_province'),
        'cmptv_city': r.get('cmptv_city'),
        'cmptv_district': r.get('cmptv_district'),
        'cmptv_longitude': _normalize_coord_val(r.get('cmptv_longitude')),
        'cmptv_latitude': _normalize_coord_val(r.get('cmptv_latitude')),
        'distance': int(r.get('distance') or 0) if r.get('distance') is not None else None,
        'distance_range': r.get('distance_range'),
        'load_time': r.get('load_time'),
        'data_source': r.get('data_source') or 'import_amap',
        'poi_id': r.get('poi_id'),
        'brand_code': r.get('brand_code'),
        'brand_name': r.get('brand_name'),
        'matched_keyword': r.get('matched_keyword'),
        'batch_id': r.get('batch_id'),
    }


def match_brand(row: Dict[str, Any], brands: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    text = f"{row.get('cmptv_store_type') or ''} {row.get('cmptv_store') or ''}"
    sorted_brands = sorted(brands, key=lambda b: b.get('sort_order', 0))
    for brand in sorted_brands:
        if row.get('brand_code') and brand.get('brand_code') == row.get('brand_code'):
            return brand
        for kw in brand.get('keywords') or []:
            if kw and kw in text:
                return brand
        if brand.get('brand_name') and brand.get('brand_name') in text:
            return brand
    return None


_FALLBACK_COLORS = [
    '#2563EB', '#D97706', '#059669', '#7C3AED', '#DB2777',
    '#0891B2', '#CA8A04', '#DC2626', '#4F46E5', '#65A30D',
]


def _slug_brand_code(name: str) -> str:
    raw = (name or '').strip() or 'unknown'
    return 't_' + hashlib.md5(raw.encode('utf-8')).hexdigest()[:10]


def resolve_brand(
    row: Dict[str, Any],
    whitelist: List[Dict[str, Any]],
    color_index: Dict[str, int],
) -> Dict[str, Any]:
    """白名单优先；未命中则用底表 CMPTV_STORE_TYPE / 竞品名作为品牌。"""
    hit = match_brand(row, whitelist)
    if hit:
        return {
            'brand_code': hit.get('brand_code'),
            'brand_name': hit.get('brand_name'),
            'color': hit.get('color') or '#2563EB',
            'from_whitelist': True,
        }
    label = (row.get('cmptv_store_type') or row.get('brand_name') or row.get('cmptv_store') or '其他').strip()
    code = row.get('brand_code') or _slug_brand_code(label)
    if code not in color_index:
        color_index[code] = len(color_index)
    color = _FALLBACK_COLORS[color_index[code] % len(_FALLBACK_COLORS)]
    return {
        'brand_code': code,
        'brand_name': label,
        'color': color,
        'from_whitelist': False,
    }


def get_latest_ods_load_time() -> Optional[date]:
    conn = _ods_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(f'SELECT MAX(LOAD_TIME) FROM {ODS_TABLE}')
            row = cur.fetchone()
            return row[0] if row else None
    finally:
        conn.close()


def _load_ods_rows_1km(load_time: date, radius_m: int) -> List[Dict[str, Any]]:
    now = time.time()
    if (
        _ODS_CACHE['rows'] is not None
        and _ODS_CACHE['load_time'] == load_time
        and now - float(_ODS_CACHE['fetched_at'] or 0) < _ODS_CACHE_TTL_SECONDS
    ):
        return _ODS_CACHE['rows']

    sql = (
        f'SELECT PROVINCE,CITY,DISTRICT,SHOP_NAME,ADDRESS,LONGITUDE,LATITUDE,'
        f'CMPTV_STORE_TYPE,CMPTV_STORE,CMPTV_ADDRESS,CMPTV_PROVINCE,CMPTV_CITY,CMPTV_DISTRICT,'
        f'CMPTV_LONGITUDE,CMPTV_LATITUDE,DISTANCE,DISTANCE_RANGE,LOAD_TIME '
        f'FROM {ODS_TABLE} WHERE LOAD_TIME = %s AND DISTANCE <= %s'
    )
    conn = _ods_conn()
    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cur:
            cur.execute(sql, [load_time, radius_m])
            rows = cur.fetchall() or []
        normalized = [_row_from_ods(r) for r in rows]
    finally:
        conn.close()

    _ODS_CACHE['load_time'] = load_time
    _ODS_CACHE['rows'] = normalized
    _ODS_CACHE['fetched_at'] = now
    return normalized


def fetch_ods_rows(
    load_time: Optional[date] = None,
    radius_m: int = None,
    city: str = '',
    shop_keyword: str = '',
    shop_name: str = '',
) -> List[Dict[str, Any]]:
    radius_m = int(radius_m if radius_m is not None else STORE_COMPETITOR_RADIUS_M)
    if load_time is None:
        load_time = get_latest_ods_load_time()
    if not load_time:
        return []

    rows = _load_ods_rows_1km(load_time, radius_m)
    if city:
        city_q = city.strip()
        rows = [
            r for r in rows
            if (r.get('city') or '') == city_q
            or city_q in build_city_display(
                r.get('province') or '',
                r.get('city') or '',
                r.get('district') or '',
                r.get('address') or '',
            )
        ]
    if shop_name:
        name_q = shop_name.strip()
        rows = [r for r in rows if (r.get('shop_name') or '') == name_q]
    elif shop_keyword:
        kw = shop_keyword.strip()
        rows = [r for r in rows if kw in (r.get('shop_name') or '')]
    return rows


def fetch_local_rows(
    radius_m: int = None,
    city: str = '',
    shop_keyword: str = '',
    shop_name: str = '',
) -> List[Dict[str, Any]]:
    ensure_local_table()
    radius_m = int(radius_m if radius_m is not None else STORE_COMPETITOR_RADIUS_M)
    sql = (
        f'SELECT * FROM {LOCAL_TABLE} WHERE is_active = 1 AND (distance IS NULL OR distance <= %s)'
    )
    params: List[Any] = [radius_m]
    if shop_name:
        sql += ' AND shop_name = %s'
        params.append(shop_name)
    elif shop_keyword:
        sql += ' AND shop_name LIKE %s'
        params.append(f'%{shop_keyword}%')
    if city:
        sql += ' AND (city = %s OR address LIKE %s)'
        params.extend([city, f'%{city}%'])

    conn = _main_conn()
    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cur:
            cur.execute(sql, params)
            rows = cur.fetchall() or []
        return [_row_from_local(r) for r in rows]
    finally:
        conn.close()


def _build_stores_from_rows(
    rows: List[Dict[str, Any]],
    whitelist: List[Dict[str, Any]],
    filter_codes: Optional[set] = None,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], int]:
    color_index: Dict[str, int] = {}
    brand_meta: Dict[str, Dict[str, Any]] = {}
    merged: List[Dict[str, Any]] = []

    for row in rows:
        brand = resolve_brand(row, whitelist, color_index)
        if filter_codes is not None and brand['brand_code'] not in filter_codes:
            continue
        row = dict(row)
        row['brand_code'] = brand['brand_code']
        row['brand_name'] = brand['brand_name']
        row['brand_color'] = brand['color']
        brand_meta[brand['brand_code']] = {
            'brand_code': brand['brand_code'],
            'brand_name': brand['brand_name'],
            'color': brand['color'],
            'from_whitelist': brand['from_whitelist'],
        }
        merged.append(row)

    brands_snapshot = list(brand_meta.values())
    brands_snapshot.sort(key=lambda b: (0 if b.get('from_whitelist') else 1, b.get('brand_name') or ''))

    stores_map: Dict[str, Dict[str, Any]] = {}
    for row in merged:
        shop_name = row.get('shop_name') or ''
        store_key = make_store_key(shop_name, row.get('shop_code') or '')
        if store_key not in stores_map:
            stores_map[store_key] = {
                'store_key': store_key,
                'store_code': row.get('shop_code') or '',
                'store_name': shop_name,
                'province': row.get('province') or '',
                'city': row.get('city') or '',
                'district': row.get('district') or '',
                'address': row.get('address') or '',
                'city_display': '',
                'longitude': row.get('longitude'),
                'latitude': row.get('latitude'),
                'pois': [],
                'summary': {
                    'brand_counts': {b['brand_code']: 0 for b in brands_snapshot},
                    'total_count': 0,
                    'nearest_distance_m': None,
                    'nearest_name': '',
                    'nearest_brand': '',
                    'nearest_brand_code': '',
                },
            }
            _fill_store_geo(stores_map[store_key], row)
        store = stores_map[store_key]
        _fill_store_geo(store, row)
        if row.get('longitude') and row.get('latitude'):
            if not store.get('longitude') or row.get('data_source') == 'import_amap':
                store['longitude'] = row.get('longitude')
                store['latitude'] = row.get('latitude')
        poi = {
            'brand_code': row.get('brand_code'),
            'brand_name': row.get('brand_name'),
            'brand_color': row.get('brand_color'),
            'name': row.get('cmptv_store'),
            'address': row.get('cmptv_address'),
            'city': row.get('cmptv_city') or '',
            'city_display': build_city_display(
                row.get('cmptv_province') or '',
                row.get('cmptv_city') or '',
                row.get('cmptv_district') or '',
                row.get('cmptv_address') or '',
            ),
            'location': (
                f"{row.get('cmptv_longitude')},{row.get('cmptv_latitude')}"
                if row.get('cmptv_longitude') and row.get('cmptv_latitude') else ''
            ),
            'distance_m': row.get('distance'),
            'tel': '',
            'poi_id': row.get('poi_id') or '',
            'cmptv_store_type': row.get('cmptv_store_type'),
            'data_source': row.get('data_source'),
        }
        store['pois'].append(poi)
        code = row.get('brand_code')
        if code not in store['summary']['brand_counts']:
            store['summary']['brand_counts'][code] = 0
        store['summary']['brand_counts'][code] += 1
        store['summary']['total_count'] += 1
        dist = row.get('distance')
        if dist is not None:
            nearest = store['summary']['nearest_distance_m']
            if nearest is None or dist < nearest:
                store['summary']['nearest_distance_m'] = dist
                store['summary']['nearest_name'] = row.get('cmptv_store') or ''
                store['summary']['nearest_brand'] = row.get('brand_name') or ''
                store['summary']['nearest_brand_code'] = row.get('brand_code') or ''

    for store in stores_map.values():
        for b in brands_snapshot:
            store['summary']['brand_counts'].setdefault(b['brand_code'], 0)
        store['city_display'] = build_city_display(
            store.get('province') or '',
            store.get('city') or '',
            store.get('district') or '',
            store.get('address') or '',
        )

    stores = list(stores_map.values())
    stores.sort(key=lambda s: (-(s['summary']['total_count'] or 0), s.get('city') or '', s.get('store_name') or ''))
    return stores, brands_snapshot, len(merged)


def merge_and_filter_rows(
    brands: Optional[List[Dict[str, Any]]] = None,
    enabled_only: bool = True,
    city: str = '',
    shop_keyword: str = '',
    shop_name: str = '',
    brand_codes: Optional[List[str]] = None,
    has_competitor: Optional[bool] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    默认展示底表全部竞品（不按白名单丢弃）。
    brand_codes 有值时，仅保留命中这些品牌编码的竞品行（可选筛选）。
    """
    whitelist = brands if brands is not None else list_brands(enabled_only=enabled_only)
    filter_codes = set(brand_codes) if brand_codes else None

    load_time = get_latest_ods_load_time()
    ods_rows = fetch_ods_rows(
        load_time=load_time,
        city=city,
        shop_keyword=shop_keyword,
        shop_name=shop_name,
    )
    local_rows = fetch_local_rows(city=city, shop_keyword=shop_keyword, shop_name=shop_name)

    local_keys = set()
    combined: List[Dict[str, Any]] = []
    for row in local_rows:
        key = (row.get('shop_name'), row.get('cmptv_store'), row.get('brand_code'), row.get('poi_id'))
        local_keys.add(key)
        combined.append(row)
    for row in ods_rows:
        key = (row.get('shop_name'), row.get('cmptv_store'), row.get('brand_code'), row.get('poi_id'))
        if key in local_keys:
            continue
        combined.append(row)

    stores, brands_snapshot, detail_count = _build_stores_from_rows(combined, whitelist, filter_codes)

    if has_competitor is True:
        stores = [s for s in stores if s['summary']['total_count'] > 0]
    elif has_competitor is False:
        stores = [s for s in stores if s['summary']['total_count'] == 0]

    meta = {
        'radius_m': STORE_COMPETITOR_RADIUS_M,
        'ods_load_time': load_time.isoformat() if load_time else None,
        'source_table': f'ods_bi.{ODS_TABLE}',
        'detail_count': detail_count,
        'store_count': len(stores),
        'brands': brands_snapshot,
        'whitelist_brands': whitelist,
        'filter_brand_codes': list(filter_codes) if filter_codes else [],
        'cache_hit': bool(
            _ODS_CACHE['rows'] is not None
            and _ODS_CACHE['load_time'] == load_time
        ),
    }
    return stores, meta


def get_base_data_meta() -> Dict[str, Any]:
    ensure_local_table()
    load_time = get_latest_ods_load_time()
    conn_main = _main_conn()
    local_count = 0
    try:
        with conn_main.cursor() as cur:
            cur.execute(f'SELECT COUNT(*) FROM {LOCAL_TABLE} WHERE is_active = 1')
            local_count = int((cur.fetchone() or [0])[0])
    finally:
        conn_main.close()

    ods_count = 0
    if load_time:
        cached = _load_ods_rows_1km(load_time, STORE_COMPETITOR_RADIUS_M)
        ods_count = len(cached)

    return {
        'radius_m': STORE_COMPETITOR_RADIUS_M,
        'ods_load_time': load_time.isoformat() if load_time else None,
        'source_table': f'ods_bi.{ODS_TABLE}',
        'ods_row_count_1km': ods_count,
        'local_row_count': local_count,
    }


def get_store_detail(
    store_key: str,
    brands: Optional[List[Dict[str, Any]]] = None,
    brand_codes: Optional[List[str]] = None,
    shop_name: str = '',
) -> Optional[Dict[str, Any]]:
    """按门店名精确取数，避免每次点选都全表合并。"""
    if shop_name:
        stores, _ = merge_and_filter_rows(
            brands=brands,
            brand_codes=brand_codes,
            shop_name=shop_name,
        )
        for s in stores:
            if s.get('store_key') == store_key or s.get('store_name') == shop_name:
                return s
        return stores[0] if stores else None

    stores, _ = merge_and_filter_rows(brands=brands, brand_codes=brand_codes)
    for s in stores:
        if s.get('store_key') == store_key:
            return s
    return None


def upsert_local_rows(rows: List[Dict[str, Any]], batch_id: str) -> int:
    ensure_local_table()
    if not rows:
        return 0
    sql = f"""
    INSERT INTO {LOCAL_TABLE} (
      province, city, district, shop_name, shop_code, address,
      longitude, latitude,
      cmptv_store_type, cmptv_store, cmptv_address,
      cmptv_province, cmptv_city, cmptv_district,
      cmptv_longitude, cmptv_latitude,
      distance, distance_range, load_time,
      brand_code, brand_name, poi_id, matched_keyword,
      data_source, batch_id, is_active
    ) VALUES (
      %(province)s, %(city)s, %(district)s, %(shop_name)s, %(shop_code)s, %(address)s,
      %(longitude)s, %(latitude)s,
      %(cmptv_store_type)s, %(cmptv_store)s, %(cmptv_address)s,
      %(cmptv_province)s, %(cmptv_city)s, %(cmptv_district)s,
      %(cmptv_longitude)s, %(cmptv_latitude)s,
      %(distance)s, %(distance_range)s, %(load_time)s,
      %(brand_code)s, %(brand_name)s, %(poi_id)s, %(matched_keyword)s,
      %(data_source)s, %(batch_id)s, 1
    )
    ON DUPLICATE KEY UPDATE
      province=VALUES(province), city=VALUES(city), district=VALUES(district),
      shop_code=VALUES(shop_code), address=VALUES(address),
      longitude=VALUES(longitude), latitude=VALUES(latitude),
      cmptv_store_type=VALUES(cmptv_store_type), cmptv_address=VALUES(cmptv_address),
      cmptv_province=VALUES(cmptv_province), cmptv_city=VALUES(cmptv_city), cmptv_district=VALUES(cmptv_district),
      cmptv_longitude=VALUES(cmptv_longitude), cmptv_latitude=VALUES(cmptv_latitude),
      distance=VALUES(distance), distance_range=VALUES(distance_range), load_time=VALUES(load_time),
      brand_name=VALUES(brand_name), matched_keyword=VALUES(matched_keyword),
      data_source=VALUES(data_source), batch_id=VALUES(batch_id), is_active=1,
      updated_at=CURRENT_TIMESTAMP
    """
    conn = _main_conn()
    affected = 0
    try:
        with conn.cursor() as cur:
            for row in rows:
                payload = dict(row)
                payload['batch_id'] = batch_id
                payload.setdefault('data_source', 'import_amap')
                payload.setdefault('load_time', date.today())
                cur.execute(sql, payload)
                affected += 1
        conn.commit()
        clear_ods_cache()
    finally:
        conn.close()
    return affected
