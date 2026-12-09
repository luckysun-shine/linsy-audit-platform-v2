"""门店周边竞品 - 品牌白名单服务"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional

import pymysql

from config.database_config import MAIN_DB_CONFIG
from config.store_competitor_config import (
    DEFAULT_BRAND_COLORS,
    SEED_BRANDS,
    STORE_COMPETITOR_MAX_ENABLED_BRANDS,
)

BRAND_CODE_RE = re.compile(r'^[a-z][a-z0-9_]{1,63}$')


def _conn():
    return pymysql.connect(**MAIN_DB_CONFIG)


def _parse_keywords(raw) -> List[str]:
    if raw is None:
        return []
    if isinstance(raw, list):
        items = raw
    elif isinstance(raw, (bytes, bytearray)):
        items = json.loads(raw.decode('utf-8'))
    elif isinstance(raw, str):
        text = raw.strip()
        if not text:
            return []
        try:
            items = json.loads(text)
        except json.JSONDecodeError:
            items = [x.strip() for x in text.split(',') if x.strip()]
    else:
        return []
    result = []
    for item in items:
        k = str(item).strip()
        if k and k not in result:
            result.append(k)
    return result


def _row_to_dict(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        'id': row['id'],
        'brand_code': row['brand_code'],
        'brand_name': row['brand_name'],
        'keywords': _parse_keywords(row.get('keywords')),
        'match_mode': row.get('match_mode') or 'name_contains',
        'color': row.get('color') or '#2563EB',
        'enabled': bool(row.get('enabled')),
        'sort_order': int(row.get('sort_order') or 0),
        'created_at': row['created_at'].isoformat(sep=' ', timespec='seconds') if row.get('created_at') else None,
        'updated_at': row['updated_at'].isoformat(sep=' ', timespec='seconds') if row.get('updated_at') else None,
    }


def ensure_brand_table():
    """确保表存在并写入种子数据。"""
    create_sql = """
    CREATE TABLE IF NOT EXISTS `store_competitor_brand` (
      `id` BIGINT NOT NULL AUTO_INCREMENT,
      `brand_code` VARCHAR(64) NOT NULL,
      `brand_name` VARCHAR(64) NOT NULL,
      `keywords` JSON NOT NULL,
      `match_mode` VARCHAR(16) NOT NULL DEFAULT 'name_contains',
      `color` VARCHAR(16) DEFAULT '#2563EB',
      `enabled` TINYINT NOT NULL DEFAULT 1,
      `sort_order` INT NOT NULL DEFAULT 0,
      `deleted_at` DATETIME DEFAULT NULL,
      `created_by` VARCHAR(100) DEFAULT NULL,
      `updated_by` VARCHAR(100) DEFAULT NULL,
      `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
      `updated_at` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
      PRIMARY KEY (`id`),
      UNIQUE KEY `uk_brand_code` (`brand_code`),
      KEY `idx_enabled` (`enabled`),
      KEY `idx_sort_order` (`sort_order`),
      KEY `idx_deleted_at` (`deleted_at`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """
    conn = _conn()
    try:
        with conn.cursor() as cur:
            cur.execute(create_sql)
            for seed in SEED_BRANDS:
                cur.execute(
                    """
                    INSERT IGNORE INTO store_competitor_brand
                      (brand_code, brand_name, keywords, match_mode, color, enabled, sort_order)
                    VALUES (%s, %s, %s, 'name_contains', %s, 1, %s)
                    """,
                    (
                        seed['brand_code'],
                        seed['brand_name'],
                        json.dumps(seed['keywords'], ensure_ascii=False),
                        seed['color'],
                        seed['sort_order'],
                    ),
                )
        conn.commit()
    finally:
        conn.close()


def list_brands(enabled_only: bool = False, include_deleted: bool = False) -> List[Dict[str, Any]]:
    ensure_brand_table()
    sql = """
        SELECT id, brand_code, brand_name, keywords, match_mode, color,
               enabled, sort_order, created_at, updated_at
        FROM store_competitor_brand
        WHERE 1=1
    """
    params: List[Any] = []
    if not include_deleted:
        sql += ' AND deleted_at IS NULL'
    if enabled_only:
        sql += ' AND enabled = 1'
    sql += ' ORDER BY sort_order ASC, id ASC'

    conn = _conn()
    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cur:
            cur.execute(sql, params)
            rows = cur.fetchall() or []
        return [_row_to_dict(r) for r in rows]
    finally:
        conn.close()


def count_enabled_brands(exclude_id: Optional[int] = None) -> int:
    ensure_brand_table()
    sql = 'SELECT COUNT(*) AS c FROM store_competitor_brand WHERE deleted_at IS NULL AND enabled = 1'
    params: List[Any] = []
    if exclude_id is not None:
        sql += ' AND id <> %s'
        params.append(exclude_id)
    conn = _conn()
    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cur:
            cur.execute(sql, params)
            row = cur.fetchone() or {}
        return int(row.get('c') or 0)
    finally:
        conn.close()


def get_brand(brand_id: int) -> Optional[Dict[str, Any]]:
    ensure_brand_table()
    conn = _conn()
    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cur:
            cur.execute(
                """
                SELECT id, brand_code, brand_name, keywords, match_mode, color,
                       enabled, sort_order, created_at, updated_at
                FROM store_competitor_brand
                WHERE id = %s AND deleted_at IS NULL
                """,
                (brand_id,),
            )
            row = cur.fetchone()
        return _row_to_dict(row) if row else None
    finally:
        conn.close()


def _normalize_keywords(keywords) -> List[str]:
    if isinstance(keywords, str):
        try:
            keywords = json.loads(keywords)
        except json.JSONDecodeError:
            keywords = [x.strip() for x in keywords.split(',') if x.strip()]
    if not isinstance(keywords, list):
        raise ValueError('keywords 须为非空数组')
    cleaned = []
    for item in keywords:
        k = str(item).strip()
        if not k:
            continue
        if len(k) > 40:
            raise ValueError(f'关键字过长：{k[:20]}…')
        if k not in cleaned:
            cleaned.append(k)
    if not cleaned:
        raise ValueError('至少填写一个检索关键字')
    return cleaned


def _pick_color(color: Optional[str], index: int = 0) -> str:
    if color and str(color).strip():
        c = str(color).strip()
        if not c.startswith('#'):
            c = f'#{c}'
        return c[:16]
    return DEFAULT_BRAND_COLORS[index % len(DEFAULT_BRAND_COLORS)]


def create_brand(payload: Dict[str, Any], operator: str = '') -> Dict[str, Any]:
    ensure_brand_table()
    brand_code = str(payload.get('brand_code') or '').strip().lower()
    brand_name = str(payload.get('brand_name') or '').strip()
    if not brand_name:
        raise ValueError('品牌名称不能为空')
    if len(brand_name) > 64:
        raise ValueError('品牌名称过长')
    if not BRAND_CODE_RE.match(brand_code):
        raise ValueError('brand_code 须为小写字母开头，仅含小写字母/数字/下划线，长度 2～64')

    keywords = _normalize_keywords(payload.get('keywords'))
    enabled = 1 if payload.get('enabled', True) else 0
    sort_order = int(payload.get('sort_order') if payload.get('sort_order') is not None else 100)
    color = _pick_color(payload.get('color'), sort_order)

    if enabled and count_enabled_brands() >= STORE_COMPETITOR_MAX_ENABLED_BRANDS:
        raise ValueError(f'启用品牌数不能超过 {STORE_COMPETITOR_MAX_ENABLED_BRANDS}')

    conn = _conn()
    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cur:
            cur.execute(
                'SELECT id FROM store_competitor_brand WHERE brand_code = %s',
                (brand_code,),
            )
            if cur.fetchone():
                raise ValueError(f'brand_code「{brand_code}」已存在')
            cur.execute(
                """
                INSERT INTO store_competitor_brand
                  (brand_code, brand_name, keywords, match_mode, color, enabled, sort_order, created_by, updated_by)
                VALUES (%s, %s, %s, 'name_contains', %s, %s, %s, %s, %s)
                """,
                (
                    brand_code,
                    brand_name,
                    json.dumps(keywords, ensure_ascii=False),
                    color,
                    enabled,
                    sort_order,
                    operator or None,
                    operator or None,
                ),
            )
            new_id = cur.lastrowid
        conn.commit()
    finally:
        conn.close()
    return get_brand(new_id)


def update_brand(brand_id: int, payload: Dict[str, Any], operator: str = '') -> Dict[str, Any]:
    ensure_brand_table()
    existing = get_brand(brand_id)
    if not existing:
        raise ValueError('品牌不存在')

    brand_name = str(payload.get('brand_name') if 'brand_name' in payload else existing['brand_name']).strip()
    if not brand_name:
        raise ValueError('品牌名称不能为空')
    keywords = _normalize_keywords(payload.get('keywords') if 'keywords' in payload else existing['keywords'])
    color = _pick_color(
        payload.get('color') if 'color' in payload else existing['color'],
        existing.get('sort_order') or 0,
    )
    sort_order = int(
        payload['sort_order'] if payload.get('sort_order') is not None else existing['sort_order']
    )
    enabled = existing['enabled']
    if 'enabled' in payload:
        enabled = bool(payload.get('enabled'))

    if enabled and not existing['enabled']:
        if count_enabled_brands() >= STORE_COMPETITOR_MAX_ENABLED_BRANDS:
            raise ValueError(f'启用品牌数不能超过 {STORE_COMPETITOR_MAX_ENABLED_BRANDS}')
    if not enabled and existing['enabled']:
        if count_enabled_brands(exclude_id=brand_id) < 1:
            raise ValueError('至少保留一个启用品牌')

    conn = _conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE store_competitor_brand
                SET brand_name=%s, keywords=%s, color=%s, enabled=%s, sort_order=%s, updated_by=%s
                WHERE id=%s AND deleted_at IS NULL
                """,
                (
                    brand_name,
                    json.dumps(keywords, ensure_ascii=False),
                    color,
                    1 if enabled else 0,
                    sort_order,
                    operator or None,
                    brand_id,
                ),
            )
        conn.commit()
    finally:
        conn.close()
    return get_brand(brand_id)


def set_brand_enabled(brand_id: int, enabled: bool, operator: str = '') -> Dict[str, Any]:
    return update_brand(brand_id, {'enabled': enabled}, operator=operator)


def delete_brand(brand_id: int, operator: str = '') -> None:
    ensure_brand_table()
    existing = get_brand(brand_id)
    if not existing:
        raise ValueError('品牌不存在')
    if existing['enabled'] and count_enabled_brands(exclude_id=brand_id) < 1:
        raise ValueError('至少保留一个启用品牌，无法删除')

    conn = _conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE store_competitor_brand
                SET deleted_at = NOW(), enabled = 0, updated_by = %s
                WHERE id = %s AND deleted_at IS NULL
                """,
                (operator or None, brand_id),
            )
        conn.commit()
    finally:
        conn.close()


def snapshot_enabled_brands() -> List[Dict[str, Any]]:
    """分析任务启动时快照。"""
    brands = list_brands(enabled_only=True)
    return [
        {
            'brand_code': b['brand_code'],
            'brand_name': b['brand_name'],
            'keywords': list(b['keywords']),
            'color': b['color'],
            'sort_order': b['sort_order'],
        }
        for b in brands
    ]


def keyword_request_count(brands: Optional[List[Dict[str, Any]]] = None) -> int:
    items = brands if brands is not None else list_brands(enabled_only=True)
    return sum(max(1, len(b.get('keywords') or [])) for b in items)
