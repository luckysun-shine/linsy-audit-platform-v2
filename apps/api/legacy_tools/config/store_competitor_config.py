"""门店周边竞品分析工具配置"""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / '.env')
except ImportError:
    pass

from config.amap_config import (  # noqa: F401  — 对外复用
    AMAP_API_INTERVAL_MS,
    AMAP_AROUND_URL,
    AMAP_GEOCODE_URL,
    AMAP_WEB_KEY,
)

BASE_DIR = os.path.dirname(os.path.dirname(__file__))

STORE_COMPETITOR_RADIUS_M = int(os.environ.get('STORE_COMPETITOR_RADIUS_M', '1000'))
STORE_COMPETITOR_API_INTERVAL_MS = int(
    os.environ.get('STORE_COMPETITOR_API_INTERVAL_MS', str(AMAP_API_INTERVAL_MS))
)
STORE_COMPETITOR_MAX_CONCURRENCY = int(os.environ.get('STORE_COMPETITOR_MAX_CONCURRENCY', '1'))
STORE_COMPETITOR_CACHE_TTL_DAYS = int(os.environ.get('STORE_COMPETITOR_CACHE_TTL_DAYS', '14'))
STORE_COMPETITOR_MAX_POIS_PER_BRAND = int(os.environ.get('STORE_COMPETITOR_MAX_POIS_PER_BRAND', '100'))
STORE_COMPETITOR_MAX_STORES = int(os.environ.get('STORE_COMPETITOR_MAX_STORES', '2000'))
STORE_COMPETITOR_MAX_ENABLED_BRANDS = int(os.environ.get('STORE_COMPETITOR_MAX_ENABLED_BRANDS', '20'))
STORE_COMPETITOR_TASK_TTL_HOURS = int(os.environ.get('STORE_COMPETITOR_TASK_TTL_HOURS', '168'))
STORE_COMPETITOR_MAX_FILE_SIZE = 10 * 1024 * 1024
STORE_COMPETITOR_OFFSET = 25

UPLOAD_DIR = os.path.join(BASE_DIR, 'uploads', 'store_competitor')
TASK_DIR = os.path.join(UPLOAD_DIR, 'tasks')
REPORTS_DIR = os.path.join(UPLOAD_DIR, 'reports')
IMPORTS_DIR = os.path.join(UPLOAD_DIR, 'imports')

TASK_REDIS_PREFIX = 'store_competitor:task:'
POI_REDIS_PREFIX = 'store_competitor:poi:'

TASK_TTL_SECONDS = STORE_COMPETITOR_TASK_TTL_HOURS * 3600
CACHE_TTL_SECONDS = STORE_COMPETITOR_CACHE_TTL_DAYS * 86400

DEFAULT_BRAND_COLORS = [
    '#2563EB', '#D97706', '#059669', '#7C3AED',
    '#DB2777', '#0891B2', '#CA8A04', '#4F46E5',
]

SEED_BRANDS = [
    {
        'brand_code': 'dipu',
        'brand_name': '狄普',
        'keywords': ['狄普'],
        'color': '#2563EB',
        'sort_order': 10,
    },
    {
        'brand_code': 'pashaman',
        'brand_name': '帕沙曼',
        'keywords': ['帕沙曼'],
        'color': '#D97706',
        'sort_order': 20,
    },
    {
        'brand_code': 'shenge',
        'brand_name': '深哥',
        'keywords': ['深哥'],
        'color': '#059669',
        'sort_order': 30,
    },
]

for _d in (UPLOAD_DIR, TASK_DIR, REPORTS_DIR, IMPORTS_DIR):
    os.makedirs(_d, exist_ok=True)
