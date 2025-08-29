"""图像数据模型"""

from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field
from enum import Enum


class ImageStatus(str, Enum):
    """图像状态枚举"""
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    PROCESSED = "processed"
    ENHANCED = "enhanced"
    FAILED = "failed"


class ImageFormat(str, Enum):
    """图像格式枚举"""
    JPEG = "jpeg"
    PNG = "png"
    GIF = "gif"
    BMP = "bmp"
    WEBP = "webp"
    TIFF = "tiff"


class ImageModel(BaseModel):
    """图像数据模型"""
    id: Optional[str] = None
    filename: str
    original_filename: str
    file_path: str
    file_size: int
    width: int
    height: int
    format: ImageFormat
    status: ImageStatus = ImageStatus.UPLOADED
    upload_time: datetime = Field(default_factory=datetime.utcnow)
    process_time: Optional[datetime] = None
    user_id: Optional[str] = None
    
    # 图像分析结果
    ai_description: Optional[str] = None
    ai_tags: Optional[List[str]] = None
    features: Optional[Dict[str, Any]] = None
    quality_metrics: Optional[Dict[str, float]] = None
    
    # 增强处理信息
    enhanced_path: Optional[str] = None
    enhancement_params: Optional[Dict[str, Any]] = None
    processing_time: Optional[float] = None
    
    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class ImageCreateRequest(BaseModel):
    """创建图像请求模型"""
    filename: str
    original_filename: str
    file_size: int
    width: int
    height: int
    format: ImageFormat
    user_id: Optional[str] = None


class ImageUpdateRequest(BaseModel):
    """更新图像请求模型"""
    status: Optional[ImageStatus] = None
    ai_description: Optional[str] = None
    ai_tags: Optional[List[str]] = None
    features: Optional[Dict[str, Any]] = None
    quality_metrics: Optional[Dict[str, float]] = None
    enhanced_path: Optional[str] = None
    enhancement_params: Optional[Dict[str, Any]] = None
    processing_time: Optional[float] = None


class ImageResponse(BaseModel):
    """图像响应模型"""
    id: str
    filename: str
    original_filename: str
    file_size: int
    width: int
    height: int
    format: ImageFormat
    status: ImageStatus
    upload_time: datetime
    process_time: Optional[datetime] = None
    
    # 可选的分析结果
    ai_description: Optional[str] = None
    ai_tags: Optional[List[str]] = None
    quality_score: Optional[float] = None
    
    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class ImageSearchRequest(BaseModel):
    """图像搜索请求模型"""
    query: Optional[str] = None
    tags: Optional[List[str]] = None
    format: Optional[ImageFormat] = None
    status: Optional[ImageStatus] = None
    user_id: Optional[str] = None
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class ImageSearchResponse(BaseModel):
    """图像搜索响应模型"""
    images: List[ImageResponse]
    total: int
    limit: int
    offset: int
    has_more: bool