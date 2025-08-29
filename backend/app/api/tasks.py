"""
任务管理API路由
"""

import logging
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from pydantic import BaseModel

from ..core.auth import get_current_user
from ..core.redis_client import redis_client, enqueue_task, get_queue_size, clear_queue
from ..models import User
from ..tasks import start_worker, stop_worker
from ..websocket.handlers import broadcast_notification

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/tasks", tags=["tasks"])

# 请求模型
class TaskCreateRequest(BaseModel):
    task_type: str
    priority: int = 1
    data: Dict[str, Any]

class BatchTaskRequest(BaseModel):
    batch_type: str
    items: List[Dict[str, Any]]
    batch_config: Optional[Dict[str, Any]] = {}

class WorkerControlRequest(BaseModel):
    action: str  # start, stop, restart
    worker_count: Optional[int] = 1

# 响应模型
class TaskResponse(BaseModel):
    task_id: str
    task_type: str
    status: str
    priority: int
    created_at: str
    updated_at: Optional[str] = None
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None

class QueueStatsResponse(BaseModel):
    queue_name: str
    size: int
    processing: int
    completed: int
    failed: int

@router.post("/create", response_model=Dict[str, Any])
async def create_task(
    request: TaskCreateRequest,
    current_user: User = Depends(get_current_user)
):
    """创建新任务"""
    try:
        # 验证任务类型
        valid_task_types = [
            'image_upload', 'image_search', 'image_enhancement',
            'workflow_execution', 'batch_processing'
        ]
        
        if request.task_type not in valid_task_types:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"无效的任务类型: {request.task_type}"
            )
        
        # 准备任务数据
        task_data = {
            'type': request.task_type,
            'user_id': current_user.id,
            **request.data
        }
        
        # 选择队列
        queue_name = _get_queue_name(request.task_type)
        
        # 加入任务队列
        task_id = await enqueue_task(queue_name, task_data, request.priority)
        
        # 发送通知
        await broadcast_notification({
            'type': 'task_created',
            'task_id': task_id,
            'task_type': request.task_type,
            'message': f'任务 {task_id} 已创建并加入队列'
        }, current_user.id)
        
        return {
            'status': 'success',
            'data': {
                'task_id': task_id,
                'task_type': request.task_type,
                'queue_name': queue_name,
                'priority': request.priority,
                'message': '任务已创建'
            }
        }
        
    except Exception as e:
        logger.error(f"创建任务失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="创建任务失败"
        )

@router.post("/batch", response_model=Dict[str, Any])
async def create_batch_task(
    request: BatchTaskRequest,
    current_user: User = Depends(get_current_user)
):
    """创建批量任务"""
    try:
        # 准备批量任务数据
        batch_data = {
            'type': 'batch_processing',
            'batch_type': request.batch_type,
            'items': request.items,
            'batch_config': request.batch_config,
            'user_id': current_user.id
        }
        
        # 加入任务队列
        task_id = await enqueue_task('batch_processing', batch_data, 2)
        
        # 发送通知
        await broadcast_notification({
            'type': 'batch_task_created',
            'task_id': task_id,
            'batch_type': request.batch_type,
            'item_count': len(request.items),
            'message': f'批量任务 {task_id} 已创建'
        }, current_user.id)
        
        return {
            'status': 'success',
            'data': {
                'task_id': task_id,
                'batch_type': request.batch_type,
                'item_count': len(request.items),
                'message': '批量任务已创建'
            }
        }
        
    except Exception as e:
        logger.error(f"创建批量任务失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="创建批量任务失败"
        )

@router.get("/status/{task_id}", response_model=Dict[str, Any])
async def get_task_status(
    task_id: str,
    current_user: User = Depends(get_current_user)
):
    """获取任务状态"""
    try:
        # 从Redis获取任务状态
        task_key = f"task:{task_id}"
        task_data = await redis_client.hgetall(task_key)
        
        if not task_data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="任务不存在"
            )
        
        # 检查权限
        if task_data.get('user_id') != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权访问此任务"
            )
        
        return {
            'status': 'success',
            'data': {
                'task_id': task_id,
                'task_type': task_data.get('type'),
                'status': task_data.get('status'),
                'progress': task_data.get('progress'),
                'created_at': task_data.get('created_at'),
                'updated_at': task_data.get('updated_at'),
                'result': task_data.get('result'),
                'error': task_data.get('error')
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取任务状态失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取任务状态失败"
        )

@router.get("/list", response_model=Dict[str, Any])
async def list_user_tasks(
    status_filter: Optional[str] = None,
    task_type: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    current_user: User = Depends(get_current_user)
):
    """获取用户任务列表"""
    try:
        # 构建查询键
        user_tasks_key = f"user_tasks:{current_user.id}"
        
        # 获取任务ID列表
        task_ids = await redis_client.lrange(user_tasks_key, offset, offset + limit - 1)
        
        tasks = []
        for task_id in task_ids:
            task_key = f"task:{task_id}"
            task_data = await redis_client.hgetall(task_key)
            
            if not task_data:
                continue
            
            # 应用过滤器
            if status_filter and task_data.get('status') != status_filter:
                continue
            
            if task_type and task_data.get('type') != task_type:
                continue
            
            tasks.append({
                'task_id': task_id,
                'task_type': task_data.get('type'),
                'status': task_data.get('status'),
                'progress': task_data.get('progress'),
                'created_at': task_data.get('created_at'),
                'updated_at': task_data.get('updated_at'),
                'result': task_data.get('result'),
                'error': task_data.get('error')
            })
        
        return {
            'status': 'success',
            'data': {
                'tasks': tasks,
                'total': len(tasks),
                'limit': limit,
                'offset': offset
            }
        }
        
    except Exception as e:
        logger.error(f"获取任务列表失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取任务列表失败"
        )

@router.delete("/cancel/{task_id}", response_model=Dict[str, Any])
async def cancel_task(
    task_id: str,
    current_user: User = Depends(get_current_user)
):
    """取消任务"""
    try:
        # 获取任务信息
        task_key = f"task:{task_id}"
        task_data = await redis_client.hgetall(task_key)
        
        if not task_data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="任务不存在"
            )
        
        # 检查权限
        if task_data.get('user_id') != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权取消此任务"
            )
        
        # 检查任务状态
        current_status = task_data.get('status')
        if current_status in ['completed', 'failed', 'cancelled']:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"无法取消已{current_status}的任务"
            )
        
        # 更新任务状态
        await redis_client.hset(task_key, 'status', 'cancelled')
        await redis_client.hset(task_key, 'updated_at', str(int(time.time())))
        
        # 发送通知
        await broadcast_notification({
            'type': 'task_cancelled',
            'task_id': task_id,
            'message': f'任务 {task_id} 已取消'
        }, current_user.id)
        
        return {
            'status': 'success',
            'message': '任务已取消'
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"取消任务失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="取消任务失败"
        )

