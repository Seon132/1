"""
异步数据库模块已禁用
系统现在使用 app/core/database.py 中的同步数据库配置
"""

from loguru import logger

# 提供兼容性的空实现
class Database:
    """数据库管理器（已禁用，使用同步版本）"""
    
    def __init__(self):
        self._initialized = False
        
    async def init_db(self, database_url=None):
        """已禁用 - 使用同步版本"""
        self._initialized = True
        logger.info("异步数据库已禁用，使用 app/core/database.py 中的同步版本")
        
    async def close(self):
        """空实现"""
        logger.info("异步数据库未初始化，无需关闭")
        
    async def create_tables(self):
        """空实现"""
        pass

# 全局实例（兼容性）
database = Database()

# 兼容性函数
async def init_database():
    """初始化数据库（已禁用）"""
    await database.init_db()
    
async def close_database():
    """关闭数据库连接（已禁用）"""
    await database.close()

def get_db_session_factory():
    """返回None（已禁用）"""
    logger.warning("异步数据库已禁用，返回None")
    return None

# 重定向到同步版本的get_db
def get_db():
    """重定向到同步数据库的get_db函数"""
    from app.core.database import get_db as sync_get_db
    return sync_get_db()