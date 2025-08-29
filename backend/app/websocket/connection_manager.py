"""
WebSocket连接管理器
"""

import json
import logging
from typing import Dict, List, Optional, Set
from fastapi import WebSocket, WebSocketDisconnect
from datetime import datetime
import asyncio

logger = logging.getLogger(__name__)

class ConnectionManager:
    """WebSocket连接管理器"""
    
    def __init__(self):
        # 存储活跃连接
        self.active_connections: Dict[str, WebSocket] = {}
        # 用户ID到连接ID的映射
        self.user_connections: Dict[str, Set[str]] = {}
        # 连接元数据
        self.connection_metadata: Dict[str, dict] = {}
        
    async def connect(self, websocket: WebSocket, user_id: str, metadata: dict = None):
        """接受WebSocket连接"""
        # 生成连接ID
        connection_id = f"{user_id}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{id(websocket)}"
        
        # 存储连接
        self.active_connections[connection_id] = websocket
        
        # 存储连接元数据
        self.connection_metadata[connection_id] = {
            'user_id': user_id,
            'connected_at': datetime.utcnow(),
            'last_ping': datetime.utcnow(),
            **(metadata or {})
        }
        
        # 建立用户映射
        if user_id not in self.user_connections:
            self.user_connections[user_id] = set()
        self.user_connections[user_id].add(connection_id)
        
        logger.info(f"WebSocket连接已建立: {connection_id}, 用户: {user_id}")
        
        return connection_id
    
    def disconnect(self, connection_id: str):
        """断开WebSocket连接"""
        if connection_id in self.active_connections:
            # 获取用户ID
            user_id = self.connection_metadata.get(connection_id, {}).get('user_id')
            
            # 移除连接
            del self.active_connections[connection_id]
            del self.connection_metadata[connection_id]
            
            # 移除用户映射
            if user_id and user_id in self.user_connections:
                self.user_connections[user_id].discard(connection_id)
                if not self.user_connections[user_id]:
                    del self.user_connections[user_id]
            
            logger.info(f"WebSocket连接已断开: {connection_id}, 用户: {user_id}")
    
    async def send_personal_message(self, message: dict, connection_id: str):
        """发送个人消息"""
        if connection_id in self.active_connections:
            try:
                websocket = self.active_connections[connection_id]
                await websocket.send_text(json.dumps(message, ensure_ascii=False))
            except Exception as e:
                logger.error(f"发送消息失败 {connection_id}: {e}")
                self.disconnect(connection_id)
    
    async def send_user_message(self, message: dict, user_id: str):
        """发送用户消息（所有该用户的连接）"""
        if user_id in self.user_connections:
            connection_ids = list(self.user_connections[user_id])
            for connection_id in connection_ids:
                await self.send_personal_message(message, connection_id)
    
    async def broadcast(self, message: dict, exclude_connections: List[str] = None):
        """广播消息"""
        exclude_connections = exclude_connections or []
        
        for connection_id in list(self.active_connections.keys()):
            if connection_id not in exclude_connections:
                await self.send_personal_message(message, connection_id)
    
    async def send_to_role(self, message: dict, role: str):
        """发送消息给特定角色的用户"""
        # 这里需要根据实际的用户角色系统来实现
        # 暂时简化处理，发送给所有连接
        await self.broadcast(message)
    
    def get_user_connections(self, user_id: str) -> List[str]:
        """获取用户的所有连接ID"""
        return list(self.user_connections.get(user_id, set()))
    
    def get_active_users(self) -> List[str]:
        """获取所有活跃用户ID"""
        return list(self.user_connections.keys())
    
    def get_connection_count(self) -> int:
        """获取活跃连接数"""
        return len(self.active_connections)
    
    def get_user_count(self) -> int:
        """获取活跃用户数"""
        return len(self.user_connections)
    
    async def ping_all_connections(self):
        """向所有连接发送ping消息"""
        ping_message = {
            'type': 'ping',
            'timestamp': datetime.utcnow().isoformat()
        }
        await self.broadcast(ping_message)
    
    async def cleanup_stale_connections(self):
        """清理失效的连接"""
        current_time = datetime.utcnow()
        stale_connections = []
        
        for connection_id, metadata in self.connection_metadata.items():
            last_ping = metadata.get('last_ping', metadata.get('connected_at'))
            if (current_time - last_ping).total_seconds() > 300:  # 5分钟无响应
                stale_connections.append(connection_id)
        
        for connection_id in stale_connections:
            logger.info(f"清理失效连接: {connection_id}")
            self.disconnect(connection_id)

# 创建全局连接管理器实例
manager = ConnectionManager()

# 定期清理任务
async def periodic_cleanup():
    """定期清理任务"""
    while True:
        try:
            # 每5分钟ping一次所有连接
            await manager.ping_all_connections()
            
            # 每10分钟清理一次过期连接
            await manager.cleanup_stale_connections()
            
            # 等待5分钟
            await asyncio.sleep(300)
            
        except Exception as e:
            logger.error(f"定期清理任务出错: {e}")
            await asyncio.sleep(60)  # 出错时等待1分钟再重试