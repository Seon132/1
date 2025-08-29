"""
健康检查API端点
"""

from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Dict, Any
from datetime import datetime
import asyncio
import psutil
from loguru import logger

from app.core.database import get_db, engine
from app.core.redis import redis_client
from app.core.config import settings

router = APIRouter()


@router.get("/")
async def basic_health_check():
    """
    基础健康检查
    
    快速检查API服务是否正常运行
    """
    return {
        "status": "healthy",
        "service": "AI Image Processing API",
        "version": settings.VERSION,
        "timestamp": datetime.now().isoformat(),
    }


@router.get("/detailed")
async def detailed_health_check(db: AsyncSession = Depends(get_db)):
    """
    详细健康检查
    
    检查所有关键组件的状态：数据库、Redis、系统资源等
    """
    health_status = {
        "status": "healthy",
        "service": "AI Image Processing API",
        "version": settings.VERSION,
        "timestamp": datetime.now().isoformat(),
        "components": {},
        "system": {},
    }
    
    try:
        # 检查数据库连接
        try:
            await db.execute("SELECT 1")
            health_status["components"]["database"] = {
                "status": "healthy",
                "message": "数据库连接正常",
            }
        except Exception as e:
            health_status["components"]["database"] = {
                "status": "unhealthy",
                "message": f"数据库连接失败: {str(e)}",
            }
            health_status["status"] = "degraded"
        
        # 检查Redis连接
        try:
            await redis_client.ping()
            health_status["components"]["redis"] = {
                "status": "healthy",
                "message": "Redis连接正常",
            }
        except Exception as e:
            health_status["components"]["redis"] = {
                "status": "unhealthy",
                "message": f"Redis连接失败: {str(e)}",
            }
            health_status["status"] = "degraded"
        
        # 检查系统资源
        try:
            # CPU使用率
            cpu_percent = psutil.cpu_percent(interval=1)
            
            # 内存使用情况
            memory = psutil.virtual_memory()
            memory_percent = memory.percent
            
            # 磁盘使用情况
            disk = psutil.disk_usage('/')
            disk_percent = (disk.used / disk.total) * 100
            
            health_status["system"] = {
                "cpu_usage": f"{cpu_percent}%",
                "memory_usage": f"{memory_percent}%",
                "disk_usage": f"{disk_percent:.1f}%",
                "available_memory": f"{memory.available / (1024**3):.1f}GB",
                "total_memory": f"{memory.total / (1024**3):.1f}GB",
            }
            
            # 检查资源使用是否过高
            if cpu_percent > 90 or memory_percent > 90 or disk_percent > 90:
                health_status["status"] = "degraded"
                health_status["components"]["system_resources"] = {
                    "status": "warning",
                    "message": "系统资源使用率较高",
                }
            else:
                health_status["components"]["system_resources"] = {
                    "status": "healthy",
                    "message": "系统资源使用正常",
                }
                
        except Exception as e:
            health_status["components"]["system_resources"] = {
                "status": "unknown",
                "message": f"无法获取系统资源信息: {str(e)}",
            }
        
        # 检查上传目录
        try:
            import os
            upload_dir = settings.UPLOAD_DIR
            if os.path.exists(upload_dir) and os.access(upload_dir, os.W_OK):
                health_status["components"]["upload_directory"] = {
                    "status": "healthy",
                    "message": "上传目录可写",
                    "path": upload_dir,
                }
            else:
                health_status["components"]["upload_directory"] = {
                    "status": "unhealthy",
                    "message": "上传目录不存在或不可写",
                    "path": upload_dir,
                }
                health_status["status"] = "degraded"
        except Exception as e:
            health_status["components"]["upload_directory"] = {
                "status": "unknown",
                "message": f"检查上传目录失败: {str(e)}",
            }
        
        return health_status
        
    except Exception as e:
        logger.error(f"健康检查失败: {e}")
        return {
            "status": "unhealthy",
            "service": "AI Image Processing API",
            "version": settings.VERSION,
            "timestamp": datetime.now().isoformat(),
            "error": str(e),
        }


@router.get("/database")
async def check_database_health(db: AsyncSession = Depends(get_db)):
    """
    数据库健康检查
    
    详细检查数据库连接和性能
    """
    try:
        start_time = datetime.now()
        
        # 执行简单查询测试连接
        await db.execute("SELECT 1")
        
        # 检查数据库版本
        result = await db.execute("SELECT version()")
        db_version = result.scalar()
        
        end_time = datetime.now()
        response_time = (end_time - start_time).total_seconds() * 1000
        
        return {
            "status": "healthy",
            "database_version": db_version,
            "response_time_ms": round(response_time, 2),
            "connection_pool_size": engine.pool.size(),
            "checked_out_connections": engine.pool.checkedout(),
            "timestamp": datetime.now().isoformat(),
        }
        
    except Exception as e:
        logger.error(f"数据库健康检查失败: {e}")
        return {
            "status": "unhealthy",
            "error": str(e),
            "timestamp": datetime.now().isoformat(),
        }


