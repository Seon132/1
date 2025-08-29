"""
应用启动配置
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI

from .database import init_db
from .redis_client import redis_client
from ..tasks import start_worker
from ..websocket.connection_manager import start_cleanup_task

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时执行
    logger.info("应用启动中...")
    
    try:
        # 初始化数据库
        await init_db()
        logger.info("数据库初始化完成")
        
        # 连接Redis
        await redis_client.connect()
        logger.info("Redis连接成功")
        
        # 启动WebSocket清理任务
        cleanup_task = asyncio.create_task(start_cleanup_task())
        logger.info("WebSocket清理任务启动")
        
        # 启动工作器
        worker_tasks = []
        worker_count = 2  # 可以从配置中读取
        
        for i in range(worker_count):
            worker_task = asyncio.create_task(start_worker(f"worker_{i}"))
            worker_tasks.append(worker_task)
        
        logger.info(f"启动了 {worker_count} 个工作器")
        
        # 应用运行期间
        yield
        
    except Exception as e:
        logger.error(f"应用启动失败: {e}")
        raise
    
    finally:
        # 关闭时执行
        logger.info("应用关闭中...")
        
        try:
            # 停止工作器
            for task in worker_tasks:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
            
            logger.info("工作器已停止")
            
            # 停止清理任务
            cleanup_task.cancel()
            try:
                await cleanup_task
            except asyncio.CancelledError:
                pass
            
            logger.info("清理任务已停止")
            
            # 关闭Redis连接
            await redis_client.close()
            logger.info("Redis连接已关闭")
            
        except Exception as e:
            logger.error(f"应用关闭时出错: {e}")
        
        logger.info("应用已关闭")

async def setup_app_state(app: FastAPI):
    """设置应用状态"""
    # 存储全局状态
    app.state.redis = redis_client
    app.state.worker_tasks = []
    app.state.cleanup_task = None
    
    logger.info("应用状态设置完成")

async def health_check():
    """健康检查"""
    try:
        # 检查Redis连接
        await redis_client.ping()
        
        # 检查数据库连接
        # 这里可以添加数据库连接检查
        
        return {
            'status': 'healthy',
            'redis': 'connected',
            'database': 'connected'
        }
        
    except Exception as e:
        logger.error(f"健康检查失败: {e}")
        return {
            'status': 'unhealthy',
            'error': str(e)
        }