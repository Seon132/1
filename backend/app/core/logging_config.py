"""
日志配置模块
用于统一管理应用的日志配置
"""

import logging
import sys
from loguru import logger
from typing import Optional


def setup_logging(
    log_level: str = "INFO",
    log_file: Optional[str] = None,
    log_rotation: str = "1 day",
    log_retention: str = "30 days"
):
    """
    设置日志配置
    
    Args:
        log_level: 日志级别
        log_file: 日志文件路径
        log_rotation: 日志文件轮转策略
        log_retention: 日志文件保留策略
    """
    
    # 移除默认的处理器
    logger.remove()
    
    # 添加控制台处理器
    logger.add(
        sys.stderr,
        format="<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        level=log_level,
        filter=lambda record: record["name"] not in ["sqlalchemy.engine", "sqlalchemy.pool"]
    )
    
    # 如果指定了日志文件，添加文件处理器
    if log_file:
        logger.add(
            log_file,
            format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} - {message}",
            level=log_level,
            rotation=log_rotation,
            retention=log_retention,
            filter=lambda record: record["name"] not in ["sqlalchemy.engine", "sqlalchemy.pool"]
        )
    
    # 设置SQLAlchemy日志级别
    # 禁用连接池的DEBUG日志
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.pool").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.dialects").setLevel(logging.WARNING)
    
    # 设置其他第三方库的日志级别
    logging.getLogger("uvicorn.access").setLevel(logging.INFO)
    logging.getLogger("uvicorn.error").setLevel(logging.INFO)
    logging.getLogger("fastapi").setLevel(logging.INFO)
    
    # 配置Python标准logging到loguru的桥接
    class InterceptHandler(logging.Handler):
        """拦截标准logging并转发到loguru"""
        
        def emit(self, record):
            # 获取对应的loguru级别
            try:
                level = logger.level(record.levelname).name
            except ValueError:
                level = record.levelno
            
            # 查找调用者
            frame, depth = logging.currentframe(), 2
            while frame.f_code.co_filename == logging.__file__:
                frame = frame.f_back
                depth += 1
            
            logger.opt(depth=depth, exception=record.exc_info).log(
                level, record.getMessage()
            )
    
    # 设置标准logging的处理器
    logging.basicConfig(handlers=[InterceptHandler()], level=0)


def configure_sqlalchemy_logging(echo: bool = False):
    """
    配置SQLAlchemy的日志
    
    Args:
        echo: 是否输出SQL语句
    """
    if not echo:
        # 完全禁用SQLAlchemy的echo
        logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
        logging.getLogger("sqlalchemy.pool").setLevel(logging.WARNING)
        logging.getLogger("sqlalchemy.dialects").setLevel(logging.WARNING)
        logging.getLogger("sqlalchemy.orm").setLevel(logging.WARNING)
    else:
        # 启用SQL语句输出，但仍然禁用连接池日志
        logging.getLogger("sqlalchemy.engine").setLevel(logging.INFO)
        logging.getLogger("sqlalchemy.pool").setLevel(logging.WARNING)
        logging.getLogger("sqlalchemy.dialects").setLevel(logging.INFO)
        logging.getLogger("sqlalchemy.orm").setLevel(logging.INFO)


def get_logger(name: str):
    """
    获取指定名称的logger
    
    Args:
        name: logger名称
        
    Returns:
        logger实例
    """
    return logger.bind(name=name)
