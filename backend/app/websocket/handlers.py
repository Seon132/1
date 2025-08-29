"""
WebSocket消息处理器 - 增强版
"""

import json
import logging
from typing import Dict, Any, Callable, Optional
from datetime import datetime
from fastapi import WebSocket
from uuid import uuid4

from .connection_manager import manager
from ..core.redis import redis_client
from ..core.auth import get_current_user_websocket
from ..core.database import get_db
from ..services.workflow_service import WorkflowService
from ..services.image_service import ImageService
from ..models import User as UserModel

logger = logging.getLogger(__name__)

class WebSocketHandler:
    """增强版WebSocket处理器"""
    
    @staticmethod
    async def handle_websocket(
        websocket: WebSocket,
        token: Optional[str] = None
    ):
        """
        处理WebSocket连接
        
        Args:
            websocket: WebSocket实例
            token: 认证令牌
        """
        connection_id = str(uuid4())
        user = None
        
        try:
            # 验证用户身份
            if token:
                try:
                    user = await get_current_user_websocket(token)
                except Exception as e:
                    logger.warning(f"WebSocket认证失败: {e}")
                    await websocket.close(code=4001, reason="Authentication failed")
                    return
            
            # 建立连接
            user_id = user.id if user else None
            user_role = user.role if user else "anonymous"
            
            success = await manager.connect(
                websocket=websocket,
                connection_id=connection_id,
                user_id=user_id,
                user_role=user_role
            )
            
            if not success:
                await websocket.close(code=4000, reason="Connection failed")
                return
            
            # 消息处理循环
            while True:
                try:
                    # 接收消息
                    data = await websocket.receive_text()
                    message = json.loads(data)
                    
                    # 处理消息
                    await WebSocketHandler._handle_message(
                        connection_id, message, user
                    )
                    
                except WebSocketDisconnect:
                    logger.info(f"WebSocket连接断开: {connection_id}")
                    break
                    
                except json.JSONDecodeError:
                    # 发送错误消息
                    await manager.send_to_connection(connection_id, {
                        "type": MessageType.ERROR,
                        "error": "Invalid JSON format",
                        "timestamp": datetime.utcnow().isoformat()
                    })
                    
                except Exception as e:
                    logger.error(f"处理WebSocket消息失败: {e}")
                    await manager.send_to_connection(connection_id, {
                        "type": MessageType.ERROR,
                        "error": str(e),
                        "timestamp": datetime.utcnow().isoformat()
                    })
        
        except Exception as e:
            logger.error(f"WebSocket处理失败: {e}")
        
        finally:
            # 断开连接
            await manager.disconnect(connection_id)

