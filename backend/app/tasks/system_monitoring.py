"""
系统监控数据采集任务
定期收集和存储系统指标数据
"""

import asyncio
import logging
from datetime import datetime, timedelta
from app.system_monitor import get_system_monitor
from app.core.redis_client import get_redis

logger = logging.getLogger(__name__)

async def collect_system_metrics():
    """收集系统指标并存储到Redis"""
    try:
        monitor = get_system_monitor()
        redis_client = get_redis()
        
        # 获取当前系统指标
        metrics = await monitor.get_system_metrics()
        
        # 存储到Redis，按小时为key
        now = datetime.utcnow()
        key = f"system_metrics:{now.strftime('%Y%m%d_%H')}"
        
        data = {
            "timestamp": now.isoformat(),
            "cpu_usage": metrics.cpu_usage,
            "memory_usage": metrics.memory_usage,
            "disk_usage": metrics.disk_usage,
            "network_io": metrics.network_io,
            "active_connections": metrics.active_connections,
            "queue_size": metrics.queue_size,
            "load_average": getattr(metrics, 'load_average', [0, 0, 0]),
            "uptime": getattr(metrics, 'uptime', 0)
        }
        
        # 保存数据，设置7天过期
        await redis_client.set_json(key, data, expire=7*24*3600)
        
        logger.info(f"✅ 系统指标收集完成: CPU {metrics.cpu_usage:.1f}%, 内存 {metrics.memory_usage:.1f}%")
        
        # 清理过期数据
        await cleanup_old_metrics()
        
    except Exception as e:
        logger.error(f"❌ 系统指标收集失败: {e}")

async def cleanup_old_metrics():
    """清理7天前的旧指标数据"""
    try:
        redis_client = get_redis()
        
        # 计算7天前的时间
        week_ago = datetime.utcnow() - timedelta(days=7)
        old_key = f"system_metrics:{week_ago.strftime('%Y%m%d_%H')}"
        
        # 删除过期的key
        await redis_client.delete(old_key)
        
    except Exception as e:
        logger.warning(f"清理旧指标数据失败: {e}")

async def start_monitoring_task():
    """启动系统监控后台任务"""
    logger.info("🚀 启动系统监控数据收集任务")
    
    while True:
        try:
            await collect_system_metrics()
            # 每5分钟收集一次
            await asyncio.sleep(300)
        except asyncio.CancelledError:
            logger.info("系统监控任务被取消")
            break
        except Exception as e:
            logger.error(f"系统监控任务异常: {e}")
            # 出错后等待30秒重试
            await asyncio.sleep(30)

# Celery任务版本（如果使用Celery）
from app.core.celery_app import celery_app

@celery_app.task(bind=True)
def collect_metrics_task(self):
    """Celery系统指标收集任务"""
    try:
        asyncio.run(collect_system_metrics())
    except Exception as e:
        logger.error(f"Celery系统指标收集失败: {e}")
        raise

# 定时任务配置
from celery.schedules import crontab

# 每5分钟执行一次
CELERY_BEAT_SCHEDULE = {
    'collect-system-metrics': {
        'task': 'app.tasks.system_monitoring.collect_metrics_task',
        'schedule': crontab(minute='*/5'),
    },
}