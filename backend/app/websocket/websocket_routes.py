"""WebSocket路由处理"""

import json
import logging
from typing import Optional
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, HTTPException
from fastapi.security import HTTPBearer
import uuid
from datetime import datetime

from .connection_manager import manager
from ..core.redis import redis_client
from ..core.celery_app import celery_app
from ..models import User
from ..core.security import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter()
security = HTTPBearer()

class WebSocketAuth:
    """WebSocket认证处理"""
    
    @staticmethod
    async def authenticate_websocket(websocket: WebSocket, token: Optional[str] = None) -> Optional[User]:
        """WebSocket连接认证"""
        if not token:
            return None
            
        try:
            # 这里需要实现token验证逻辑
            # 暂时返回None，后续需要集成实际的认证系统
            return None
        except Exception as e:
            logger.error(f"WebSocket认证失败: {e}")
            return None

@router.websocket("/ws/{client_id}")
async def websocket_endpoint(websocket: WebSocket, client_id: str, token: Optional[str] = None):
    """WebSocket连接端点"""
    connection_id = f"{client_id}_{uuid.uuid4().hex[:8]}"
    user = None
    user_id = None
    
    try:
        # 认证用户（可选）
        if token:
            user = await WebSocketAuth.authenticate_websocket(websocket, token)
            if user:
                user_id = str(user.id)
        
        # 建立连接
        await manager.connect(websocket, connection_id, user_id)
        
        # 发送欢迎消息
        welcome_message = {
            'type': 'welcome',
            'connection_id': connection_id,
            'user_id': user_id,
            'timestamp': datetime.utcnow().isoformat(),
            'message': '连接已建立，欢迎使用AI搜图系统！'
        }
        await manager.send_personal_message(welcome_message, connection_id)
        
        # 监听消息
        while True:
            try:
                # 接收消息
                data = await websocket.receive_text()
                message = json.loads(data)
                
                # 处理消息
                await handle_websocket_message(connection_id, user_id, message)
                
            except WebSocketDisconnect:
                logger.info(f"WebSocket连接断开: {connection_id}")
                break
            except json.JSONDecodeError:
                error_message = {
                    'type': 'error',
                    'message': '消息格式错误，请发送有效的JSON数据',
                    'timestamp': datetime.utcnow().isoformat()
                }
                await manager.send_personal_message(error_message, connection_id)
            except Exception as e:
                logger.error(f"处理WebSocket消息时出错: {e}")
                error_message = {
                    'type': 'error',
                    'message': f'处理消息时出错: {str(e)}',
                    'timestamp': datetime.utcnow().isoformat()
                }
                await manager.send_personal_message(error_message, connection_id)
                
    except Exception as e:
        logger.error(f"WebSocket连接出错: {e}")
    finally:
        # 断开连接
        manager.disconnect(connection_id)

async def handle_websocket_message(connection_id: str, user_id: Optional[str], message: dict):
    """处理WebSocket消息"""
    message_type = message.get('type')
    
    try:
        if message_type == 'ping':
            # 处理心跳
            await handle_ping(connection_id, message)
            
        elif message_type == 'search_request':
            # 处理搜索请求
            await handle_search_request(connection_id, user_id, message)
            
        elif message_type == 'task_status_request':
            # 处理任务状态查询
            await handle_task_status_request(connection_id, message)
            
        elif message_type == 'subscribe':
            # 处理频道订阅
            await handle_subscribe(connection_id, message)
            
        elif message_type == 'unsubscribe':
            # 处理取消订阅
            await handle_unsubscribe(connection_id, message)
            
        elif message_type == 'chat':
            # 处理聊天消息
            await handle_chat_message(connection_id, user_id, message)
            
        else:
            # 未知消息类型
            error_message = {
                'type': 'error',
                'message': f'未知的消息类型: {message_type}',
                'timestamp': datetime.utcnow().isoformat()
            }
            await manager.send_personal_message(error_message, connection_id)
            
    except Exception as e:
        logger.error(f"处理消息类型 {message_type} 时出错: {e}")
        error_message = {
            'type': 'error',
            'message': f'处理消息时出错: {str(e)}',
            'timestamp': datetime.utcnow().isoformat()
        }
        await manager.send_personal_message(error_message, connection_id)

async def handle_ping(connection_id: str, message: dict):
    """处理心跳消息"""
    pong_message = {
        'type': 'pong',
        'timestamp': datetime.utcnow().isoformat(),
        'original_timestamp': message.get('timestamp')
    }
    await manager.send_personal_message(pong_message, connection_id)

