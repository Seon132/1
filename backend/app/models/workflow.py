"""
工作流相关数据模型
"""

from sqlalchemy import Column, Integer, String, DateTime, Text, Boolean, Float, JSON, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field
import uuid

from . import Base


class WorkflowStatus(str, Enum):
    """工作流状态枚举"""
    IDLE = "idle"
    PROCESSING = "processing"
    COMPLETED = "completed"
    ERROR = "error"
    PAUSED = "paused"
    CANCELLED = "cancelled"


class WorkflowStep(str, Enum):
    """工作流步骤枚举"""
    UPLOAD = "upload"
    ANALYSIS = "analysis"
    GOOGLE_SEARCH = "google_search"
    TOPAZ_ENHANCEMENT = "topaz_enhancement"
    COMPLETED = "completed"


# SQLAlchemy模型
class WorkflowModel(Base):
    """工作流数据库模型"""
    __tablename__ = "workflow_models"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, nullable=True)  # 用户ID（可选）
    
    # 基本信息
    status = Column(String, default=WorkflowStatus.IDLE, nullable=False)
    current_step = Column(String, default=WorkflowStep.UPLOAD, nullable=False)
    progress = Column(Float, default=0.0, nullable=False)
    
    # 时间信息
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 配置信息
    options = Column(JSON, nullable=True)  # 工作流选项
    
    # 错误信息
    error_message = Column(Text, nullable=True)
    error_details = Column(JSON, nullable=True)
    
    # 关联关系
    images = relationship("ImageModel", back_populates="workflow", cascade="all, delete-orphan")
    results = relationship("WorkflowResultModel", back_populates="workflow", uselist=False)
    executions = relationship("WorkflowExecutionModel", back_populates="workflow", cascade="all, delete-orphan")


class ImageModel(Base):
    """工作流图像数据库模型"""
    __tablename__ = "workflow_images"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    workflow_id = Column(String, ForeignKey("workflow_models.id"), nullable=False)
    
    # 文件信息
    filename = Column(String, nullable=False)
    original_filename = Column(String, nullable=False)
    file_path = Column(String, nullable=False)
    file_size = Column(Integer, nullable=False)
    mime_type = Column(String, nullable=False)
    
    # 图像信息
    width = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)
    format = Column(String, nullable=True)
    
    # 元数据
    image_metadata = Column(JSON, nullable=True)
    
    # 时间信息
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # 关联关系
    workflow = relationship("WorkflowModel", back_populates="images")


class WorkflowResultModel(Base):
    """工作流结果数据库模型"""
    __tablename__ = "workflow_results"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    workflow_id = Column(String, ForeignKey("workflow_models.id"), nullable=False)
    
    # Google搜图结果
    search_query = Column(String, nullable=True)
    search_results = Column(JSON, nullable=True)  # 搜索结果列表
    search_total_results = Column(Integer, nullable=True)
    search_processing_time = Column(Float, nullable=True)
    
    # Topaz增强结果
    enhanced_image_path = Column(String, nullable=True)
    enhancement_scale = Column(Float, nullable=True)
    enhancement_processing_time = Column(Float, nullable=True)
    enhancement_settings = Column(JSON, nullable=True)
    
    # 质量分析
    quality_metrics = Column(JSON, nullable=True)
    
    # 时间信息
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关联关系
    workflow = relationship("WorkflowModel", back_populates="results")


# Pydantic模型（API接口）
class ImageInfo(BaseModel):
    """图像信息"""
    id: str
    filename: str
    original_filename: str
    file_size: int
    mime_type: str
    width: Optional[int] = None
    height: Optional[int] = None
    format: Optional[str] = None
    url: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class SearchResult(BaseModel):
    """搜索结果"""
    url: str
    title: str
    source: str
    thumbnail_url: Optional[str] = None
    similarity: Optional[float] = None
    metadata: Optional[Dict[str, Any]] = None


class SearchResults(BaseModel):
    """搜索结果集合"""
    query: str
    images: List[SearchResult]
    total_results: int
    processing_time: float
    best_match: Optional[SearchResult] = None


