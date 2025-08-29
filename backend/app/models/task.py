"""任务数据模型"""

from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field
from enum import Enum


class TaskStatus(str, Enum):
    """任务状态枚举"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    RETRY = "retry"


class TaskType(str, Enum):
    """任务类型枚举"""
    IMAGE_UPLOAD = "image_upload"
    IMAGE_PROCESS = "image_process"
    IMAGE_ENHANCE = "image_enhance"
    AI_ANALYSIS = "ai_analysis"
    REVERSE_SEARCH = "reverse_search"
    WORKFLOW = "workflow"
    BROWSER_SEARCH = "browser_search"


class TaskPriority(str, Enum):
    """任务优先级枚举"""
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class TaskModel(BaseModel):
    """任务数据模型"""
    id: Optional[str] = None
    task_id: str  # Celery任务ID
    task_type: TaskType
    status: TaskStatus = TaskStatus.PENDING
    priority: TaskPriority = TaskPriority.NORMAL
    
    # 任务参数
    params: Dict[str, Any] = Field(default_factory=dict)
    
    # 任务结果
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    
    # 时间信息
    created_at: datetime = Field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    # 进度信息
    progress: int = Field(default=0, ge=0, le=100)
    current_step: Optional[str] = None
    total_steps: Optional[int] = None
    
    # 用户信息
    user_id: Optional[str] = None
    
    # 重试信息
    retry_count: int = Field(default=0, ge=0)
    max_retries: int = Field(default=3, ge=0)
    
    # 资源使用
    processing_time: Optional[float] = None
    memory_usage: Optional[int] = None
    
    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class TaskCreateRequest(BaseModel):
    """创建任务请求模型"""
    task_type: TaskType
    priority: TaskPriority = TaskPriority.NORMAL
    params: Dict[str, Any] = Field(default_factory=dict)
    user_id: Optional[str] = None
    max_retries: int = Field(default=3, ge=0)


class TaskUpdateRequest(BaseModel):
    """更新任务请求模型"""
    status: Optional[TaskStatus] = None
    progress: Optional[int] = Field(None, ge=0, le=100)
    current_step: Optional[str] = None
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    processing_time: Optional[float] = None
    memory_usage: Optional[int] = None


class TaskResponse(BaseModel):
    """任务响应模型"""
    id: str
    task_id: str
    task_type: TaskType
    status: TaskStatus
    priority: TaskPriority
    progress: int
    current_step: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    processing_time: Optional[float] = None
    
    # 可选的结果信息
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    
    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class TaskSearchRequest(BaseModel):
    """任务搜索请求模型"""
    task_type: Optional[TaskType] = None
    status: Optional[TaskStatus] = None
    priority: Optional[TaskPriority] = None
    user_id: Optional[str] = None
    created_after: Optional[datetime] = None
    created_before: Optional[datetime] = None
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class TaskSearchResponse(BaseModel):
    """任务搜索响应模型"""
    tasks: List[TaskResponse]
    total: int
    limit: int
    offset: int
    has_more: bool


class TaskStatsResponse(BaseModel):
    """任务统计响应模型"""
    total_tasks: int
    pending_tasks: int
    processing_tasks: int
    completed_tasks: int
    failed_tasks: int
    cancelled_tasks: int
    average_processing_time: Optional[float] = None
    success_rate: float