async def handle_search_request(connection_id: str, user_id: Optional[str], message: dict):
    """处理搜索请求"""
    try:
        search_data = message.get('data', {})
        search_type = search_data.get('type', 'image')  # image, text, advanced
        query = search_data.get('query')
        
        if not query:
            error_message = {
                'type': 'error',
                'message': '搜索查询不能为空',
                'timestamp': datetime.utcnow().isoformat()
            }
            await manager.send_personal_message(error_message, connection_id)
            return
        
        # 生成任务ID
        task_id = f"search_{uuid.uuid4().hex[:12]}"
        
        # 根据搜索类型选择不同的Celery任务
        if search_type == 'image':
            # 图像搜索任务
            task = celery_app.send_task(
                'search_worker.image_search',
                args=[query, user_id],
                task_id=task_id,
                queue='image_search'
            )
        elif search_type == 'text':
            # 文本搜索任务
            task = celery_app.send_task(
                'search_worker.text_search',
                args=[query, user_id],
                task_id=task_id,
                queue='text_search'
            )
        elif search_type == 'advanced':
            # 高级搜索任务
            filters = search_data.get('filters', {})
            task = celery_app.send_task(
                'search_worker.advanced_search',
                args=[query, filters, user_id],
                task_id=task_id,
                queue='advanced_search'
            )
        else:
            error_message = {
                'type': 'error',
                'message': f'不支持的搜索类型: {search_type}',
                'timestamp': datetime.utcnow().isoformat()
            }
            await manager.send_personal_message(error_message, connection_id)
            return
        
        # 在Redis中存储任务与连接的映射
        await redis_client.set_json(
            f"task_connection:{task_id}",
            {
                'connection_id': connection_id,
                'user_id': user_id,
                'search_type': search_type,
                'query': query,
                'created_at': datetime.utcnow().isoformat()
            },
            expire=3600  # 1小时过期
        )
        
        # 发送任务已提交的响应
        response_message = {
            'type': 'search_submitted',
            'task_id': task_id,
            'search_type': search_type,
            'query': query,
            'timestamp': datetime.utcnow().isoformat(),
            'message': '搜索任务已提交，正在处理中...'
        }
        await manager.send_personal_message(response_message, connection_id)
        
    except Exception as e:
        logger.error(f"处理搜索请求时出错: {e}")
        error_message = {
            'type': 'error',
            'message': f'提交搜索任务时出错: {str(e)}',
            'timestamp': datetime.utcnow().isoformat()
        }
        await manager.send_personal_message(error_message, connection_id)

async def handle_task_status_request(connection_id: str, message: dict):
    """处理任务状态查询"""
    try:
        task_id = message.get('task_id')
        if not task_id:
            error_message = {
                'type': 'error',
                'message': '任务ID不能为空',
                'timestamp': datetime.utcnow().isoformat()
            }
            await manager.send_personal_message(error_message, connection_id)
            return
        
        # 查询任务状态
        task_result = celery_app.AsyncResult(task_id)
        
        status_message = {
            'type': 'task_status',
            'task_id': task_id,
            'status': task_result.status,
            'timestamp': datetime.utcnow().isoformat()
        }
        
        # 如果任务完成，包含结果
        if task_result.ready():
            if task_result.successful():
                status_message['result'] = task_result.result
            else:
                status_message['error'] = str(task_result.info)
        
        await manager.send_personal_message(status_message, connection_id)
        
    except Exception as e:
        logger.error(f"查询任务状态时出错: {e}")
        error_message = {
            'type': 'error',
            'message': f'查询任务状态时出错: {str(e)}',
            'timestamp': datetime.utcnow().isoformat()
        }
        await manager.send_personal_message(error_message, connection_id)

async def handle_subscribe(connection_id: str, message: dict):
    """处理频道订阅"""
    try:
        channel = message.get('channel')
        if not channel:
            error_message = {
                'type': 'error',
                'message': '频道名称不能为空',
                'timestamp': datetime.utcnow().isoformat()
            }
            await manager.send_personal_message(error_message, connection_id)
            return
        
        # 在Redis中存储订阅关系
        await redis_client.sadd(f"channel_subscribers:{channel}", connection_id)
        await redis_client.sadd(f"connection_channels:{connection_id}", channel)
        
        # 发送订阅成功消息
        success_message = {
            'type': 'subscribed',
            'channel': channel,
            'timestamp': datetime.utcnow().isoformat(),
            'message': f'已成功订阅频道: {channel}'
        }
        await manager.send_personal_message(success_message, connection_id)
        
    except Exception as e:
        logger.error(f"处理频道订阅时出错: {e}")
        error_message = {
            'type': 'error',
            'message': f'订阅频道时出错: {str(e)}',
            'timestamp': datetime.utcnow().isoformat()
        }
        await manager.send_personal_message(error_message, connection_id)

async def handle_unsubscribe(connection_id: str, message: dict):
    """处理取消订阅"""
    try:
        channel = message.get('channel')
        if not channel:
            error_message = {
                'type': 'error',
                'message': '频道名称不能为空',
                'timestamp': datetime.utcnow().isoformat()
            }
            await manager.send_personal_message(error_message, connection_id)
            return
        
        # 从Redis中移除订阅关系
        await redis_client.srem(f"channel_subscribers:{channel}", connection_id)
        await redis_client.srem(f"connection_channels:{connection_id}", channel)
        
        # 发送取消订阅成功消息
        success_message = {
            'type': 'unsubscribed',
            'channel': channel,
            'timestamp': datetime.utcnow().isoformat(),
            'message': f'已取消订阅频道: {channel}'
        }
        await manager.send_personal_message(success_message, connection_id)
        
    except Exception as e:
        logger.error(f"处理取消订阅时出错: {e}")
        error_message = {
            'type': 'error',
            'message': f'取消订阅时出错: {str(e)}',
            'timestamp': datetime.utcnow().isoformat()
        }
        await manager.send_personal_message(error_message, connection_id)

