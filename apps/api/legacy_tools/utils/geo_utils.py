"""地理工具：坐标规范化、Haversine 距离"""
from __future__ import annotations

import math
import re
from typing import Optional, Tuple


def parse_float(value) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        if math.isnan(float(value)):
            return None
        return float(value)
    text = str(value).strip()
    if not text:
        return None
    text = text.replace('，', ',').replace(' ', '')
    try:
        return float(text)
    except ValueError:
        m = re.search(r'-?\d+(\.\d+)?', text)
        if m:
            try:
                return float(m.group(0))
            except ValueError:
                return None
        return None


def normalize_coord(lng, lat, decimals: int = 6) -> Optional[Tuple[float, float]]:
    """规范化经纬度；非法则返回 None。"""
    lon = parse_float(lng)
    la = parse_float(lat)
    if lon is None or la is None:
        return None
    if not (-180.0 <= lon <= 180.0 and -90.0 <= la <= 90.0):
        return None
    return round(lon, decimals), round(la, decimals)


def is_roughly_china(lng: float, lat: float) -> bool:
    return 70.0 <= lng <= 140.0 and 15.0 <= lat <= 55.0


def haversine_m(lng1: float, lat1: float, lng2: float, lat2: float) -> float:
    """两点球面距离（米）。"""
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def parse_location(location: str) -> Optional[Tuple[float, float]]:
    """解析高德 location 字符串「经度,纬度」。"""
    if not location:
        return None
    parts = str(location).replace('，', ',').split(',')
    if len(parts) < 2:
        return None
    return normalize_coord(parts[0], parts[1])
