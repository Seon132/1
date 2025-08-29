from sqlalchemy import Column, Integer, String, DateTime, Text, Float, Boolean, JSON
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from enum import Enum

Base = declarative_base()

class LogLevel(str, Enum):
    """日志级别枚举"""
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"

class SystemStatus(str, Enum):
    """系统状态枚举"""
    HEALTHY = "healthy"
    WARNING = "warning"
    ERROR = "error"
    MAINTENANCE = "maintenance"
    OFFLINE = "offline"

class MetricType(str, Enum):
    """指标类型枚举"""
    CPU = "cpu"
    MEMORY = "memory"
    DISK = "disk"
    NETWORK = "network"
    DATABASE = "database"
    REDIS = "redis"
    QUEUE = "queue"
    API = "api"
    CUSTOM = "custom"

class SystemLogModel(Base):
    """系统日志数据库模型"""
    __tablename__ = "system_log_records"
    
    id = Column(Integer, primary_key=True, index=True)
    level = Column(String(20), nullable=False, default=LogLevel.INFO)
    message = Column(Text, nullable=False)
    module = Column(String(100), nullable=True)  # 模块名称
    function = Column(String(100), nullable=True)  # 函数名称
    line_number = Column(Integer, nullable=True)  # 行号
    
    # 上下文信息
    user_id = Column(Integer, nullable=True)
    session_id = Column(String(100), nullable=True)
    request_id = Column(String(100), nullable=True)
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(String(500), nullable=True)
    
    # 错误信息
    exception_type = Column(String(100), nullable=True)
    exception_message = Column(Text, nullable=True)
    stack_trace = Column(Text, nullable=True)
    
    # 额外数据
    extra_data = Column(JSON, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

class SystemMetricsModel(Base):
    """系统指标数据库模型"""
    __tablename__ = "system_metrics"
    
    id = Column(Integer, primary_key=True, index=True)
    metric_type = Column(String(20), nullable=False)
    metric_name = Column(String(100), nullable=False)
    metric_value = Column(Float, nullable=False)
    metric_unit = Column(String(20), nullable=True)  # 单位：%, MB, ms等
    
    # 指标详情
    description = Column(String(200), nullable=True)
    threshold_warning = Column(Float, nullable=True)
    threshold_critical = Column(Float, nullable=True)
    
    # 标签和维度
    labels = Column(JSON, nullable=True)  # 指标标签
    dimensions = Column(JSON, nullable=True)  # 指标维度
    
    # 时间信息
    timestamp = Column(DateTime, nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class SystemConfigModel(Base):
    """系统配置数据库模型"""
    __tablename__ = "system_config"
    
    id = Column(Integer, primary_key=True, index=True)
    config_key = Column(String(100), nullable=False, unique=True)
    config_value = Column(Text, nullable=False)
    config_type = Column(String(20), nullable=False, default="string")  # string, int, float, bool, json
    description = Column(String(500), nullable=True)
    
    # 配置分组
    category = Column(String(50), nullable=True)
    subcategory = Column(String(50), nullable=True)
    
    # 配置属性
    is_sensitive = Column(Boolean, default=False)  # 是否敏感信息
    is_readonly = Column(Boolean, default=False)  # 是否只读
    requires_restart = Column(Boolean, default=False)  # 是否需要重启
    
    # 验证规则
    validation_rules = Column(JSON, nullable=True)
    default_value = Column(Text, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class SystemHealthModel(Base):
    """系统健康检查数据库模型"""
    __tablename__ = "system_health"
    
    id = Column(Integer, primary_key=True, index=True)
    service_name = Column(String(100), nullable=False)
    status = Column(String(20), nullable=False, default=SystemStatus.HEALTHY)
    response_time = Column(Float, nullable=True)  # 响应时间（毫秒）
    
    # 健康检查详情
    check_details = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    
    # 依赖服务状态
    dependencies = Column(JSON, nullable=True)
    
    checked_at = Column(DateTime, nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)

# Pydantic 模型
class SystemLogCreate(BaseModel):
    """创建系统日志请求模型"""
    level: LogLevel
    message: str
    module: Optional[str] = None
    function: Optional[str] = None
    line_number: Optional[int] = None
    user_id: Optional[int] = None
    session_id: Optional[str] = None
    request_id: Optional[str] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    exception_type: Optional[str] = None
    exception_message: Optional[str] = None
    stack_trace: Optional[str] = None
    extra_data: Optional[Dict[str, Any]] = None
    
    class Config:
        use_enum_values = True

class SystemLogResponse(BaseModel):
    """系统日志响应模型"""
    id: int
    level: LogLevel
    message: str
    module: Optional[str] = None
    function: Optional[str] = None
    line_number: Optional[int] = None
    user_id: Optional[int] = None
    session_id: Optional[str] = None
    request_id: Optional[str] = None
    ip_address: Optional[str] = None
    exception_type: Optional[str] = None
    exception_message: Optional[str] = None
    extra_data: Optional[Dict[str, Any]] = None
    created_at: datetime
    
    class Config:
        use_enum_values = True
        from_attributes = True

class SystemMetricsCreate(BaseModel):
    """创建系统指标请求模型"""
    metric_type: MetricType
    metric_name: str
    metric_value: float
    metric_unit: Optional[str] = None
    description: Optional[str] = None
    threshold_warning: Optional[float] = None
    threshold_critical: Optional[float] = None
    labels: Optional[Dict[str, Any]] = None
    dimensions: Optional[Dict[str, Any]] = None
    timestamp: Optional[datetime] = None
    
    class Config:
        use_enum_values = True

class SystemMetricsResponse(BaseModel):
    """系统指标响应模型"""
    id: int
    metric_type: MetricType
    metric_name: str
    metric_value: float
    metric_unit: Optional[str] = None
    description: Optional[str] = None
    threshold_warning: Optional[float] = None
    threshold_critical: Optional[float] = None
    labels: Optional[Dict[str, Any]] = None
    dimensions: Optional[Dict[str, Any]] = None
    timestamp: datetime
    created_at: datetime
    
    class Config:
        use_enum_values = True
        from_attributes = True

class SystemHealthResponse(BaseModel):
    """系统健康检查响应模型"""
    service_name: str
    status: SystemStatus
    response_time: Optional[float] = None
    check_details: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    dependencies: Optional[Dict[str, Any]] = None
    checked_at: datetime
    
    class Config:
        use_enum_values = True
        from_attributes = True

class SystemStatsResponse(BaseModel):
    """系统统计响应模型"""
    total_logs: int
    logs_by_level: Dict[str, int]
    recent_errors: List[SystemLogResponse]
    system_health: List[SystemHealthResponse]
    key_metrics: List[SystemMetricsResponse]
    uptime: float  # 系统运行时间（秒）
    
class SystemConfigResponse(BaseModel):
    """系统配置响应模型"""
    config_key: str
    config_value: str
    config_type: str
    description: Optional[str] = None
    category: Optional[str] = None
    subcategory: Optional[str] = None
    is_sensitive: bool
    is_readonly: bool
    requires_restart: bool
    
    class Config:
        from_attributes = True

class SystemConfigUpdate(BaseModel):
    """系统配置更新请求模型"""
    config_value: str
    description: Optional[str] = None

class LogQueryParams(BaseModel):
    """日志查询参数模型"""
    level: Optional[LogLevel] = None
    module: Optional[str] = None
    user_id: Optional[int] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    search_text: Optional[str] = None
    page: int = 1
    page_size: int = 50
    
    class Config:
        use_enum_values = True

class MetricsQueryParams(BaseModel):
    """指标查询参数模型"""
    metric_type: Optional[MetricType] = None
    metric_name: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    aggregation: Optional[str] = "avg"  # avg, sum, min, max, count
    interval: Optional[str] = "1h"  # 1m, 5m, 1h, 1d
    
    class Config:
        use_enum_values = True