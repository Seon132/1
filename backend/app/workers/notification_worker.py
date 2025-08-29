"""
通知处理Worker - 处理各种通知任务
"""

import asyncio
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
import json
from celery import Task

from ..core.celery_app import celery_app, TaskStatus, TaskPriority
from ..core.redis import redis_client
from ..websocket.connection_manager import manager
from ..websocket.websocket_routes import notify_task_result
from ..models.notification import NotificationModel
from ..database import get_db

logger = logging.getLogger(__name__)


class NotificationWorker:
    """通知处理Worker类"""
    
    @staticmethod
    @celery_app.task(
        bind=True,
        name="notification.send",
        queue="notification_queue",
        priority=TaskPriority.HIGH
    )
    def send_notification(self: Task, task_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        发送通知
        
        Args:
            task_data: 通知数据
            
        Returns:
            发送结果
        """
        try:
            notification_type = task_data.get("type", "info")
            recipients = task_data.get("recipients", [])
            message = task_data.get("message", "")
            title = task_data.get("title", "")
            data = task_data.get("data", {})
            
            # 更新任务状态
            self.update_state(
                state=TaskStatus.PROCESSING,
                meta={"message": "开始发送通知", "progress": 0}
            )
            
            # 发送通知
            result = asyncio.run(NotificationWorker._send_notification_async(
                notification_type, recipients, title, message, data, self
            ))
            
            return result
            
        except Exception as e:
            logger.error(f"发送通知失败: {e}")
            self.update_state(
                state=TaskStatus.FAILED,
                meta={"error": str(e)}
            )
            raise
    
    @staticmethod
    async def _send_notification_async(
        notification_type: str,
        recipients: List[str],
        title: str,
        message: str,
        data: Dict[str, Any],
        task: Task
    ) -> Dict[str, Any]:
        """异步发送通知"""
        
        sent_count = 0
        failed_count = 0
        total_recipients = len(recipients)
        
        # 创建通知记录
        async with get_db() as db:
            notification = NotificationModel(
                type=notification_type,
                title=title,
                message=message,
                data=data,
                recipients=recipients,
                status="sending",
                created_at=datetime.utcnow()
            )
            db.add(notification)
            await db.commit()
            await db.refresh(notification)
            notification_id = notification.id
        
        try:
            # 发送给每个接收者
            for i, recipient in enumerate(recipients):
                # 更新进度
                progress = int((i / total_recipients) * 100) if total_recipients > 0 else 100
                task.update_state(
                    state=TaskStatus.PROCESSING,
                    meta={
                        "message": f"发送给 {recipient}",
                        "progress": progress,
                        "sent": sent_count,
                        "failed": failed_count
                    }
                )
                
                try:
                    # 根据通知类型选择发送方式
                    if notification_type in ["websocket", "realtime"]:
                        await NotificationWorker._send_websocket_notification(
                            recipient, title, message, data
                        )
                    elif notification_type == "email":
                        await NotificationWorker._send_email_notification(
                            recipient, title, message, data
                        )
                    elif notification_type == "sms":
                        await NotificationWorker._send_sms_notification(
                            recipient, title, message, data
                        )
                    elif notification_type == "push":
                        await NotificationWorker._send_push_notification(
                            recipient, title, message, data
                        )
                    else:
                        # 默认使用WebSocket
                        await NotificationWorker._send_websocket_notification(
                            recipient, title, message, data
                        )
                    
                    sent_count += 1
                    
                except Exception as e:
                    logger.error(f"发送通知给 {recipient} 失败: {e}")
                    failed_count += 1
            
            # 更新通知记录状态
            async with get_db() as db:
                notification = await db.query(NotificationModel).filter(
                    NotificationModel.id == notification_id
                ).first()
                
                if notification:
                    notification.status = "completed" if failed_count == 0 else "partial"
                    notification.sent_count = sent_count
                    notification.failed_count = failed_count
                    notification.completed_at = datetime.utcnow()
                    await db.commit()
            
            return {
                "status": "success",
                "notification_id": notification_id,
                "total_recipients": total_recipients,
                "sent_count": sent_count,
                "failed_count": failed_count,
                "success_rate": (sent_count / total_recipients) * 100 if total_recipients > 0 else 0
            }
            
        except Exception as e:
            # 更新通知记录为失败状态
            async with get_db() as db:
                notification = await db.query(NotificationModel).filter(
                    NotificationModel.id == notification_id
                ).first()
                
                if notification:
                    notification.status = "failed"
                    notification.error_message = str(e)
                    notification.completed_at = datetime.utcnow()
                    await db.commit()
            
            raise
    
    @staticmethod
    async def _send_websocket_notification(
        recipient: str,
        title: str,
        message: str,
        data: Dict[str, Any]
    ):
        """发送WebSocket通知"""
        
        notification_data = {
            "type": "notification",
            "title": title,
            "message": message,
            "data": data,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        # 发送给特定用户
        await manager.send_user_message(recipient, notification_data)
        
        # 同时保存到Redis作为离线消息
        redis_ops = await get_redis_ops()
        offline_key = f"offline_notifications:{recipient}"
        await redis_ops.lpush(offline_key, json.dumps(notification_data))
        
        # 设置过期时间（7天）
        await redis_ops.expire(offline_key, 7 * 24 * 3600)
    
    @staticmethod
    async def _send_email_notification(
        recipient: str,
        title: str,
        message: str,
        data: Dict[str, Any]
    ):
        """发送邮件通知"""
        
        # 这里应该集成实际的邮件服务（如SendGrid、AWS SES等）
        # 目前只是模拟发送
        
        logger.info(f"发送邮件通知给 {recipient}: {title}")
        
        # 模拟邮件发送延迟
        await asyncio.sleep(0.5)
        
        # 实际实现示例：
        # import aiosmtplib
        # from email.mime.text import MIMEText
        # from email.mime.multipart import MIMEMultipart
        # 
        # msg = MIMEMultipart()
        # msg['From'] = settings.EMAIL_FROM
        # msg['To'] = recipient
        # msg['Subject'] = title
        # 
        # body = message
        # msg.attach(MIMEText(body, 'plain'))
        # 
        # await aiosmtplib.send(
        #     msg,
        #     hostname=settings.SMTP_HOST,
        #     port=settings.SMTP_PORT,
        #     username=settings.SMTP_USER,
        #     password=settings.SMTP_PASSWORD,
        #     use_tls=True
        # )
        
        logger.info(f"邮件通知发送成功: {recipient}")
    
    @staticmethod
    async def _send_sms_notification(
        recipient: str,
        title: str,
        message: str,
        data: Dict[str, Any]
    ):
        """发送短信通知"""
        
        # 这里应该集成实际的短信服务（如Twilio、阿里云短信等）
        # 目前只是模拟发送
        
        logger.info(f"发送短信通知给 {recipient}: {title}")
        
        # 模拟短信发送延迟
        await asyncio.sleep(0.3)
        
        # 实际实现示例：
        # from twilio.rest import Client
        # 
        # client = Client(settings.TWILIO_SID, settings.TWILIO_TOKEN)
        # 
        # message = client.messages.create(
        #     body=f"{title}\n{message}",
        #     from_=settings.TWILIO_PHONE,
        #     to=recipient
        # )
        
        logger.info(f"短信通知发送成功: {recipient}")
    
    @staticmethod
    async def _send_push_notification(
        recipient: str,
        title: str,
        message: str,
        data: Dict[str, Any]
    ):
        """发送推送通知"""
        
        # 这里应该集成实际的推送服务（如Firebase、APNs等）
        # 目前只是模拟发送
        
        logger.info(f"发送推送通知给 {recipient}: {title}")
        
        # 模拟推送发送延迟
        await asyncio.sleep(0.2)
        
        # 实际实现示例：
        # from pyfcm import FCMNotification
        # 
        # push_service = FCMNotification(api_key=settings.FCM_API_KEY)
        # 
        # result = push_service.notify_single_device(
        #     registration_id=recipient,
        #     message_title=title,
        #     message_body=message,
        #     data_message=data
        # )
        
        logger.info(f"推送通知发送成功: {recipient}")


    @staticmethod
    @celery_app.task(
        bind=True,
        name="notification.broadcast",
        queue="notification_queue",
        priority=TaskPriority.NORMAL
    )
    def broadcast_notification(self: Task, task_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        广播通知给所有用户或特定角色
        
        Args:
            task_data: 广播数据
            
        Returns:
            广播结果
        """
        try:
            notification_type = task_data.get("type", "info")
            title = task_data.get("title", "")
            message = task_data.get("message", "")
            data = task_data.get("data", {})
            target_role = task_data.get("target_role")  # 可选，指定角色
            
            # 更新任务状态
            self.update_state(
                state=TaskStatus.PROCESSING,
                meta={"message": "开始广播通知", "progress": 0}
            )
            
            # 执行广播
            result = asyncio.run(NotificationWorker._broadcast_notification_async(
                notification_type, title, message, data, target_role, self
            ))
            
            return result
            
        except Exception as e:
            logger.error(f"广播通知失败: {e}")
            self.update_state(
                state=TaskStatus.FAILED,
                meta={"error": str(e)}
            )
            raise
    
    @staticmethod
    async def _broadcast_notification_async(
        notification_type: str,
        title: str,
        message: str,
        data: Dict[str, Any],
        target_role: Optional[str],
        task: Task
    ) -> Dict[str, Any]:
        """异步广播通知"""
        
        notification_data = {
            "type": "broadcast_notification",
            "notification_type": notification_type,
            "title": title,
            "message": message,
            "data": data,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        # 广播给所有连接的用户或特定角色
        if target_role:
            sent_count = await manager.send_to_role(target_role, notification_data)
        else:
            sent_count = await manager.broadcast(notification_data)
        
        # 保存广播记录
        async with get_db() as db:
            notification = NotificationModel(
                type="broadcast",
                title=title,
                message=message,
                data=data,
                recipients=[],  # 广播没有具体接收者列表
                status="completed",
                sent_count=sent_count,
                created_at=datetime.utcnow(),
                completed_at=datetime.utcnow()
            )
            db.add(notification)
            await db.commit()
            await db.refresh(notification)
        
        return {
            "status": "success",
            "notification_id": notification.id,
            "broadcast_count": sent_count,
            "target_role": target_role
        }


    @staticmethod
    @celery_app.task(
        bind=True,
        name="notification.cleanup",
        queue="system_queue",
        priority=TaskPriority.LOW
    )
    def cleanup_notifications(self: Task, task_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        清理过期通知
        
        Args:
            task_data: 清理配置
            
        Returns:
            清理结果
        """
        try:
            days_old = task_data.get("days_old", 30)
            dry_run = task_data.get("dry_run", False)
            
            # 更新任务状态
            self.update_state(
                state=TaskStatus.PROCESSING,
                meta={"message": "开始清理过期通知", "progress": 0}
            )
            
            # 执行清理
            result = asyncio.run(NotificationWorker._cleanup_notifications_async(
                days_old, dry_run, self
            ))
            
            return result
            
        except Exception as e:
            logger.error(f"清理通知失败: {e}")
            self.update_state(
                state=TaskStatus.FAILED,
                meta={"error": str(e)}
            )
            raise
    
    @staticmethod
    async def _cleanup_notifications_async(
        days_old: int,
        dry_run: bool,
        task: Task
    ) -> Dict[str, Any]:
        """异步清理通知"""
        from datetime import timedelta
        
        cutoff_date = datetime.utcnow() - timedelta(days=days_old)
        cleaned_count = 0
        
        try:
            async with get_db() as db:
                # 查找过期通知
                expired_notifications = await db.query(NotificationModel).filter(
                    NotificationModel.created_at < cutoff_date
                ).all()
                
                total_notifications = len(expired_notifications)
                
                for i, notification in enumerate(expired_notifications):
                    # 更新进度
                    progress = int((i / total_notifications) * 100) if total_notifications > 0 else 100
                    task.update_state(
                        state=TaskStatus.PROCESSING,
                        meta={
                            "message": f"清理通知 {i+1}/{total_notifications}",
                            "progress": progress
                        }
                    )
                    
                    if not dry_run:
                        await db.delete(notification)
                    
                    cleaned_count += 1
                
                if not dry_run:
                    await db.commit()
                
                # 同时清理Redis中的离线消息
                redis_cleaned = await NotificationWorker._cleanup_redis_notifications(
                    days_old, dry_run
                )
                
                return {
                    "status": "completed",
                    "cleaned_notifications": cleaned_count,
                    "redis_cleaned": redis_cleaned,
                    "dry_run": dry_run,
                    "cutoff_date": cutoff_date.isoformat()
                }
                
        except Exception as e:
            logger.error(f"清理过程中出错: {e}")
            raise
    
    @staticmethod
    async def _cleanup_redis_notifications(days_old: int, dry_run: bool) -> int:
        """清理Redis中的离线通知"""
        
        # redis_ops = await get_redis_ops()
        cleaned_count = 0
        
        try:
            # 获取所有离线通知键
            pattern = "offline_notifications:*"
            keys = await redis_client.keys(pattern)
            
            cutoff_timestamp = (datetime.utcnow() - timedelta(days=days_old)).timestamp()
            
            for key in keys:
                # 获取列表中的所有消息
                messages = await redis_client.lrange(key, 0, -1)
                
                valid_messages = []
                for message in messages:
                    try:
                        msg_data = json.loads(message)
                        msg_timestamp = datetime.fromisoformat(
                            msg_data.get("timestamp", "").replace("Z", "+00:00")
                        ).timestamp()
                        
                        if msg_timestamp >= cutoff_timestamp:
                            valid_messages.append(message)
                        else:
                            cleaned_count += 1
                    except Exception:
                        # 无法解析的消息也删除
                        cleaned_count += 1
                
                if not dry_run:
                    # 删除整个列表并重新创建有效消息
                    await redis_client.delete(key)
                    if valid_messages:
                        for msg in valid_messages:
                            await redis_client.lpush(key, msg)
                        # 重新设置过期时间
                        await redis_client.expire(key, 7 * 24 * 3600)
            
            return cleaned_count
            
        except Exception as e:
            logger.error(f"清理Redis通知失败: {e}")
            return 0


    @staticmethod
    @celery_app.task(
        bind=True,
        name="notification.get_offline",
        queue="notification_queue",
        priority=TaskPriority.HIGH
    )
    def get_offline_notifications(self: Task, task_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        获取用户的离线通知
        
        Args:
            task_data: 包含user_id的数据
            
        Returns:
            离线通知列表
        """
        try:
            user_id = task_data.get("user_id")
            limit = task_data.get("limit", 50)
            
            if not user_id:
                raise ValueError("缺少user_id参数")
            
            # 获取离线通知
            result = asyncio.run(NotificationWorker._get_offline_notifications_async(
                user_id, limit
            ))
            
            return result
            
        except Exception as e:
            logger.error(f"获取离线通知失败: {e}")
            self.update_state(
                state=TaskStatus.FAILED,
                meta={"error": str(e)}
            )
            raise
    
    @staticmethod
    async def _get_offline_notifications_async(
        user_id: str,
        limit: int
    ) -> Dict[str, Any]:
        """异步获取离线通知"""
        
        # redis_ops = await get_redis_ops()
        offline_key = f"offline_notifications:{user_id}"
        
        try:
            # 获取离线消息
            messages = await redis_client.lrange(offline_key, 0, limit - 1)
            
            notifications = []
            for message in messages:
                try:
                    notification_data = json.loads(message)
                    notifications.append(notification_data)
                except Exception as e:
                    logger.error(f"解析离线通知失败: {e}")
            
            # 标记为已读（可选：删除已获取的消息）
            # await redis_client.ltrim(offline_key, limit, -1)
            
            return {
                "status": "success",
                "user_id": user_id,
                "notifications": notifications,
                "count": len(notifications)
            }
            
        except Exception as e:
            logger.error(f"获取离线通知失败: {e}")
            return {
                "status": "error",
                "user_id": user_id,
                "notifications": [],
                "count": 0,
                "error": str(e)
            }


# 新增的Celery任务，与celery_app.py中的路由配置对应

@celery_app.task(bind=True, name="notification_send_task")
def notification_send_task(self: Task, notification_data: Dict[str, Any], user_id: str = None) -> Dict[str, Any]:
    """
    发送通知任务
    
    Args:
        notification_data: 通知数据
        user_id: 用户ID
        
    Returns:
        发送结果
    """
    try:
        # 更新任务状态
        self.update_state(
            state=TaskStatus.PROCESSING,
            meta={"message": "开始发送通知", "progress": 0}
        )
        
        # 调用NotificationWorker发送通知
        result = asyncio.run(NotificationWorker._send_notification_async(
            notification_data.get("type", "info"),
            notification_data.get("recipients", []),
            notification_data.get("title", ""),
            notification_data.get("message", ""),
            notification_data.get("data", {}),
            self
        ))
        
        # 通过WebSocket通知客户端任务完成
        if user_id:
            asyncio.run(notify_task_result(
                user_id=user_id,
                task_id=self.request.id,
                task_type="notification_send",
                status="completed",
                result=result,
                message="通知发送完成"
            ))
        
        return result
        
    except Exception as e:
        logger.error(f"发送通知任务失败: {e}")
        
        # 通过WebSocket通知客户端任务失败
        if user_id:
            asyncio.run(notify_task_result(
                user_id=user_id,
                task_id=self.request.id,
                task_type="notification_send",
                status="failed",
                error=str(e),
                message="通知发送失败"
            ))
        
        self.update_state(
            state=TaskStatus.FAILED,
            meta={"error": str(e)}
        )
        raise


@celery_app.task(bind=True, name="notification_broadcast_task")
def notification_broadcast_task(self: Task, broadcast_data: Dict[str, Any], user_id: str = None) -> Dict[str, Any]:
    """
    广播通知任务
    
    Args:
        broadcast_data: 广播数据
        user_id: 用户ID
        
    Returns:
        广播结果
    """
    try:
        # 更新任务状态
        self.update_state(
            state=TaskStatus.PROCESSING,
            meta={"message": "开始广播通知", "progress": 0}
        )
        
        # 调用NotificationWorker广播通知
        result = asyncio.run(NotificationWorker._broadcast_notification_async(
            broadcast_data.get("type", "info"),
            broadcast_data.get("title", ""),
            broadcast_data.get("message", ""),
            broadcast_data.get("data", {}),
            broadcast_data.get("target_role"),
            self
        ))
        
        # 通过WebSocket通知客户端任务完成
        if user_id:
            asyncio.run(notify_task_result(
                user_id=user_id,
                task_id=self.request.id,
                task_type="notification_broadcast",
                status="completed",
                result=result,
                message="广播通知完成"
            ))
        
        return result
        
    except Exception as e:
        logger.error(f"广播通知任务失败: {e}")
        
        # 通过WebSocket通知客户端任务失败
        if user_id:
            asyncio.run(notify_task_result(
                user_id=user_id,
                task_id=self.request.id,
                task_type="notification_broadcast",
                status="failed",
                error=str(e),
                message="广播通知失败"
            ))
        
        self.update_state(
            state=TaskStatus.FAILED,
            meta={"error": str(e)}
        )
        raise


@celery_app.task(bind=True, name="notification_cleanup_task")
def notification_cleanup_task(self: Task, cleanup_config: Dict[str, Any], user_id: str = None) -> Dict[str, Any]:
    """
    清理通知任务
    
    Args:
        cleanup_config: 清理配置
        user_id: 用户ID
        
    Returns:
        清理结果
    """
    try:
        # 更新任务状态
        self.update_state(
            state=TaskStatus.PROCESSING,
            meta={"message": "开始清理通知", "progress": 0}
        )
        
        # 调用NotificationWorker清理通知
        result = asyncio.run(NotificationWorker._cleanup_notifications_async(
            cleanup_config.get("days_old", 30),
            cleanup_config.get("dry_run", False),
            self
        ))
        
        # 通过WebSocket通知客户端任务完成
        if user_id:
            asyncio.run(notify_task_result(
                user_id=user_id,
                task_id=self.request.id,
                task_type="notification_cleanup",
                status="completed",
                result=result,
                message="通知清理完成"
            ))
        
        return result
        
    except Exception as e:
        logger.error(f"清理通知任务失败: {e}")
        
        # 通过WebSocket通知客户端任务失败
        if user_id:
            asyncio.run(notify_task_result(
                user_id=user_id,
                task_id=self.request.id,
                task_type="notification_cleanup",
                status="failed",
                error=str(e),
                message="通知清理失败"
            ))
        
        self.update_state(
            state=TaskStatus.FAILED,
            meta={"error": str(e)}
        )
        raise


@celery_app.task(bind=True, name="notification_offline_task")
def notification_offline_task(self: Task, user_id: str, limit: int = 50) -> Dict[str, Any]:
    """
    获取离线通知任务
    
    Args:
        user_id: 用户ID
        limit: 获取数量限制
        
    Returns:
        离线通知列表
    """
    try:
        # 更新任务状态
        self.update_state(
            state=TaskStatus.PROCESSING,
            meta={"message": "获取离线通知", "progress": 0}
        )
        
        # 调用NotificationWorker获取离线通知
        result = asyncio.run(NotificationWorker._get_offline_notifications_async(
            user_id, limit
        ))
        
        # 通过WebSocket通知客户端任务完成
        asyncio.run(notify_task_result(
            user_id=user_id,
            task_id=self.request.id,
            task_type="notification_offline",
            status="completed",
            result=result,
            message="离线通知获取完成"
        ))
        
        return result
        
    except Exception as e:
        logger.error(f"获取离线通知任务失败: {e}")
        
        # 通过WebSocket通知客户端任务失败
        asyncio.run(notify_task_result(
            user_id=user_id,
            task_id=self.request.id,
            task_type="notification_offline",
            status="failed",
            error=str(e),
            message="离线通知获取失败"
        ))
        
        self.update_state(
            state=TaskStatus.FAILED,
            meta={"error": str(e)}
        )
        raise