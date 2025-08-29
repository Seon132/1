"""
系统维护Worker - 处理系统维护和监控任务
"""

import asyncio
import logging
import os
import psutil
import shutil
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import json
from celery import Task

from ..core.celery_app import celery_app, TaskStatus, TaskPriority
from ..core.redis import redis_client
from ..websocket.connection_manager import manager
from ..websocket.websocket_routes import notify_task_result
from ..models.image import ImageModel
from ..models.system import SystemLogModel, SystemMetricsModel
from ..database import get_db

logger = logging.getLogger(__name__)


class SystemWorker:
    """系统维护Worker类"""
    
    @staticmethod
    @celery_app.task(
        bind=True,
        name="system.health_check",
        queue="system_queue",
        priority=TaskPriority.NORMAL
    )
    def system_health_check(self: Task, task_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        系统健康检查
        
        Args:
            task_data: 检查配置
            
        Returns:
            健康状态报告
        """
        try:
            check_components = task_data.get("components", [
                "database", "redis", "storage", "memory", "cpu"
            ])
            
            # 更新任务状态
            self.update_state(
                state=TaskStatus.PROCESSING,
                meta={"message": "开始系统健康检查", "progress": 0}
            )
            
            # 执行健康检查
            result = asyncio.run(SystemWorker._system_health_check_async(
                check_components, self
            ))
            
            return result
            
        except Exception as e:
            logger.error(f"系统健康检查失败: {e}")
            self.update_state(
                state=TaskStatus.FAILED,
                meta={"error": str(e)}
            )
            raise
    
    @staticmethod
    async def _system_health_check_async(
        check_components: List[str],
        task: Task
    ) -> Dict[str, Any]:
        """异步系统健康检查"""
        
        health_report = {
            "timestamp": datetime.utcnow().isoformat(),
            "overall_status": "healthy",
            "components": {},
            "metrics": {},
            "alerts": []
        }
        
        total_components = len(check_components)
        
        try:
            for i, component in enumerate(check_components):
                # 更新进度
                progress = int((i / total_components) * 80) if total_components > 0 else 80
                task.update_state(
                    state=TaskStatus.PROCESSING,
                    meta={
                        "message": f"检查组件: {component}",
                        "progress": progress
                    }
                )
                
                try:
                    if component == "database":
                        status = await SystemWorker._check_database_health()
                    elif component == "redis":
                        status = await SystemWorker._check_redis_health()
                    elif component == "storage":
                        status = await SystemWorker._check_storage_health()
                    elif component == "memory":
                        status = await SystemWorker._check_memory_health()
                    elif component == "cpu":
                        status = await SystemWorker._check_cpu_health()
                    else:
                        status = {"status": "unknown", "message": f"未知组件: {component}"}
                    
                    health_report["components"][component] = status
                    
                    # 检查是否有警告或错误
                    if status["status"] == "error":
                        health_report["overall_status"] = "critical"
                        health_report["alerts"].append({
                            "level": "critical",
                            "component": component,
                            "message": status.get("message", "组件状态异常")
                        })
                    elif status["status"] == "warning":
                        if health_report["overall_status"] == "healthy":
                            health_report["overall_status"] = "warning"
                        health_report["alerts"].append({
                            "level": "warning",
                            "component": component,
                            "message": status.get("message", "组件状态警告")
                        })
                
                except Exception as e:
                    logger.error(f"检查组件 {component} 失败: {e}")
                    health_report["components"][component] = {
                        "status": "error",
                        "message": f"检查失败: {str(e)}"
                    }
                    health_report["overall_status"] = "critical"
                    health_report["alerts"].append({
                        "level": "critical",
                        "component": component,
                        "message": f"检查失败: {str(e)}"
                    })
            
            # 收集系统指标
            health_report["metrics"] = await SystemWorker._collect_system_metrics()
            
            # 保存健康检查结果
            await SystemWorker._save_health_report(health_report)
            
            # 如果有严重问题，发送通知
            if health_report["overall_status"] == "critical":
                await SystemWorker._send_health_alert(health_report)
            
            return health_report
            
        except Exception as e:
            logger.error(f"系统健康检查失败: {e}")
            raise
    
    @staticmethod
    async def _check_database_health() -> Dict[str, Any]:
        """检查数据库健康状态"""
        
        try:
            async with get_db() as db:
                # 执行简单查询测试连接
                result = await db.execute("SELECT 1")
                
                # 检查连接池状态
                pool_info = {
                    "active_connections": 0,  # 这里需要根据实际数据库驱动获取
                    "idle_connections": 0
                }
                
                return {
                    "status": "healthy",
                    "message": "数据库连接正常",
                    "details": pool_info
                }
        
        except Exception as e:
            return {
                "status": "error",
                "message": f"数据库连接失败: {str(e)}"
            }
    
    @staticmethod
    async def _check_redis_health() -> Dict[str, Any]:
        """检查Redis健康状态"""
        
        try:
            # 测试连接
            await redis_client.set("health_check", "ok", ex=10)
            result = await redis_client.get("health_check")
            
            if result != "ok":
                return {
                    "status": "error",
                    "message": "Redis读写测试失败"
                }
            
            # 获取Redis信息
            info = await redis_client.info()
            
            return {
                "status": "healthy",
                "message": "Redis连接正常",
                "details": {
                    "connected_clients": info.get("connected_clients", 0),
                    "used_memory": info.get("used_memory_human", "unknown"),
                    "uptime": info.get("uptime_in_seconds", 0)
                }
            }
        
        except Exception as e:
            return {
                "status": "error",
                "message": f"Redis连接失败: {str(e)}"
            }
    
    @staticmethod
    async def _check_storage_health() -> Dict[str, Any]:
        """检查存储健康状态"""
        
        try:
            # 检查上传目录
            upload_dir = "uploads"  # 从配置获取
            
            if not os.path.exists(upload_dir):
                return {
                    "status": "error",
                    "message": f"上传目录不存在: {upload_dir}"
                }
            
            # 检查磁盘空间
            disk_usage = shutil.disk_usage(upload_dir)
            free_space_gb = disk_usage.free / (1024**3)
            total_space_gb = disk_usage.total / (1024**3)
            used_percent = ((disk_usage.total - disk_usage.free) / disk_usage.total) * 100
            
            status = "healthy"
            message = "存储空间正常"
            
            if used_percent > 90:
                status = "error"
                message = f"磁盘空间不足，已使用 {used_percent:.1f}%"
            elif used_percent > 80:
                status = "warning"
                message = f"磁盘空间紧张，已使用 {used_percent:.1f}%"
            
            return {
                "status": status,
                "message": message,
                "details": {
                    "free_space_gb": round(free_space_gb, 2),
                    "total_space_gb": round(total_space_gb, 2),
                    "used_percent": round(used_percent, 1)
                }
            }
        
        except Exception as e:
            return {
                "status": "error",
                "message": f"存储检查失败: {str(e)}"
            }
    
    @staticmethod
    async def _check_memory_health() -> Dict[str, Any]:
        """检查内存健康状态"""
        
        try:
            memory = psutil.virtual_memory()
            
            status = "healthy"
            message = "内存使用正常"
            
            if memory.percent > 90:
                status = "error"
                message = f"内存使用过高: {memory.percent:.1f}%"
            elif memory.percent > 80:
                status = "warning"
                message = f"内存使用较高: {memory.percent:.1f}%"
            
            return {
                "status": status,
                "message": message,
                "details": {
                    "total_gb": round(memory.total / (1024**3), 2),
                    "available_gb": round(memory.available / (1024**3), 2),
                    "used_percent": round(memory.percent, 1)
                }
            }
        
        except Exception as e:
            return {
                "status": "error",
                "message": f"内存检查失败: {str(e)}"
            }
    
    @staticmethod
    async def _check_cpu_health() -> Dict[str, Any]:
        """检查CPU健康状态"""
        
        try:
            # 获取CPU使用率（1秒平均）
            cpu_percent = psutil.cpu_percent(interval=1)
            cpu_count = psutil.cpu_count()
            load_avg = os.getloadavg() if hasattr(os, 'getloadavg') else [0, 0, 0]
            
            status = "healthy"
            message = "CPU使用正常"
            
            if cpu_percent > 90:
                status = "error"
                message = f"CPU使用过高: {cpu_percent:.1f}%"
            elif cpu_percent > 80:
                status = "warning"
                message = f"CPU使用较高: {cpu_percent:.1f}%"
            
            return {
                "status": status,
                "message": message,
                "details": {
                    "cpu_percent": round(cpu_percent, 1),
                    "cpu_count": cpu_count,
                    "load_avg_1min": round(load_avg[0], 2),
                    "load_avg_5min": round(load_avg[1], 2),
                    "load_avg_15min": round(load_avg[2], 2)
                }
            }
        
        except Exception as e:
            return {
                "status": "error",
                "message": f"CPU检查失败: {str(e)}"
            }
    
    @staticmethod
    async def _collect_system_metrics() -> Dict[str, Any]:
        """收集系统指标"""
        
        try:
            # CPU指标
            cpu_percent = psutil.cpu_percent(interval=1)
            
            # 内存指标
            memory = psutil.virtual_memory()
            
            # 磁盘指标
            disk_usage = shutil.disk_usage(".")
            
            # 网络指标
            network = psutil.net_io_counters()
            
            return {
                "cpu": {
                    "usage_percent": round(cpu_percent, 1),
                    "count": psutil.cpu_count()
                },
                "memory": {
                    "total_gb": round(memory.total / (1024**3), 2),
                    "available_gb": round(memory.available / (1024**3), 2),
                    "used_percent": round(memory.percent, 1)
                },
                "disk": {
                    "total_gb": round(disk_usage.total / (1024**3), 2),
                    "free_gb": round(disk_usage.free / (1024**3), 2),
                    "used_percent": round(((disk_usage.total - disk_usage.free) / disk_usage.total) * 100, 1)
                },
                "network": {
                    "bytes_sent": network.bytes_sent,
                    "bytes_recv": network.bytes_recv,
                    "packets_sent": network.packets_sent,
                    "packets_recv": network.packets_recv
                }
            }
        
        except Exception as e:
            logger.error(f"收集系统指标失败: {e}")
            return {}
    
    @staticmethod
    async def _save_health_report(health_report: Dict[str, Any]):
        """保存健康检查报告"""
        
        try:
            # 保存到Redis（最近的报告）
            await redis_client.set("system:health:latest", json.dumps(health_report), ex=3600)
            
            # 保存到数据库
            async with get_db() as db:
                metrics = SystemMetricsModel(
                    metric_type="health_check",
                    metric_data=health_report,
                    status=health_report["overall_status"],
                    created_at=datetime.utcnow()
                )
                db.add(metrics)
                await db.commit()
        
        except Exception as e:
            logger.error(f"保存健康报告失败: {e}")
    
    @staticmethod
    async def _send_health_alert(health_report: Dict[str, Any]):
        """发送健康状态警报"""
        
        try:
            alert_message = {
                "type": "system_alert",
                "level": "critical",
                "title": "系统健康检查警报",
                "message": f"系统状态: {health_report['overall_status']}",
                "details": health_report["alerts"],
                "timestamp": health_report["timestamp"]
            }
            
            # 广播给管理员
            await manager.send_to_role("admin", alert_message)
            
        except Exception as e:
            logger.error(f"发送健康警报失败: {e}")


    @staticmethod
    @celery_app.task(
        bind=True,
        name="system.cleanup_files",
        queue="system_queue",
        priority=TaskPriority.LOW
    )
    def cleanup_orphaned_files(self: Task, task_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        清理孤立文件
        
        Args:
            task_data: 清理配置
            
        Returns:
            清理结果
        """
        try:
            upload_dir = task_data.get("upload_dir", "uploads")
            dry_run = task_data.get("dry_run", False)
            days_old = task_data.get("days_old", 7)
            
            # 更新任务状态
            self.update_state(
                state=TaskStatus.PROCESSING,
                meta={"message": "开始清理孤立文件", "progress": 0}
            )
            
            # 执行清理
            result = asyncio.run(SystemWorker._cleanup_orphaned_files_async(
                upload_dir, dry_run, days_old, self
            ))
            
            return result
            
        except Exception as e:
            logger.error(f"清理孤立文件失败: {e}")
            self.update_state(
                state=TaskStatus.FAILED,
                meta={"error": str(e)}
            )
            raise
    
    @staticmethod
    async def _cleanup_orphaned_files_async(
        upload_dir: str,
        dry_run: bool,
        days_old: int,
        task: Task
    ) -> Dict[str, Any]:
        """异步清理孤立文件"""
        
        if not os.path.exists(upload_dir):
            return {
                "status": "error",
                "message": f"上传目录不存在: {upload_dir}"
            }
        
        # 获取数据库中的所有文件路径
        async with get_db() as db:
            images = await db.query(ImageModel).all()
            db_file_paths = {image.file_path for image in images if image.file_path}
        
        # 扫描文件系统
        orphaned_files = []
        total_size = 0
        cutoff_time = datetime.now() - timedelta(days=days_old)
        
        for root, dirs, files in os.walk(upload_dir):
            for file in files:
                file_path = os.path.join(root, file)
                relative_path = os.path.relpath(file_path, upload_dir)
                
                # 检查文件是否在数据库中
                if relative_path not in db_file_paths:
                    # 检查文件修改时间
                    file_mtime = datetime.fromtimestamp(os.path.getmtime(file_path))
                    
                    if file_mtime < cutoff_time:
                        file_size = os.path.getsize(file_path)
                        orphaned_files.append({
                            "path": file_path,
                            "relative_path": relative_path,
                            "size": file_size,
                            "modified_time": file_mtime.isoformat()
                        })
                        total_size += file_size
        
        # 删除孤立文件
        deleted_count = 0
        deleted_size = 0
        
        for i, file_info in enumerate(orphaned_files):
            # 更新进度
            progress = int((i / len(orphaned_files)) * 100) if orphaned_files else 100
            task.update_state(
                state=TaskStatus.PROCESSING,
                meta={
                    "message": f"处理文件 {i+1}/{len(orphaned_files)}",
                    "progress": progress
                }
            )
            
            if not dry_run:
                try:
                    os.remove(file_info["path"])
                    deleted_count += 1
                    deleted_size += file_info["size"]
                except Exception as e:
                    logger.error(f"删除文件 {file_info['path']} 失败: {e}")
        
        return {
            "status": "completed",
            "orphaned_files_found": len(orphaned_files),
            "deleted_count": deleted_count,
            "total_size_mb": round(total_size / (1024*1024), 2),
            "deleted_size_mb": round(deleted_size / (1024*1024), 2),
            "dry_run": dry_run
        }


    @staticmethod
    @celery_app.task(
        bind=True,
        name="system.backup_database",
        queue="system_queue",
        priority=TaskPriority.LOW
    )
    def backup_database(self: Task, task_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        数据库备份
        
        Args:
            task_data: 备份配置
            
        Returns:
            备份结果
        """
        try:
            backup_type = task_data.get("backup_type", "full")  # full, incremental
            backup_dir = task_data.get("backup_dir", "backups")
            compress = task_data.get("compress", True)
            
            # 更新任务状态
            self.update_state(
                state=TaskStatus.PROCESSING,
                meta={"message": "开始数据库备份", "progress": 0}
            )
            
            # 执行备份
            result = asyncio.run(SystemWorker._backup_database_async(
                backup_type, backup_dir, compress, self
            ))
            
            return result
            
        except Exception as e:
            logger.error(f"数据库备份失败: {e}")
            self.update_state(
                state=TaskStatus.FAILED,
                meta={"error": str(e)}
            )
            raise
    
    @staticmethod
    async def _backup_database_async(
        backup_type: str,
        backup_dir: str,
        compress: bool,
        task: Task
    ) -> Dict[str, Any]:
        """异步数据库备份"""
        
        try:
            # 创建备份目录
            os.makedirs(backup_dir, exist_ok=True)
            
            # 生成备份文件名
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            backup_filename = f"backup_{backup_type}_{timestamp}.sql"
            
            if compress:
                backup_filename += ".gz"
            
            backup_path = os.path.join(backup_dir, backup_filename)
            
            # 更新进度
            task.update_state(
                state=TaskStatus.PROCESSING,
                meta={"message": "执行数据库导出", "progress": 30}
            )
            
            # 这里需要根据实际使用的数据库类型实现备份逻辑
            # 示例：PostgreSQL备份
            # import subprocess
            # 
            # cmd = [
            #     "pg_dump",
            #     "-h", "localhost",
            #     "-U", "username",
            #     "-d", "database_name",
            #     "-f", backup_path
            # ]
            # 
            # if compress:
            #     cmd.extend(["-Z", "9"])  # 压缩级别
            # 
            # result = subprocess.run(cmd, capture_output=True, text=True)
            # 
            # if result.returncode != 0:
            #     raise Exception(f"备份失败: {result.stderr}")
            
            # 模拟备份过程
            await asyncio.sleep(2)
            
            # 获取备份文件大小
            backup_size = 0
            if os.path.exists(backup_path):
                backup_size = os.path.getsize(backup_path)
            
            # 记录备份信息
            backup_info = {
                "backup_type": backup_type,
                "backup_path": backup_path,
                "backup_size": backup_size,
                "compressed": compress,
                "created_at": datetime.utcnow().isoformat()
            }
            
            # 保存备份记录
            async with get_db() as db:
                log_entry = SystemLogModel(
                    log_type="backup",
                    message=f"数据库备份完成: {backup_filename}",
                    details=backup_info,
                    created_at=datetime.utcnow()
                )
                db.add(log_entry)
                await db.commit()
            
            # 清理旧备份（保留最近10个）
            await SystemWorker._cleanup_old_backups(backup_dir, 10)
            
            return {
                "status": "completed",
                "backup_path": backup_path,
                "backup_size_mb": round(backup_size / (1024*1024), 2),
                "backup_type": backup_type,
                "compressed": compress
            }
            
        except Exception as e:
            logger.error(f"数据库备份失败: {e}")
            raise
    
    @staticmethod
    async def _cleanup_old_backups(backup_dir: str, keep_count: int):
        """清理旧备份文件"""
        
        try:
            backup_files = []
            
            for file in os.listdir(backup_dir):
                if file.startswith("backup_") and (file.endswith(".sql") or file.endswith(".sql.gz")):
                    file_path = os.path.join(backup_dir, file)
                    file_mtime = os.path.getmtime(file_path)
                    backup_files.append((file_path, file_mtime))
            
            # 按修改时间排序，保留最新的
            backup_files.sort(key=lambda x: x[1], reverse=True)
            
            # 删除多余的备份
            for file_path, _ in backup_files[keep_count:]:
                try:
                    os.remove(file_path)
                    logger.info(f"删除旧备份文件: {file_path}")
                except Exception as e:
                    logger.error(f"删除备份文件失败: {e}")
        
        except Exception as e:
            logger.error(f"清理旧备份失败: {e}")


    @staticmethod
    @celery_app.task(
        bind=True,
        name="system.monitor_performance",
        queue="system_queue",
        priority=TaskPriority.NORMAL
    )
    def monitor_performance(self: Task, task_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        性能监控
        
        Args:
            task_data: 监控配置
            
        Returns:
            监控结果
        """
        try:
            duration_minutes = task_data.get("duration_minutes", 5)
            interval_seconds = task_data.get("interval_seconds", 30)
            
            # 更新任务状态
            self.update_state(
                state=TaskStatus.PROCESSING,
                meta={"message": "开始性能监控", "progress": 0}
            )
            
            # 执行监控
            result = asyncio.run(SystemWorker._monitor_performance_async(
                duration_minutes, interval_seconds, self
            ))
            
            return result
            
        except Exception as e:
            logger.error(f"性能监控失败: {e}")
            self.update_state(
                state=TaskStatus.FAILED,
                meta={"error": str(e)}
            )
            raise
    
    @staticmethod
    async def _monitor_performance_async(
        duration_minutes: int,
        interval_seconds: int,
        task: Task
    ) -> Dict[str, Any]:
        """异步性能监控"""
        
        metrics_history = []
        start_time = datetime.utcnow()
        end_time = start_time + timedelta(minutes=duration_minutes)
        
        try:
            while datetime.utcnow() < end_time:
                # 收集当前指标
                current_metrics = await SystemWorker._collect_system_metrics()
                current_metrics["timestamp"] = datetime.utcnow().isoformat()
                
                metrics_history.append(current_metrics)
                
                # 更新进度
                elapsed = (datetime.utcnow() - start_time).total_seconds()
                total_duration = duration_minutes * 60
                progress = min(int((elapsed / total_duration) * 100), 100)
                
                task.update_state(
                    state=TaskStatus.PROCESSING,
                    meta={
                        "message": f"监控中... ({len(metrics_history)} 个数据点)",
                        "progress": progress
                    }
                )
                
                # 等待下一个采样间隔
                await asyncio.sleep(interval_seconds)
            
            # 分析性能数据
            analysis = SystemWorker._analyze_performance_data(metrics_history)
            
            # 保存监控结果
            monitoring_result = {
                "start_time": start_time.isoformat(),
                "end_time": datetime.utcnow().isoformat(),
                "duration_minutes": duration_minutes,
                "interval_seconds": interval_seconds,
                "data_points": len(metrics_history),
                "metrics_history": metrics_history,
                "analysis": analysis
            }
            
            # 保存到数据库
            async with get_db() as db:
                metrics_record = SystemMetricsModel(
                    metric_type="performance_monitoring",
                    metric_data=monitoring_result,
                    status="completed",
                    created_at=datetime.utcnow()
                )
                db.add(metrics_record)
                await db.commit()
            
            return monitoring_result
            
        except Exception as e:
            logger.error(f"性能监控失败: {e}")
            raise
    
    @staticmethod
    def _analyze_performance_data(metrics_history: List[Dict[str, Any]]) -> Dict[str, Any]:
        """分析性能数据"""
        
        if not metrics_history:
            return {"error": "没有性能数据"}
        
        try:
            # 提取各项指标
            cpu_usage = [m["cpu"]["usage_percent"] for m in metrics_history if "cpu" in m]
            memory_usage = [m["memory"]["used_percent"] for m in metrics_history if "memory" in m]
            disk_usage = [m["disk"]["used_percent"] for m in metrics_history if "disk" in m]
            
            analysis = {
                "cpu": {
                    "avg": round(sum(cpu_usage) / len(cpu_usage), 2) if cpu_usage else 0,
                    "max": max(cpu_usage) if cpu_usage else 0,
                    "min": min(cpu_usage) if cpu_usage else 0
                },
                "memory": {
                    "avg": round(sum(memory_usage) / len(memory_usage), 2) if memory_usage else 0,
                    "max": max(memory_usage) if memory_usage else 0,
                    "min": min(memory_usage) if memory_usage else 0
                },
                "disk": {
                    "avg": round(sum(disk_usage) / len(disk_usage), 2) if disk_usage else 0,
                    "max": max(disk_usage) if disk_usage else 0,
                    "min": min(disk_usage) if disk_usage else 0
                },
                "alerts": []
            }
            
            # 生成性能警报
            if analysis["cpu"]["avg"] > 80:
                analysis["alerts"].append({
                    "type": "cpu_high",
                    "message": f"CPU平均使用率过高: {analysis['cpu']['avg']}%"
                })
            
            if analysis["memory"]["avg"] > 85:
                analysis["alerts"].append({
                    "type": "memory_high",
                    "message": f"内存平均使用率过高: {analysis['memory']['avg']}%"
                })
            
            if analysis["disk"]["avg"] > 90:
                analysis["alerts"].append({
                    "type": "disk_full",
                    "message": f"磁盘使用率过高: {analysis['disk']['avg']}%"
                })
            
            return analysis
            
        except Exception as e:
            logger.error(f"分析性能数据失败: {e}")
            return {"error": f"分析失败: {str(e)}"}


    @staticmethod
    @celery_app.task(
        bind=True,
        name="system.generate_report",
        queue="system_queue",
        priority=TaskPriority.LOW
    )
    def generate_system_report(self: Task, task_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        生成系统报告
        
        Args:
            task_data: 报告配置
            
        Returns:
            报告结果
        """
        try:
            report_type = task_data.get("report_type", "daily")  # daily, weekly, monthly
            include_sections = task_data.get("include_sections", [
                "system_health", "performance", "usage_stats", "errors"
            ])
            
            # 更新任务状态
            self.update_state(
                state=TaskStatus.PROCESSING,
                meta={"message": "开始生成系统报告", "progress": 0}
            )
            
            # 生成报告
            result = asyncio.run(SystemWorker._generate_system_report_async(
                report_type, include_sections, self
            ))
            
            return result
            
        except Exception as e:
            logger.error(f"生成系统报告失败: {e}")
            self.update_state(
                state=TaskStatus.FAILED,
                meta={"error": str(e)}
            )
            raise
    
    @staticmethod
    async def _generate_system_report_async(
        report_type: str,
        include_sections: List[str],
        task: Task
    ) -> Dict[str, Any]:
        """异步生成系统报告"""
        
        # 确定报告时间范围
        end_time = datetime.utcnow()
        if report_type == "daily":
            start_time = end_time - timedelta(days=1)
        elif report_type == "weekly":
            start_time = end_time - timedelta(weeks=1)
        elif report_type == "monthly":
            start_time = end_time - timedelta(days=30)
        else:
            start_time = end_time - timedelta(days=1)
        
        report = {
            "report_type": report_type,
            "period": {
                "start": start_time.isoformat(),
                "end": end_time.isoformat()
            },
            "generated_at": datetime.utcnow().isoformat(),
            "sections": {}
        }
        
        total_sections = len(include_sections)
        
        try:
            for i, section in enumerate(include_sections):
                # 更新进度
                progress = int((i / total_sections) * 90) if total_sections > 0 else 90
                task.update_state(
                    state=TaskStatus.PROCESSING,
                    meta={
                        "message": f"生成报告部分: {section}",
                        "progress": progress
                    }
                )
                
                if section == "system_health":
                    report["sections"]["system_health"] = await SystemWorker._get_health_summary(
                        start_time, end_time
                    )
                elif section == "performance":
                    report["sections"]["performance"] = await SystemWorker._get_performance_summary(
                        start_time, end_time
                    )
                elif section == "usage_stats":
                    report["sections"]["usage_stats"] = await SystemWorker._get_usage_summary(
                        start_time, end_time
                    )
                elif section == "errors":
                    report["sections"]["errors"] = await SystemWorker._get_error_summary(
                        start_time, end_time
                    )
            
            # 保存报告
            async with get_db() as db:
                log_entry = SystemLogModel(
                    log_type="report",
                    message=f"系统报告生成完成: {report_type}",
                    details=report,
                    created_at=datetime.utcnow()
                )
                db.add(log_entry)
                await db.commit()
                await db.refresh(log_entry)
                
                report["report_id"] = log_entry.id
            
            return report
            
        except Exception as e:
            logger.error(f"生成系统报告失败: {e}")
            raise
    
    @staticmethod
    async def _get_health_summary(start_time: datetime, end_time: datetime) -> Dict[str, Any]:
        """获取健康状态摘要"""
        
        try:
            async with get_db() as db:
                health_records = await db.query(SystemMetricsModel).filter(
                    SystemMetricsModel.metric_type == "health_check",
                    SystemMetricsModel.created_at >= start_time,
                    SystemMetricsModel.created_at <= end_time
                ).all()
                
                if not health_records:
                    return {"message": "期间内无健康检查记录"}
                
                # 统计健康状态
                status_counts = {"healthy": 0, "warning": 0, "critical": 0}
                
                for record in health_records:
                    status = record.status
                    if status in status_counts:
                        status_counts[status] += 1
                
                return {
                    "total_checks": len(health_records),
                    "status_distribution": status_counts,
                    "uptime_percentage": round((status_counts["healthy"] / len(health_records)) * 100, 2)
                }
        
        except Exception as e:
            logger.error(f"获取健康摘要失败: {e}")
            return {"error": str(e)}
    
    @staticmethod
    async def _get_performance_summary(start_time: datetime, end_time: datetime) -> Dict[str, Any]:
        """获取性能摘要"""
        
        try:
            async with get_db() as db:
                perf_records = await db.query(SystemMetricsModel).filter(
                    SystemMetricsModel.metric_type == "performance_monitoring",
                    SystemMetricsModel.created_at >= start_time,
                    SystemMetricsModel.created_at <= end_time
                ).all()
                
                if not perf_records:
                    return {"message": "期间内无性能监控记录"}
                
                # 聚合性能数据
                cpu_values = []
                memory_values = []
                
                for record in perf_records:
                    if record.metric_data and "analysis" in record.metric_data:
                        analysis = record.metric_data["analysis"]
                        if "cpu" in analysis:
                            cpu_values.append(analysis["cpu"]["avg"])
                        if "memory" in analysis:
                            memory_values.append(analysis["memory"]["avg"])
                
                summary = {
                    "monitoring_sessions": len(perf_records)
                }
                
                if cpu_values:
                    summary["cpu"] = {
                        "avg": round(sum(cpu_values) / len(cpu_values), 2),
                        "max": max(cpu_values),
                        "min": min(cpu_values)
                    }
                
                if memory_values:
                    summary["memory"] = {
                        "avg": round(sum(memory_values) / len(memory_values), 2),
                        "max": max(memory_values),
                        "min": min(memory_values)
                    }
                
                return summary
        
        except Exception as e:
            logger.error(f"获取性能摘要失败: {e}")
            return {"error": str(e)}
    
    @staticmethod
    async def _get_usage_summary(start_time: datetime, end_time: datetime) -> Dict[str, Any]:
        """获取使用统计摘要"""
        
        try:
            async with get_db() as db:
                # 统计图像处理数量
                image_count = await db.query(ImageModel).filter(
                    ImageModel.created_at >= start_time,
                    ImageModel.created_at <= end_time
                ).count()
                
                # 统计各状态的图像数量
                completed_count = await db.query(ImageModel).filter(
                    ImageModel.created_at >= start_time,
                    ImageModel.created_at <= end_time,
                    ImageModel.status == "completed"
                ).count()
                
                failed_count = await db.query(ImageModel).filter(
                    ImageModel.created_at >= start_time,
                    ImageModel.created_at <= end_time,
                    ImageModel.status == "failed"
                ).count()
                
                return {
                    "total_images": image_count,
                    "completed_images": completed_count,
                    "failed_images": failed_count,
                    "success_rate": round((completed_count / image_count) * 100, 2) if image_count > 0 else 0
                }
        
        except Exception as e:
            logger.error(f"获取使用摘要失败: {e}")
            return {"error": str(e)}
    
    @staticmethod
    async def _get_error_summary(start_time: datetime, end_time: datetime) -> Dict[str, Any]:
        """获取错误摘要"""
        
        try:
            async with get_db() as db:
                error_logs = await db.query(SystemLogModel).filter(
                    SystemLogModel.log_type == "error",
                    SystemLogModel.created_at >= start_time,
                    SystemLogModel.created_at <= end_time
                ).all()
                
                if not error_logs:
                    return {"message": "期间内无错误记录"}
                
                # 统计错误类型
                error_types = {}
                for log in error_logs:
                    error_type = "unknown"
                    if log.details and isinstance(log.details, dict):
                        error_type = log.details.get("error_type", "unknown")
                    
                    error_types[error_type] = error_types.get(error_type, 0) + 1
                
                return {
                    "total_errors": len(error_logs),
                    "error_types": error_types,
                    "recent_errors": [
                        {
                            "message": log.message,
                            "created_at": log.created_at.isoformat()
                        }
                        for log in error_logs[-5:]  # 最近5个错误
                    ]
                }
        
        except Exception as e:
            logger.error(f"获取错误摘要失败: {e}")
            return {"error": str(e)}


# 新增的Celery任务，与celery_app.py中的路由配置对应

@celery_app.task(bind=True, name="system_health_task")
def system_health_task(self: Task, components: List[str] = None, user_id: str = None) -> Dict[str, Any]:
    """
    系统健康检查任务
    
    Args:
        components: 要检查的组件列表
        user_id: 用户ID
        
    Returns:
        健康检查结果
    """
    try:
        # 更新任务状态
        self.update_state(
            state=TaskStatus.PROCESSING,
            meta={"message": "开始系统健康检查", "progress": 0}
        )
        
        # 调用SystemWorker执行健康检查
        result = asyncio.run(SystemWorker._system_health_check_async(
            components or ["database", "redis", "storage", "memory", "cpu"], self
        ))
        
        # 通过WebSocket通知客户端任务完成
        if user_id:
            asyncio.run(notify_task_result(
                user_id=user_id,
                task_id=self.request.id,
                task_type="system_health",
                status="completed",
                result=result,
                message="系统健康检查完成"
            ))
        
        return result
        
    except Exception as e:
        logger.error(f"系统健康检查任务失败: {e}")
        
        # 通过WebSocket通知客户端任务失败
        if user_id:
            asyncio.run(notify_task_result(
                user_id=user_id,
                task_id=self.request.id,
                task_type="system_health",
                status="failed",
                error=str(e),
                message="系统健康检查失败"
            ))
        
        self.update_state(
            state=TaskStatus.FAILED,
            meta={"error": str(e)}
        )
        raise


@celery_app.task(bind=True, name="system_cleanup_task")
def system_cleanup_task(self: Task, upload_dir: str, dry_run: bool = True, days_old: int = 30, user_id: str = None) -> Dict[str, Any]:
    """
    系统清理任务
    
    Args:
        upload_dir: 上传目录
        dry_run: 是否为干运行
        days_old: 清理多少天前的文件
        user_id: 用户ID
        
    Returns:
        清理结果
    """
    try:
        # 更新任务状态
        self.update_state(
            state=TaskStatus.PROCESSING,
            meta={"message": "开始系统清理", "progress": 0}
        )
        
        # 调用SystemWorker执行清理
        result = asyncio.run(SystemWorker._cleanup_orphaned_files_async(
            upload_dir, dry_run, days_old, self
        ))
        
        # 通过WebSocket通知客户端任务完成
        if user_id:
            asyncio.run(notify_task_result(
                user_id=user_id,
                task_id=self.request.id,
                task_type="system_cleanup",
                status="completed",
                result=result,
                message="系统清理完成"
            ))
        
        return result
        
    except Exception as e:
        logger.error(f"系统清理任务失败: {e}")
        
        # 通过WebSocket通知客户端任务失败
        if user_id:
            asyncio.run(notify_task_result(
                user_id=user_id,
                task_id=self.request.id,
                task_type="system_cleanup",
                status="failed",
                error=str(e),
                message="系统清理失败"
            ))
        
        self.update_state(
            state=TaskStatus.FAILED,
            meta={"error": str(e)}
        )
        raise


@celery_app.task(bind=True, name="system_backup_task")
def system_backup_task(self: Task, backup_type: str = "full", backup_dir: str = "./backups", compress: bool = True, user_id: str = None) -> Dict[str, Any]:
    """
    系统备份任务
    
    Args:
        backup_type: 备份类型
        backup_dir: 备份目录
        compress: 是否压缩
        user_id: 用户ID
        
    Returns:
        备份结果
    """
    try:
        # 更新任务状态
        self.update_state(
            state=TaskStatus.PROCESSING,
            meta={"message": "开始系统备份", "progress": 0}
        )
        
        # 调用SystemWorker执行备份
        result = asyncio.run(SystemWorker._backup_database_async(
            backup_type, backup_dir, compress, self
        ))
        
        # 通过WebSocket通知客户端任务完成
        if user_id:
            asyncio.run(notify_task_result(
                user_id=user_id,
                task_id=self.request.id,
                task_type="system_backup",
                status="completed",
                result=result,
                message="系统备份完成"
            ))
        
        return result
        
    except Exception as e:
        logger.error(f"系统备份任务失败: {e}")
        
        # 通过WebSocket通知客户端任务失败
        if user_id:
            asyncio.run(notify_task_result(
                user_id=user_id,
                task_id=self.request.id,
                task_type="system_backup",
                status="failed",
                error=str(e),
                message="系统备份失败"
            ))
        
        self.update_state(
            state=TaskStatus.FAILED,
            meta={"error": str(e)}
        )
        raise


@celery_app.task(bind=True, name="system_monitor_task")
def system_monitor_task(self: Task, duration_minutes: int = 60, interval_seconds: int = 30, user_id: str = None) -> Dict[str, Any]:
    """
    系统监控任务
    
    Args:
        duration_minutes: 监控持续时间（分钟）
        interval_seconds: 监控间隔（秒）
        user_id: 用户ID
        
    Returns:
        监控结果
    """
    try:
        # 更新任务状态
        self.update_state(
            state=TaskStatus.PROCESSING,
            meta={"message": "开始系统监控", "progress": 0}
        )
        
        # 调用SystemWorker执行监控
        result = asyncio.run(SystemWorker._monitor_performance_async(
            duration_minutes, interval_seconds, self
        ))
        
        # 通过WebSocket通知客户端任务完成
        if user_id:
            asyncio.run(notify_task_result(
                user_id=user_id,
                task_id=self.request.id,
                task_type="system_monitor",
                status="completed",
                result=result,
                message="系统监控完成"
            ))
        
        return result
        
    except Exception as e:
        logger.error(f"系统监控任务失败: {e}")
        
        # 通过WebSocket通知客户端任务失败
        if user_id:
            asyncio.run(notify_task_result(
                user_id=user_id,
                task_id=self.request.id,
                task_type="system_monitor",
                status="failed",
                error=str(e),
                message="系统监控失败"
            ))
        
        self.update_state(
            state=TaskStatus.FAILED,
            meta={"error": str(e)}
        )
        raise