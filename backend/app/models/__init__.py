"""数据模型模块"""
from datetime import datetime
from typing import Optional, List, Dict, Any
from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, Float, JSON, ForeignKey, Index
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, Mapped, mapped_column
from sqlalchemy.sql import func
from enum import Enum as PyEnum
import uuid

Base = declarative_base()

# 导入工作流相关模型 - 表名冲突已修复
from .workflow import (
    WorkflowModel,
    ImageModel, 
    WorkflowResultModel,
    WorkflowStatus,
    WorkflowStep,
    WorkflowOptions,
    WorkflowUpdate,
    WorkflowResponse,
    WorkflowResults,
    ImageInfo,
    SearchResult,
    SearchResults,
    EnhancedImage,
    QualityMetrics,
    WorkflowCreate,
    WorkflowListResponse,
    StartWorkflowRequest,
    StartWorkflowResponse,
    UploadImageRequest,
    UploadImageResponse,
    WorkflowStatusResponse
)

class UserRole(PyEnum):
    """用户角色枚举"""
    ADMIN = "admin"
    USER = "user"
    GUEST = "guest"

class TaskStatus(PyEnum):
    """任务状态枚举"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

class WorkflowStatus(PyEnum):
    """工作流状态枚举"""
    DRAFT = "draft"
    ACTIVE = "active"
    INACTIVE = "inactive"
    ARCHIVED = "archived"

class ImageStatus(PyEnum):
    """图片状态枚举"""
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    PROCESSED = "processed"
    FAILED = "failed"

class ImageType(PyEnum):
    """图片类型枚举"""
    PHOTO = "photo"
    ILLUSTRATION = "illustration"
    ANIMATION = "animation"
    VECTOR = "vector"
    OTHER = "other"

class ExecutionStatus(PyEnum):
    """执行状态枚举"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

class User(Base):
    """用户模型"""
    __tablename__ = "users"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    email: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[Optional[str]] = mapped_column(String(100))
    avatar_url: Mapped[Optional[str]] = mapped_column(String(500))
    role: Mapped[str] = mapped_column(String(20), default=UserRole.USER.value, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_login: Mapped[Optional[datetime]] = mapped_column(DateTime)
    preferences: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)
    
    # 关系
    images: Mapped[List["Image"]] = relationship("Image", back_populates="user", cascade="all, delete-orphan")
    workflows: Mapped[List["Workflow"]] = relationship("Workflow", back_populates="user", cascade="all, delete-orphan")
    workflow_executions: Mapped[List["WorkflowExecution"]] = relationship("WorkflowExecution", back_populates="user")
    search_history: Mapped[List["SearchHistory"]] = relationship("SearchHistory", back_populates="user", cascade="all, delete-orphan")
    user_sessions: Mapped[List["UserSession"]] = relationship("UserSession", back_populates="user", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<User(id={self.id}, username='{self.username}', email='{self.email}')>"

class Image(Base):
    """图片模型"""
    __tablename__ = "images"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    title: Mapped[Optional[str]] = mapped_column(String(255))  # 图片标题
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    width: Mapped[Optional[int]] = mapped_column(Integer)
    height: Mapped[Optional[int]] = mapped_column(Integer)
    hash_value: Mapped[Optional[str]] = mapped_column(String(64), index=True)  # 用于去重
    
    # 图片类型和状态
    image_type: Mapped[str] = mapped_column(String(20), default=ImageType.OTHER.value, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default=ImageStatus.UPLOADED.value, nullable=False)
    is_public: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    
    # AI分析结果
    tags: Mapped[Optional[List[str]]] = mapped_column(JSON)  # 图片标签
    description: Mapped[Optional[str]] = mapped_column(Text)  # AI生成的描述
    features: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON)  # 特征向量等
    analysis_status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    analysis_result: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON)
    
    # 元数据
    exif_data: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON)
    image_metadata: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON)
    
    # 时间戳
    upload_time: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False)
    processed_time: Mapped[Optional[datetime]] = mapped_column(DateTime)
    
    # 关联
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)
    
    # 关系
    user: Mapped["User"] = relationship("User", back_populates="images")
    
    # 索引
    __table_args__ = (
        Index('idx_images_user_created', 'user_id', 'created_at'),
        Index('idx_images_analysis_status', 'analysis_status'),
        Index('idx_images_hash', 'hash_value'),
    )
    
    def __repr__(self):
        return f"<Image(id={self.id}, filename='{self.filename}', user_id={self.user_id})>"

