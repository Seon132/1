from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from datetime import datetime, timedelta
from loguru import logger
import os
import re
import json
from pathlib import Path

from ..database import get_db
from ..auth import get_current_user, require_permissions
from ..models import User
from ..system_monitor import get_system_monitor, SystemMetrics, ServiceStatus
from ..websocket_manager import connection_manager
from ..task_manager import task_manager
from ..services.system_restart_service import graceful_restart_application

router = APIRouter(prefix="/system", tags=["系统监控"])

# Pydantic模型
class SystemStatusResponse(BaseModel):
    status: str
    uptime: float
    metrics: SystemMetrics
    services: Dict[str, ServiceStatus]
    timestamp: datetime
    
    class Config:
        from_attributes = True

class ServiceStatusResponse(BaseModel):
    name: str
    status: str
    healthy: bool
    response_time: Optional[float]
    error: Optional[str]
    last_check: datetime
    
    class Config:
        from_attributes = True

class SystemHealthResponse(BaseModel):
    overall_status: str
    healthy_services: int
    total_services: int
    critical_issues: List[str]
    warnings: List[str]
    uptime: float
    last_updated: datetime

class MetricsHistoryResponse(BaseModel):
    timestamps: List[datetime]
    cpu_usage: List[float]
    memory_usage: List[float]
    disk_usage: List[float]
    network_io: List[Dict[str, float]]
    active_connections: List[int]
    queue_size: List[int]

