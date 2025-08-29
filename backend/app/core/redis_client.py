"""
Redis客户端配置
"""

import redis.asyncio as redis
import json
import logging
from typing import Any, Optional, Dict, List
from datetime import datetime, timedelta

from ..config import settings

logger = logging.getLogger(__name__)

class RedisClient:
    """Redis异步客户端"""
    
    def __init__(self):
        self.redis: Optional[redis.Redis] = None
        self.connected = False
    
    async def connect(self):
        """连接Redis"""
        try:
            self.redis = redis.Redis(
                host=settings.REDIS_HOST,
                port=settings.REDIS_PORT,
                password=settings.REDIS_PASSWORD,
                db=settings.REDIS_DB,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_keepalive=True,
                socket_keepalive_options={},
                health_check_interval=30
            )
            
            # 测试连接
            await self.redis.ping()
            self.connected = True
            logger.info("Redis连接成功")
            
        except Exception as e:
            logger.error(f"Redis连接失败: {e}")
            self.connected = False
            raise
    
    async def disconnect(self):
        """断开Redis连接"""
        if self.redis:
            await self.redis.close()
            self.connected = False
            logger.info("Redis连接已断开")
    
    async def ping(self) -> bool:
        """检查Redis连接状态"""
        try:
            if self.redis:
                await self.redis.ping()
                return True
        except Exception as e:
            logger.error(f"Redis ping失败: {e}")
            self.connected = False
        return False
    
    # 基础操作
    async def get(self, key: str) -> Optional[str]:
        """获取值"""
        try:
            return await self.redis.get(key)
        except Exception as e:
            logger.error(f"Redis GET失败 {key}: {e}")
            return None
    
    async def set(self, key: str, value: str, ex: Optional[int] = None) -> bool:
        """设置值"""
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
    
    async def ttl(self, key: str) -> int:
        """获取剩余过期时间"""
        try:
            return await self.redis.ttl(key)
        except Exception as e:
            logger.error(f"Redis TTL失败 {key}: {e}")
            return -1
    
    # JSON操作
    async def set_json(self, key: str, value: Any, ex: Optional[int] = None) -> bool:
        """设置JSON值"""
        try:
            json_str = json.dumps(value, ensure_ascii=False, default=str)
            return await self.set(key, json_str, ex=ex)
        except Exception as e:
            logger.error(f"Redis SET_JSON失败 {key}: {e}")
            return False
    
    async def get_json(self, key: str) -> Optional[Any]:
        """获取JSON值"""
        try:
            value = await self.get(key)
            if value:
                return json.loads(value)
            return None
        except Exception as e:
            logger.error(f"Redis GET_JSON失败 {key}: {e}")
            return None
    
    # 哈希操作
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
    
    # 列表操作
    async def lpush(self, name: str, *values: str) -> int:
        """左侧推入列表"""
        try:
            return await self.redis.lpush(name, *values)
        except Exception as e:
            logger.error(f"Redis LPUSH失败 {name}: {e}")
            return 0
    
    async def rpush(self, name: str, *values: str) -> int:
        """右侧推入列表"""
        try:
            return await self.redis.rpush(name, *values)
        except Exception as e:
            logger.error(f"Redis RPUSH失败 {name}: {e}")
            return 0
    
    async def lpop(self, name: str) -> Optional[str]:
        """左侧弹出列表"""
        try:
            return await self.redis.lpop(name)
        except Exception as e:
            logger.error(f"Redis LPOP失败 {name}: {e}")
            return None
    
    async def rpop(self, name: str) -> Optional[str]:
        """右侧弹出列表"""
        try:
            return await self.redis.rpop(name)
        except Exception as e:
            logger.error(f"Redis RPOP失败 {name}: {e}")
            return None
    
    async def lrange(self, name: str, start: int, end: int) -> List[str]:
        """获取列表范围"""
        try:
            return await self.redis.lrange(name, start, end)
        except Exception as e:
            logger.error(f"Redis LRANGE失败 {name}: {e}")
            return []
    
    async def llen(self, name: str) -> int:
        """获取列表长度"""
        try:
            return await self.redis.llen(name)
        except Exception as e:
            logger.error(f"Redis LLEN失败 {name}: {e}")
            return 0
    
    # 集合操作
    async def sadd(self, name: str, *values: str) -> int:
        """添加到集合"""
        try:
            return await self.redis.sadd(name, *values)
        except Exception as e:
            logger.error(f"Redis SADD失败 {name}: {e}")
            return 0
    
    async def srem(self, name: str, *values: str) -> int:
        """从集合移除"""
        try:
            return await self.redis.srem(name, *values)
        except Exception as e:
            logger.error(f"Redis SREM失败 {name}: {e}")
            return 0
    
    async def smembers(self, name: str) -> set:
        """获取集合成员"""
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
    
    async def scard(self, name: str) -> int:
        """获取集合大小"""
        try:
            return await self.redis.scard(name)
        except Exception as e:
            logger.error(f"Redis SCARD失败 {name}: {e}")
            return 0
    
    # 有序集合操作
    async def zadd(self, name: str, mapping: Dict[str, float]) -> int:
        """添加到有序集合"""
        try:
            return await self.redis.zadd(name, mapping)
        except Exception as e:
            logger.error(f"Redis ZADD失败 {name}: {e}")
            return 0
    
    async def zrem(self, name: str, *values: str) -> int:
        """从有序集合移除"""
        try:
            return await self.redis.zrem(name, *values)
        except Exception as e:
            logger.error(f"Redis ZREM失败 {name}: {e}")
            return 0
    
    async def zrange(self, name: str, start: int, end: int, withscores: bool = False) -> List:
        """获取有序集合范围"""
        try:
            return await self.redis.zrange(name, start, end, withscores=withscores)
        except Exception as e:
            logger.error(f"Redis ZRANGE失败 {name}: {e}")
            return []
    
    async def zcard(self, name: str) -> int:
        """获取有序集合大小"""
        try:
            return await self.redis.zcard(name)
        except Exception as e:
            logger.error(f"Redis ZCARD失败 {name}: {e}")
            return 0
    
    # 发布订阅
    async def publish(self, channel: str, message: str) -> int:
        """发布消息"""
        try:
            return await self.redis.publish(channel, message)
        except Exception as e:
            logger.error(f"Redis PUBLISH失败 {channel}: {e}")
            return 0
    
    async def subscribe(self, *channels: str):
        """订阅频道"""
        try:
            pubsub = self.redis.pubsub()
            await pubsub.subscribe(*channels)
            return pubsub
        except Exception as e:
            logger.error(f"Redis SUBSCRIBE失败 {channels}: {e}")
            return None
    
    # 系统信息
    async def info(self, section: Optional[str] = None) -> Dict[str, Any]:
        """获取Redis信息"""
        try:
            return await self.redis.info(section)
        except Exception as e:
            logger.error(f"Redis INFO失败: {e}")
            return {}
    
    async def dbsize(self) -> int:
        """获取数据库大小"""
        try:
            return await self.redis.dbsize()
        except Exception as e:
            logger.error(f"Redis DBSIZE失败: {e}")
            return 0
    
    # 缓存装饰器相关
    async def cache_get(self, key: str, default: Any = None) -> Any:
        """获取缓存"""
        value = await self.get_json(key)
        return value if value is not None else default
    
    async def cache_set(self, key: str, value: Any, ttl: int = 3600) -> bool:
        """设置缓存"""
        return await self.set_json(key, value, ex=ttl)
    
    async def cache_delete(self, pattern: str) -> int:
        """删除匹配的缓存键"""
        try:
            keys = await self.redis.keys(pattern)
            if keys:
                return await self.delete(*keys)
            return 0
        except Exception as e:
            logger.error(f"Redis缓存删除失败 {pattern}: {e}")
            return 0

