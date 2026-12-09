"""
Redis配置文件
提供Redis连接配置，支持不同环境的配置
"""

import os

class RedisConfig:
    """Redis配置类"""
    
    # 默认配置
    DEFAULT_HOST = 'localhost'
    DEFAULT_PORT = 6379
    DEFAULT_DB = 0
    DEFAULT_PASSWORD = None
    
    # 从环境变量获取配置
    HOST = os.environ.get('REDIS_HOST', DEFAULT_HOST)
    PORT = int(os.environ.get('REDIS_PORT', DEFAULT_PORT))
    DB = int(os.environ.get('REDIS_DB', DEFAULT_DB))
    PASSWORD = os.environ.get('REDIS_PASSWORD') or None
    
    # 连接池配置
    MAX_CONNECTIONS = int(os.environ.get('REDIS_MAX_CONNECTIONS', 10))
    SOCKET_TIMEOUT = int(os.environ.get('REDIS_SOCKET_TIMEOUT', 5))
    SOCKET_CONNECT_TIMEOUT = int(os.environ.get('REDIS_SOCKET_CONNECT_TIMEOUT', 5))
    
    # 缓存过期时间配置（秒）
    CACHE_EXPIRE_TIMES = {
        'employee_info': 3600,      # 员工信息：1小时
        'hotel_orders': 1800,       # 酒店订单：30分钟
        'anomalies': 1800,          # 异常检测：30分钟（预警列表）
        'statistics': 3600,         # 统计数据：1小时（汇总数据）
        'trends': 1800,             # 趋势数据：30分钟
        'filter_options': 7200,     # 筛选选项：2小时
        'risk_assessment': 1800,    # 风险评估数据：30分钟
        'department_stats': 3600,   # 部门统计数据：1小时
        'risk_map_data': 1800,      # 风险地图数据：30分钟
        'department_detail': 1800,  # 部门详情数据：30分钟
        'behavior_monitor_summary': 3600,  # 员工行为监管汇总：1小时
        'behavior_monitor_alerts': 1800,   # 员工行为监管预警列表：30分钟
    }
    
    @classmethod
    def get_config(cls):
        """获取Redis配置"""
        return {
            'host': cls.HOST,
            'port': cls.PORT,
            'db': cls.DB,
            'password': cls.PASSWORD,
            'max_connections': cls.MAX_CONNECTIONS,
            'socket_timeout': cls.SOCKET_TIMEOUT,
            'socket_connect_timeout': cls.SOCKET_CONNECT_TIMEOUT,
        }
    
    @classmethod
    def get_cache_expire_time(cls, cache_type):
        """获取指定缓存类型的过期时间"""
        return cls.CACHE_EXPIRE_TIMES.get(cache_type, 1800)  # 默认30分钟
