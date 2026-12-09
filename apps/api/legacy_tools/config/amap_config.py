"""高德地图共用配置（Web 服务 Key / 周边搜索 / 地理编码）。

门店周边竞品、经销商私设网点导单等后端能力统一从此读取。
"""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / '.env')
except ImportError:
    pass

AMAP_WEB_KEY = os.environ.get('AMAP_WEB_KEY', '').strip()
AMAP_AROUND_URL = os.environ.get(
    'AMAP_AROUND_URL',
    'https://restapi.amap.com/v3/place/around',
).strip()
AMAP_GEOCODE_URL = os.environ.get(
    'AMAP_GEOCODE_URL',
    'https://restapi.amap.com/v3/geocode/geo',
).strip()
AMAP_API_INTERVAL_MS = int(os.environ.get('AMAP_API_INTERVAL_MS', os.environ.get('STORE_COMPETITOR_API_INTERVAL_MS', '150')))