# 全局Redis客户端实例
redis_client = RedisClient()

# 任务队列相关函数
async def enqueue_task(queue_name: str, task_data: dict, priority: int = 0) -> bool:
    """将任务加入队列"""
    try:
        task_id = f"task:{datetime.utcnow().timestamp()}"
        task_info = {
            'id': task_id,
            'data': task_data,
            'created_at': datetime.utcnow().isoformat(),
            'priority': priority,
            'status': 'pending'
        }
        
        # 添加到优先级队列
        await redis_client.zadd(f"queue:{queue_name}", {task_id: priority})
        
        # 存储任务详情
        await redis_client.set_json(f"task_data:{task_id}", task_info, ex=86400)  # 24小时过期
        
        logger.info(f"任务已加入队列 {queue_name}: {task_id}")
        return True
        
    except Exception as e:
        logger.error(f"任务入队失败: {e}")
        return False

async def dequeue_task(queue_name: str) -> Optional[dict]:
    """从队列中取出任务"""
    try:
        # 从优先级队列中取出最高优先级任务
        result = await redis_client.zrange(f"queue:{queue_name}", 0, 0, withscores=True)
        if not result:
            return None
        
        task_id = result[0][0]
        
        # 移除队列中的任务
        await redis_client.zrem(f"queue:{queue_name}", task_id)
        
        # 获取任务详情
        task_info = await redis_client.get_json(f"task_data:{task_id}")
        if task_info:
            task_info['status'] = 'processing'
            task_info['started_at'] = datetime.utcnow().isoformat()
            
            # 更新任务状态
            await redis_client.set_json(f"task_data:{task_id}", task_info, ex=86400)
            
            logger.info(f"任务已出队 {queue_name}: {task_id}")
            return task_info
        
        return None
        
    except Exception as e:
        logger.error(f"任务出队失败: {e}")
        return None

async def get_queue_size(queue_name: str) -> int:
    """获取队列大小"""
    try:
        return await redis_client.zcard(f"queue:{queue_name}")
    except Exception as e:
        logger.error(f"获取队列大小失败: {e}")
        return 0

async def clear_queue(queue_name: str) -> bool:
    """清空队列"""
    try:
        await redis_client.delete(f"queue:{queue_name}")
        return True
    except Exception as e:
        logger.error(f"清空队列失败: {e}")
        return False