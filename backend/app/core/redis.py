"""
Redis连接和操作管理
"""

import redis.asyncio as redis
import json
import logging
from typing import Any, Optional, Dict, List, Union
from datetime import datetime, timedelta
import asyncio
from contextlib import asynccontextmanager

from .config import settings

logger = logging.getLogger(__name__)

class RedisManager:
    """Redis连接管理器"""
    
    def __init__(self):
        self.redis_pool: Optional[redis.ConnectionPool] = None
        self.redis_client: Optional[redis.Redis] = None
        self.connected = False
        
    async def connect(self):
        """建立Redis连接"""
        try:
            # 使用Redis URL创建连接池
            self.redis_pool = redis.ConnectionPool.from_url(
                settings.REDIS_URL,
                decode_responses=True,
                max_connections=20,
                socket_connect_timeout=5,
                socket_keepalive=True,
                health_check_interval=30
            )
            
            # 创建Redis客户端
            self.redis_client = redis.Redis(connection_pool=self.redis_pool)
            
            # 测试连接
            await self.redis_client.ping()
            self.connected = True
            logger.info("✅ Redis连接成功")
            
        except Exception as e:
            logger.error(f"❌ Redis连接失败: {e}")
            self.connected = False
            # Redis连接失败不应该阻止应用启动
            logger.warning("Redis不可用，某些功能可能受限")
    
    async def disconnect(self):
        """断开Redis连接"""
        if self.redis_client:
            await self.redis_client.close()
        if self.redis_pool:
            await self.redis_pool.disconnect()
        self.connected = False
        logger.info("Redis连接已断开")
    
    async def ping(self) -> bool:
        """检查Redis连接状态"""
        try:
            if self.redis_client:
                await self.redis_client.ping()
                return True
        except Exception as e:
            logger.error(f"Redis ping失败: {e}")
            self.connected = False
        return False
    
    @asynccontextmanager
    async def get_connection(self):
        """获取Redis连接的上下文管理器"""
        if not self.connected:
            await self.connect()
        yield self.redis_client

# 创建全局Redis管理器实例
redis_manager = RedisManager()

