"""
维护任务模块
处理系统清理、健康检查等定期任务
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete, func

from app.core.celery_app import celery_app
from app.db.session import AsyncSessionLocal
from app.db.models import Task, SystemLog, SearchHistory, Image

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, name="app.workers.maintenance_tasks.cleanup_expired_results")
def cleanup_expired_results(self):
    """清理过期的任务结果和系统日志"""
    try:
        # 这是一个同步任务，调用异步清理函数
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        result = loop.run_until_complete(_cleanup_expired_results())
        loop.close()
        
        return {
            "status": "success",
            "message": f"清理完成: {result}",
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"清理过期结果失败: {e}")
        return {
            "status": "error",
            "message": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }


async def _cleanup_expired_results():
    """异步清理过期数据"""
    cleanup_summary = {
        "expired_tasks": 0,
        "old_logs": 0,
        "old_search_history": 0
    }
    
    async with AsyncSessionLocal() as db:
        try:
            # 清理过期任务（7天前）
            expired_date = datetime.utcnow() - timedelta(days=7)
            
            # 清理已完成的任务结果
            result = await db.execute(
                delete(Task).where(
                    Task.completed_at < expired_date,
                    Task.status.in_(["SUCCESS", "FAILURE"])
                )
            )
            cleanup_summary["expired_tasks"] = result.rowcount
            
            # 清理老旧系统日志（30天前）
            log_expired_date = datetime.utcnow() - timedelta(days=30)
            result = await db.execute(
                delete(SystemLog).where(SystemLog.created_at < log_expired_date)
            )
            cleanup_summary["old_logs"] = result.rowcount
            
            # 清理老旧搜索历史（14天前）
            search_expired_date = datetime.utcnow() - timedelta(days=14)
            result = await db.execute(
                delete(SearchHistory).where(SearchHistory.created_at < search_expired_date)
            )
            cleanup_summary["old_search_history"] = result.rowcount
            
            await db.commit()
            
        except Exception as e:
            await db.rollback()
            raise e
    
    return cleanup_summary


@celery_app.task(bind=True, name="app.workers.maintenance_tasks.health_check")
def health_check(self):
    """系统健康检查任务"""
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        result = loop.run_until_complete(_perform_health_check())
        loop.close()
        
        return result
    except Exception as e:
        logger.error(f"健康检查失败: {e}")
        return {
            "status": "error",
            "message": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }


async def _perform_health_check():
    """执行系统健康检查"""
    health_status = {
        "timestamp": datetime.utcnow().isoformat(),
        "database": {"status": "unknown", "details": {}},
        "redis": {"status": "unknown", "details": {}},
        "storage": {"status": "unknown", "details": {}},
        "overall": "unknown"
    }
    
    # 检查数据库连接
    try:
        async with AsyncSessionLocal() as db:
            result = await db.execute(select(func.count()).select_from(Task))
            task_count = result.scalar()
            
            health_status["database"] = {
                "status": "healthy",
                "details": {
                    "connection": "ok",
                    "total_tasks": task_count
                }
            }
    except Exception as e:
        health_status["database"] = {
            "status": "unhealthy",
            "details": {"error": str(e)}
        }
    
    # 检查Redis连接
    try:
        from app.core.redis_client import redis_client
        await redis_client.ping()
        
        health_status["redis"] = {
            "status": "healthy",
            "details": {"connection": "ok"}
        }
    except Exception as e:
        health_status["redis"] = {
            "status": "unhealthy",
            "details": {"error": str(e)}
        }
    
    # 检查存储空间
    try:
        import os
        import shutil
        from app.core.config import settings
        
        # 检查上传目录磁盘空间
        if os.path.exists(settings.UPLOAD_DIR):
            total, used, free = shutil.disk_usage(settings.UPLOAD_DIR)
            free_percentage = (free / total) * 100
            
            status = "healthy" if free_percentage > 10 else "warning"
            if free_percentage < 5:
                status = "critical"
            
            health_status["storage"] = {
                "status": status,
                "details": {
                    "total_gb": round(total / (1024**3), 2),
                    "used_gb": round(used / (1024**3), 2),
                    "free_gb": round(free / (1024**3), 2),
                    "free_percentage": round(free_percentage, 2)
                }
            }
        else:
            health_status["storage"] = {
                "status": "warning",
                "details": {"error": "Upload directory not found"}
            }
    except Exception as e:
        health_status["storage"] = {
            "status": "error",
            "details": {"error": str(e)}
        }
    
    # 确定总体健康状态
    all_services = [
        health_status["database"]["status"],
        health_status["redis"]["status"],
        health_status["storage"]["status"]
    ]
    
    if all(status == "healthy" for status in all_services):
        health_status["overall"] = "healthy"
    elif any(status in ["critical", "error"] for status in all_services):
        health_status["overall"] = "critical"
    elif any(status in ["unhealthy", "warning"] for status in all_services):
        health_status["overall"] = "warning"
    else:
        health_status["overall"] = "unknown"
    
    # 如果健康状态不佳，记录日志
    if health_status["overall"] != "healthy":
        logger.warning(f"系统健康检查发现问题: {health_status}")
    
    return health_status


@celery_app.task(bind=True, name="app.workers.maintenance_tasks.cleanup_orphaned_files")
def cleanup_orphaned_files(self):
    """清理孤儿文件任务"""
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        result = loop.run_until_complete(_cleanup_orphaned_files())
        loop.close()
        
        return {
            "status": "success",
            "cleaned_files": result,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"清理孤儿文件失败: {e}")
        return {
            "status": "error",
            "message": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }


async def _cleanup_orphaned_files():
    """清理孤儿文件（数据库中没有记录的文件）"""
    import os
    from app.core.config import settings
    
    cleaned_files = []
    
    if not os.path.exists(settings.UPLOAD_DIR):
        return cleaned_files
    
    async with AsyncSessionLocal() as db:
        # 获取数据库中所有的文件路径
        result = await db.execute(select(Image.file_path, Image.thumbnail_path))
        db_files = set()
        
        for row in result:
            if row.file_path:
                db_files.add(os.path.basename(row.file_path))
            if row.thumbnail_path:
                db_files.add(os.path.basename(row.thumbnail_path))
        
        # 扫描上传目录中的所有文件
        for root, dirs, files in os.walk(settings.UPLOAD_DIR):
            for file in files:
                if file not in db_files:
                    # 检查文件年龄，只清理7天以上的文件
                    file_path = os.path.join(root, file)
                    file_age = datetime.utcnow() - datetime.fromtimestamp(os.path.getmtime(file_path))
                    
                    if file_age.days > 7:
                        try:
                            os.remove(file_path)
                            cleaned_files.append(file_path)
                            logger.info(f"已删除孤儿文件: {file_path}")
                        except Exception as e:
                            logger.error(f"删除孤儿文件失败 {file_path}: {e}")
    
    return cleaned_files


# 导出所有维护任务
__all__ = [
    "cleanup_expired_results",
    "health_check", 
    "cleanup_orphaned_files"
]