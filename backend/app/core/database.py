"""
数据库配置和连接管理
"""

from sqlalchemy import create_engine, MetaData
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
import redis.asyncio as redis
from loguru import logger

from app.core.config import settings

# SQLAlchemy配置 - 临时使用SQLite
DATABASE_URL = "sqlite:///./test.db"
engine = create_engine(
    DATABASE_URL,
    poolclass=StaticPool,
    connect_args={"check_same_thread": False},
    echo=settings.DEBUG,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 数据库基类 - 独立定义避免循环导入
Base = declarative_base()

# 元数据
metadata = MetaData()


def get_db():
    """
    获取数据库会话
    
    Yields:
        数据库会话
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Redis连接
redis_client = None


async def init_redis():
    """初始化Redis连接"""
    global redis_client
    try:
        redis_client = redis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
            max_connections=20,
        )
        # 测试连接
        await redis_client.ping()
        logger.info("Redis连接成功")
    except Exception as e:
        logger.error(f"Redis连接失败: {e}")
        redis_client = None


async def close_redis():
    """关闭Redis连接"""
    global redis_client
    if redis_client:
        await redis_client.close()
        redis_client = None
        logger.info("Redis连接已关闭")


def get_redis():
    """
    获取Redis客户端
    
    Returns:
        Redis客户端或None
    """
    return redis_client


def create_tables():
    """创建数据库表（同步版本）"""
    try:
        # 不导入模型以避免冲突，使用直接SQL创建简单表
        logger.info("跳过复杂模型导入，使用简单表结构")
        
        # 在automated_workflow.py中会自动创建workflows_simple表
        logger.info("数据库表将在API调用时按需创建")
    except Exception as e:
        logger.error(f"创建数据库表失败: {e}")
        raise


async def check_database_connection() -> bool:
    """
    检查数据库连接
    
    Returns:
        连接是否正常
    """
    try:
        db = SessionLocal()
        db.execute("SELECT 1")
        db.close()
        return True
    except Exception as e:
        logger.error(f"数据库连接检查失败: {e}")
        return False


async def check_redis_connection() -> bool:
    """
    检查Redis连接
    
    Returns:
        连接是否正常
    """
    try:
        if redis_client:
            await redis_client.ping()
            return True
        return False
    except Exception as e:
        logger.error(f"Redis连接检查失败: {e}")
        return False