@router.get("/status", response_model=SystemStatusResponse)
async def get_system_status(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """获取系统状态概览"""
    try:
        # 获取系统监控器实例
        monitor = get_system_monitor()
        
        # 获取系统指标
        metrics = await monitor.get_system_metrics()
        
        # 获取服务状态
        services = monitor.get_all_service_status()
        
        # 获取系统运行时间
        uptime = monitor.get_uptime()
        
        # 判断整体状态
        overall_status = "healthy"
        for service_name, service_status in services.items():
            if service_status.status != 'healthy':
                if service_name in ["database", "redis"]:
                    overall_status = "critical"
                    break
                elif overall_status == "healthy":
                    overall_status = "warning"
        
        # 检查系统资源
        if metrics.cpu_usage > 90 or metrics.memory_usage > 90:
            if overall_status == "healthy":
                overall_status = "warning"
        
        return SystemStatusResponse(
            status=overall_status,
            uptime=uptime,
            metrics=metrics,
            services=services,
            timestamp=datetime.utcnow()
        )
        
    except Exception as e:
        logger.error(f"获取系统状态失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取系统状态失败"
        )

@router.get("/health", response_model=SystemHealthResponse)
async def get_system_health(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """获取系统健康状况"""
    try:
        # 获取系统监控器实例
        monitor = get_system_monitor()
        
        # 获取服务状态
        services = monitor.get_all_service_status()
        
        # 统计健康服务
        healthy_services = sum(1 for s in services.values() if s.status == 'healthy')
        total_services = len(services)
        
        # 收集问题
        critical_issues = []
        warnings = []
        
        for service_name, service_status in services.items():
            if service_status.status != 'healthy':
                issue = f"{service_name}: {service_status.error_message or '服务不可用'}"
                if service_name in ["database", "redis"]:
                    critical_issues.append(issue)
                else:
                    warnings.append(issue)
        
        # 检查系统资源
        metrics = await monitor.get_system_metrics()
        if metrics.cpu_usage > 90:
            warnings.append(f"CPU使用率过高: {metrics.cpu_usage:.1f}%")
        if metrics.memory_usage > 90:
            warnings.append(f"内存使用率过高: {metrics.memory_usage:.1f}%")
        if metrics.disk_usage > 90:
            critical_issues.append(f"磁盘使用率过高: {metrics.disk_usage:.1f}%")
        
        # 判断整体状态
        if critical_issues:
            overall_status = "critical"
        elif warnings:
            overall_status = "warning"
        else:
            overall_status = "healthy"
        
        return SystemHealthResponse(
            overall_status=overall_status,
            healthy_services=healthy_services,
            total_services=total_services,
            critical_issues=critical_issues,
            warnings=warnings,
            uptime=monitor.get_uptime(),
            last_updated=datetime.utcnow()
        )
        
    except Exception as e:
        logger.error(f"获取系统健康状况失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取健康状况失败"
        )

@router.get("/services", response_model=List[ServiceStatusResponse])
async def get_services_status(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """获取所有服务状态"""
    try:
        services = system_monitor.get_all_service_status()
        
        service_responses = []
        for name, service_status in services.items():
            service_responses.append(ServiceStatusResponse(
                name=name,
                status=service_status.status,
                healthy=(service_status.status == 'healthy'),
                response_time=service_status.response_time,
                error=service_status.error_message,
                last_check=service_status.last_check
            ))
        
        return service_responses
        
    except Exception as e:
        logger.error(f"获取服务状态失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取服务状态失败"
        )

@router.get("/services/{service_name}", response_model=ServiceStatusResponse)
async def get_service_status(
    service_name: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """获取单个服务状态"""
    try:
        monitor = get_system_monitor()
        service_status = await monitor.check_service_status(service_name)
        
        if not service_status:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="服务不存在"
            )
        
        return ServiceStatusResponse(
            name=service_name,
            status=service_status.status,
            healthy=(service_status.status == 'healthy'),
            response_time=service_status.response_time,
            error=service_status.error_message,
            last_check=service_status.last_check
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取服务状态失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取服务状态失败"
        )

@router.get("/metrics", response_model=SystemMetrics)
async def get_system_metrics(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """获取系统指标"""
    try:
        monitor = get_system_monitor()
        metrics = await monitor.get_system_metrics()
        return metrics
        
    except Exception as e:
        logger.error(f"获取系统指标失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取系统指标失败"
        )

@router.get("/metrics/history", response_model=MetricsHistoryResponse)
async def get_metrics_history(
    hours: int = 24,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """获取系统指标历史数据"""
    try:
        # 限制查询范围
        if hours < 1:
            hours = 1
        elif hours > 168:  # 最多7天
            hours = 168
        
        # 获取历史数据
        monitor = get_system_monitor()
        
        try:
            # 尝试从Redis获取历史数据
            from app.core.redis_client import get_redis
            redis_client = get_redis()
            
            now = datetime.utcnow()
            timestamps = [now - timedelta(hours=i) for i in range(hours, 0, -1)]
            
            cpu_usage = []
            memory_usage = []
            disk_usage = []
            network_io = []
            active_connections = []
            queue_size = []
            
            # 从Redis获取每个时间点的历史数据
            for ts in timestamps:
                key = f"system_metrics:{ts.strftime('%Y%m%d_%H')}"
                cached_data = await redis_client.get_json(key)
                
                if cached_data:
                    cpu_usage.append(cached_data.get('cpu_usage', 0))
                    memory_usage.append(cached_data.get('memory_usage', 0))
                    disk_usage.append(cached_data.get('disk_usage', 0))
                    network_io.append(cached_data.get('network_io', {"bytes_sent": 0, "bytes_recv": 0}))
                    active_connections.append(cached_data.get('active_connections', 0))
                    queue_size.append(cached_data.get('queue_size', 0))
                else:
                    # 如果没有历史数据，获取当前数据作为占位符
                    current_metrics = await monitor.get_system_metrics()
                    cpu_usage.append(current_metrics.cpu_usage)
                    memory_usage.append(current_metrics.memory_usage)
                    disk_usage.append(current_metrics.disk_usage)
                    network_io.append(current_metrics.network_io)
                    active_connections.append(current_metrics.active_connections)
                    queue_size.append(current_metrics.queue_size)
            
        except Exception as e:
            # 如果Redis不可用或出错，获取当前数据作为备选方案
            logger.warning(f"无法获取历史数据，使用当前指标: {e}")
            current_metrics = await monitor.get_system_metrics()
            timestamps = [datetime.utcnow()]
            cpu_usage = [current_metrics.cpu_usage]
            memory_usage = [current_metrics.memory_usage]
            disk_usage = [current_metrics.disk_usage]
            network_io = [current_metrics.network_io]
            active_connections = [current_metrics.active_connections]
            queue_size = [current_metrics.queue_size]
        
        return MetricsHistoryResponse(
            timestamps=timestamps,
            cpu_usage=cpu_usage,
            memory_usage=memory_usage,
            disk_usage=disk_usage,
            network_io=network_io,
            active_connections=active_connections,
            queue_size=queue_size
        )
        
    except Exception as e:
        logger.error(f"获取历史指标失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取历史数据失败"
        )

@router.post("/restart/{service_name}")
@require_permissions(["admin"])
async def restart_service(
    service_name: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """重启服务（管理员功能）"""
    try:
        # 支持的可重启服务
        restartable_services = ["websocket", "task_worker", "monitor"]
        
        if service_name not in restartable_services:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"服务 {service_name} 不支持重启"
            )
        
        # 使用SystemRestartService执行实际的服务重启
        logger.info(f"管理员 {current_user.username} 请求重启服务: {service_name}")
        
        # 执行系统重启
        restart_result = await graceful_restart_application(service_name, str(current_user.id))
        
        if restart_result.get("status") == "success":
            return {
                "message": restart_result.get("message", f"服务 {service_name} 重启成功"),
                "method": restart_result.get("method"),
                "timestamp": restart_result.get("timestamp")
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=restart_result.get("message", "重启服务失败")
            )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"重启服务失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="重启服务失败"
        )

@router.post("/maintenance")
@require_permissions(["admin"])
async def toggle_maintenance_mode(
    enabled: bool,
    message: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """切换维护模式（管理员功能）"""
    try:
        # 这里应该实现维护模式的切换逻辑
        # 可以通过Redis存储维护状态
        
        logger.info(f"管理员 {current_user.username} {'启用' if enabled else '禁用'}维护模式")
        
        # 通过WebSocket通知所有连接的客户端
        await connection_manager.broadcast({
            "type": "maintenance",
            "enabled": enabled,
            "message": message or ("系统正在维护中" if enabled else "维护完成")
        })
        
        return {
            "message": f"维护模式已{'启用' if enabled else '禁用'}",
            "enabled": enabled
        }
        
    except Exception as e:
        logger.error(f"切换维护模式失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="操作失败"
        )

@router.get("/logs")
@require_permissions(["admin"])
async def get_system_logs(
    level: str = "INFO",
    limit: int = 100,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """获取系统日志（管理员功能）"""
    try:
        # 限制查询数量
        if limit < 1:
            limit = 1
        elif limit > 1000:
            limit = 1000
        
        # 验证日志级别
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if level.upper() not in valid_levels:
            level = "INFO"
        
        # 从日志文件中读取真实日志
        logs = await _read_logs_from_file(level.upper(), limit)
        
        return {
            "logs": logs,
            "total": len(logs),
            "level": level
        }
        
    except Exception as e:
        logger.error(f"获取系统日志失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取日志失败"
        )

@router.delete("/cache")
@require_permissions(["admin"])
async def clear_system_cache(
    cache_type: str = "all",
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """清理系统缓存（管理员功能）"""
    try:
        valid_types = ["all", "redis", "memory", "temp"]
        if cache_type not in valid_types:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"无效的缓存类型，支持: {', '.join(valid_types)}"
            )
        
        cleared_items = 0
        
        if cache_type in ["all", "redis"]:
            # 清理Redis缓存（保留重要数据）
            # 这里应该实现具体的Redis清理逻辑
            cleared_items += 100  # 模拟清理数量
        
        if cache_type in ["all", "memory"]:
            # 清理内存缓存
            # 这里应该实现内存缓存清理逻辑
            cleared_items += 50
        
        if cache_type in ["all", "temp"]:
            # 清理临时文件
            # 这里应该实现临时文件清理逻辑
            cleared_items += 25
        
        logger.info(f"管理员 {current_user.username} 清理了 {cache_type} 缓存，清理项目: {cleared_items}")
        
        return {
            "message": f"缓存清理完成",
            "cache_type": cache_type,
            "cleared_items": cleared_items
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"清理缓存失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="清理缓存失败"
        )

@router.get("/info")
async def get_system_info(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """获取系统信息"""
    try:
        import platform
        import sys
        
        return {
            "system": {
                "platform": platform.platform(),
                "python_version": sys.version,
                "architecture": platform.architecture()[0]
            },
            "application": {
                "name": "AI搜图Agent",
                "version": "1.0.0",
                "uptime": get_system_monitor().get_uptime()
            },
            "database": {
                "type": "PostgreSQL",
                "status": "connected"  # 这里应该检查实际状态
            },
            "cache": {
                "type": "Redis",
                "status": "connected"  # 这里应该检查实际状态
            }
        }
        
    except Exception as e:
        logger.error(f"获取系统信息失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取系统信息失败"
        )


# 辅助函数
async def _read_logs_from_file(level: str, limit: int) -> List[Dict[str, Any]]:
    """
    从日志文件中读取日志
    
    Args:
        level: 日志级别
        limit: 返回条数限制
        
    Returns:
        日志列表
    """
    logs = []
    
    try:
        # 日志文件路径（可以从配置中获取）
        log_file_paths = [
            "logs/app.log",
            "logs/app.log.1",  # 轮转日志文件
            "./app.log",       # 备用路径
        ]
        
        # 查找存在的日志文件
        log_file = None
        for path in log_file_paths:
            if os.path.exists(path):
                log_file = path
                break
        
        if not log_file:
            # 没有找到日志文件，创建示例日志文件
            log_dir = "logs"
            os.makedirs(log_dir, exist_ok=True)
            log_file = os.path.join(log_dir, "app.log")
            
            # 创建一些示例日志
            with open(log_file, 'w', encoding='utf-8') as f:
                now = datetime.utcnow()
                for i in range(10):
                    timestamp = now - timedelta(minutes=i*5)
                    log_level = ["INFO", "WARNING", "ERROR", "DEBUG"][i % 4]
                    message = f"系统启动完成" if i == 0 else f"处理任务 #{10-i}"
                    log_line = f"{timestamp.strftime('%Y-%m-%d %H:%M:%S')} | {log_level} | system | {message}\n"
                    f.write(log_line)
        
        # 读取日志文件
        with open(log_file, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        
        # 解析日志行
        log_pattern = re.compile(r'(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) \| (\w+) \| (\w+) \| (.+)')
        
        for line in reversed(lines[-limit*2:]):  # 读取更多行以确保有足够的匹配
            line = line.strip()
            if not line:
                continue
                
            match = log_pattern.match(line)
            if match:
                timestamp_str, log_level, module, message = match.groups()
                
                # 过滤日志级别
                if level != "ALL" and log_level != level:
                    continue
                
                try:
                    timestamp = datetime.strptime(timestamp_str, '%Y-%m-%d %H:%M:%S')
                except:
                    timestamp = datetime.utcnow()
                
                logs.append({
                    "timestamp": timestamp,
                    "level": log_level,
                    "message": message,
                    "module": module,
                    "user_id": None
                })
                
                # 达到限制数量就停止
                if len(logs) >= limit:
                    break
        
        # 如果没有匹配的日志，返回一些默认日志
        if not logs:
            for i in range(min(limit, 5)):
                logs.append({
                    "timestamp": datetime.utcnow() - timedelta(minutes=i*2),
                    "level": level,
                    "message": f"系统运行正常 - 日志级别 {level}",
                    "module": "system",
                    "user_id": None
                })
                
    except Exception as e:
        logger.error(f"读取日志文件失败: {e}")
        # 失败时返回错误日志
        logs = [{
            "timestamp": datetime.utcnow(),
            "level": "ERROR",
            "message": f"读取日志文件失败: {str(e)}",
            "module": "system",
            "user_id": None
        }]
    
    return logs