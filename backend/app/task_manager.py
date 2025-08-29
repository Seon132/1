import asyncio
import json
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable
from enum import Enum
from dataclasses import dataclass, asdict
from loguru import logger
import redis.asyncio as redis
from celery import Celery
from .websocket_manager import connection_manager

class TaskStatus(str, Enum):
    """任务状态枚举"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    RETRY = "retry"

class TaskType(str, Enum):
    """任务类型枚举"""
    IMAGE_UPLOAD = "image_upload"
    IMAGE_SEARCH = "image_search"
    IMAGE_ENHANCEMENT = "image_enhancement"
    WORKFLOW_EXECUTION = "workflow_execution"
    BATCH_PROCESSING = "batch_processing"
    DATA_EXPORT = "data_export"

@dataclass
class Task:
    """任务数据模型"""
    id: str
    type: TaskType
    status: TaskStatus
    user_id: str
    title: str
    description: Optional[str] = None
    progress: int = 0
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    created_at: datetime = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    retry_count: int = 0
    max_retries: int = 3
    priority: int = 0  # 0=低, 1=中, 2=高
    metadata: Optional[Dict[str, Any]] = None
    
    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now()
            
    def to_dict(self) -> dict:
        """转换为字典"""
        data = asdict(self)
        # 转换datetime为ISO格式字符串
        for key, value in data.items():
            if isinstance(value, datetime):
                data[key] = value.isoformat() if value else None
        return data
        
    @classmethod
    def from_dict(cls, data: dict) -> 'Task':
        """从字典创建任务"""
        # 转换ISO格式字符串为datetime
        for key in ['created_at', 'started_at', 'completed_at']:
            if data.get(key):
                data[key] = datetime.fromisoformat(data[key])
        return cls(**data)

class TaskManager:
    """任务管理器"""
    
    def __init__(self, redis_url: str, celery_broker_url: str):
        self.redis_url = redis_url
        self.redis_client: Optional[redis.Redis] = None
        
        # 初始化Celery
        self.celery_app = Celery(
            'ai_search_tasks',
            broker=celery_broker_url,
            backend=redis_url
        )
        
        # 任务处理函数注册表
        self.task_handlers: Dict[TaskType, Callable] = {}
        
        # 内存中的任务缓存
        self.task_cache: Dict[str, Task] = {}
        
    async def init_redis(self):
        """初始化Redis连接"""
        try:
            self.redis_client = redis.from_url(self.redis_url)
            await self.redis_client.ping()
            logger.info("TaskManager Redis连接初始化成功")
        except Exception as e:
            logger.error(f"TaskManager Redis连接初始化失败: {e}")
            
    def register_handler(self, task_type: TaskType, handler: Callable):
        """注册任务处理函数"""
        self.task_handlers[task_type] = handler
        logger.info(f"注册任务处理器: {task_type}")
        
    async def create_task(
        self,
        task_type: TaskType,
        user_id: str,
        title: str,
        description: Optional[str] = None,
        priority: int = 0,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Task:
        """创建新任务"""
        task = Task(
            id=str(uuid.uuid4()),
            type=task_type,
            status=TaskStatus.PENDING,
            user_id=user_id,
            title=title,
            description=description,
            priority=priority,
            metadata=metadata or {}
        )
        
        # 保存到Redis
        await self._save_task(task)
        
        # 缓存到内存
        self.task_cache[task.id] = task
        
        # 发送WebSocket通知
        await connection_manager.send_task_update(task.to_dict())
        
        logger.info(f"创建任务: {task.id} ({task.type}) for user {user_id}")
        return task
        
    async def start_task(self, task_id: str) -> bool:
        """启动任务执行"""
        task = await self.get_task(task_id)
        if not task:
            return False
            
        if task.status != TaskStatus.PENDING:
            logger.warning(f"任务 {task_id} 状态不是PENDING，无法启动")
            return False
            
        # 更新任务状态
        task.status = TaskStatus.RUNNING
        task.started_at = datetime.now()
        await self._save_task(task)
        
        # 发送WebSocket通知
        await connection_manager.send_task_update(task.to_dict())
        
        # 异步执行任务
        asyncio.create_task(self._execute_task(task))
        
        logger.info(f"启动任务执行: {task_id}")
        return True
        
    async def _execute_task(self, task: Task):
        """执行任务"""
        try:
            handler = self.task_handlers.get(task.type)
            if not handler:
                raise ValueError(f"未找到任务类型 {task.type} 的处理器")
                
            # 执行任务处理函数
            result = await handler(task)
            
            # 更新任务状态为完成
            task.status = TaskStatus.COMPLETED
            task.progress = 100
            task.result = result
            task.completed_at = datetime.now()
            
        except Exception as e:
            logger.error(f"任务执行失败 {task.id}: {e}")
            
            # 更新任务状态为失败
            task.status = TaskStatus.FAILED
            task.error = str(e)
            task.completed_at = datetime.now()
            
            # 检查是否需要重试
            if task.retry_count < task.max_retries:
                task.retry_count += 1
                task.status = TaskStatus.RETRY
                logger.info(f"任务 {task.id} 将进行第 {task.retry_count} 次重试")
                
                # 延迟重试
                await asyncio.sleep(2 ** task.retry_count)  # 指数退避
                task.status = TaskStatus.PENDING
                await asyncio.create_task(self._execute_task(task))
                return
                
        finally:
            # 保存任务状态
            await self._save_task(task)
            
            # 发送WebSocket通知
            await connection_manager.send_task_update(task.to_dict())
            
    async def cancel_task(self, task_id: str) -> bool:
        """取消任务"""
        task = await self.get_task(task_id)
        if not task:
            return False
            
        if task.status in [TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED]:
            return False
            
        task.status = TaskStatus.CANCELLED
        task.completed_at = datetime.now()
        await self._save_task(task)
        
        # 发送WebSocket通知
        await connection_manager.send_task_update(task.to_dict())
        
        logger.info(f"取消任务: {task_id}")
        return True
        
    async def get_task(self, task_id: str) -> Optional[Task]:
        """获取任务信息"""
        # 先从缓存获取
        if task_id in self.task_cache:
            return self.task_cache[task_id]
            
        # 从Redis获取
        if self.redis_client:
            try:
                data = await self.redis_client.get(f"task:{task_id}")
                if data:
                    task_dict = json.loads(data)
                    task = Task.from_dict(task_dict)
                    self.task_cache[task_id] = task
                    return task
            except Exception as e:
                logger.error(f"从Redis获取任务失败 {task_id}: {e}")
                
        return None
        
    async def get_user_tasks(
        self,
        user_id: str,
        status: Optional[TaskStatus] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[Task]:
        """获取用户任务列表"""
        if not self.redis_client:
            return []
            
        try:
            # 获取用户所有任务ID
            task_ids = await self.redis_client.smembers(f"user_tasks:{user_id}")
            
            tasks = []
            for task_id in task_ids:
                task = await self.get_task(task_id.decode())
                if task and (not status or task.status == status):
                    tasks.append(task)
                    
            # 按创建时间倒序排序
            tasks.sort(key=lambda x: x.created_at, reverse=True)
            
            # 分页
            return tasks[offset:offset + limit]
            
        except Exception as e:
            logger.error(f"获取用户任务列表失败 {user_id}: {e}")
            return []
            
    async def get_task_stats(self, user_id: Optional[str] = None) -> Dict[str, int]:
        """获取任务统计信息"""
        stats = {
            "total": 0,
            "pending": 0,
            "running": 0,
            "completed": 0,
            "failed": 0,
            "cancelled": 0
        }
        
        if user_id:
            tasks = await self.get_user_tasks(user_id, limit=1000)
        else:
            # 获取所有任务（管理员功能）
            tasks = list(self.task_cache.values())
            
        for task in tasks:
            stats["total"] += 1
            stats[task.status.value] += 1
            
        return stats
        
    async def update_task_progress(self, task_id: str, progress: int, message: Optional[str] = None):
        """更新任务进度"""
        task = await self.get_task(task_id)
        if not task:
            return
            
        task.progress = max(0, min(100, progress))
        if message:
            if not task.metadata:
                task.metadata = {}
            task.metadata["progress_message"] = message
            
        await self._save_task(task)
        
        # 发送WebSocket通知
        await connection_manager.send_task_update(task.to_dict())
        
    async def cleanup_old_tasks(self, days: int = 7):
        """清理旧任务"""
        cutoff_date = datetime.now() - timedelta(days=days)
        
        tasks_to_remove = []
        for task_id, task in self.task_cache.items():
            if task.completed_at and task.completed_at < cutoff_date:
                tasks_to_remove.append(task_id)
                
        for task_id in tasks_to_remove:
            await self._remove_task(task_id)
            
        logger.info(f"清理了 {len(tasks_to_remove)} 个旧任务")
        
    async def _save_task(self, task: Task):
        """保存任务到Redis"""
        if not self.redis_client:
            return
            
        try:
            # 保存任务数据
            await self.redis_client.set(
                f"task:{task.id}",
                json.dumps(task.to_dict(), ensure_ascii=False),
                ex=86400 * 7  # 7天过期
            )
            
            # 添加到用户任务集合
            await self.redis_client.sadd(f"user_tasks:{task.user_id}", task.id)
            
            # 更新缓存
            self.task_cache[task.id] = task
            
        except Exception as e:
            logger.error(f"保存任务失败 {task.id}: {e}")
            
    async def _remove_task(self, task_id: str):
        """删除任务"""
        if not self.redis_client:
            return
            
        try:
            task = await self.get_task(task_id)
            if task:
                # 从Redis删除
                await self.redis_client.delete(f"task:{task_id}")
                await self.redis_client.srem(f"user_tasks:{task.user_id}", task_id)
                
                # 从缓存删除
                if task_id in self.task_cache:
                    del self.task_cache[task_id]
                    
        except Exception as e:
            logger.error(f"删除任务失败 {task_id}: {e}")

# 全局任务管理器实例（需要在应用启动时初始化）
task_manager: Optional[TaskManager] = None

def get_task_manager() -> TaskManager:
    """获取任务管理器实例"""
    if task_manager is None:
        raise RuntimeError("TaskManager未初始化")
    return task_manager