@router.get("/redis")
async def check_redis_health():
    """
    Redis健康检查
    
    详细检查Redis连接和性能
    """
    try:
        start_time = datetime.now()
        
        # 测试基本连接
        await redis_client.ping()
        
        # 获取Redis信息
        info = await redis_client.info()
        
        end_time = datetime.now()
        response_time = (end_time - start_time).total_seconds() * 1000
        
        return {
            "status": "healthy",
            "redis_version": info.get("redis_version"),
            "used_memory": info.get("used_memory_human"),
            "connected_clients": info.get("connected_clients"),
            "total_commands_processed": info.get("total_commands_processed"),
            "response_time_ms": round(response_time, 2),
            "timestamp": datetime.now().isoformat(),
        }
        
    except Exception as e:
        logger.error(f"Redis健康检查失败: {e}")
        return {
            "status": "unhealthy",
            "error": str(e),
            "timestamp": datetime.now().isoformat(),
        }


@router.get("/system")
async def check_system_health():
    """
    系统资源健康检查
    
    详细检查系统CPU、内存、磁盘等资源使用情况
    """
    try:
        # CPU信息
        cpu_count = psutil.cpu_count()
        cpu_percent = psutil.cpu_percent(interval=1, percpu=True)
        cpu_avg = sum(cpu_percent) / len(cpu_percent)
        
        # 内存信息
        memory = psutil.virtual_memory()
        
        # 磁盘信息
        disk = psutil.disk_usage('/')
        
        # 网络信息
        network = psutil.net_io_counters()
        
        # 进程信息
        process_count = len(psutil.pids())
        
        return {
            "status": "healthy",
            "cpu": {
                "count": cpu_count,
                "usage_percent": round(cpu_avg, 2),
                "per_cpu_usage": [round(p, 2) for p in cpu_percent],
            },
            "memory": {
                "total_gb": round(memory.total / (1024**3), 2),
                "available_gb": round(memory.available / (1024**3), 2),
                "used_gb": round(memory.used / (1024**3), 2),
                "usage_percent": round(memory.percent, 2),
            },
            "disk": {
                "total_gb": round(disk.total / (1024**3), 2),
                "free_gb": round(disk.free / (1024**3), 2),
                "used_gb": round(disk.used / (1024**3), 2),
                "usage_percent": round((disk.used / disk.total) * 100, 2),
            },
            "network": {
                "bytes_sent": network.bytes_sent,
                "bytes_recv": network.bytes_recv,
                "packets_sent": network.packets_sent,
                "packets_recv": network.packets_recv,
            },
            "processes": {
                "count": process_count,
            },
            "timestamp": datetime.now().isoformat(),
        }
        
    except Exception as e:
        logger.error(f"系统健康检查失败: {e}")
        return {
            "status": "unhealthy",
            "error": str(e),
            "timestamp": datetime.now().isoformat(),
        }


@router.get("/readiness")
async def readiness_check(db: AsyncSession = Depends(get_db)):
    """
    就绪检查
    
    检查服务是否准备好接收请求
    """
    try:
        # 检查关键依赖
        checks = []
        
        # 数据库检查
        try:
            await db.execute("SELECT 1")
            checks.append({"component": "database", "status": "ready"})
        except Exception as e:
            checks.append({"component": "database", "status": "not_ready", "error": str(e)})
        
        # Redis检查
        try:
            await redis_client.ping()
            checks.append({"component": "redis", "status": "ready"})
        except Exception as e:
            checks.append({"component": "redis", "status": "not_ready", "error": str(e)})
        
        # 上传目录检查
        try:
            import os
            upload_dir = settings.UPLOAD_DIR
            os.makedirs(upload_dir, exist_ok=True)
            if os.access(upload_dir, os.W_OK):
                checks.append({"component": "upload_directory", "status": "ready"})
            else:
                checks.append({"component": "upload_directory", "status": "not_ready", "error": "目录不可写"})
        except Exception as e:
            checks.append({"component": "upload_directory", "status": "not_ready", "error": str(e)})
        
        # 判断整体就绪状态
        all_ready = all(check["status"] == "ready" for check in checks)
        
        return {
            "ready": all_ready,
            "checks": checks,
            "timestamp": datetime.now().isoformat(),
        }
        
    except Exception as e:
        logger.error(f"就绪检查失败: {e}")
        return {
            "ready": False,
            "error": str(e),
            "timestamp": datetime.now().isoformat(),
        }


@router.get("/liveness")
async def liveness_check():
    """
    存活检查
    
    简单检查服务是否还活着
    """
    return {
        "alive": True,
        "service": "AI Image Processing API",
        "timestamp": datetime.now().isoformat(),
    }