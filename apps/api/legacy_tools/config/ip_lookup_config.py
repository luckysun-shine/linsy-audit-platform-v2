"""IP 归属地查询工具配置"""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / '.env')
except ImportError:
    pass

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
DEFAULT_XDB = os.path.join(BASE_DIR, 'data', 'ip2region', 'ip2region_v4.xdb')

# 阿里云市场 IP 查询（APPCODE 鉴权）
ALICLOUD_IP_APPCODE = os.environ.get('ALICLOUD_IP_APPCODE', '').strip()
ALICLOUD_IP_API_URL = os.environ.get(
    'ALICLOUD_IP_API_URL',
    'https://kzipquery.market.alicloudapi.com/api/ip/queryv2',
).strip()
# 离线库仅作 API 失败时的兜底
IP_LOOKUP_OFFLINE_FALLBACK = os.environ.get('IP_LOOKUP_OFFLINE_FALLBACK', 'true').lower() == 'true'

IP2REGION_XDB_PATH = os.environ.get('IP2REGION_XDB_PATH', DEFAULT_XDB).strip()
IP_LOOKUP_CACHE_TTL_DAYS = int(os.environ.get('IP_LOOKUP_CACHE_TTL_DAYS', '90'))
IP_LOOKUP_NEGATIVE_CACHE_TTL_DAYS = int(os.environ.get('IP_LOOKUP_NEGATIVE_CACHE_TTL_DAYS', '7'))
IP_LOOKUP_API_INTERVAL = float(os.environ.get('IP_LOOKUP_API_INTERVAL', '0.15'))
IP_LOOKUP_MAX_CONCURRENCY = int(os.environ.get('IP_LOOKUP_MAX_CONCURRENCY', '2'))
IP_LOOKUP_SYNC_MAX_ROWS = int(os.environ.get('IP_LOOKUP_SYNC_MAX_ROWS', '500'))
IP_LOOKUP_MAX_ROWS = int(os.environ.get('IP_LOOKUP_MAX_ROWS', '50000'))
IP_LOOKUP_TASK_TTL_HOURS = int(os.environ.get('IP_LOOKUP_TASK_TTL_HOURS', '168'))
IP_LOOKUP_MAX_FILE_SIZE = 20 * 1024 * 1024

UPLOAD_DIR = os.path.join(BASE_DIR, 'uploads', 'ip_lookup')
TASK_DIR = os.path.join(UPLOAD_DIR, 'tasks')
REPORTS_DIR = os.path.join(UPLOAD_DIR, 'reports')
RESPONSES_DIR = os.path.join(UPLOAD_DIR, 'responses')

TASK_REDIS_PREFIX = 'ip_lookup:task:'
RESULT_REDIS_PREFIX = 'ip_lookup:result:'

TASK_TTL_SECONDS = IP_LOOKUP_TASK_TTL_HOURS * 3600
CACHE_TTL_SECONDS = IP_LOOKUP_CACHE_TTL_DAYS * 86400
NEGATIVE_CACHE_TTL_SECONDS = IP_LOOKUP_NEGATIVE_CACHE_TTL_DAYS * 86400

STATUS_LABELS = {
    'offline': '离线库命中',
    'offline_fallback': '离线兜底(API失败)',
    'success': '线上查询成功',
    'cached': '缓存命中',
    'private': '内网地址',
    'invalid': '无效 IP',
    'not_found': '无归属信息',
    'failed': '查询失败',
}

SOURCE_LABELS = {
    'alicloud': '阿里云API',
    'offline': '离线库(兜底)',
    'api': '线上API',
    'cache': '缓存',
}

for _d in (UPLOAD_DIR, TASK_DIR, REPORTS_DIR, RESPONSES_DIR):
    os.makedirs(_d, exist_ok=True)
