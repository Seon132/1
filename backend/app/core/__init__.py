"""
核心模块初始化
"""

from .config import settings
from .database import (
    get_db,
    get_redis,
    init_redis,
    close_redis,
    create_tables,
    check_database_connection,
    check_redis_connection,
)
from .security import (
    security_manager,
    get_current_user,
    get_optional_user,
    require_permissions,
)
from .middleware import setup_middleware

__all__ = [
    "settings",
    "get_db",
    "get_redis",
    "init_redis",
    "close_redis",
    "create_tables",
    "check_database_connection",
    "check_redis_connection",
    "security_manager",
    "get_current_user",
    "get_optional_user",
    "require_permissions",
    "setup_middleware",
]