class MessageHandler:
    """WebSocket消息处理器"""
    
    def __init__(self):
        self.handlers: Dict[str, Callable] = {
            'ping': self.handle_ping,
            'pong': self.handle_pong,
            'subscribe_workflow': self.handle_subscribe_workflow,
            'unsubscribe_workflow': self.handle_unsubscribe_workflow,
            'subscribe_system': self.handle_subscribe_system,
            'unsubscribe_system': self.handle_unsubscribe_system,
            'get_workflow_status': self.handle_get_workflow_status,
            'get_system_status': self.handle_get_system_status,
            'heartbeat': self.handle_heartbeat,
            'subscribe': self.handle_subscribe,
            'unsubscribe': self.handle_unsubscribe,
            'get_stats': self.handle_get_stats,
            'send_message': self.handle_send_message,
        }
        
        # 服务将在处理消息时动态创建，因为需要数据库会话
        self.workflow_service = None
        self.image_service = None
    
    async def handle_message(self, websocket: WebSocket, connection_id: str, message: str):
        """处理WebSocket消息"""
        try:
            data = json.loads(message)
            message_type = data.get('type')
            
            if message_type not in self.handlers:
                await self.send_error(connection_id, f"未知消息类型: {message_type}")
                return
            
            # 调用对应的处理器
            handler = self.handlers[message_type]
            await handler(connection_id, data)
            
        except json.JSONDecodeError:
            await self.send_error(connection_id, "无效的JSON格式")
        except Exception as e:
            logger.error(f"处理消息出错 {connection_id}: {e}")
            await self.send_error(connection_id, f"处理消息出错: {str(e)}")
    
    async def send_error(self, connection_id: str, error_message: str):
        """发送错误消息"""
        await manager.send_personal_message({
            'type': 'error',
            'message': error_message,
            'timestamp': datetime.utcnow().isoformat()
        }, connection_id)
    
    async def send_success(self, connection_id: str, message: str, data: dict = None):
        """发送成功消息"""
        response = {
            'type': 'success',
            'message': message,
            'timestamp': datetime.utcnow().isoformat()
        }
        if data:
            response['data'] = data
        
        await manager.send_personal_message(response, connection_id)
    
    async def handle_ping(self, connection_id: str, data: dict):
        """处理ping消息"""
        await manager.send_personal_message({
            'type': 'pong',
            'timestamp': datetime.utcnow().isoformat()
        }, connection_id)
    
    async def handle_pong(self, connection_id: str, data: dict):
        """处理pong消息"""
        # 更新连接的最后活跃时间
        if connection_id in manager.connection_metadata:
            manager.connection_metadata[connection_id]['last_ping'] = datetime.utcnow()
    
    async def handle_subscribe_workflow(self, connection_id: str, data: dict):
        """订阅工作流更新"""
        workflow_id = data.get('workflow_id')
        if not workflow_id:
            await self.send_error(connection_id, "缺少workflow_id参数")
            return
        
        # 将连接添加到工作流订阅列表
        subscription_key = f"workflow_subscribers:{workflow_id}"
        await redis_client.sadd(subscription_key, connection_id)
        
        # 发送当前工作流状态
        try:
            # 创建数据库会话和服务实例
            async for db in get_db():
                workflow_service = WorkflowService(db)
                workflow = await workflow_service.get_workflow(workflow_id)
                break
            if workflow:
                await manager.send_personal_message({
                    'type': 'workflow_status',
                    'workflow_id': workflow_id,
                    'status': workflow.status,
                    'progress': workflow.progress,
                    'result': workflow.result,
                    'error_message': workflow.error_message,
                    'timestamp': datetime.utcnow().isoformat()
                }, connection_id)
            
            await self.send_success(connection_id, f"已订阅工作流 {workflow_id}")
            
        except Exception as e:
            logger.error(f"获取工作流状态失败: {e}")
            await self.send_error(connection_id, f"获取工作流状态失败: {str(e)}")
    
    async def handle_unsubscribe_workflow(self, connection_id: str, data: dict):
        """取消订阅工作流更新"""
        workflow_id = data.get('workflow_id')
        if not workflow_id:
            await self.send_error(connection_id, "缺少workflow_id参数")
            return
        
        # 从工作流订阅列表中移除连接
        subscription_key = f"workflow_subscribers:{workflow_id}"
        await redis_client.srem(subscription_key, connection_id)
        
        await self.send_success(connection_id, f"已取消订阅工作流 {workflow_id}")
    
    async def handle_subscribe_system(self, connection_id: str, data: dict):
        """订阅系统状态更新"""
        # 将连接添加到系统订阅列表
        subscription_key = "system_subscribers"
        await redis_client.sadd(subscription_key, connection_id)
        
        # 发送当前系统状态
        try:
            system_status = await self.get_system_status()
            await manager.send_personal_message({
                'type': 'system_status',
                'data': system_status,
                'timestamp': datetime.utcnow().isoformat()
            }, connection_id)
            
            await self.send_success(connection_id, "已订阅系统状态")
            
        except Exception as e:
            logger.error(f"获取系统状态失败: {e}")
            await self.send_error(connection_id, f"获取系统状态失败: {str(e)}")
    
    async def handle_unsubscribe_system(self, connection_id: str, data: dict):
        """取消订阅系统状态更新"""
        subscription_key = "system_subscribers"
        await redis_client.srem(subscription_key, connection_id)
        
        await self.send_success(connection_id, "已取消订阅系统状态")
    
    async def handle_get_workflow_status(self, connection_id: str, data: dict):
        """获取工作流状态"""
        workflow_id = data.get('workflow_id')
        if not workflow_id:
            await self.send_error(connection_id, "缺少workflow_id参数")
            return
        
        try:
            # 创建数据库会话和服务实例
            async for db in get_db():
                workflow_service = WorkflowService(db)
                workflow = await workflow_service.get_workflow(workflow_id)
                break
            if workflow:
                await manager.send_personal_message({
                    'type': 'workflow_status',
                    'workflow_id': workflow_id,
                    'status': workflow.status,
                    'progress': workflow.progress,
                    'result': workflow.result,
                    'error_message': workflow.error_message,
                    'timestamp': datetime.utcnow().isoformat()
                }, connection_id)
            else:
                await self.send_error(connection_id, f"工作流 {workflow_id} 不存在")
                
        except Exception as e:
            logger.error(f"获取工作流状态失败: {e}")
            await self.send_error(connection_id, f"获取工作流状态失败: {str(e)}")
    
    async def handle_get_system_status(self, connection_id: str, data: dict):
        """获取系统状态"""
        try:
            system_status = await self.get_system_status()
            await manager.send_personal_message({
                'type': 'system_status',
                'data': system_status,
                'timestamp': datetime.utcnow().isoformat()
            }, connection_id)
            
        except Exception as e:
            logger.error(f"获取系统状态失败: {e}")
            await self.send_error(connection_id, f"获取系统状态失败: {str(e)}")
    
    async def handle_subscribe(self, connection_id: str, data: dict):
        """处理订阅请求"""
        channels = data.get("channels", [])
        
        # 获取连接信息
        connection_info = manager.connections.get(connection_id)
        if not connection_info:
            await self.send_error(connection_id, "连接不存在")
            return
        
        user_role = connection_info.get("user_role", "anonymous")
        
        # 验证订阅权限
        allowed_channels = self._get_allowed_channels(user_role)
        
        subscribed_channels = []
        for channel in channels:
            if channel in allowed_channels:
                subscribed_channels.append(channel)
                logger.info(f"连接 {connection_id} 订阅频道: {channel}")
        
        await manager.send_to_connection(connection_id, {
            "type": "subscription_confirmed",
            "subscribed_channels": subscribed_channels,
            "timestamp": datetime.utcnow().isoformat()
        })
    
    async def handle_unsubscribe(self, connection_id: str, data: dict):
        """处理取消订阅请求"""
        channels = data.get("channels", [])
        
        unsubscribed_channels = []
        for channel in channels:
            unsubscribed_channels.append(channel)
            logger.info(f"连接 {connection_id} 取消订阅频道: {channel}")
        
        await manager.send_to_connection(connection_id, {
            "type": "unsubscription_confirmed",
            "unsubscribed_channels": unsubscribed_channels,
            "timestamp": datetime.utcnow().isoformat()
        })
    
    async def handle_get_stats(self, connection_id: str, data: dict):
        """处理获取统计信息请求"""
        # 获取连接信息
        connection_info = manager.connections.get(connection_id)
        if not connection_info:
            await self.send_error(connection_id, "连接不存在")
            return
        
        user_role = connection_info.get("user_role", "anonymous")
        
        # 只有管理员可以获取统计信息
        if user_role != "admin":
            await self.send_error(connection_id, "权限不足")
            return
        
        stats = await manager.get_connection_stats()
        
        await manager.send_to_connection(connection_id, {
            "type": "stats",
            "data": stats,
            "timestamp": datetime.utcnow().isoformat()
        })
    
    async def handle_send_message(self, connection_id: str, data: dict):
        """处理发送消息请求"""
        # 获取连接信息
        connection_info = manager.connections.get(connection_id)
        if not connection_info:
            await self.send_error(connection_id, "连接不存在")
            return
        
        user_id = connection_info.get("user_id")
        user_role = connection_info.get("user_role", "anonymous")
        
        if not user_id:
            await self.send_error(connection_id, "需要认证")
            return
        
        target_type = data.get("target_type")  # user, role, broadcast
        target_id = data.get("target_id")
        content = data.get("content")
        
        if not content:
            await self.send_error(connection_id, "消息内容不能为空")
            return
        
        # 构造消息
        user_message = {
            "type": MessageType.NOTIFICATION,
            "title": f"来自用户的消息",
            "content": content,
            "sender_id": user_id,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        success_count = 0
        
        try:
            if target_type == "user" and target_id:
                # 发送给指定用户
                success_count = await manager.send_to_user(int(target_id), user_message)
                
            elif target_type == "role" and target_id:
                # 发送给指定角色
                if user_role == "admin":  # 只有管理员可以按角色发送
                    success_count = await manager.send_to_role(target_id, user_message)
                else:
                    await self.send_error(connection_id, "权限不足，无法按角色发送消息")
                    return
                    
            elif target_type == "broadcast":
                # 广播消息
                if user_role == "admin":  # 只有管理员可以广播
                    success_count = await manager.broadcast(
                        user_message,
                        exclude_connections={connection_id}
                    )
                else:
                    await self.send_error(connection_id, "权限不足，无法广播消息")
                    return
            
            # 发送确认消息
            await manager.send_to_connection(connection_id, {
                "type": "message_sent",
                "success_count": success_count,
                "timestamp": datetime.utcnow().isoformat()
            })
            
        except Exception as e:
            logger.error(f"发送消息失败: {e}")
            await self.send_error(connection_id, f"发送消息失败: {str(e)}")
    
    async def handle_heartbeat(self, connection_id: str, data: dict):
        """处理心跳消息"""
        # 更新连接的最后活跃时间
        if connection_id in manager.connection_metadata:
            manager.connection_metadata[connection_id]['last_ping'] = datetime.utcnow()
        
        await manager.send_personal_message({
            'type': 'heartbeat_ack',
            'timestamp': datetime.utcnow().isoformat()
        }, connection_id)
    
    def _get_allowed_channels(self, user_role: str) -> list:
        """
        获取用户允许订阅的频道
        
        Args:
            user_role: 用户角色
            
        Returns:
            允许的频道列表
        """
        base_channels = [
            "notifications",    # 通知频道
            "task_updates"      # 任务更新频道
        ]
        
        if user_role == "admin":
            base_channels.extend([
                "system_alerts",    # 系统警报
                "all_users",       # 所有用户
                "admin_only"       # 管理员专用
            ])
        
        return base_channels
    
    async def get_system_status(self) -> dict:
        """获取系统状态"""
        # 获取连接统计
        connection_stats = manager.get_connection_stats()
        
        # 获取Redis状态
        redis_info = await redis_client.info()
        
        # 获取工作流统计和图像统计
        async for db in get_db():
            workflow_service = WorkflowService(db)
            image_service = ImageService(db)
            workflow_stats = await workflow_service.get_workflow_stats()
            image_stats = await image_service.get_image_stats()
            break
        
        return {
            'connections': connection_stats,
            'redis': {
                'connected': redis_info.get('connected_clients', 0),
                'memory_usage': redis_info.get('used_memory_human', '0B'),
                'uptime': redis_info.get('uptime_in_seconds', 0)
            },
            'workflows': workflow_stats,
            'images': image_stats,
            'timestamp': datetime.utcnow().isoformat()
        }

# 全局消息处理器实例
message_handler = MessageHandler()

# 广播函数
async def broadcast_workflow_update(workflow_id: str, status: str, progress: int = None, 
                                  result: dict = None, error_message: str = None):
    """广播工作流更新"""
    subscription_key = f"workflow_subscribers:{workflow_id}"
    subscribers = await redis_client.smembers(subscription_key)
    
    message = {
        'type': 'workflow_update',
        'workflow_id': workflow_id,
        'status': status,
        'progress': progress,
        'result': result,
        'error_message': error_message,
        'timestamp': datetime.utcnow().isoformat()
    }
    
    for connection_id in subscribers:
        await manager.send_personal_message(message, connection_id.decode())

async def broadcast_system_update(data: dict):
    """广播系统状态更新"""
    subscription_key = "system_subscribers"
    subscribers = await redis_client.smembers(subscription_key)
    
    message = {
        'type': 'system_update',
        'data': data,
        'timestamp': datetime.utcnow().isoformat()
    }
    
    for connection_id in subscribers:
        await manager.send_personal_message(message, connection_id.decode())

async def broadcast_notification(notification_type: str, message: str, data: dict = None):
    """广播通知消息"""
    notification = {
        'type': 'notification',
        'notification_type': notification_type,
        'message': message,
        'data': data or {},
        'timestamp': datetime.utcnow().isoformat()
    }
    
    # 广播给所有连接的客户端
    await manager.broadcast(notification)

# 便捷函数
async def send_task_update(
    user_id: int,
    task_id: str,
    status: str,
    progress: int = 0,
    message: str = "",
    result: Optional[Dict[str, Any]] = None
):
    """
    发送任务更新通知
    
    Args:
        user_id: 用户ID
        task_id: 任务ID
        status: 任务状态
        progress: 进度百分比
        message: 状态消息
        result: 任务结果
    """
    await manager.send_task_update(user_id, task_id, status, progress, message, result)


async def send_notification(
    user_id: int,
    title: str,
    content: str,
    notification_type: str = "info",
    data: Optional[Dict[str, Any]] = None
):
    """
    发送通知
    
    Args:
        user_id: 用户ID
        title: 通知标题
        content: 通知内容
        notification_type: 通知类型
        data: 附加数据
    """
    await manager.send_notification(user_id, title, content, notification_type, data)


async def send_system_alert(
    message: str,
    level: str = "info",
    data: Optional[Dict[str, Any]] = None
):
    """
    发送系统警报给管理员
    
    Args:
        message: 警报消息
        level: 警报级别
        data: 附加数据
    """
    alert_message = {
        "type": MessageType.SYSTEM_ALERT,
        "message": message,
        "level": level,
        "data": data,
        "timestamp": datetime.utcnow().isoformat()
    }
    
    await manager.send_to_role("admin", alert_message)


async def broadcast_maintenance_notice(
    title: str,
    content: str,
    scheduled_time: Optional[str] = None
):
    """
    广播维护通知
    
    Args:
        title: 通知标题
        content: 通知内容
        scheduled_time: 计划时间
    """
    notice = {
        "type": MessageType.NOTIFICATION,
        "title": title,
        "content": content,
        "notification_type": "maintenance",
        "scheduled_time": scheduled_time,
        "timestamp": datetime.utcnow().isoformat()
    }
    
    await manager.broadcast(notice)