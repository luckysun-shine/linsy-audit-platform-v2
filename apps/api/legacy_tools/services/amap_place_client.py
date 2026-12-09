"""高德地图周边搜索客户端"""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

import requests

from config.amap_config import (
    AMAP_API_INTERVAL_MS,
    AMAP_AROUND_URL,
    AMAP_GEOCODE_URL,
    AMAP_WEB_KEY,
)
from config.store_competitor_config import (
    STORE_COMPETITOR_MAX_POIS_PER_BRAND,
    STORE_COMPETITOR_OFFSET,
    STORE_COMPETITOR_RADIUS_M,
)
from utils.geo_utils import parse_location


class AmapPlaceError(Exception):
    def __init__(self, info: str, status: str = '0'):
        super().__init__(info)
        self.info = info
        self.status = status


def is_amap_configured() -> bool:
    return bool(AMAP_WEB_KEY)


def search_around(
    lng: float,
    lat: float,
    keyword: str,
    radius: int = None,
    key: str = None,
    max_pois: int = None,
) -> List[Dict[str, Any]]:
    """
    周边搜索。keywords 每次只能传一个关键字。
    返回原始 pois 列表（未做品牌名过滤）。
    """
    api_key = (key or AMAP_WEB_KEY or '').strip()
    if not api_key:
        raise AmapPlaceError('未配置 AMAP_WEB_KEY')

    radius = int(radius if radius is not None else STORE_COMPETITOR_RADIUS_M)
    max_pois = int(max_pois if max_pois is not None else STORE_COMPETITOR_MAX_POIS_PER_BRAND)
    keyword = (keyword or '').strip()
    if not keyword:
        return []

    location = f'{lng:.6f},{lat:.6f}'
    interval = max(0, AMAP_API_INTERVAL_MS) / 1000.0
    results: List[Dict[str, Any]] = []
    page = 1

    while len(results) < max_pois:
        params = {
            'key': api_key,
            'location': location,
            'keywords': keyword,
            'radius': radius,
            'offset': STORE_COMPETITOR_OFFSET,
            'page': page,
            'extensions': 'all',
            'sortrule': 'distance',
            'output': 'JSON',
        }
        try:
            resp = requests.get(AMAP_AROUND_URL, params=params, timeout=20)
            data = resp.json()
        except Exception as e:
            raise AmapPlaceError(f'高德请求失败: {e}') from e

        status = str(data.get('status', '0'))
        info = str(data.get('info') or data.get('infocode') or '')
        if status != '1':
            raise AmapPlaceError(info or '高德接口返回失败', status=status)

        pois = data.get('pois') or []
        if not isinstance(pois, list):
            pois = []
        if not pois:
            break

        for poi in pois:
            results.append(poi)
            if len(results) >= max_pois:
                break

        # 同参翻页上限约 200；本工具按 max_pois 截断
        count = int(data.get('count') or 0)
        if page * STORE_COMPETITOR_OFFSET >= count or len(pois) < STORE_COMPETITOR_OFFSET:
            break
        page += 1
        if interval > 0:
            time.sleep(interval)

    return results[:max_pois]


def geocode_address(address: str, key: str = None) -> Optional[Dict[str, Any]]:
    """
    地理编码：地址 → 经纬度。
    成功返回 {'lng': float, 'lat': float, 'formatted_address': str, 'level': str}
    无结果返回 None；Key/网络异常抛 AmapPlaceError。
    """
    api_key = (key or AMAP_WEB_KEY or '').strip()
    if not api_key:
        raise AmapPlaceError('未配置 AMAP_WEB_KEY')

    address = (address or '').strip()
    if not address:
        return None

    params = {
        'key': api_key,
        'address': address,
        'output': 'JSON',
    }
    try:
        resp = requests.get(AMAP_GEOCODE_URL, params=params, timeout=20)
        data = resp.json()
    except Exception as e:
        raise AmapPlaceError(f'高德地理编码请求失败: {e}') from e

    status = str(data.get('status', '0'))
    info = str(data.get('info') or data.get('infocode') or '')
    if status != '1':
        raise AmapPlaceError(info or '高德地理编码返回失败', status=status)

    geocodes = data.get('geocodes') or []
    if not isinstance(geocodes, list) or not geocodes:
        return None

    first = geocodes[0] or {}
    coord = parse_location(first.get('location') or '')
    if not coord:
        return None
    return {
        'lng': coord[0],
        'lat': coord[1],
        'formatted_address': first.get('formatted_address') or address,
        'level': first.get('level') or '',
    }


def diagnose_amap(lng: float = 113.264385, lat: float = 23.129112, keyword: str = '家具') -> Dict[str, Any]:
    """健康检查：探测 Key 是否可用。"""
    if not is_amap_configured():
        return {
            'configured': False,
            'ok': False,
            'message': '未配置 AMAP_WEB_KEY',
        }
    try:
        pois = search_around(lng, lat, keyword, max_pois=3)
        return {
            'configured': True,
            'ok': True,
            'message': '高德周边搜索可用',
            'sample_count': len(pois),
            'sample_names': [p.get('name') for p in pois[:3]],
        }
    except AmapPlaceError as e:
        return {
            'configured': True,
            'ok': False,
            'message': str(e.info or e),
            'status': e.status,
        }
    except Exception as e:
        return {
            'configured': True,
            'ok': False,
            'message': str(e),
        }
