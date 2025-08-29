"""
WebSocket API路由
"""

import json
import logging
from typing import Dict, Any
from fastapi import WebSocket, WebSocketDisconnect, Depends, HTTPException, status
from fastapi.routing import APIRouter

from ..core.auth import get_current_user_websocket
from ..websocket import manager, message_handler
from ..models import User

logger = logging.getLogger(__name__)

router = APIRouter()

@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket连接端点"""
    await websocket.accept()
    
    # 初始连接，等待认证
    connection_id = None
    user = None
    
    try:
        # 等待认证消息
        auth_data = await websocket.receive_text()
        auth_message = json.loads(auth_data)
        
        if auth_message.get('type') != 'auth':
            await websocket.send_text(json.dumps({
                'type': 'error',
                'message': '首先需要进行身份认证'
            }))
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
        
        # 验证token
        token = auth_message.get('token')
        if not token:
            await websocket.send_text(json.dumps({
                'type': 'error',
                'message': '缺少认证token'
            }))
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
        
        try:
            # 这里需要实现token验证逻辑
            # user = await get_current_user_from_token(token)
            # 临时使用模拟用户
            user_id = auth_message.get('user_id', 'anonymous')
            user = type('User', (), {'id': user_id, 'username': f'user_{user_id}'})()
            
        except Exception as e:
            await websocket.send_text(json.dumps({
                'type': 'error',
                'message': '认证失败'
            }))
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
        
        # 连接成功
        connection_id = await manager.connect(websocket, user.id, {
            'user_agent': websocket.headers.get('user-agent', ''),
            'ip_address': websocket.client.host if websocket.client else 'unknown'
        })
        
        # 发送认证成功消息
        await websocket.send_text(json.dumps({
            'type': 'auth_success',
            'connection_id': connection_id,
            'user_id': user.id
        }))
        
        logger.info(f"WebSocket连接建立: {connection_id} (用户: {user.id})")
        
        # 消息处理循环
        while True:
            try:
                # 接收消息
                data = await websocket.receive_text()
                message = json.loads(data)
                
                # 处理消息
                await message_handler.handle_message(connection_id, message)
                
            except WebSocketDisconnect:
                logger.info(f"WebSocket连接断开: {connection_id}")
                break
            except json.JSONDecodeError:
                await websocket.send_text(json.dumps({
                    'type': 'error',
                    'message': '无效的JSON格式'
                }))
            except Exception as e:
                logger.error(f"WebSocket消息处理错误: {e}")
                await websocket.send_text(json.dumps({
                    'type': 'error',
                    'message': '消息处理失败'
                }))
    
    except WebSocketDisconnect:
        logger.info(f"WebSocket连接断开: {connection_id}")
    except Exception as e:
        logger.error(f"WebSocket连接错误: {e}")
    finally:
        # 清理连接
        if connection_id:
            await manager.disconnect(connection_id)

@router.websocket("/ws/{user_id}")
async def websocket_endpoint_with_user(websocket: WebSocket, user_id: str):
    """带用户ID的WebSocket连接端点（用于测试）"""
    await websocket.accept()
    
    connection_id = None
    
    try:
        # 直接连接（测试用）
        connection_id = await manager.connect(websocket, user_id, {
            'user_agent': websocket.headers.get('user-agent', ''),
            'ip_address': websocket.client.host if websocket.client else 'unknown'
        })
        
        # 发送连接成功消息
        await websocket.send_text(json.dumps({
            'type': 'connected',
            'connection_id': connection_id,
            'user_id': user_id
        }))
        
        logger.info(f"WebSocket连接建立: {connection_id} (用户: {user_id})")
        
        # 消息处理循环
        while True:
            try:
                # 接收消息
                data = await websocket.receive_text()
                message = json.loads(data)
                
                # 处理消息
                await message_handler.handle_message(connection_id, message)
                
            except WebSocketDisconnect:
                logger.info(f"WebSocket连接断开: {connection_id}")
                break
            except json.JSONDecodeError:
                await websocket.send_text(json.dumps({
                    'type': 'error',
                    'message': '无效的JSON格式'
                }))
            except Exception as e:
                logger.error(f"WebSocket消息处理错误: {e}")
                await websocket.send_text(json.dumps({
                    'type': 'error',
                    'message': '消息处理失败'
                }))
    
    except WebSocketDisconnect:
        logger.info(f"WebSocket连接断开: {connection_id}")
    except Exception as e:
        logger.error(f"WebSocket连接错误: {e}")
    finally:
        # 清理连接
        if connection_id:
            await manager.disconnect(connection_id)

# WebSocket状态API
@router.get("/ws/stats")
async def get_websocket_stats():
    """获取WebSocket连接统计"""
    try:
        stats = await manager.get_connection_stats()
        return {
            'status': 'success',
            'data': stats
        }
    except Exception as e:
        logger.error(f"获取WebSocket统计失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取统计信息失败"
        )

@router.get("/ws/connections")
async def get_active_connections():
    """获取活跃连接列表"""
    try:
        connections = []
        for connection_id, connection_info in manager.connections.items():
            connections.append({
                'connection_id': connection_id,
                'user_id': connection_info.get('user_id'),
                'connected_at': connection_info.get('connected_at'),
                'last_ping': connection_info.get('last_ping'),
                'metadata': connection_info.get('metadata', {})
            })
        
        return {
            'status': 'success',
            'data': {
                'connections': connections,
                'total': len(connections)
            }
        }
    except Exception as e:
        logger.error(f"获取连接列表失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取连接列表失败"
        )

@router.post("/ws/broadcast")
async def broadcast_message(message_data: Dict[str, Any]):
    """广播消息到所有连接"""
    try:
        await manager.broadcast(message_data)
        return {
            'status': 'success',
            'message': '消息已广播'
        }
    except Exception as e:
        logger.error(f"广播消息失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="广播消息失败"
        )

@router.post("/ws/send/{user_id}")
async def send_user_message(user_id: str, message_data: Dict[str, Any]):
    """发送消息给特定用户"""
    try:
        await manager.send_user_message(user_id, message_data)
        return {
            'status': 'success',
            'message': f'消息已发送给用户 {user_id}'
        }
    except Exception as e:
        logger.error(f"发送用户消息失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="发送消息失败"
        )

@router.delete("/ws/connection/{connection_id}")
async def disconnect_connection(connection_id: str):
    """断开特定连接"""
    try:
        await manager.disconnect(connection_id)
        return {
            'status': 'success',
            'message': f'连接 {connection_id} 已断开'
        }
    except Exception as e:
        logger.error(f"断开连接失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="断开连接失败"
        )