"""IP 归属地解析：缓存 → 阿里云 API → ip2region 离线兜底"""
from __future__ import annotations

import ipaddress
import re
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any, Dict, Optional

from config.ip_lookup_config import (
    CACHE_TTL_SECONDS,
    IP2REGION_XDB_PATH,
    IP_LOOKUP_OFFLINE_FALLBACK,
    NEGATIVE_CACHE_TTL_SECONDS,
    RESULT_REDIS_PREFIX,
    STATUS_LABELS,
)
from services.alicloud_ip_client import (
    AlicloudIpApiError,
    alicloud_ip_configured,
    lookup_ip_query,
)
from utils.redis_cache import redis_cache


@dataclass
class IpGeoResult:
    ip: str
    country: str = ''
    province: str = ''
    city: str = ''
    area: str = ''
    isp: str = ''
    source: str = ''
    status: str = ''
    status_label: str = ''
    message: Optional[str] = None
    queried_at: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class Ip2RegionResolver:
    """ip2region 离线库（兜底）"""

    def __init__(self, xdb_path: str = IP2REGION_XDB_PATH):
        self.xdb_path = xdb_path
        self._searcher = None
        self.available = False
        self._init_searcher()

    def _init_searcher(self):
        if not IP2REGION_XDB_PATH or not __import__('os').path.isfile(self.xdb_path):
            return
        try:
            import ip2region.searcher as xdb
            import ip2region.util as util
            self._searcher = xdb.new_with_file_only(util.IPv4, self.xdb_path)
            self.available = True
        except Exception as e:
            print(f'ip2region 初始化失败: {e}')
            self._searcher = None
            self.available = False

    def lookup_raw(self, ip: str) -> Optional[str]:
        if not self._searcher:
            return None
        try:
            return self._searcher.search(ip)
        except Exception as e:
            print(f'ip2region 查询失败 {ip}: {e}')
            return None


def normalize_ip(raw: Any) -> tuple[str, str, Optional[str]]:
    if raw is None:
        return '', '', None
    s = str(raw).strip()
    note = None
    if not s or s.lower() in ('nan', 'none', 'null', '-'):
        return '', s, None
    s = s.replace('，', ',').replace('；', ';')
    if re.search(r'[,;|\s/]+', s):
        parts = re.split(r'[,;|\s/]+', s)
        s = parts[0].strip()
        if len(parts) > 1:
            note = '单元格含多个 IP'
    s = re.sub(r':\d+$', '', s)
    return s, str(raw).strip(), note


def is_valid_ipv4(ip: str) -> bool:
    try:
        obj = ipaddress.ip_address(ip)
        return isinstance(obj, ipaddress.IPv4Address)
    except ValueError:
        return False


def is_private_ip(ip: str) -> bool:
    try:
        obj = ipaddress.ip_address(ip)
        return bool(
            obj.is_private
            or obj.is_loopback
            or obj.is_link_local
            or obj.is_reserved
        )
    except ValueError:
        return False


def _parse_offline_region(region: str) -> tuple[str, str, str, str]:
    parts = (region or '').split('|')
    country = parts[0].strip() if len(parts) > 0 else ''
    province = parts[1].strip() if len(parts) > 1 else ''
    city = parts[2].strip() if len(parts) > 2 else ''
    isp = parts[3].strip() if len(parts) > 3 else ''
    return country, province, city, isp


def _is_offline_hit(country: str, province: str, city: str) -> bool:
    if not country or country in ('0', ''):
        return False
    has_prov = province and province not in ('0', '')
    has_city = city and city not in ('0', '')
    return has_prov or has_city


def _build_area(country: str, province: str, city: str) -> str:
    if province and city and city not in ('0', ''):
        return f'{province}{city}'
    if province and province not in ('0', ''):
        return province
    return country or ''


def _result_key(ip: str) -> str:
    return f'{RESULT_REDIS_PREFIX}{ip}'


def _is_usable_cache(data: Dict[str, Any]) -> bool:
    if data.get('status') in ('not_found',):
        return False
    if alicloud_ip_configured() and data.get('source') == 'offline':
        return False
    return True


def _get_cached_result(ip: str) -> Optional[Dict[str, Any]]:
    try:
        data = redis_cache.get(_result_key(ip))
        if isinstance(data, dict) and _is_usable_cache(data):
            return data
    except Exception:
        pass
    return None


def _save_result(ip: str, data: Dict[str, Any], negative: bool = False) -> None:
    ttl = NEGATIVE_CACHE_TTL_SECONDS if negative else CACHE_TTL_SECONDS
    try:
        redis_cache.set(_result_key(ip), data, expire=ttl)
    except Exception as e:
        print(f'写入 IP 缓存失败 {ip}: {e}')


def count_ip_lookup_cache() -> int:
    if not redis_cache.redis_client:
        return 0
    try:
        return len(redis_cache.redis_client.keys(f'{RESULT_REDIS_PREFIX}*'))
    except Exception as e:
        print(f'统计 IP 缓存失败: {e}')
        return 0


