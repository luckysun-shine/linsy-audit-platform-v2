"""图片 PS 篡改检测配置"""

# PS 强证据关键词（单条即可倾向 Photoshop 编辑）
PS_STRONG_KEYWORDS = [
    'photoshop', 'adobe photoshop',
]

# PS 中证据关键词（后期处理软件，单独出现标为低风险）
PS_MEDIUM_KEYWORDS = [
    'adobe', 'lightroom', 'camera raw', 'bridge', 'capture one',
]

# 综合风险分数阈值（标准模式）
RISK_THRESHOLDS = {
    'high': 70,
    'medium': 40,
    'low': 15,
}

# 判定元数据被剥离：非系统标签少于此数量且文件大于此字节数
METADATA_STRIPPED_MIN_FILE_SIZE = 10 * 1024
METADATA_STRIPPED_MAX_TAGS = 4

# 不计入元数据丰富度的系统/文件标签前缀
METADATA_SYSTEM_PREFIXES = (
    'SourceFile', 'System:', 'File:File', 'File:Directory',
    'ExifTool:', 'Composite:',
)

# ELA 默认参数
ELA_DEFAULT_QUALITY = 85
ELA_QUALITY_SEARCH_MIN = 60
ELA_QUALITY_SEARCH_MAX = 95
ELA_MAX_ANALYSIS_EDGE = 2048
ELA_RELATIVE_THRESHOLD = 0.08
ELA_ABSOLUTE_THRESHOLD = 10

# ELA 判定区间（异常分数百分比）
ELA_SCORE_HIGH_MIN = 4.0
ELA_SCORE_HIGH_MAX = 12.0
ELA_SCORE_OVERCOMPRESSED = 12.0

# 显著连通域：占画面最小比例（通用模式 0.5%）
ELA_CONNECTED_REGION_MIN_RATIO = 0.005

# ELA 分析模式
ELA_MODES = {
  # 通用：照片篡改，偏全局异常
    'general': {
        'grid_rows': 8,
        'grid_cols': 6,
        'regional_ratio_high': 6.0,
        'regional_ratio_medium': 4.0,
        'regional_ratio_low': 3.0,
        'hotspot_multiplier': 3.0,
        'connected_region_min_ratio': 0.005,
        'use_content_mask': False,
        'adaptive_percentile': 92,
        'edge_margin_ratio': 0.08,
        'zone_skew_ratio': 1.6,
    },
    # 单据：截图/回单，偏局部格子和文字区域差异
    'document': {
        'grid_rows': 8,
        'grid_cols': 6,
        'regional_ratio_high': 5.0,
        'regional_ratio_medium': 3.5,
        'regional_ratio_low': 2.8,
        'hotspot_multiplier': 2.5,
        'connected_region_min_ratio': 0.001,
        'use_content_mask': True,
        'adaptive_percentile': 90,
        'edge_margin_ratio': 0.06,
        'zone_skew_ratio': 1.4,
    },
}

DEFAULT_ELA_MODE = 'auto'
# auto 模式下 ELADetector 初始化占位，逐文件分析前会按图像类型切换
ELA_AUTO_FALLBACK_MODE = 'general'

# 图像类型自动识别
IMAGE_TYPE_ELA_MODE_MAP = {
    'screenshot': 'document',
    'photo': 'general',
}
SCREENSHOT_SOFTWARE_KEYWORDS = [
    'snipping tool', 'snip', 'screenshot', 'screen capture', 'sharex', 'greenshot',
    'wechat', '微信', 'qq', '钉钉', 'dingtalk', '企业微信', 'wps', '截图',
    'printscreen', 'faststone', 'picpick', 'hypersnap',
]

# 第三期：多质量 ELA 交叉验证质量档
ELA_MULTI_QUALITY_LEVELS = [75, 85, 95]
ELA_MULTI_QUALITY_CV_PERCENTILE = 92
ELA_MULTI_QUALITY_DIVERGENCE_RATIO = 2.2
ELA_MULTI_QUALITY_REGIONAL_HIGH = 4.0
ELA_MULTI_QUALITY_REGIONAL_MEDIUM = 2.8

