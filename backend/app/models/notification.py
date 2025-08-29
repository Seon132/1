from sqlalchemy import Column, Integer, String, DateTime, Text, Boolean, ForeignKey, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from enum import Enum

Base = declarative_base()

class NotificationType(str, Enum):
    """通知类型枚举"""
    INFO = "info"
    SUCCESS = "success"
    WARNING = "warning"
    ERROR = "error"
    SYSTEM = "system"
    WORKFLOW = "workflow"
    SEARCH = "search"
    UPLOAD = "upload"

class NotificationStatus(str, Enum):
    """通知状态枚举"""
    UNREAD = "unread"
    READ = "read"
    ARCHIVED = "archived"
    DELETED = "deleted"

class NotificationPriority(str, Enum):
    """通知优先级枚举"""
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"

class NotificationModel(Base):
    """通知数据库模型"""
    __tablename__ = "notifications"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    notification_type = Column(String(20), nullable=False, default=NotificationType.INFO)
    priority = Column(String(20), nullable=False, default=NotificationPriority.NORMAL)
    status = Column(String(20), nullable=False, default=NotificationStatus.UNREAD)
    
    # 相关资源信息
    resource_type = Column(String(50), nullable=True)  # workflow, search, upload等
    resource_id = Column(Integer, nullable=True)
    
    # 通知数据
    data = Column(JSON, nullable=True)  # 额外的通知数据
    action_url = Column(String(500), nullable=True)  # 点击通知后的跳转链接
    
    # 时间信息
    scheduled_at = Column(DateTime, nullable=True)  # 计划发送时间
    sent_at = Column(DateTime, nullable=True)  # 实际发送时间
    read_at = Column(DateTime, nullable=True)  # 阅读时间
    expires_at = Column(DateTime, nullable=True)  # 过期时间
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关联关系
    user = relationship("UserModel", back_populates="notifications")

class NotificationTemplate(Base):
    """通知模板数据库模型"""
    __tablename__ = "notification_templates"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, unique=True)
    title_template = Column(String(200), nullable=False)
    message_template = Column(Text, nullable=False)
    notification_type = Column(String(20), nullable=False)
    priority = Column(String(20), nullable=False, default=NotificationPriority.NORMAL)
    
    # 模板配置
    is_active = Column(Boolean, default=True)
    variables = Column(JSON, nullable=True)  # 模板变量定义
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class NotificationSettings(Base):
    """用户通知设置数据库模型"""
    __tablename__ = "notification_settings"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, unique=True)
    
    # 通知开关
    email_enabled = Column(Boolean, default=True)
    push_enabled = Column(Boolean, default=True)
    sms_enabled = Column(Boolean, default=False)
    
    # 通知类型开关
    workflow_notifications = Column(Boolean, default=True)
    search_notifications = Column(Boolean, default=True)
    upload_notifications = Column(Boolean, default=True)
    system_notifications = Column(Boolean, default=True)
    
    # 通知时间设置
    quiet_hours_start = Column(String(5), nullable=True)  # 免打扰开始时间 "22:00"
    quiet_hours_end = Column(String(5), nullable=True)  # 免打扰结束时间 "08:00"
    timezone = Column(String(50), default="UTC")
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关联关系
    user = relationship("UserModel", back_populates="notification_settings")

# Pydantic 模型
class NotificationCreate(BaseModel):
    """创建通知请求模型"""
    user_id: int
    title: str
    message: str
    notification_type: NotificationType = NotificationType.INFO
    priority: NotificationPriority = NotificationPriority.NORMAL
    resource_type: Optional[str] = None
    resource_id: Optional[int] = None
    data: Optional[Dict[str, Any]] = None
    action_url: Optional[str] = None
    scheduled_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    
    class Config:
        use_enum_values = True

class NotificationUpdate(BaseModel):
    """更新通知请求模型"""
    status: Optional[NotificationStatus] = None
    read_at: Optional[datetime] = None
    
    class Config:
        use_enum_values = True

class NotificationResponse(BaseModel):
    """通知响应模型"""
    id: int
    title: str
    message: str
    notification_type: NotificationType
    priority: NotificationPriority
    status: NotificationStatus
    resource_type: Optional[str] = None
    resource_id: Optional[int] = None
    data: Optional[Dict[str, Any]] = None
    action_url: Optional[str] = None
    sent_at: Optional[datetime] = None
    read_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    created_at: datetime
    
    class Config:
        use_enum_values = True
        from_attributes = True

class NotificationListResponse(BaseModel):
    """通知列表响应模型"""
    notifications: List[NotificationResponse]
    total_count: int
    unread_count: int
    page: int
    page_size: int
    has_next: bool

class NotificationStatsResponse(BaseModel):
    """通知统计响应模型"""
    total_notifications: int
    unread_notifications: int
    read_notifications: int
    notifications_by_type: Dict[str, int]
    notifications_by_priority: Dict[str, int]
    recent_notifications: List[NotificationResponse]

class NotificationSettingsResponse(BaseModel):
    """通知设置响应模型"""
    email_enabled: bool
    push_enabled: bool
    sms_enabled: bool
    workflow_notifications: bool
    search_notifications: bool
    upload_notifications: bool
    system_notifications: bool
    quiet_hours_start: Optional[str] = None
    quiet_hours_end: Optional[str] = None
    timezone: str
    
    class Config:
        from_attributes = True

class NotificationSettingsUpdate(BaseModel):
    """通知设置更新请求模型"""
    email_enabled: Optional[bool] = None
    push_enabled: Optional[bool] = None
    sms_enabled: Optional[bool] = None
    workflow_notifications: Optional[bool] = None
    search_notifications: Optional[bool] = None
    upload_notifications: Optional[bool] = None
    system_notifications: Optional[bool] = None
    quiet_hours_start: Optional[str] = None
    quiet_hours_end: Optional[str] = None
    timezone: Optional[str] = None

class BulkNotificationCreate(BaseModel):
    """批量创建通知请求模型"""
    user_ids: List[int]
    title: str
    message: str
    notification_type: NotificationType = NotificationType.INFO
    priority: NotificationPriority = NotificationPriority.NORMAL
    resource_type: Optional[str] = None
    data: Optional[Dict[str, Any]] = None
    action_url: Optional[str] = None
    scheduled_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    
    class Config:
        use_enum_values = True

class NotificationTemplateCreate(BaseModel):
    """创建通知模板请求模型"""
    name: str
    title_template: str
    message_template: str
    notification_type: NotificationType
    priority: NotificationPriority = NotificationPriority.NORMAL
    variables: Optional[Dict[str, Any]] = None
    
    class Config:
        use_enum_values = True

class NotificationTemplateResponse(BaseModel):
    """通知模板响应模型"""
    id: int
    name: str
    title_template: str
    message_template: str
    notification_type: NotificationType
    priority: NotificationPriority
    is_active: bool
    variables: Optional[Dict[str, Any]] = None
    created_at: datetime
    
    class Config:
        use_enum_values = True
        from_attributes = True