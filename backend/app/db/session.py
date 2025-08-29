"""
数据库会话管理
基于SQLAlchemy异步操作
"""

import logging
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.pool import NullPool
from app.core.config import settings

logger = logging.getLogger(__name__)

# 基类
Base = declarative_base()

# 创建异步引擎
try:
    engine = create_async_engine(
        settings.DATABASE_URL,
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
        pool_timeout=settings.DB_POOL_TIMEOUT,
        echo=settings.DATABASE_ECHO,
        pool_pre_ping=True,  # 预检查连接是否有效
        pool_recycle=3600,   # 连接回收时间（1小时）
    )
    logger.info(f"✅ 数据库引擎创建成功: {settings.POSTGRES_SERVER}:{settings.POSTGRES_PORT}")
except Exception as e:
    logger.error(f"❌ 数据库引擎创建失败: {e}")
    # 创建一个空的引擎以避免导入错误
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        poolclass=NullPool,
        echo=False
    )

# 创建异步会话工厂
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=True,
    autocommit=False
)

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    数据库会话依赖注入
    用于FastAPI路由中获取数据库连接
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception as e:
            logger.error(f"数据库会话异常: {e}")
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_database():
    """初始化数据库表结构"""
    try:
        # 导入所有模型以确保它们被注册
        import app.db.models
        
        async with engine.begin() as conn:
            # 创建所有表
            await conn.run_sync(Base.metadata.create_all)
        
        logger.info("✅ 数据库表结构初始化完成")
        return True
        
    except Exception as e:
        logger.error(f"❌ 数据库初始化失败: {e}")
        return False


async def close_database():
    """关闭数据库连接"""
    try:
        await engine.dispose()
        logger.info("✅ 数据库连接已关闭")
    except Exception as e:
        logger.error(f"❌ 关闭数据库连接失败: {e}")


async def check_database_connection() -> bool:
    """检查数据库连接状态"""
    try:
        async with AsyncSessionLocal() as session:
            # 执行简单查询测试连接
            result = await session.execute("SELECT 1")
            result.scalar()
            return True
    except Exception as e:
        logger.error(f"❌ 数据库连接检查失败: {e}")
        return False


# 数据库健康检查
async def database_health_check() -> dict:
    """数据库健康检查"""
    try:
        connection_ok = await check_database_connection()
        
        if connection_ok:
            async with AsyncSessionLocal() as session:
                # 获取数据库版本信息
                result = await session.execute("SELECT version()")
                version = result.scalar()
                
                return {
                    "status": "healthy",
                    "connection": "ok",
                    "database": settings.POSTGRES_DB,
                    "host": settings.POSTGRES_SERVER,
                    "port": settings.POSTGRES_PORT,
                    "version": version,
                    "pool_size": settings.DB_POOL_SIZE
                }
        else:
            return {
                "status": "unhealthy",
                "connection": "failed",
                "database": settings.POSTGRES_DB,
                "host": settings.POSTGRES_SERVER,
                "port": settings.POSTGRES_PORT,
                "error": "无法连接到数据库"
            }
            
    except Exception as e:
        return {
            "status": "error",
            "connection": "error",
            "error": str(e)
        }