class Workflow(Base):
    """工作流模型"""
    __tablename__ = "workflows"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    
    # 工作流定义
    definition: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)  # 工作流步骤定义
    version: Mapped[str] = mapped_column(String(20), default="1.0", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default=WorkflowStatus.DRAFT.value, nullable=False)
    
    # 配置
    config: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON)  # 工作流配置
    tags: Mapped[Optional[List[str]]] = mapped_column(JSON)  # 标签
    
    # 统计信息
    execution_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    success_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failure_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    
    # 关联
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)
    
    # 关系
    user: Mapped["User"] = relationship("User", back_populates="workflows")
    executions: Mapped[List["WorkflowExecution"]] = relationship("WorkflowExecution", back_populates="workflow", cascade="all, delete-orphan")
    
    # 索引
    __table_args__ = (
        Index('idx_workflows_user_status', 'user_id', 'status'),
        Index('idx_workflows_created', 'created_at'),
    )
    
    def __repr__(self):
        return f"<Workflow(id={self.id}, name='{self.name}', user_id={self.user_id})>"

class WorkflowExecution(Base):
    """工作流执行记录模型"""
    __tablename__ = "workflow_executions"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    execution_id: Mapped[str] = mapped_column(String(36), unique=True, index=True, nullable=False, default=lambda: str(uuid.uuid4()))
    
    # 执行状态
    status: Mapped[str] = mapped_column(String(20), default=TaskStatus.PENDING.value, nullable=False)
    progress: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    current_step: Mapped[Optional[str]] = mapped_column(String(100))
    
    # 输入输出
    input_data: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON)
    output_data: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON)
    
    # 执行信息
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    execution_log: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(JSON)
    
    # 资源使用
    cpu_time: Mapped[Optional[float]] = mapped_column(Float)  # CPU时间（秒）
    memory_usage: Mapped[Optional[int]] = mapped_column(Integer)  # 内存使用（字节）
    
    # 关联
    workflow_id: Mapped[int] = mapped_column(Integer, ForeignKey("workflows.id"), nullable=False)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)
    
    # 关系
    workflow: Mapped["Workflow"] = relationship("Workflow", back_populates="executions")
    user: Mapped["User"] = relationship("User", back_populates="workflow_executions")
    tasks: Mapped[List["Task"]] = relationship("Task", back_populates="workflow_execution", cascade="all, delete-orphan")
    
    # 索引
    __table_args__ = (
        Index('idx_workflow_executions_workflow_status', 'workflow_id', 'status'),
        Index('idx_workflow_executions_user_created', 'user_id', 'created_at'),
        Index('idx_workflow_executions_status_created', 'status', 'created_at'),
    )
    
    def __repr__(self):
        return f"<WorkflowExecution(id={self.id}, execution_id='{self.execution_id}', status='{self.status}')>"

