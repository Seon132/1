"""
数据库模型定义
基于SQLAlchemy ORM
"""

import uuid
from datetime import datetime
from typing import Optional, Dict, Any
from sqlalchemy import Column, Integer, String, DateTime, Text, Boolean, Float, JSON, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from .session import Base


class TimestampMixin:
    """时间戳混入类"""
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class User(Base, TimestampMixin):
    """用户模型"""
    __tablename__ = "users"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    username = Column(String(50), unique=True, nullable=False, index=True)
    email = Column(String(100), unique=True, nullable=False, index=True)
    hashed_password = Column(String(128), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    is_admin = Column(Boolean, default=False, nullable=False)
    
    # 用户设置
    settings = Column(JSON, nullable=True)
    last_login = Column(DateTime(timezone=True), nullable=True)
    
    # 关联关系
    images = relationship("Image", back_populates="user", cascade="all, delete-orphan")
    workflows = relationship("Workflow", back_populates="user", cascade="all, delete-orphan")


class Image(Base, TimestampMixin):
    """图像模型"""
    __tablename__ = "images"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    
    # 文件信息
    filename = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_size = Column(Integer, nullable=False)
    mime_type = Column(String(100), nullable=False)
    
    # 图像信息
    width = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)
    format = Column(String(20), nullable=True)
    
    # 图像状态
    status = Column(String(20), default="uploaded", nullable=False)
    is_public = Column(Boolean, default=False, nullable=False)
    
    # AI分析结果
    features = Column(JSON, nullable=True)  # 存储各种特征
    ai_description = Column(Text, nullable=True)
    ai_tags = Column(JSON, nullable=True)  # 标签数组
    quality_metrics = Column(JSON, nullable=True)
    
    # 增强处理信息
    enhanced_path = Column(String(500), nullable=True)
    enhancement_params = Column(JSON, nullable=True)
    processing_time = Column(Float, nullable=True)
    
    # 关联关系
    user = relationship("User", back_populates="images")
    
    def __repr__(self):
        return f"<Image(id={self.id}, filename={self.filename}, user_id={self.user_id})>"


class Workflow(Base, TimestampMixin):
    """工作流模型"""
    __tablename__ = "workflows"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    
    # 基本信息
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String(20), default="idle", nullable=False)
    current_step = Column(String(50), nullable=True)
    progress = Column(Float, default=0.0, nullable=False)
    
    # 时间信息
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    
    # 配置和结果
    config = Column(JSON, nullable=True)
    results = Column(JSON, nullable=True)
    
    # 错误信息
    error_message = Column(Text, nullable=True)
    error_details = Column(JSON, nullable=True)
    
    # 关联关系
    user = relationship("User", back_populates="workflows")
    executions = relationship("WorkflowExecution", back_populates="workflow", cascade="all, delete-orphan")


class WorkflowExecution(Base, TimestampMixin):
    """工作流执行记录"""
    __tablename__ = "workflow_executions"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workflow_id = Column(UUID(as_uuid=True), ForeignKey("workflows.id"), nullable=False)
    
    # 任务信息
    task_id = Column(String(100), nullable=True, index=True)  # Celery任务ID
    
    # 执行状态
    status = Column(String(20), default="pending", nullable=False)
    progress = Column(Float, default=0.0, nullable=False)
    current_step = Column(String(50), nullable=True)
    
    # 输入输出数据
    input_params = Column(JSON, nullable=True)
    output_data = Column(JSON, nullable=True)
    
    # 时间信息
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    
    # 错误信息
    error_message = Column(Text, nullable=True)
    error_details = Column(JSON, nullable=True)
    
    # 关联关系
    workflow = relationship("Workflow", back_populates="executions")


class SearchHistory(Base, TimestampMixin):
    """搜索历史记录"""
    __tablename__ = "search_history"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    
    # 搜索信息
    search_type = Column(String(50), nullable=False)  # text, image, similarity等
    query_text = Column(Text, nullable=True)
    query_image_id = Column(UUID(as_uuid=True), nullable=True)
    
    # 搜索参数
    filters = Column(JSON, nullable=True)
    limit = Column(Integer, nullable=True)
    threshold = Column(Float, nullable=True)
    
    # 搜索结果
    results_count = Column(Integer, default=0, nullable=False)
    results_data = Column(JSON, nullable=True)
    processing_time = Column(Float, nullable=True)
    
    # 关联关系
    user = relationship("User")


class SystemLog(Base, TimestampMixin):
    """系统日志模型"""
    __tablename__ = "system_logs"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # 日志信息
    level = Column(String(20), nullable=False)  # INFO, WARNING, ERROR等
    category = Column(String(50), nullable=False)  # api, worker, system等
    message = Column(Text, nullable=False)
    
    # 上下文信息
    user_id = Column(UUID(as_uuid=True), nullable=True)
    request_id = Column(String(100), nullable=True)
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(Text, nullable=True)
    
    # 详细信息
    details = Column(JSON, nullable=True)
    stack_trace = Column(Text, nullable=True)


class ApiToken(Base, TimestampMixin):
    """API令牌模型"""
    __tablename__ = "api_tokens"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    
    # 令牌信息
    name = Column(String(100), nullable=False)
    token_hash = Column(String(128), nullable=False, unique=True, index=True)
    is_active = Column(Boolean, default=True, nullable=False)
    
    # 权限和限制
    scopes = Column(JSON, nullable=True)  # 权限范围
    rate_limit = Column(Integer, nullable=True)  # 速率限制
    
    # 时间限制
    expires_at = Column(DateTime(timezone=True), nullable=True)
    last_used = Column(DateTime(timezone=True), nullable=True)
    
    # 关联关系
    user = relationship("User")


class Task(Base, TimestampMixin):
    """异步任务模型"""
    __tablename__ = "tasks"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    
    # 任务信息
    task_id = Column(String(100), unique=True, nullable=False, index=True)  # Celery任务ID
    task_type = Column(String(50), nullable=False)
    task_name = Column(String(100), nullable=False)
    
    # 任务状态
    status = Column(String(20), default="pending", nullable=False)
    progress = Column(Float, default=0.0, nullable=False)
    
    # 任务数据
    input_data = Column(JSON, nullable=True)
    result_data = Column(JSON, nullable=True)
    error_info = Column(JSON, nullable=True)
    
    # 时间信息
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    
    # 关联关系
    user = relationship("User")


# 索引定义
from sqlalchemy import Index

# 为常用查询创建索引
Index('idx_images_user_created', Image.user_id, Image.created_at.desc())
Index('idx_images_status', Image.status)
Index('idx_workflows_user_status', Workflow.user_id, Workflow.status)
Index('idx_search_history_user_created', SearchHistory.user_id, SearchHistory.created_at.desc())
Index('idx_tasks_status', Task.status)
Index('idx_tasks_user_id', Task.user_id)