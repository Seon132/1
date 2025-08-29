import asyncio
import psutil
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from loguru import logger
import redis.asyncio as redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from .websocket_manager import connection_manager

@dataclass
class ServiceStatus:
    """服务状态数据模型"""
    name: str
    status: str  # healthy, unhealthy, unknown
    response_time: Optional[float] = None
    error_message: Optional[str] = None
    last_check: datetime = None
    metadata: Optional[Dict[str, Any]] = None
    
    def __post_init__(self):
        if self.last_check is None:
            self.last_check = datetime.now()
            
    def to_dict(self) -> dict:
        data = asdict(self)
        if self.last_check:
            data['last_check'] = self.last_check.isoformat()
        return data

@dataclass
class SystemMetrics:
    """系统指标数据模型"""
    timestamp: datetime
    cpu_usage: float
    memory_usage: float
    disk_usage: float
    network_io: Dict[str, int]
    active_connections: int
    task_queue_size: int
    error_rate: float
    
    def to_dict(self) -> dict:
        data = asdict(self)
        data['timestamp'] = self.timestamp.isoformat()
        return data

class SystemMonitor:
    """系统监控器"""
    
    def __init__(self, redis_url: str, db_session_factory):
        self.redis_url = redis_url
        self.redis_client: Optional[redis.Redis] = None
        self.db_session_factory = db_session_factory
        
        # 服务状态缓存
        self.service_status: Dict[str, ServiceStatus] = {}
        
        # 系统指标历史（内存中保存最近1小时的数据）
        self.metrics_history: List[SystemMetrics] = []
        self.max_history_size = 360  # 1小时，每10秒一个数据点
        
        # 监控配置
        self.check_interval = 10  # 检查间隔（秒）
        self.is_monitoring = False
        
        # 错误计数器
        self.error_counts: Dict[str, int] = {}
        self.error_window = timedelta(minutes=5)
        
    async def init_redis(self):
        """初始化Redis连接"""
        try:
            self.redis_client = redis.from_url(self.redis_url)
            await self.redis_client.ping()
            logger.info("SystemMonitor Redis连接初始化成功")
        except Exception as e:
            logger.error(f"SystemMonitor Redis连接初始化失败: {e}")
            
    async def start_monitoring(self):
        """启动系统监控"""
        if self.is_monitoring:
            return
            
        self.is_monitoring = True
        logger.info("启动系统监控")
        
        # 启动监控循环
        asyncio.create_task(self._monitoring_loop())
        
    async def stop_monitoring(self):
        """停止系统监控"""
        self.is_monitoring = False
        logger.info("停止系统监控")
        
    async def _monitoring_loop(self):
        """监控循环"""
        while self.is_monitoring:
            try:
                # 收集系统指标
                metrics = await self._collect_system_metrics()
                self._add_metrics_to_history(metrics)
                
                # 检查服务状态
                await self._check_all_services()
                
                # 发送WebSocket更新
                await self._send_status_update()
                
                # 清理旧数据
                await self._cleanup_old_data()
                
            except Exception as e:
                logger.error(f"监控循环错误: {e}")
                
            await asyncio.sleep(self.check_interval)
            
    async def _collect_system_metrics(self) -> SystemMetrics:
        """收集系统指标"""
        # CPU使用率
        cpu_usage = psutil.cpu_percent(interval=1)
        
        # 内存使用率
        memory = psutil.virtual_memory()
        memory_usage = memory.percent
        
        # 磁盘使用率
        disk = psutil.disk_usage('/')
        disk_usage = disk.percent
        
        # 网络IO
        network = psutil.net_io_counters()
        network_io = {
            'bytes_sent': network.bytes_sent,
            'bytes_recv': network.bytes_recv,
            'packets_sent': network.packets_sent,
            'packets_recv': network.packets_recv
        }
        
        # WebSocket连接数
        active_connections = len(connection_manager.active_connections)
        
        # 任务队列大小（从Redis获取）
        task_queue_size = 0
        if self.redis_client:
            try:
                task_queue_size = await self.redis_client.llen('celery')
            except:
                pass
                
        # 错误率计算
        error_rate = await self._calculate_error_rate()
        
        return SystemMetrics(
            timestamp=datetime.now(),
            cpu_usage=cpu_usage,
            memory_usage=memory_usage,
            disk_usage=disk_usage,
            network_io=network_io,
            active_connections=active_connections,
            task_queue_size=task_queue_size,
            error_rate=error_rate
        )
        
    def _add_metrics_to_history(self, metrics: SystemMetrics):
        """添加指标到历史记录"""
        self.metrics_history.append(metrics)
        
        # 保持历史记录大小
        if len(self.metrics_history) > self.max_history_size:
            self.metrics_history.pop(0)
            
    async def _check_all_services(self):
        """检查所有服务状态"""
        # 检查数据库
        await self._check_database()
        
        # 检查Redis
        await self._check_redis()
        
        # 检查WebSocket
        await self._check_websocket()
        
        # 检查任务工作器
        await self._check_task_worker()
        
        # 检查API服务
        await self._check_api_service()
        
    async def _check_database(self):
        """检查数据库状态"""
        start_time = time.time()
        
        try:
            async with self.db_session_factory() as session:
                result = await session.execute(text("SELECT 1"))
                await result.fetchone()
                
            response_time = (time.time() - start_time) * 1000
            
            self.service_status['database'] = ServiceStatus(
                name='database',
                status='healthy',
                response_time=response_time
            )
            
        except Exception as e:
            self.service_status['database'] = ServiceStatus(
                name='database',
                status='unhealthy',
                error_message=str(e)
            )
            await self._record_error('database')
            
    async def _check_redis(self):
        """检查Redis状态"""
        start_time = time.time()
        
        try:
            if self.redis_client:
                await self.redis_client.ping()
                response_time = (time.time() - start_time) * 1000
                
                # 获取Redis信息
                info = await self.redis_client.info()
                
                self.service_status['redis'] = ServiceStatus(
                    name='redis',
                    status='healthy',
                    response_time=response_time,
                    metadata={
                        'connected_clients': info.get('connected_clients', 0),
                        'used_memory': info.get('used_memory_human', '0B'),
                        'keyspace_hits': info.get('keyspace_hits', 0),
                        'keyspace_misses': info.get('keyspace_misses', 0)
                    }
                )
            else:
                raise Exception("Redis客户端未初始化")
                
        except Exception as e:
            self.service_status['redis'] = ServiceStatus(
                name='redis',
                status='unhealthy',
                error_message=str(e)
            )
            await self._record_error('redis')
            
    async def _check_websocket(self):
        """检查WebSocket状态"""
        try:
            stats = await connection_manager.get_connection_stats()
            
            self.service_status['websocket'] = ServiceStatus(
                name='websocket',
                status='healthy',
                metadata=stats
            )
            
        except Exception as e:
            self.service_status['websocket'] = ServiceStatus(
                name='websocket',
                status='unhealthy',
                error_message=str(e)
            )
            await self._record_error('websocket')
            
    async def _check_task_worker(self):
        """检查任务工作器状态"""
        try:
            # 这里可以检查Celery工作器状态
            # 暂时标记为健康
            self.service_status['task_worker'] = ServiceStatus(
                name='task_worker',
                status='healthy',
                metadata={
                    'queue_size': self.metrics_history[-1].task_queue_size if self.metrics_history else 0
                }
            )
            
        except Exception as e:
            self.service_status['task_worker'] = ServiceStatus(
                name='task_worker',
                status='unhealthy',
                error_message=str(e)
            )
            await self._record_error('task_worker')
            
    async def _check_api_service(self):
        """检查API服务状态"""
        try:
            # API服务本身在运行，所以标记为健康
            self.service_status['api_service'] = ServiceStatus(
                name='api_service',
                status='healthy',
                metadata={
                    'active_connections': len(connection_manager.active_connections)
                }
            )
            
        except Exception as e:
            self.service_status['api_service'] = ServiceStatus(
                name='api_service',
                status='unhealthy',
                error_message=str(e)
            )
            await self._record_error('api_service')
            
    async def _calculate_error_rate(self) -> float:
        """计算错误率"""
        now = datetime.now()
        cutoff = now - self.error_window
        
        total_errors = 0
        for service, count in self.error_counts.items():
            total_errors += count
            
        # 简化的错误率计算
        # 实际应用中应该基于请求总数计算
        return min(total_errors / 100.0, 1.0)
        
    async def _record_error(self, service: str):
        """记录错误"""
        if service not in self.error_counts:
            self.error_counts[service] = 0
        self.error_counts[service] += 1
        
    async def _send_status_update(self):
        """发送状态更新到WebSocket"""
        try:
            # 准备状态数据
            status_data = {
                'services': {name: status.to_dict() for name, status in self.service_status.items()},
                'metrics': self.metrics_history[-1].to_dict() if self.metrics_history else None,
                'summary': {
                    'healthy_services': sum(1 for s in self.service_status.values() if s.status == 'healthy'),
                    'total_services': len(self.service_status),
                    'overall_status': 'healthy' if all(s.status == 'healthy' for s in self.service_status.values()) else 'degraded'
                }
            }
            
            # 发送WebSocket更新
            await connection_manager.send_system_status(status_data)
            
        except Exception as e:
            logger.error(f"发送状态更新失败: {e}")
            
    async def _cleanup_old_data(self):
        """清理旧数据"""
        # 清理错误计数器
        now = datetime.now()
        cutoff = now - self.error_window
        
        # 这里简化处理，实际应该基于时间戳清理
        if len(self.error_counts) > 100:
            self.error_counts.clear()
            
    async def get_system_metrics(self) -> SystemMetrics:
        """获取当前系统指标"""
        if self.metrics_history:
            return self.metrics_history[-1]
        else:
            # 如果没有历史数据，立即收集一次
            return await self._collect_system_metrics()
    
    def get_all_service_status(self) -> Dict[str, ServiceStatus]:
        """获取所有服务状态"""
        return self.service_status.copy()
    
    def get_uptime(self) -> float:
        """获取系统运行时间（秒）"""
        return self._get_uptime()
    
    async def check_service_status(self, service_name: str) -> Optional[ServiceStatus]:
        """检查特定服务状态"""
        return self.service_status.get(service_name)
    
    async def restart(self):
        """重启监控服务"""
        logger.info("重启系统监控服务")
        await self.stop_monitoring()
        await asyncio.sleep(1)
        await self.start_monitoring()
    
    async def get_system_status(self) -> Dict[str, Any]:
        """获取系统状态"""
        return {
            'services': {name: status.to_dict() for name, status in self.service_status.items()},
            'metrics': self.metrics_history[-1].to_dict() if self.metrics_history else None,
            'metrics_history': [m.to_dict() for m in self.metrics_history[-60:]], # 最近10分钟
            'summary': {
                'healthy_services': sum(1 for s in self.service_status.values() if s.status == 'healthy'),
                'total_services': len(self.service_status),
                'overall_status': 'healthy' if all(s.status == 'healthy' for s in self.service_status.values()) else 'degraded',
                'uptime': self._get_uptime()
            }
        }
        
    def _get_uptime(self) -> float:
        """获取系统运行时间（秒）"""
        try:
            uptime_seconds = time.time() - psutil.boot_time()
            return uptime_seconds
        except:
            return 0.0

# 全局系统监控器实例（需要在应用启动时初始化）
system_monitor: Optional[SystemMonitor] = None

def get_system_monitor() -> SystemMonitor:
    """获取系统监控器实例"""
    if system_monitor is None:
        raise RuntimeError("SystemMonitor未初始化")
    return system_monitor