# ELA 热力图（展示：FotoForensics 原始读图；检测逻辑仍用 ela_detector）
ELA_HEATMAP_SUBDIR = 'ela_heatmaps'
ORIGINAL_PREVIEW_SUBDIR = 'original_previews'
ORIGINAL_PREVIEW_MAX_EDGE = 360
ELA_HEATMAP_DISPLAY_STYLE = 'fotoforensics'  # fotoforensics | enhanced
ELA_HEATMAP_MAX_EDGE = 0
ELA_HEATMAP_SAFETY_MAX_EDGE = 4096
ELA_HEATMAP_RESAVE_QUALITY = 90
ELA_HEATMAP_BLOCK_SIZE = 8
ELA_HEATMAP_DOCUMENT_GRID_ROWS = 12
ELA_HEATMAP_DOCUMENT_GRID_COLS = 8
ELA_HEATMAP_TABLE_HEADER_SKIP_RATIO = 0.34
ELA_HEATMAP_CELL_RATIO_FAINT = 2.4
ELA_HEATMAP_CELL_RATIO_STRONG = 3.1
ELA_HEATMAP_CELL_ERROR_PERCENTILE = 88
ELA_HEATMAP_CELL_BOOST_MEDIUM = 1.55
ELA_HEATMAP_CELL_BOOST_MAX = 2.4
ELA_HEATMAP_CELL_BOOST_SLOPE = 0.35
ELA_HEATMAP_BLOCK_BOOST_MAX = 0.45
ELA_HEATMAP_EMPHASIS_BLEND = 0.0       # enhanced 模式才使用
ELA_HEATMAP_MULTI_QUALITY_LEVELS = [75, 85, 95]
ELA_HEATMAP_AMPLIFY = 18               # FF 线性放大（保留全图文字纹理）
ELA_HEATMAP_NOISE_FLOOR_PERCENTILE = 0  # 0=不减全局噪点，避免整图发黑
ELA_HEATMAP_BACKGROUND_WHITE_THRESHOLD = 240
ELA_HEATMAP_HOTSPOT_CELL_RATIO = 1.65   # 表格格误差达中位格该倍数再局部加亮
ELA_HEATMAP_HOTSPOT_BOOST_MAX = 2.4     # 热点格最大额外放大
ELA_HEATMAP_TAIL_SATURATE_PERCENTILE = 0  # 0=关闭全局尾部饱和（防仅亮一小块）
ELA_HEATMAP_BLACK_PERCENTILE = 0       # enhanced 模式使用
ELA_HEATMAP_STRETCH_PERCENTILE = 99.5  # enhanced 模式使用
ELA_HEATMAP_GAMMA = 1.0
ELA_HEATMAP_BASE_FLOOR_RATIO = 0.0

# 检测灵敏度：normal=标准, strict=严格(减少误报), sensitive=敏感(提高检出)
SENSITIVITY_MODES = {
    'normal': {
        'risk_offset': 0,
        'ela_threshold_scale': 1.0,
        'ps_confidence_threshold': 40,
        'ela_region_scale': 1.0,
    },
    'strict': {
        'risk_offset': 15,
        'ela_threshold_scale': 1.25,
        'ps_confidence_threshold': 55,
        'ela_region_scale': 1.5,
    },
    'sensitive': {
        'risk_offset': -10,
        'ela_threshold_scale': 0.85,
        'ps_confidence_threshold': 30,
        'ela_region_scale': 0.7,
    },
}

DEFAULT_SENSITIVITY = 'normal'

# 印章检测（红色公章为主）
SEAL_MAX_ANALYSIS_EDGE = 2048
SEAL_MIN_AREA_RATIO = 0.003        # 最小占画面 0.3%（过滤小面积 UI 红字）
SEAL_MAX_AREA_RATIO = 0.25         # 最大占画面 25%
SEAL_MIN_FILL_RATIO = 0.12         # 连通域面积/外接矩形面积
SEAL_MIN_ASPECT = 0.45
SEAL_MAX_ASPECT = 2.2
# 相对文字尺寸：仅当红色块明显大于同图文字时才视为印章
SEAL_TEXT_MAX_AREA_RATIO = 0.0006      # 小于此比例视为文字/UI 参考样本
SEAL_TEXT_MAX_EDGE_RATIO = 0.028       # 或外接边长 < 短边 2.8% 视为文字参考
SEAL_TEXT_FALLBACK_EDGE_RATIO = 0.012  # 无文字样本时，假设文字高度约为短边 1.2%
SEAL_MIN_TEXT_SIZE_MULTIPLIER = 4.0    # 印章最短边 >= 文字参考尺寸 × 4
SEAL_MIN_AREA_VS_TEXT_MULTIPLIER = 10.0  # 印章面积 >= 文字参考面积 × 10

# 疑似 PS 贴章置信度分级
SEAL_PASTE_RISK_THRESHOLDS = {
    'high': 70,
    'medium': 45,
    'low': 25,
}
