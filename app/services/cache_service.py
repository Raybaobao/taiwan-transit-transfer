"""
Cache Service for Transit Router
快取服務 - 使用 Redis 快取路線搜尋結果
"""
import json
from datetime import datetime, timedelta
from typing import Optional, Any
from flask import Flask

class CacheService:
    """
    簡化的快取服務
    
    支援：
    1. 記憶體快取（單一伺服器）
    2. Redis 快取（分散式部署）
    """
    
    def __init__(self, redis_url: str = None):
        self._memory_cache = {}
        self._redis_client = None
        
        if redis_url:
            try:
                import redis
                self._redis_client = redis.from_url(redis_url)
            except ImportError:
                print("Redis not available, using memory cache only")
    
    def get(self, key: str) -> Optional[Any]:
        """取得快取值"""
        # 先檢查 Redis
        if self._redis_client:
            try:
                value = self._redis_client.get(key)
                if value:
                    return json.loads(value)
            except Exception:
                pass
        
        # 回退至記憶體
        if key in self._memory_cache:
            value, expires_at = self._memory_cache[key]
            if datetime.now() < expires_at:
                return value
            else:
                del self._memory_cache[key]
        
        return None
    
    def set(self, key: str, value: Any, ttl_seconds: int = 300):
        """設定快取值"""
        expires_at = datetime.now() + timedelta(seconds=ttl_seconds)
        
        # 存入記憶體
        self._memory_cache[key] = (value, expires_at)
        
        # 存入 Redis
        if self._redis_client:
            try:
                self._redis_client.setex(key, ttl_seconds, json.dumps(value, default=str))
            except Exception:
                pass
    
    def delete(self, key: str):
        """刪除快取值"""
        if key in self._memory_cache:
            del self._memory_cache[key]
        
        if self._redis_client:
            try:
                self._redis_client.delete(key)
            except Exception:
                pass
    
    def clear_pattern(self, pattern: str):
        """清除符合模式的鍵"""
        # 清除記憶體
        keys_to_delete = [k for k in self._memory_cache if pattern in k]
        for key in keys_to_delete:
            del self._memory_cache[key]
        
        # 清除 Redis
        if self._redis_client:
            try:
                for key in self._redis_client.scan_iter(match=pattern):
                    self._redis_client.delete(key)
            except Exception:
                pass


_cache_service: Optional[CacheService] = None

def init_cache(app: Flask):
    """初始化快取服務"""
    global _cache_service
    redis_url = app.config.get('REDIS_URL')
    _cache_service = CacheService(redis_url)
    return _cache_service

def get_cache_service() -> CacheService:
    """取得快取服務實例"""
    global _cache_service
    if _cache_service is None:
        _cache_service = CacheService()
    return _cache_service


def generate_cache_key(origin: str, destination: str, datetime: str, mode: str) -> str:
    """產生快取鍵"""
    return f"route:{origin}:{destination}:{datetime}:{mode}"
