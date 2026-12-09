"""
Redis缓存管理器
提供通用的缓存操作方法，用于优化数据查询性能
"""

import redis
import json
import pickle
from datetime import timedelta
from typing import Any, Optional, Union
import hashlib

class RedisCache:
    """Redis缓存管理器"""
    
    def __init__(self, host='localhost', port=6379, db=0, password=None, 
                 max_connections=None, socket_timeout=None, socket_connect_timeout=None):
        """初始化Redis连接"""
        try:
            # 构建Redis连接参数
            redis_params = {
                'host': host,
                'port': port,
                'db': db,
                'password': password,
                'decode_responses': False,  # 不自动解码，支持pickle
                'retry_on_timeout': True
            }
            
            # 添加可选的连接参数
            if socket_connect_timeout is not None:
                redis_params['socket_connect_timeout'] = socket_connect_timeout
            else:
                redis_params['socket_connect_timeout'] = 5
                
            if socket_timeout is not None:
                redis_params['socket_timeout'] = socket_timeout
            else:
                redis_params['socket_timeout'] = 5
            
            self.redis_client = redis.Redis(**redis_params)
            
            # 测试连接
            self.redis_client.ping()
            print("Redis连接成功")
        except Exception as e:
            print(f"Redis连接失败: {str(e)}")
            self.redis_client = None
    
    def _generate_key(self, prefix: str, *args, **kwargs) -> str:
        """生成缓存键"""
        # 将参数转换为字符串并排序
        key_parts = [prefix]
        
        # 添加位置参数
        for arg in args:
            if arg is not None:
                key_parts.append(str(arg))
        
        # 添加关键字参数（排序）
        if kwargs:
            sorted_kwargs = sorted(kwargs.items())
            for key, value in sorted_kwargs:
                if value is not None:
                    key_parts.append(f"{key}:{value}")
        
        # 生成MD5哈希作为键
        key_string = "|".join(key_parts)
        return f"cache:{hashlib.md5(key_string.encode()).hexdigest()}"
    
    def set(self, key: str, value: Any, expire: Optional[Union[int, timedelta]] = None) -> bool:
        """设置缓存"""
        if not self.redis_client:
            return False
        
        try:
            # 序列化值
            if isinstance(value, (dict, list, tuple)):
                serialized_value = pickle.dumps(value)
            else:
                serialized_value = str(value).encode()
            
            # 设置缓存
            if expire:
                if isinstance(expire, timedelta):
                    expire_seconds = int(expire.total_seconds())
                else:
                    expire_seconds = expire
                return self.redis_client.setex(key, expire_seconds, serialized_value)
            else:
                return self.redis_client.set(key, serialized_value)
        except Exception as e:
            print(f"设置缓存失败: {str(e)}")
            return False
    
    def get(self, key: str) -> Optional[Any]:
        """获取缓存"""
        if not self.redis_client:
            return None
        
        try:
            value = self.redis_client.get(key)
            if value is None:
                return None
            
            # 尝试反序列化
            try:
                return pickle.loads(value)
            except:
                # 如果pickle失败，尝试JSON
                try:
                    return json.loads(value.decode())
                except:
                    # 如果都失败，返回原始字符串
                    return value.decode()
        except Exception as e:
            print(f"获取缓存失败: {str(e)}")
            return None
    
    def delete(self, key: str) -> bool:
        """删除缓存"""
        if not self.redis_client:
            return False
        
        try:
            return bool(self.redis_client.delete(key))
        except Exception as e:
            print(f"删除缓存失败: {str(e)}")
            return False
    
    def exists(self, key: str) -> bool:
        """检查缓存是否存在"""
        if not self.redis_client:
            return False
        
        try:
            return bool(self.redis_client.exists(key))
        except Exception as e:
            print(f"检查缓存失败: {str(e)}")
            return False
    
    def expire(self, key: str, expire: Union[int, timedelta]) -> bool:
        """设置过期时间"""
        if not self.redis_client:
            return False
        
        try:
            if isinstance(expire, timedelta):
                expire_seconds = int(expire.total_seconds())
            else:
                expire_seconds = expire
            return bool(self.redis_client.expire(key, expire_seconds))
        except Exception as e:
            print(f"设置过期时间失败: {str(e)}")
            return False
    
    def clear_pattern(self, pattern: str) -> int:
        """清除匹配模式的缓存"""
        if not self.redis_client:
            return 0
        
        try:
            keys = self.redis_client.keys(pattern)
            if keys:
                return self.redis_client.delete(*keys)
            return 0
        except Exception as e:
            print(f"清除模式缓存失败: {str(e)}")
            return 0
    
    def get_or_set(self, key: str, callback: callable, expire: Optional[Union[int, timedelta]] = None, *args, **kwargs) -> Any:
        """获取缓存，如果不存在则设置"""
        # 尝试获取缓存
        cached_value = self.get(key)
        if cached_value is not None:
            return cached_value
        
        # 缓存不存在，执行回调函数
        try:
            value = callback(*args, **kwargs)
            if value is not None:
                self.set(key, value, expire)
            return value
        except Exception as e:
            print(f"回调函数执行失败: {str(e)}")
            return None
    
    def cache_decorator(self, prefix: str, expire: Optional[Union[int, timedelta]] = None):
        """缓存装饰器"""
        def decorator(func):
            def wrapper(*args, **kwargs):
                # 生成缓存键
                cache_key = self._generate_key(prefix, *args, **kwargs)
                
                # 尝试获取缓存
                cached_value = self.get(cache_key)
                if cached_value is not None:
                    return cached_value
                
                # 缓存不存在，执行原函数
                try:
                    result = func(*args, **kwargs)
                    if result is not None:
                        self.set(cache_key, result, expire)
                    return result
                except Exception as e:
                    print(f"函数执行失败: {str(e)}")
                    return None
            
            return wrapper
        return decorator

# 导入Redis配置
from config.redis_config import RedisConfig

# 全局Redis缓存实例
redis_cache = RedisCache(**RedisConfig.get_config())