async def handle_chat_message(connection_id: str, user_id: Optional[str], message: dict):
    """处理聊天消息"""
    try:
        chat_data = message.get('data', {})
        content = chat_data.get('content')
        target_type = chat_data.get('target_type', 'broadcast')  # broadcast, user, channel
        target = chat_data.get('target')
        
        if not content:
            error_message = {
                'type': 'error',
                'message': '消息内容不能为空',
                'timestamp': datetime.utcnow().isoformat()
            }
            await manager.send_personal_message(error_message, connection_id)
            return
        
        # 构建聊天消息
        chat_message = {
            'type': 'chat_message',
            'from_connection': connection_id,
            'from_user': user_id,
            'content': content,
            'timestamp': datetime.utcnow().isoformat()
        }
        
        # 根据目标类型发送消息
        if target_type == 'broadcast':
            # 广播消息
            await manager.broadcast(chat_message, exclude_connections=[connection_id])
        elif target_type == 'user' and target:
            # 发送给特定用户
            await manager.send_user_message(chat_message, target)
        elif target_type == 'channel' and target:
            # 发送给频道订阅者
            await send_to_channel(target, chat_message, exclude_connections=[connection_id])
        
        # 发送发送成功确认
        confirm_message = {
            'type': 'message_sent',
            'target_type': target_type,
            'target': target,
            'timestamp': datetime.utcnow().isoformat()
        }
        await manager.send_personal_message(confirm_message, connection_id)
        
    except Exception as e:
        logger.error(f"处理聊天消息时出错: {e}")
        error_message = {
            'type': 'error',
            'message': f'发送消息时出错: {str(e)}',
            'timestamp': datetime.utcnow().isoformat()
        }
        await manager.send_personal_message(error_message, connection_id)

async def send_to_channel(channel: str, message: dict, exclude_connections: list = None):
    """发送消息到频道订阅者"""
    try:
        exclude_connections = exclude_connections or []
        
        # 获取频道订阅者
        subscribers = await redis_client.smembers(f"channel_subscribers:{channel}")
        
        # 发送消息给所有订阅者
        for connection_id in subscribers:
            if connection_id not in exclude_connections:
                await manager.send_personal_message(message, connection_id)
                
    except Exception as e:
        logger.error(f"发送频道消息时出错: {e}")

# 任务结果通知函数
async def notify_task_result(task_id: str, result: dict, status: str = 'completed'):
    """通知任务结果"""
    try:
        # 获取任务对应的连接信息
        task_info = await redis_client.get_json(f"task_connection:{task_id}")
        if not task_info:
            logger.warning(f"未找到任务 {task_id} 的连接信息")
            return
        
        connection_id = task_info.get('connection_id')
        if not connection_id:
            return
        
        # 构建结果消息
        result_message = {
            'type': 'task_result',
            'task_id': task_id,
            'status': status,
            'result': result,
            'search_type': task_info.get('search_type'),
            'query': task_info.get('query'),
            'timestamp': datetime.utcnow().isoformat()
        }
        
        # 发送结果
        await manager.send_personal_message(result_message, connection_id)
        
        # 清理Redis中的任务信息
        await redis_client.delete(f"task_connection:{task_id}")
        
    except Exception as e:
        logger.error(f"通知任务结果时出错: {e}")

# 系统通知函数
async def send_system_notification(message: str, level: str = 'info', target_type: str = 'all', target: str = None):
    """发送系统通知"""
    try:
        notification = {
            'type': 'system_notification',
            'level': level,  # info, warning, error
            'message': message,
            'timestamp': datetime.utcnow().isoformat()
        }
        
        if target_type == 'all':
            # 广播给所有连接
            await manager.broadcast(notification)
        elif target_type == 'user' and target:
            # 发送给特定用户
            await manager.send_user_message(notification, target)
        elif target_type == 'channel' and target:
            # 发送给频道订阅者
            await send_to_channel(target, notification)
            
    except Exception as e:
        logger.error(f"发送系统通知时出错: {e}")

# 获取WebSocket统计信息的API端点
@router.get("/ws/stats")
async def get_websocket_stats():
    """获取WebSocket连接统计信息"""
    try:
        stats = manager.get_connection_stats()
        return {
            'success': True,
            'data': stats,
            'timestamp': datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"获取WebSocket统计信息时出错: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# 发送系统通知的API端点
@router.post("/ws/notify")
async def send_notification_api(
    message: str,
    level: str = 'info',
    target_type: str = 'all',
    target: Optional[str] = None
):
    """发送系统通知API"""
    try:
        await send_system_notification(message, level, target_type, target)
        return {
            'success': True,
            'message': '通知已发送',
            'timestamp': datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"发送通知API时出错: {e}")
        raise HTTPException(status_code=500, detail=str(e))