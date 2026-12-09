"""极速数据 API 客户端：发票 OCR + 查验"""
import threading
import time

import requests

from config.invoice_verify_config import JISUAPI_APPKEY, API_REQUEST_INTERVAL

OCR_URL = 'https://api.jisuapi.com/invoicerecognition2/recognize'
VERIFY_URL = 'https://api.jisuapi.com/invoiceverify/verify'
IP_LOCATION_URL = 'https://api.jisuapi.com/ip/location'

_api_rate_lock = threading.Lock()
_last_api_call_at = 0.0


class JisuApiError(Exception):
    def __init__(self, status, message, deduct=False):
        super().__init__(message)
        self.status = status
        self.message = message
        self.deduct = deduct


def _ensure_appkey():
    if not JISUAPI_APPKEY:
        raise JisuApiError(101, '未配置 JISUAPI_APPKEY 环境变量')


def _wait_api_slot():
    """并发安全限流：保证相邻 API 请求间隔不低于配置值"""
    global _last_api_call_at
    with _api_rate_lock:
        now = time.monotonic()
        wait = API_REQUEST_INTERVAL - (now - _last_api_call_at)
        if wait > 0:
            time.sleep(wait)
        _last_api_call_at = time.monotonic()


def recognize_invoice(pic_base64, typeid='auto'):
    """发票 OCR 识别"""
    _ensure_appkey()
    _wait_api_slot()
    resp = requests.post(
        OCR_URL,
        data={'appkey': JISUAPI_APPKEY, 'pic': pic_base64, 'typeid': typeid},
        timeout=60,
    )
    resp.raise_for_status()
    data = resp.json()
    if data.get('status') != 0:
        raise JisuApiError(data.get('status', -1), data.get('msg', 'OCR 识别失败'))
    return data.get('result') or {}


def verify_invoice(params):
    """发票真伪查验"""
    _ensure_appkey()
    _wait_api_slot()
    payload = {'appkey': JISUAPI_APPKEY}
    payload.update({k: v for k, v in params.items() if v is not None and str(v).strip() != ''})
    resp = requests.post(VERIFY_URL, data=payload, timeout=60)
    resp.raise_for_status()
    data = resp.json()
    if data.get('status') != 0:
        status = data.get('status', -1)
        deduct = status in (201, 203, 211)
        raise JisuApiError(status, data.get('msg', '查验失败'), deduct=deduct)
    return data.get('result') or {}


def lookup_ip_location(ip: str):
    """IP 归属地查询（线上补全）"""
    _ensure_appkey()
    from config.ip_lookup_config import IP_LOOKUP_API_INTERVAL
    with _api_rate_lock:
        time.sleep(IP_LOOKUP_API_INTERVAL)
    resp = requests.get(
        IP_LOCATION_URL,
        params={'appkey': JISUAPI_APPKEY, 'ip': ip},
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()
    if data.get('status') != 0:
        raise JisuApiError(data.get('status', -1), data.get('msg', 'IP 查询失败'))
    return data.get('result') or {}