class Task(Base):
    """任务模型"""
    __tablename__ = "tasks"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    task_id: Mapped[str] = mapped_column(String(36), unique=True, index=True, nullable=False, default=lambda: str(uuid.uuid4()))
    
    # 任务信息
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    task_type: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default=TaskStatus.PENDING.value, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=5, nullable=False)  # 1-10，数字越小优先级越高
    
    # 任务数据
    input_data: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON)
    output_data: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON)
    config: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON)
    
    # 执行信息
    progress: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    
    # 资源信息
    worker_id: Mapped[Optional[str]] = mapped_column(String(100))
    cpu_time: Mapped[Optional[float]] = mapped_column(Float)
    memory_usage: Mapped[Optional[int]] = mapped_column(Integer)
    
    # 关联
    workflow_execution_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("workflow_executions.id"))
    parent_task_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("tasks.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)
    
    # 关系
    workflow_execution: Mapped[Optional["WorkflowExecution"]] = relationship("WorkflowExecution", back_populates="tasks")
    parent_task: Mapped[Optional["Task"]] = relationship("Task", remote_side=[id])
    child_tasks: Mapped[List["Task"]] = relationship("Task")
    
    # 索引
    __table_args__ = (
        Index('idx_tasks_status_priority', 'status', 'priority'),
        Index('idx_tasks_workflow_execution', 'workflow_execution_id'),
        Index('idx_tasks_created', 'created_at'),
        Index('idx_tasks_type_status', 'task_type', 'status'),
    )
    
    def __repr__(self):
        return f"<Task(id={self.id}, task_id='{self.task_id}', name='{self.name}', status='{self.status}')>"

class SearchHistory(Base):
    """搜索历史模型"""
    __tablename__ = "search_history"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    
    # 搜索信息
    query_text: Mapped[Optional[str]] = mapped_column(Text)  # 文本查询
    query_image_path: Mapped[Optional[str]] = mapped_column(String(500))  # 图片查询路径
    search_type: Mapped[str] = mapped_column(String(20), nullable=False)  # text, image, hybrid
    
    # 搜索参数
    search_params: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON)
    filters: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON)
    
    # 结果信息
    result_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    results: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(JSON)
    
    # 性能指标
    search_time: Mapped[Optional[float]] = mapped_column(Float)  # 搜索耗时（秒）
    
    # 关联
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False)
    
    # 关系
    user: Mapped["User"] = relationship("User", back_populates="search_history")
    
    # 索引
    __table_args__ = (
        Index('idx_search_history_user_created', 'user_id', 'created_at'),
        Index('idx_search_history_type', 'search_type'),
    )
    
    def __repr__(self):
        return f"<SearchHistory(id={self.id}, user_id={self.user_id}, search_type='{self.search_type}')>"

class UserSession(Base):
    """用户会话模型"""
    __tablename__ = "user_sessions"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    
    # 会话信息
    ip_address: Mapped[Optional[str]] = mapped_column(String(45))  # 支持IPv6
    user_agent: Mapped[Optional[str]] = mapped_column(Text)
    device_info: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON)
    
    # 会话状态
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_activity: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    
    # 关联
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False)
    
    # 关系
    user: Mapped["User"] = relationship("User", back_populates="user_sessions")
    
    # 索引
    __table_args__ = (
        Index('idx_user_sessions_user_active', 'user_id', 'is_active'),
        Index('idx_user_sessions_expires', 'expires_at'),
    )
    
    def __repr__(self):
        return f"<UserSession(id={self.id}, session_id='{self.session_id}', user_id={self.user_id})>"

class SystemLog(Base):
    """系统日志模型"""
    __tablename__ = "system_logs"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    
    # 日志信息
    level: Mapped[str] = mapped_column(String(10), nullable=False)  # DEBUG, INFO, WARNING, ERROR, CRITICAL
    message: Mapped[str] = mapped_column(Text, nullable=False)
    module: Mapped[Optional[str]] = mapped_column(String(100))  # 模块名
    function: Mapped[Optional[str]] = mapped_column(String(100))  # 函数名
    
    # 上下文信息
    user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"))
    session_id: Mapped[Optional[str]] = mapped_column(String(64))
    request_id: Mapped[Optional[str]] = mapped_column(String(36))
    
    # 额外数据
    extra_data: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON)
    stack_trace: Mapped[Optional[str]] = mapped_column(Text)
    
    # 时间戳
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False)
    
    # 索引
    __table_args__ = (
        Index('idx_system_logs_level_created', 'level', 'created_at'),
        Index('idx_system_logs_module', 'module'),
        Index('idx_system_logs_user', 'user_id'),
        Index('idx_system_logs_created', 'created_at'),
    )
    
    def __repr__(self):
        return f"<SystemLog(id={self.id}, level='{self.level}', module='{self.module}')>"