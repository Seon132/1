"""
AI图像处理工作流 - FastAPI后端主应用
"""

from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import uvicorn
import logging
import os
from datetime import datetime
from prometheus_client import make_asgi_app
from loguru import logger

from .core.config import settings
from .core.logging_config import setup_logging, configure_sqlalchemy_logging
from .database import init_database, close_database
from .core.redis import init_redis, close_redis
# from .core.celery_app import celery_app  # 暂时禁用以避免模型冲突
# 暂时只导入必要的路由以避免模型冲突
from .api import automated_workflow
# from .api import auth, images, workflows, websocket, tasks, search, system, test_upload, enhance
# from .system_monitor import SystemMonitor  # 暂时禁用以避免模型冲突

# 配置日志
setup_logging(
    log_level=settings.LOG_LEVEL,
    log_file=settings.LOG_FILE,
    log_rotation=settings.LOG_ROTATION,
    log_retention=settings.LOG_RETENTION
)

# 配置SQLAlchemy日志
configure_sqlalchemy_logging(echo=False)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时执行
    logger.info("🚀 启动AI图像处理工作流服务...")
    
    try:
        # 初始化数据库（暂时禁用异步版本）
        # await init_database()
        logger.info("✅ 数据库初始化跳过（使用同步版本）")
        
        # 初始化Redis (已禁用)
        logger.info("⚠️ Redis已禁用，部分功能不可用")
        
        # 确保上传目录存在
        os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
        logger.info(f"✅ 上传目录已准备: {settings.UPLOAD_DIR}")
        
        # 初始化系统监控器（暂时禁用）
        # from . import system_monitor
        # from .database import get_db_session_factory
        # system_monitor.system_monitor = SystemMonitor(
        #     redis_url=settings.REDIS_URL,
        #     db_session_factory=get_db_session_factory()
        # )
        # await system_monitor.system_monitor.init_redis()
        # await system_monitor.system_monitor.start_monitoring()
        logger.info("✅ 系统监控器已禁用")
        
        logger.info("✅ 服务启动完成")
        
    except Exception as e:
        logger.error(f"❌ 服务启动失败: {e}")
        raise
    
    yield
    
    # 关闭时执行
    logger.info("🛑 正在关闭服务...")
    try:
        # 停止系统监控器（已禁用）
        # from . import system_monitor
        # if system_monitor.system_monitor:
        #     await system_monitor.system_monitor.stop_monitoring()
        #     logger.info("✅ 系统监控器已停止")
        logger.info("✅ 系统监控器未启用")
        
        # Redis已禁用，无需关闭
        # await close_database()
        logger.info("✅ 服务关闭完成")
    except Exception as e:
        logger.error(f"❌ 服务关闭时出错: {e}")


def create_app() -> FastAPI:
    """创建FastAPI应用实例"""
    
    # 创建FastAPI应用
    app = FastAPI(
        title="AI图像处理工作流",
        description="基于AI的智能图像处理和搜索系统",
        version="1.0.0",
        lifespan=lifespan,
        docs_url="/docs" if settings.DEBUG else None,
        redoc_url="/redoc" if settings.DEBUG else None,
    )
    
    # 添加中间件
    setup_middleware(app)
    
    # 添加异常处理器
    setup_exception_handlers(app)
    
    # 注册路由
    setup_routes(app)
    
    # 挂载静态文件
    setup_static_files(app)
    
    return app


def setup_middleware(app: FastAPI):
    """设置中间件"""
    
    # CORS中间件
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # 信任主机中间件
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["*"]  # 生产环境应该限制具体域名
    )
    
    # Gzip压缩中间件
    app.add_middleware(GZipMiddleware, minimum_size=1000)


def setup_exception_handlers(app: FastAPI):
    """设置异常处理器"""
    
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": True,
                "message": exc.detail,
                "status_code": exc.status_code
            }
        )
    
    @app.exception_handler(Exception)
    async def general_exception_handler(request: Request, exc: Exception):
        logger.error(f"未处理的异常: {exc}", exc_info=True)
        return JSONResponse(
            status_code=500,
            content={
                "error": True,
                "message": "内部服务器错误",
                "status_code": 500
            }
        )