class EnhancedImage(BaseModel):
    """增强后的图像"""
    url: str
    file_path: str
    scale: float
    format: str
    size: int
    width: int
    height: int
    processing_time: float
    settings: Optional[Dict[str, Any]] = None


class QualityMetrics(BaseModel):
    """质量指标"""
    sharpness_score: Optional[float] = None
    noise_level: Optional[float] = None
    contrast_score: Optional[float] = None
    brightness_score: Optional[float] = None
    color_saturation: Optional[float] = None
    overall_quality: Optional[float] = None


class WorkflowResults(BaseModel):
    """工作流结果"""
    search_results: Optional[SearchResults] = None
    enhanced_image: Optional[EnhancedImage] = None
    quality_metrics: Optional[QualityMetrics] = None


class WorkflowOptions(BaseModel):
    """工作流选项"""
    enable_google_search: bool = Field(default=True, description="启用Google搜图")
    enable_topaz_enhancement: bool = Field(default=True, description="启用Topaz增强")
    enhancement_scale: float = Field(default=2.0, ge=1.0, le=6.0, description="增强倍数")
    search_limit: int = Field(default=10, ge=1, le=50, description="搜索结果限制")
    quality_analysis: bool = Field(default=True, description="启用质量分析")


class WorkflowCreate(BaseModel):
    """创建工作流请求"""
    user_id: Optional[str] = None
    options: Optional[WorkflowOptions] = None


class WorkflowUpdate(BaseModel):
    """更新工作流请求"""
    status: Optional[WorkflowStatus] = None
    current_step: Optional[WorkflowStep] = None
    progress: Optional[float] = Field(None, ge=0.0, le=100.0)
    error_message: Optional[str] = None
    error_details: Optional[Dict[str, Any]] = None


class WorkflowExecutionModel(Base):
    """工作流执行记录数据库模型"""
    __tablename__ = "workflow_execution_models"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    workflow_id = Column(String, ForeignKey("workflow_models.id"), nullable=False)
    user_id = Column(String, nullable=True)
    
    # 执行状态
    status = Column(String, default="pending", nullable=False)
    progress = Column(Float, default=0.0, nullable=False)
    current_step = Column(String, nullable=True)
    
    # 输入输出数据
    input_params = Column(JSON, nullable=True)
    output_data = Column(JSON, nullable=True)
    
    # 时间信息
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 错误信息
    error_message = Column(Text, nullable=True)
    error_details = Column(JSON, nullable=True)
    
    # 关联关系
    workflow = relationship("WorkflowModel", back_populates="executions")


class WorkflowResponse(BaseModel):
    """工作流响应"""
    id: str
    user_id: Optional[str] = None
    status: WorkflowStatus
    current_step: WorkflowStep
    progress: float
    
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    updated_at: datetime
    
    options: Optional[WorkflowOptions] = None
    error_message: Optional[str] = None
    error_details: Optional[Dict[str, Any]] = None
    
    images: List[ImageInfo] = []
    results: Optional[WorkflowResults] = None
    
    class Config:
        from_attributes = True


class WorkflowListResponse(BaseModel):
    """工作流列表响应"""
    workflows: List[WorkflowResponse]
    total: int
    page: int
    limit: int
    has_next: bool
    has_prev: bool


class StartWorkflowRequest(BaseModel):
    """启动工作流请求"""
    image_id: str
    options: Optional[WorkflowOptions] = None


class StartWorkflowResponse(BaseModel):
    """启动工作流响应"""
    workflow_id: str
    status: WorkflowStatus
    estimated_time: Optional[int] = None  # 预估处理时间（秒）


class UploadImageRequest(BaseModel):
    """上传图像请求（用于文档）"""
    pass  # 实际使用 multipart/form-data


class UploadImageResponse(BaseModel):
    """上传图像响应"""
    image_id: str
    filename: str
    file_size: int
    mime_type: str
    width: Optional[int] = None
    height: Optional[int] = None
    url: str


class WorkflowStatusResponse(BaseModel):
    """工作流状态响应"""
    workflow_id: str
    status: WorkflowStatus
    current_step: WorkflowStep
    progress: float
    results: Optional[WorkflowResults] = None
    error: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    estimated_remaining_time: Optional[int] = None  # 预估剩余时间（秒）