def clear_ip_lookup_cache() -> int:
    deleted = redis_cache.clear_pattern(f'{RESULT_REDIS_PREFIX}*')
    print(f'已清理 IP 归属地缓存 {deleted} 条')
    return deleted


def _dict_to_result(ip: str, data: Dict[str, Any], status: str = 'cached') -> IpGeoResult:
    src = data.get('source') or 'cache'
    st = status if status != 'cached' else 'cached'
    return IpGeoResult(
        ip=ip,
        country=data.get('country', ''),
        province=data.get('province', ''),
        city=data.get('city', ''),
        area=data.get('area', ''),
        isp=data.get('isp', ''),
        source=src,
        status=st,
        status_label=STATUS_LABELS.get(st, st),
        message=data.get('message'),
        queried_at=data.get('queried_at') or data.get('cached_at'),
    )


def _parse_online_result(ip: str, result: Dict[str, Any]) -> IpGeoResult:
    country = (result.get('country') or '').strip()
    province = (result.get('province') or '').strip()
    city = (result.get('city') or '').strip()
    isp = (result.get('isp') or '').strip()
    area = _build_area(country, province, city)
    now = datetime.now().isoformat(timespec='seconds')
    return IpGeoResult(
        ip=ip,
        country=country,
        province=province,
        city=city,
        area=area,
        isp=isp,
        source='alicloud',
        status='success',
        status_label=STATUS_LABELS['success'],
        queried_at=now,
    )


class HybridIpLookup:
    def __init__(self):
        self.offline = Ip2RegionResolver()

    @property
    def offline_available(self) -> bool:
        return self.offline.available

    @property
    def online_configured(self) -> bool:
        return alicloud_ip_configured()

    # 兼容旧字段名
    @property
    def baidu_configured(self) -> bool:
        return self.online_configured

    def _try_offline(self, ip: str, now: str, *, save_cache: bool = True) -> Optional[IpGeoResult]:
        if not IP_LOOKUP_OFFLINE_FALLBACK or not self.offline.available:
            return None
        raw = self.offline.lookup_raw(ip)
        if not raw:
            return None
        country, province, city, isp = _parse_offline_region(raw)
        if not _is_offline_hit(country, province, city):
            return None
        if city in ('0', ''):
            city = ''
        area = _build_area(country, province, city)
        payload = {
            'ip': ip,
            'country': country,
            'province': province,
            'city': city,
            'area': area,
            'isp': isp,
            'source': 'offline',
            'status': 'offline',
            'cached_at': now,
        }
        if save_cache:
            _save_result(ip, payload)
        return IpGeoResult(
            ip=ip,
            country=country,
            province=province,
            city=city,
            area=area,
            isp=isp,
            source='offline',
            status='offline',
            status_label=STATUS_LABELS['offline'],
            queried_at=now,
        )

    def lookup(
        self,
        ip: str,
        *,
        use_api: bool = True,
        api_calls_counter: Optional[list] = None,
    ) -> IpGeoResult:
        now = datetime.now().isoformat(timespec='seconds')

        if not is_valid_ipv4(ip):
            return IpGeoResult(
                ip=ip, status='invalid', status_label=STATUS_LABELS['invalid'], queried_at=now
            )

        if is_private_ip(ip):
            return IpGeoResult(
                ip=ip,
                country='内网',
                province='-',
                city='-',
                area='内网',
                status='private',
                status_label=STATUS_LABELS['private'],
                queried_at=now,
            )

        cached = _get_cached_result(ip)
        if cached:
            return _dict_to_result(ip, cached, status='cached')

        api_error: Optional[str] = None
        if use_api and alicloud_ip_configured():
            try:
                result = lookup_ip_query(ip)
                if api_calls_counter is not None:
                    api_calls_counter[0] += 1

                geo = _parse_online_result(ip, result)
                payload = geo.to_dict()
                payload['cached_at'] = now
                _save_result(ip, payload)
                return geo
            except AlicloudIpApiError as e:
                if e.deduct and api_calls_counter is not None:
                    api_calls_counter[0] += 1
                api_error = str(e.message or e)
            except Exception as e:
                api_error = str(e)
        elif use_api and not alicloud_ip_configured():
            api_error = '未配置阿里云 IP API（ALICLOUD_IP_APPCODE）'

        offline_geo = self._try_offline(ip, now, save_cache=not bool(api_error))
        if offline_geo:
            if api_error:
                short_err = api_error.split('\n')[0][:120]
                offline_geo.status = 'offline_fallback'
                offline_geo.status_label = STATUS_LABELS['offline_fallback']
                offline_geo.message = f'阿里云 API 调用失败，已使用离线库：{short_err}'
            return offline_geo

        if api_error:
            return IpGeoResult(
                ip=ip,
                status='failed',
                status_label=STATUS_LABELS['failed'],
                message=api_error,
                queried_at=now,
            )

        return IpGeoResult(
            ip=ip,
            status='not_found',
            status_label=STATUS_LABELS['not_found'],
            message='线上与离线均未查到归属信息',
            queried_at=now,
        )


hybrid_lookup = HybridIpLookup()