def setup_routes(app: FastAPI):
    """设置路由"""
    
    # 根路径
    @app.get("/")
    async def root():
        return {
            "message": "AI图像处理工作流API",
            "version": "1.0.0",
            "status": "running"
        }
    
    # 健康检查
    @app.get("/health")
    async def health_check():
        return {
            "status": "healthy",
            "timestamp": datetime.utcnow().isoformat()
        }
    
    # 注册API路由
    # from .api.v1 import api_router
    # app.include_router(api_router, prefix="/api/v1")  # 暂时禁用，避免路由冲突
    
    # 暂时只注册自动化工作流路由
    app.include_router(automated_workflow.router, prefix="/api/v1/automated-workflow", tags=["自动化工作流"])
    
    # 向量搜索路由暂时禁用，避免模型冲突
    # try:
    #     from .api.v1.endpoints.vector_search import router as vector_search_router
    #     app.include_router(vector_search_router, prefix="/api/v1/vector-search", tags=["向量搜索"])
    #     logger.info("✅ 向量搜索路由已注册")
    # except ImportError as e:
    #     logger.warning(f"⚠️ 向量搜索路由注册失败: {e}")
    logger.info("⚠️ 向量搜索路由暂时禁用，避免模型冲突")
    
    # 阶段1: 恢复核心功能（上传）
    # 认证路由已移除，系统无需登录即可使用
    
    try:
        from .api import simple_upload
        app.include_router(simple_upload.router, prefix="/api/v1", tags=["文件上传"])
        logger.info("✅ 简化上传路由已加载")
    except ImportError as e:
        logger.warning(f"⚠️ 上传路由导入失败: {e}")
    
    # 阶段2: 恢复搜索和工作流路由
    try:
        from .api import search
        app.include_router(search.router, prefix="/api/v1", tags=["搜索"])
        logger.info("✅ 搜索路由已恢复")
    except ImportError as e:
        logger.warning(f"⚠️ 搜索路由导入失败: {e}")
    
    try:
        from .api import workflows
        app.include_router(workflows.router, prefix="/api/v1", tags=["工作流"])
        logger.info("✅ 工作流路由已恢复")
    except ImportError as e:
        logger.warning(f"⚠️ 工作流路由导入失败: {e}")
    
    try:
        from .api import simple_images
        app.include_router(simple_images.router, prefix="/api/v1", tags=["图像管理"])
        logger.info("✅ 简化图像管理路由已加载")
    except ImportError as e:
        logger.warning(f"⚠️ 简化图像管理路由导入失败: {e}")
    
    try:
        from .api import simple_search
        app.include_router(simple_search.router, prefix="/api/v1", tags=["图像搜索"])
        logger.info("✅ 简化图像搜索路由已加载")
    except ImportError as e:
        logger.warning(f"⚠️ 简化图像搜索路由导入失败: {e}")
    
    # 阶段3: 恢复完整功能路由
    try:
        from .api import tasks
        app.include_router(tasks.router, prefix="/api/v1", tags=["任务管理"])
        logger.info("✅ 任务管理路由已恢复")
    except ImportError as e:
        logger.warning(f"⚠️ 任务管理路由导入失败: {e}")
    
    try:
        from .api import system
        app.include_router(system.router, prefix="/api/v1", tags=["系统管理"])
        logger.info("✅ 系统管理路由已恢复")
    except ImportError as e:
        logger.warning(f"⚠️ 系统管理路由导入失败: {e}")
        
    try:
        from .api import websocket
        app.include_router(websocket.router, prefix="/api/v1", tags=["WebSocket"])
        logger.info("✅ WebSocket路由已恢复")
    except ImportError as e:
        logger.warning(f"⚠️ WebSocket路由导入失败: {e}")
        
    try:
        from .api import enhance
        app.include_router(enhance.router, prefix="/api/v1", tags=["图像增强"])
        logger.info("✅ 图像增强路由已恢复")
    except ImportError as e:
        logger.warning(f"⚠️ 图像增强路由导入失败: {e}")
        
    # test_upload路由暂时跳过，可能与upload路由冲突


def setup_static_files(app: FastAPI):
    """设置静态文件服务"""
    
    # 上传文件静态服务
    if os.path.exists(settings.UPLOAD_DIR):
        app.mount(
            "/uploads", 
            StaticFiles(directory=settings.UPLOAD_DIR), 
            name="uploads"
        )
    
    # 下载图片静态服务
    static_dir = os.path.join(os.getcwd(), "static")
    if not os.path.exists(static_dir):
        os.makedirs(static_dir, exist_ok=True)
    app.mount(
        "/static", 
        StaticFiles(directory=static_dir), 
        name="static"
    )
    
    # Prometheus监控端点
    if settings.ENABLE_METRICS:
        metrics_app = make_asgi_app()
        app.mount("/metrics", metrics_app)


# 创建应用实例
app = create_app()


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,
        log_level="info"
    )
