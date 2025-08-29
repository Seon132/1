"""
WebSocket模块
"""

from .connection_manager import manager, ConnectionManager
from .websocket_routes import router, notify_task_result, send_system_notification
try:
    from .handlers import message_handler, MessageHandler, broadcast_workflow_update, broadcast_system_update, broadcast_notification
except ImportError:
    # handlers模块可能不存在，使用默认值
    message_handler = None
    MessageHandler = None
    broadcast_workflow_update = None
    broadcast_system_update = None
    broadcast_notification = None

__all__ = [
    'manager',
    'ConnectionManager',
    'router',
    'notify_task_result',
    'send_system_notification',
    'message_handler',
    'MessageHandler',
    'broadcast_workflow_update',
    'broadcast_system_update',
    'broadcast_notification'
]