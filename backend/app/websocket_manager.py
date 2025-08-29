import json
import asyncio
from typing import Dict, List, Set, Optional, Any
from fastapi import WebSocket, WebSocketDisconnect
from loguru import logger
import redis.asyncio as redis
from datetime import datetime

class ConnectionManager:
    """WebSocket连接管理器"""
    
    def __init__(self):
        # 存储活跃连接
        self.active_connections: Dict[str, WebSocket] = {}
        # 用户订阅的频道
        self.user_subscriptions: Dict[str, Set[str]] = {}
        # Redis连接
        self.redis_client: Optional[redis.Redis] = None
        
    async def init_redis(self, redis_url: str):
        """初始化Redis连接"""
        try:
            self.redis_client = redis.from_url(redis_url)
            await self.redis_client.ping()
            logger.info("Redis连接初始化成功")
        except Exception as e:
            logger.error(f"Redis连接初始化失败: {e}")
            
    async def connect(self, websocket: WebSocket, user_id: str):
        """建立WebSocket连接"""
        await websocket.accept()
        self.active_connections[user_id] = websocket
        self.user_subscriptions[user_id] = set()
        
        logger.info(f"用户 {user_id} 已连接WebSocket")
        
        # 发送连接成功消息
        await self.send_personal_message({
            "type": "connection",
            "status": "connected",
            "user_id": user_id,
            "timestamp": datetime.now().isoformat()
        }, user_id)
        
    async def disconnect(self, user_id: str):
        """断开WebSocket连接"""
        if user_id in self.active_connections:
            del self.active_connections[user_id]
            
        if user_id in self.user_subscriptions:
            del self.user_subscriptions[user_id]
            
        logger.info(f"用户 {user_id} 已断开WebSocket连接")
        
    async def send_personal_message(self, message: dict, user_id: str):
        """发送个人消息"""
        if user_id in self.active_connections:
            try:
                websocket = self.active_connections[user_id]
                await websocket.send_text(json.dumps(message, ensure_ascii=False))
            except Exception as e:
                logger.error(f"发送消息给用户 {user_id} 失败: {e}")
                await self.disconnect(user_id)
                
    async def broadcast_message(self, message: dict, user_ids: Optional[List[str]] = None):
        """广播消息"""
        target_users = user_ids or list(self.active_connections.keys())
        
        for user_id in target_users:
            await self.send_personal_message(message, user_id)
            
    async def subscribe_channel(self, user_id: str, channel: str):
        """订阅频道"""
        if user_id in self.user_subscriptions:
            self.user_subscriptions[user_id].add(channel)
            logger.info(f"用户 {user_id} 订阅频道 {channel}")
            
    async def unsubscribe_channel(self, user_id: str, channel: str):
        """取消订阅频道"""
        if user_id in self.user_subscriptions:
            self.user_subscriptions[user_id].discard(channel)
            logger.info(f"用户 {user_id} 取消订阅频道 {channel}")
            
    async def send_to_channel(self, message: dict, channel: str):
        """向频道发送消息"""
        target_users = [
            user_id for user_id, channels in self.user_subscriptions.items()
            if channel in channels
        ]
        
        if target_users:
            message["channel"] = channel
            await self.broadcast_message(message, target_users)
            
    async def send_task_update(self, task_data: dict):
        """发送任务更新"""
        message = {
            "type": "task_update",
            "data": task_data,
            "timestamp": datetime.now().isoformat()
        }
        
        # 发送给订阅任务频道的用户
        await self.send_to_channel(message, "tasks")
        
        # 如果有特定用户ID，也发送给该用户
        if "user_id" in task_data:
            await self.send_personal_message(message, task_data["user_id"])
            
    async def send_system_status(self, status_data: dict):
        """发送系统状态更新"""
        message = {
            "type": "system_status",
            "data": status_data,
            "timestamp": datetime.now().isoformat()
        }
        
        # 发送给订阅系统状态频道的用户
        await self.send_to_channel(message, "system_status")
        
    async def send_search_result(self, result_data: dict, user_id: str):
        """发送搜索结果"""
        message = {
            "type": "search_result",
            "data": result_data,
            "timestamp": datetime.now().isoformat()
        }
        
        await self.send_personal_message(message, user_id)
        
    async def get_connection_stats(self) -> dict:
        """获取连接统计信息"""
        return {
            "active_connections": len(self.active_connections),
            "total_subscriptions": sum(len(subs) for subs in self.user_subscriptions.values()),
            "connected_users": list(self.active_connections.keys())
        }
        
    async def handle_message(self, websocket: WebSocket, user_id: str, message: dict):
        """处理接收到的WebSocket消息"""
        try:
            message_type = message.get("type")
            
            if message_type == "subscribe":
                channel = message.get("channel")
                if channel:
                    await self.subscribe_channel(user_id, channel)
                    await self.send_personal_message({
                        "type": "subscription_success",
                        "channel": channel
                    }, user_id)
                    
            elif message_type == "unsubscribe":
                channel = message.get("channel")
                if channel:
                    await self.unsubscribe_channel(user_id, channel)
                    await self.send_personal_message({
                        "type": "unsubscription_success",
                        "channel": channel
                    }, user_id)
                    
            elif message_type == "ping":
                await self.send_personal_message({
                    "type": "pong",
                    "timestamp": datetime.now().isoformat()
                }, user_id)
                
            else:
                logger.warning(f"未知消息类型: {message_type}")
                
        except Exception as e:
            logger.error(f"处理WebSocket消息失败: {e}")
            await self.send_personal_message({
                "type": "error",
                "message": "消息处理失败"
            }, user_id)

# 全局连接管理器实例
connection_manager = ConnectionManager()