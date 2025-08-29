"""
任务工作器
"""

import asyncio
import logging
from typing import Dict, Callable, Any, Optional
from datetime import datetime
import signal
import sys

from ..core.redis_client import redis_client, dequeue_task, get_queue_size
from ..websocket.handlers import broadcast_workflow_update, broadcast_system_update
from .image_tasks import ImageProcessor
from .workflow_tasks import WorkflowProcessor

logger = logging.getLogger(__name__)

class TaskWorker:
    """任务工作器"""
    
    def __init__(self, worker_id: str = "worker-1"):
        self.worker_id = worker_id
        self.running = False
        self.processors: Dict[str, Callable] = {}
        self.tasks: Dict[str, asyncio.Task] = {}
        
        # 注册任务处理器
        self.image_processor = ImageProcessor()
        self.workflow_processor = WorkflowProcessor()
        
        self.register_processor('image_upload', self.image_processor.process_upload)
        self.register_processor('image_search', self.image_processor.process_search)
        self.register_processor('image_enhancement', self.image_processor.process_enhancement)
        self.register_processor('workflow_execution', self.workflow_processor.process_workflow)
        self.register_processor('batch_processing', self.workflow_processor.process_batch)
    
    def register_processor(self, task_type: str, processor: Callable):
        """注册任务处理器"""
        self.processors[task_type] = processor
        logger.info(f"已注册任务处理器: {task_type}")
    
    async def start(self):
        """启动工作器"""
        if self.running:
            logger.warning("工作器已在运行")
            return
        
        self.running = True
        logger.info(f"启动任务工作器: {self.worker_id}")
        
        # 启动队列监听任务
        queues = ['image_processing', 'workflow_execution', 'batch_processing', 'system_tasks']
        
        for queue_name in queues:
            task = asyncio.create_task(self._process_queue(queue_name))
            self.tasks[queue_name] = task
        
        # 启动状态监控任务
        monitor_task = asyncio.create_task(self._monitor_status())
        self.tasks['monitor'] = monitor_task
        
        # 等待所有任务完成
        try:
            await asyncio.gather(*self.tasks.values())
        except asyncio.CancelledError:
            logger.info("工作器任务被取消")
    
    async def stop(self):
        """停止工作器"""
        if not self.running:
            return
        
        self.running = False
        logger.info(f"停止任务工作器: {self.worker_id}")
        
        # 取消所有任务
        for task in self.tasks.values():
            if not task.done():
                task.cancel()
        
        # 等待任务完成
        if self.tasks:
            await asyncio.gather(*self.tasks.values(), return_exceptions=True)
        
        self.tasks.clear()
    
    async def _process_queue(self, queue_name: str):
        """处理队列任务"""
        logger.info(f"开始监听队列: {queue_name}")
        
        while self.running:
            try:
                # 从队列中获取任务
                task_info = await dequeue_task(queue_name)
                
                if task_info:
                    await self._execute_task(task_info)
                else:
                    # 没有任务时等待一段时间
                    await asyncio.sleep(1)
                    
            except Exception as e:
                logger.error(f"处理队列 {queue_name} 出错: {e}")
                await asyncio.sleep(5)  # 出错时等待更长时间
    
    async def _execute_task(self, task_info: dict):
        """执行任务"""
        task_id = task_info.get('id')
        task_data = task_info.get('data', {})
        task_type = task_data.get('type')
        
        logger.info(f"开始执行任务: {task_id} ({task_type})")
        
        try:
            # 更新任务状态
            await self._update_task_status(task_id, 'processing', {'started_at': datetime.utcnow().isoformat()})
            
            # 获取对应的处理器
            processor = self.processors.get(task_type)
            if not processor:
                raise ValueError(f"未找到任务类型 {task_type} 的处理器")
            
            # 执行任务
            result = await processor(task_data)
            
            # 更新任务状态为完成
            await self._update_task_status(task_id, 'completed', {
                'result': result,
                'completed_at': datetime.utcnow().isoformat()
            })
            
            # 广播任务完成通知
            if task_type.startswith('workflow'):
                workflow_id = task_data.get('workflow_id')
                if workflow_id:
                    await broadcast_workflow_update(workflow_id, 'completed', 100, result)
            
            logger.info(f"任务执行完成: {task_id}")
            
        except Exception as e:
            logger.error(f"任务执行失败 {task_id}: {e}")
            
            # 更新任务状态为失败
            await self._update_task_status(task_id, 'failed', {
                'error': str(e),
                'failed_at': datetime.utcnow().isoformat()
            })
            
            # 广播任务失败通知
            if task_type.startswith('workflow'):
                workflow_id = task_data.get('workflow_id')
                if workflow_id:
                    await broadcast_workflow_update(workflow_id, 'failed', error_message=str(e))
    
    async def _update_task_status(self, task_id: str, status: str, extra_data: dict = None):
        """更新任务状态"""
        try:
            # 获取当前任务信息
            task_info = await redis_client.get_json(f"task_data:{task_id}")
            if task_info:
                task_info['status'] = status
                if extra_data:
                    task_info.update(extra_data)
                
                # 保存更新后的任务信息
                await redis_client.set_json(f"task_data:{task_id}", task_info, ex=86400)
                
        except Exception as e:
            logger.error(f"更新任务状态失败 {task_id}: {e}")
    
    async def _monitor_status(self):
        """监控工作器状态"""
        while self.running:
            try:
                # 收集队列状态
                queue_stats = {}
                queues = ['image_processing', 'workflow_execution', 'batch_processing', 'system_tasks']
                
                for queue_name in queues:
                    size = await get_queue_size(queue_name)
                    queue_stats[queue_name] = size
                
                # 更新工作器状态
                worker_status = {
                    'worker_id': self.worker_id,
                    'status': 'running' if self.running else 'stopped',
                    'queue_stats': queue_stats,
                    'last_update': datetime.utcnow().isoformat()
                }
                
                await redis_client.set_json(f"worker_status:{self.worker_id}", worker_status, ex=60)
                
                # 广播系统状态更新
                await broadcast_system_update({
                    'worker_status': worker_status,
                    'queue_stats': queue_stats
                })
                
                # 每30秒更新一次
                await asyncio.sleep(30)
                
            except Exception as e:
                logger.error(f"监控状态出错: {e}")
                await asyncio.sleep(30)

# 全局工作器实例
worker = TaskWorker()

async def start_worker():
    """启动工作器"""
    try:
        # 连接Redis
        if not redis_client.connected:
            await redis_client.connect()
        
        # 启动工作器
        await worker.start()
        
    except KeyboardInterrupt:
        logger.info("收到中断信号，正在停止工作器...")
        await stop_worker()
    except Exception as e:
        logger.error(f"工作器启动失败: {e}")
        raise

async def stop_worker():
    """停止工作器"""
    try:
        await worker.stop()
        await redis_client.disconnect()
        logger.info("工作器已停止")
    except Exception as e:
        logger.error(f"停止工作器失败: {e}")

def signal_handler(signum, frame):
    """信号处理器"""
    logger.info(f"收到信号 {signum}，正在停止工作器...")
    asyncio.create_task(stop_worker())
    sys.exit(0)

# 注册信号处理器
signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

if __name__ == "__main__":
    # 直接运行工作器
    asyncio.run(start_worker())