@router.get("/queues/stats", response_model=Dict[str, Any])
async def get_queue_stats(current_user: User = Depends(get_current_user)):
    """获取队列统计信息"""
    try:
        queues = ['image_processing', 'workflow_execution', 'batch_processing']
        stats = {}
        
        for queue_name in queues:
            size = await get_queue_size(queue_name)
            
            # 获取处理中的任务数量
            processing_key = f"queue:{queue_name}:processing"
            processing = await redis_client.scard(processing_key)
            
            # 获取完成和失败的任务数量（从统计中获取）
            completed_key = f"queue:{queue_name}:stats:completed"
            failed_key = f"queue:{queue_name}:stats:failed"
            
            completed = await redis_client.get(completed_key) or 0
            failed = await redis_client.get(failed_key) or 0
            
            stats[queue_name] = {
                'size': size,
                'processing': processing,
                'completed': int(completed),
                'failed': int(failed)
            }
        
        return {
            'status': 'success',
            'data': stats
        }
        
    except Exception as e:
        logger.error(f"获取队列统计失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取队列统计失败"
        )

@router.post("/queues/clear/{queue_name}", response_model=Dict[str, Any])
async def clear_task_queue(
    queue_name: str,
    current_user: User = Depends(get_current_user)
):
    """清空任务队列"""
    try:
        # 检查权限（只有管理员可以清空队列）
        if not getattr(current_user, 'is_admin', False):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="需要管理员权限"
            )
        
        # 清空队列
        cleared_count = await clear_queue(queue_name)
        
        return {
            'status': 'success',
            'data': {
                'queue_name': queue_name,
                'cleared_count': cleared_count,
                'message': f'队列 {queue_name} 已清空'
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"清空队列失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="清空队列失败"
        )

@router.post("/workers/control", response_model=Dict[str, Any])
async def control_workers(
    request: WorkerControlRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user)
):
    """控制工作器"""
    try:
        # 检查权限（只有管理员可以控制工作器）
        if not getattr(current_user, 'is_admin', False):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="需要管理员权限"
            )
        
        if request.action == 'start':
            # 启动工作器
            for i in range(request.worker_count):
                background_tasks.add_task(start_worker, f"worker_{i}")
            
            message = f"已启动 {request.worker_count} 个工作器"
            
        elif request.action == 'stop':
            # 停止工作器
            background_tasks.add_task(stop_worker)
            message = "工作器停止命令已发送"
            
        elif request.action == 'restart':
            # 重启工作器
            background_tasks.add_task(stop_worker)
            await asyncio.sleep(2)  # 等待停止
            for i in range(request.worker_count):
                background_tasks.add_task(start_worker, f"worker_{i}")
            
            message = f"工作器重启命令已发送，将启动 {request.worker_count} 个工作器"
            
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="无效的操作"
            )
        
        return {
            'status': 'success',
            'message': message
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"控制工作器失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="控制工作器失败"
        )

@router.get("/workers/status", response_model=Dict[str, Any])
async def get_worker_status(current_user: User = Depends(get_current_user)):
    """获取工作器状态"""
    try:
        # 从Redis获取工作器状态
        workers_key = "workers:status"
        workers_data = await redis_client.hgetall(workers_key)
        
        workers = []
        for worker_id, status_data in workers_data.items():
            try:
                status_info = json.loads(status_data)
                workers.append({
                    'worker_id': worker_id,
                    'status': status_info.get('status'),
                    'current_task': status_info.get('current_task'),
                    'processed_tasks': status_info.get('processed_tasks', 0),
                    'last_heartbeat': status_info.get('last_heartbeat'),
                    'started_at': status_info.get('started_at')
                })
            except json.JSONDecodeError:
                continue
        
        return {
            'status': 'success',
            'data': {
                'workers': workers,
                'total_workers': len(workers),
                'active_workers': len([w for w in workers if w['status'] == 'running'])
            }
        }
        
    except Exception as e:
        logger.error(f"获取工作器状态失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取工作器状态失败"
        )

def _get_queue_name(task_type: str) -> str:
    """根据任务类型获取队列名称"""
    queue_mapping = {
        'image_upload': 'image_processing',
        'image_search': 'image_processing',
        'image_enhancement': 'image_processing',
        'workflow_execution': 'workflow_execution',
        'batch_processing': 'batch_processing'
    }
    
    return queue_mapping.get(task_type, 'default')

import asyncio
import time
import json