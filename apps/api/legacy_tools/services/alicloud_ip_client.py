"""阿里云市场 IP 查询 API 客户端（APPCODE 鉴权）"""
from __future__ import annotations

import json
import socket
import time
from typing import Any, Dict, Optional

import urllib3

from config.ip_lookup_config import (
    ALICLOUD_IP_API_URL,
    ALICLOUD_IP_APPCODE,
    IP_LOOKUP_API_INTERVAL,
)

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

_pool: Optional[urllib3.PoolManager] = None


class AlicloudIpApiError(Exception):
    def __init__(self, code, message, deduct=False):
        super().__init__(message)
        self.code = code
        self.message = message
        self.deduct = deduct


def alicloud_ip_configured() -> bool:
    return bool(ALICLOUD_IP_APPCODE and ALICLOUD_IP_API_URL)


def _get_pool() -> urllib3.PoolManager:
    global _pool
    if _pool is None:
        _pool = urllib3.PoolManager(cert_reqs='CERT_REQUIRED', num_pools=4, maxsize=8)
    return _pool


def _api_host() -> str:
    url = ALICLOUD_IP_API_URL.rstrip('/')
    if url.startswith('https://'):
        return url[8:].split('/')[0]
    if url.startswith('http://'):
        return url[7:].split('/')[0]
    return url.split('/')[0]


def _extract_result(payload: Dict[str, Any]) -> Dict[str, Any]:
    code = payload.get('code')
    if code not in (200, '200') and payload.get('success') is not True:
        msg = payload.get('msg') or payload.get('message') or '阿里云 IP 查询失败'
        raise AlicloudIpApiError(code or -1, str(msg), deduct=True)

    data = payload.get('data') or {}
    if not isinstance(data, dict):
        raise AlicloudIpApiError(code or -1, '无返回数据', deduct=True)
    return data


def lookup_ip_query(ip: str) -> Dict[str, Any]:
    """查询 IP 归属地"""
    if not alicloud_ip_configured():
        raise AlicloudIpApiError(-1, '未配置 ALICLOUD_IP_APPCODE')

    time.sleep(IP_LOOKUP_API_INTERVAL)
    url = f'{ALICLOUD_IP_API_URL.rstrip("/")}?ip={ip}'
    headers = {'Authorization': f'APPCODE {ALICLOUD_IP_APPCODE}'}

    try:
        resp = _get_pool().request('GET', url, headers=headers, timeout=urllib3.Timeout(connect=10, read=30))
    except Exception as e:
        raise AlicloudIpApiError(-1, f'阿里云 API 请求失败：{e}', deduct=False)

    body = resp.data.decode('utf-8', errors='replace')
    if resp.status >= 400:
        raise AlicloudIpApiError(resp.status, f'HTTP {resp.status}: {body[:200]}', deduct=resp.status < 500)

    try:
        payload = json.loads(body)
    except json.JSONDecodeError as e:
        raise AlicloudIpApiError(-1, f'响应解析失败：{e}', deduct=False)

    result = _extract_result(payload)
    country = (result.get('country') or '').strip()
    province = (result.get('province') or '').strip()
    city = (result.get('city') or '').strip()
    isp = (result.get('isp') or '').strip()

    return {
        'country': country,
        'province': province,
        'city': city,
        'isp': isp,
        'raw': result,
    }


def diagnose_alicloud_ip_api(test_ip: str = '8.8.8.8') -> Dict[str, Any]:
    host = _api_host()
    result: Dict[str, Any] = {
        'configured': alicloud_ip_configured(),
        'api_url': ALICLOUD_IP_API_URL or None,
        'host': host,
        'test_ip': test_ip,
        'dns_ok': False,
        'dns_ip': None,
        'tcp_ok': False,
        'api_ok': False,
        'api_message': '',
        'sample': None,
    }
    if not alicloud_ip_configured():
        result['api_message'] = '未配置 ALICLOUD_IP_APPCODE'
        return result

    try:
        result['dns_ip'] = socket.gethostbyname(host)
        result['dns_ok'] = True
    except Exception as e:
        result['api_message'] = f'DNS 解析失败: {e}'
        return result

    for port in (443, 80):
        try:
            sock = socket.create_connection((host, port), timeout=5)
            sock.close()
            result['tcp_ok'] = True
            result['tcp_port'] = port
            break
        except Exception:
            continue

    try:
        sample = lookup_ip_query(test_ip)
        result['api_ok'] = True
        result['api_message'] = 'API 调用成功'
        result['sample'] = {
            'country': sample.get('country'),
            'province': sample.get('province'),
            'city': sample.get('city'),
            'isp': sample.get('isp'),
        }
    except AlicloudIpApiError as e:
        result['api_message'] = str(e.message or e)
    except Exception as e:
        result['api_message'] = str(e)

    return result
