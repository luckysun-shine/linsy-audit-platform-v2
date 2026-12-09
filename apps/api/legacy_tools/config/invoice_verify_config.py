"""发票查验工具配置"""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / '.env')
except ImportError:
    pass

# Paddle / PaddleX 在 Windows 上禁用 mkldnn，避免 oneDNN 报错
os.environ.setdefault('FLAGS_use_mkldnn', '0')
os.environ.setdefault('PADDLE_ENABLE_MKLDNN', '0')
os.environ.setdefault('PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK', 'True')

JISUAPI_APPKEY = os.environ.get('JISUAPI_APPKEY', '').strip()

MAX_SINGLE_FILE_SIZE = 20 * 1024 * 1024
MAX_TOTAL_SIZE = 1024 * 1024 * 1024
MAX_FILE_COUNT = 500
BATCH_SIZE = 50
UPLOAD_BATCH_SIZE = 20

ALLOWED_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.pdf'}
ALLOWED_MIME_TYPES = {
    'image/jpeg', 'image/jpg', 'image/png', 'application/pdf',
}

MAX_CONCURRENCY = int(os.environ.get('INVOICE_VERIFY_MAX_CONCURRENCY', '4'))
API_REQUEST_INTERVAL = float(os.environ.get('INVOICE_VERIFY_API_INTERVAL', '0.15'))
PROGRESS_UPDATE_EVERY = int(os.environ.get('INVOICE_VERIFY_PROGRESS_EVERY', '1'))
TASK_TTL_SECONDS = int(os.environ.get('INVOICE_VERIFY_TASK_TTL_HOURS', '168')) * 3600

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, 'uploads', 'invoice_verify')
TASK_DIR = os.path.join(UPLOAD_DIR, 'tasks')
ORIGINALS_DIR = os.path.join(UPLOAD_DIR, 'originals')
PREVIEWS_DIR = os.path.join(UPLOAD_DIR, 'previews')
EVIDENCE_DIR = os.path.join(UPLOAD_DIR, 'evidence')
RESPONSES_DIR = os.path.join(UPLOAD_DIR, 'responses')
REPORTS_DIR = os.path.join(UPLOAD_DIR, 'reports')

TASK_REDIS_PREFIX = 'invoice_verify:task:'

# 查验资产库缓存（linsy_risk_asset_platform.invoice_verify_asset）
INVOICE_VERIFY_CACHE_ENABLED = os.environ.get('INVOICE_VERIFY_CACHE_ENABLED', 'true').lower() == 'true'
INVOICE_VERIFY_CACHE_DAYS = int(os.environ.get('INVOICE_VERIFY_CACHE_DAYS', '30'))
# 正常票可能后续红冲/作废，仅短期内跳过 API
INVOICE_VERIFY_CACHE_DAYS_NORMAL = int(os.environ.get('INVOICE_VERIFY_CACHE_DAYS_NORMAL', '7'))
TERMINAL_VERIFY_STATES = (2, 3, 7, 8)

# 免费 OCR 策略（均可通过环境变量关闭）
OCR_USE_PDF_TEXT = os.environ.get('INVOICE_OCR_USE_PDF', 'true').lower() == 'true'
OCR_USE_QR = os.environ.get('INVOICE_OCR_USE_QR', 'true').lower() == 'true'
OCR_USE_PADDLE = os.environ.get('INVOICE_OCR_USE_PADDLE', 'true').lower() == 'true'
# INVOICE_OCR_ENGINE=free（默认）| jisuapi

STATE_LABELS = {
    1: '正常',
    2: '作废',
    3: '冲红',
    7: '部分冲红',
    8: '全额冲红',
}

RISK_TAG_LABELS = {
    'verify_ok': '查验成功',
    'amount_mismatch': '金额不一致',
    'post_issue_red_flush': '开票后红冲',
    'red_flush': '冲红',
    'partial_red_flush': '部分冲红',
    'full_red_flush': '全额冲红',
    'void_invoice': '已作废',
    'verify_failed': '查验失败',
    'ocr_failed': '识别失败',
    'duplicate_invoice': '同票重复',
    'from_cache': '资产库命中',
}

# 票种代码 → 中文（QR type / 查验 API type）
INVOICE_TYPE_LABELS = {
    '01': '增值税专用发票',
    '02': '货运运输业增值税专用发票',
    '04': '增值税普通发票',
    '08': '增值税电子专用发票',
    '10': '增值税电子普通发票',
    '11': '卷式发票',
    '14': '通行费电子发票',
    '15': '二手车销售统一发票',
    '20': '电子专票（旧）',
    '31': '全电专用发票',
    '32': '全电普通发票',
    '51': '铁路电子客票',
    '61': '航空运输电子客票行程单',
}

for _d in (UPLOAD_DIR, TASK_DIR, ORIGINALS_DIR, PREVIEWS_DIR, EVIDENCE_DIR, RESPONSES_DIR, REPORTS_DIR):
    os.makedirs(_d, exist_ok=True)
