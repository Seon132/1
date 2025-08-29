"""
WebSocket路由配置
"""

import logging
from typing import Optional
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query, Depends
from fastapi.security import HTTPBearer

from .handlers import WebSocketHandler, message_handler
from ..core.auth import get_current_user_websocket

logger = logging.getLogger(__name__)
security = HTTPBearer(auto_error=False)

router = APIRouter()


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    token: Optional[str] = Query(None)
):
    """
    WebSocket连接端点
    
    Args:
        websocket: WebSocket连接
        token: 认证令牌（可选）
    """
    await WebSocketHandler.handle_websocket(websocket, token)


@router.websocket("/ws/authenticated")
async def authenticated_websocket_endpoint(
    websocket: WebSocket,
    token: str = Query(...)
):
    """
    需要认证的WebSocket连接端点
    
    Args:
        websocket: WebSocket连接
        token: 认证令牌（必需）
    """
    try:
        # 验证令牌
        user = await get_current_user_websocket(token)
        if not user:
            await websocket.close(code=4001, reason="Authentication failed")
            return
        
        await WebSocketHandler.handle_websocket(websocket, token)
        
    except Exception as e:
        logger.error(f"认证WebSocket连接失败: {e}")
        await websocket.close(code=4001, reason="Authentication failed")


@router.websocket("/ws/admin")
async def admin_websocket_endpoint(
    websocket: WebSocket,
    token: str = Query(...)
):
    """
    管理员专用WebSocket连接端点
    
    Args:
        websocket: WebSocket连接
        token: 认证令牌（必需）
    """
    try:
        # 验证令牌和管理员权限
        user = await get_current_user_websocket(token)
        if not user or user.role != "admin":
            await websocket.close(code=4003, reason="Admin access required")
            return
        
        await WebSocketHandler.handle_websocket(websocket, token)
        
    except Exception as e:
        logger.error(f"管理员WebSocket连接失败: {e}")
        await websocket.close(code=4003, reason="Admin access required")


@router.websocket("/ws/workflow/{workflow_id}")
async def workflow_websocket_endpoint(
    websocket: WebSocket,
    workflow_id: str,
    token: Optional[str] = Query(None)
):
    """
    工作流专用WebSocket连接端点
    
    Args:
        websocket: WebSocket连接
        workflow_id: 工作流ID
        token: 认证令牌（可选）
    """
    connection_id = None
    
    try:
        # 建立连接
        await websocket.accept()
        
        # 验证用户身份（如果提供了令牌）
        user = None
        if token:
            try:
                user = await get_current_user_websocket(token)
            except Exception as e:
                logger.warning(f"工作流WebSocket认证失败: {e}")
                await websocket.close(code=4001, reason="Authentication failed")
                return
        
        # 注册连接到工作流
        from uuid import uuid4
        connection_id = str(uuid4())
        
        user_id = user.id if user else None
        user_role = user.role if user else "anonymous"
        
        # 连接到管理器
        from .connection_manager import manager
        success = await manager.connect(
            websocket=websocket,
            connection_id=connection_id,
            user_id=user_id,
            user_role=user_role
        )
        
        if not success:
            await websocket.close(code=4000, reason="Connection failed")
            return
        
        # 自动订阅工作流更新
        await message_handler.handle_subscribe_workflow(
            connection_id, 
            {"workflow_id": workflow_id}
        )
        
        # 消息处理循环
        while True:
            try:
                data = await websocket.receive_text()
                await message_handler.handle_message(
                    websocket, connection_id, data
                )
            except WebSocketDisconnect:
                logger.info(f"工作流WebSocket连接断开: {connection_id}")
                break
            except Exception as e:
                logger.error(f"处理工作流WebSocket消息失败: {e}")
                break
    
    except Exception as e:
        logger.error(f"工作流WebSocket处理失败: {e}")
    
    finally:
        # 清理连接
        if connection_id:
            await manager.disconnect(connection_id)


@router.websocket("/ws/system")
async def system_websocket_endpoint(
    websocket: WebSocket,
    token: str = Query(...)
):
    """
    系统监控专用WebSocket连接端点
    
    Args:
        websocket: WebSocket连接
        token: 认证令牌（必需）
    """
    connection_id = None
    
    try:
        # 验证管理员权限
        user = await get_current_user_websocket(token)
        if not user or user.role != "admin":
            await websocket.close(code=4003, reason="Admin access required")
            return
        
        # 建立连接
        await websocket.accept()
        
        from uuid import uuid4
        connection_id = str(uuid4())
        
        # 连接到管理器
        from .connection_manager import manager
        success = await manager.connect(
            websocket=websocket,
            connection_id=connection_id,
            user_id=user.id,
            user_role=user.role
        )
        
        if not success:
            await websocket.close(code=4000, reason="Connection failed")
            return
        
        # 自动订阅系统状态
        await message_handler.handle_subscribe_system(connection_id, {})
        
        # 消息处理循环
        while True:
            try:
                data = await websocket.receive_text()
                await message_handler.handle_message(
                    websocket, connection_id, data
                )
            except WebSocketDisconnect:
                logger.info(f"系统WebSocket连接断开: {connection_id}")
                break
            except Exception as e:
                logger.error(f"处理系统WebSocket消息失败: {e}")
                break
    
    except Exception as e:
        logger.error(f"系统WebSocket处理失败: {e}")
    
    finally:
        # 清理连接
        if connection_id:
            await manager.disconnect(connection_id)


# 健康检查端点
@router.get("/ws/health")
async def websocket_health():
    """
    WebSocket服务健康检查
    
    Returns:
        服务状态信息
    """
    from .connection_manager import manager
    
    try:
        stats = await manager.get_connection_stats()
        
        return {
            "status": "healthy",
            "connections": stats,
            "timestamp": manager._get_current_time().isoformat()
        }
    
    except Exception as e:
        logger.error(f"WebSocket健康检查失败: {e}")
        return {
            "status": "unhealthy",
            "error": str(e),
            "timestamp": manager._get_current_time().isoformat()
        }


# 连接统计端点
@router.get("/ws/stats")
async def websocket_stats(
    current_user = Depends(get_current_user_websocket)
):
    """
    获取WebSocket连接统计（需要管理员权限）
    
    Args:
        current_user: 当前用户
        
    Returns:
        连接统计信息
    """
    if current_user.role != "admin":
        from fastapi import HTTPException
        raise HTTPException(status_code=403, detail="需要管理员权限")
    
    from .connection_manager import manager
    
    try:
        stats = await manager.get_connection_stats()
        detailed_stats = {
            "total_connections": stats["total_connections"],
            "active_connections": stats["active_connections"],
            "connections_by_role": stats["connections_by_role"],
            "message_queues": len(manager.message_queues),
            "heartbeat_tasks": len(manager.heartbeat_tasks),
            "timestamp": manager._get_current_time().isoformat()
        }
        
        return detailed_stats
    
    except Exception as e:
        logger.error(f"获取WebSocket统计失败: {e}")
        from fastapi import HTTPException
        raise HTTPException(status_code=500, detail=f"获取统计失败: {str(e)}")