class RedisOperations:
    """Redis操作封装类"""
    
    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client
    
    # ============ 基础操作 ============
    async def get(self, key: str) -> Optional[str]:
        """获取字符串值"""
        try:
            return await self.redis.get(key)
        except Exception as e:
            logger.error(f"Redis GET失败 {key}: {e}")
            return None
    
    async def set(self, key: str, value: str, ex: Optional[int] = None) -> bool:
        """设置字符串值"""
        try:
            return await self.redis.set(key, value, ex=ex)
        except Exception as e:
            logger.error(f"Redis SET失败 {key}: {e}")
            return False
    
    async def delete(self, *keys: str) -> int:
        """删除键"""
        try:
            return await self.redis.delete(*keys)
        except Exception as e:
            logger.error(f"Redis DELETE失败 {keys}: {e}")
            return 0
    
    async def exists(self, key: str) -> bool:
        """检查键是否存在"""
        try:
            return await self.redis.exists(key) > 0
        except Exception as e:
            logger.error(f"Redis EXISTS失败 {key}: {e}")
            return False
    
    async def expire(self, key: str, seconds: int) -> bool:
        """设置过期时间"""
        try:
            return await self.redis.expire(key, seconds)
        except Exception as e:
            logger.error(f"Redis EXPIRE失败 {key}: {e}")
            return False
    
    # ============ JSON操作 ============
    async def set_json(self, key: str, value: Any, ex: Optional[int] = None) -> bool:
        """设置JSON值"""
        try:
            json_str = json.dumps(value, ensure_ascii=False)
            return await self.set(key, json_str, ex=ex)
        except Exception as e:
            logger.error(f"Redis SET_JSON失败 {key}: {e}")
            return False
    
    async def get_json(self, key: str) -> Optional[Any]:
        """获取JSON值"""
        try:
            json_str = await self.get(key)
            if json_str:
                return json.loads(json_str)
            return None
        except Exception as e:
            logger.error(f"Redis GET_JSON失败 {key}: {e}")
            return None
    
    # ============ 哈希操作 ============
    async def hset(self, name: str, key: str, value: str) -> bool:
        """设置哈希字段"""
        try:
            return await self.redis.hset(name, key, value)
        except Exception as e:
            logger.error(f"Redis HSET失败 {name}.{key}: {e}")
            return False
    
    async def hget(self, name: str, key: str) -> Optional[str]:
        """获取哈希字段"""
        try:
            return await self.redis.hget(name, key)
        except Exception as e:
            logger.error(f"Redis HGET失败 {name}.{key}: {e}")
            return None
    
    async def hgetall(self, name: str) -> Dict[str, str]:
        """获取所有哈希字段"""
        try:
            return await self.redis.hgetall(name)
        except Exception as e:
            logger.error(f"Redis HGETALL失败 {name}: {e}")
            return {}
    
    async def hdel(self, name: str, *keys: str) -> int:
        """删除哈希字段"""
        try:
            return await self.redis.hdel(name, *keys)
        except Exception as e:
            logger.error(f"Redis HDEL失败 {name}: {e}")
            return 0
    
    # ============ 列表操作 ============
    async def lpush(self, name: str, *values: str) -> int:
        """从左侧推入列表"""
        try:
            return await self.redis.lpush(name, *values)
        except Exception as e:
            logger.error(f"Redis LPUSH失败 {name}: {e}")
            return 0
    
    async def rpush(self, name: str, *values: str) -> int:
        """从右侧推入列表"""
        try:
            return await self.redis.rpush(name, *values)
        except Exception as e:
            logger.error(f"Redis RPUSH失败 {name}: {e}")
            return 0
    
    async def lpop(self, name: str) -> Optional[str]:
        """从左侧弹出列表元素"""
        try:
            return await self.redis.lpop(name)
        except Exception as e:
            logger.error(f"Redis LPOP失败 {name}: {e}")
            return None
    
    async def rpop(self, name: str) -> Optional[str]:
        """从右侧弹出列表元素"""
        try:
            return await self.redis.rpop(name)
        except Exception as e:
            logger.error(f"Redis RPOP失败 {name}: {e}")
            return None
    
    async def llen(self, name: str) -> int:
        """获取列表长度"""
        try:
            return await self.redis.llen(name)
        except Exception as e:
            logger.error(f"Redis LLEN失败 {name}: {e}")
            return 0
    
    async def lrange(self, name: str, start: int, end: int) -> List[str]:
        """获取列表范围"""
        try:
            return await self.redis.lrange(name, start, end)
        except Exception as e:
            logger.error(f"Redis LRANGE失败 {name}: {e}")
            return []
    
    # ============ 集合操作 ============
    async def sadd(self, name: str, *values: str) -> int:
        """添加集合成员"""
        try:
            return await self.redis.sadd(name, *values)
        except Exception as e:
            logger.error(f"Redis SADD失败 {name}: {e}")
            return 0
    
    async def srem(self, name: str, *values: str) -> int:
        """移除集合成员"""
        try:
            return await self.redis.srem(name, *values)
        except Exception as e:
            logger.error(f"Redis SREM失败 {name}: {e}")
            return 0
    
    async def smembers(self, name: str) -> set:
        """获取所有集合成员"""
        try:
            return await self.redis.smembers(name)
        except Exception as e:
            logger.error(f"Redis SMEMBERS失败 {name}: {e}")
            return set()
    
    async def sismember(self, name: str, value: str) -> bool:
        """检查是否为集合成员"""
        try:
            return await self.redis.sismember(name, value)
        except Exception as e:
            logger.error(f"Redis SISMEMBER失败 {name}: {e}")
            return False
    
    # ============ 发布订阅 ============
    async def publish(self, channel: str, message: str) -> int:
        """发布消息"""
        try:
            return await self.redis.publish(channel, message)
        except Exception as e:
            logger.error(f"Redis PUBLISH失败 {channel}: {e}")
            return 0
    
    async def publish_json(self, channel: str, message: Any) -> int:
        """发布JSON消息"""
        try:
            json_message = json.dumps(message, ensure_ascii=False)
            return await self.publish(channel, json_message)
        except Exception as e:
            logger.error(f"Redis PUBLISH_JSON失败 {channel}: {e}")
            return 0

# 创建Redis操作实例的便捷函数
async def get_redis_ops() -> RedisOperations:
    """获取Redis操作实例"""
    async with redis_manager.get_connection() as redis_client:
        return RedisOperations(redis_client)

# 全局Redis客户端实例（用于向后兼容）
redis_client = None

async def init_redis():
    """初始化Redis连接"""
    global redis_client
    await redis_manager.connect()
    redis_client = redis_manager.redis_client

async def close_redis():
    """关闭Redis连接"""
    await redis_manager.disconnect()

# 导出主要对象
__all__ = [
    'redis_manager',
    'RedisOperations',
    'get_redis_ops',
    'redis_client',
    'init_redis',
    'close_redis'
]