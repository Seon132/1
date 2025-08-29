from sqlalchemy import Column, Integer, String, DateTime, Text, Float, Boolean, ForeignKey, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from enum import Enum

Base = declarative_base()

class SearchType(str, Enum):
    """搜索类型枚举"""
    TEXT = "text"
    IMAGE = "image"
    SIMILAR = "similar"
    REVERSE = "reverse"
    HYBRID = "hybrid"

class SearchStatus(str, Enum):
    """搜索状态枚举"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

class SearchHistoryModel(Base):
    """搜索历史数据库模型"""
    __tablename__ = "search_history_records"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    search_type = Column(String(20), nullable=False, default=SearchType.TEXT)
    query_text = Column(Text, nullable=True)
    query_image_path = Column(String(500), nullable=True)
    search_params = Column(JSON, nullable=True)
    results_count = Column(Integer, default=0)
    search_time = Column(Float, nullable=True)  # 搜索耗时（秒）
    status = Column(String(20), default=SearchStatus.PENDING)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关联关系
    user = relationship("UserModel", back_populates="search_history")
    search_results = relationship("SearchResultModel", back_populates="search_history", cascade="all, delete-orphan")

class SearchResultModel(Base):
    """搜索结果数据库模型"""
    __tablename__ = "search_results"
    
    id = Column(Integer, primary_key=True, index=True)
    search_history_id = Column(Integer, ForeignKey("search_history.id"), nullable=False)
    image_id = Column(Integer, ForeignKey("images.id"), nullable=False)
    similarity_score = Column(Float, nullable=True)
    relevance_score = Column(Float, nullable=True)
    rank_position = Column(Integer, nullable=False)
    match_details = Column(JSON, nullable=True)  # 匹配详情
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # 关联关系
    search_history = relationship("SearchHistoryModel", back_populates="search_results")
    image = relationship("ImageModel", back_populates="search_results")

class SearchIndexModel(Base):
    """搜索索引数据库模型"""
    __tablename__ = "search_index"
    
    id = Column(Integer, primary_key=True, index=True)
    image_id = Column(Integer, ForeignKey("images.id"), nullable=False, unique=True)
    text_features = Column(Text, nullable=True)  # 文本特征
    visual_features = Column(Text, nullable=True)  # 视觉特征向量
    semantic_features = Column(Text, nullable=True)  # 语义特征
    keywords = Column(JSON, nullable=True)  # 关键词列表
    tags = Column(JSON, nullable=True)  # 标签列表
    index_version = Column(String(20), default="1.0")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关联关系
    image = relationship("ImageModel", back_populates="search_index")

# Pydantic 模型
class SearchRequest(BaseModel):
    """搜索请求模型"""
    query_text: Optional[str] = None
    query_image_path: Optional[str] = None
    search_type: SearchType = SearchType.TEXT
    similarity_threshold: float = 0.7
    max_results: int = 50
    include_metadata: bool = True
    filters: Optional[Dict[str, Any]] = None
    
    class Config:
        use_enum_values = True

class SearchResult(BaseModel):
    """搜索结果模型"""
    image_id: int
    filename: str
    file_path: str
    similarity_score: Optional[float] = None
    relevance_score: Optional[float] = None
    rank_position: int
    match_details: Optional[Dict[str, Any]] = None
    image_metadata: Optional[Dict[str, Any]] = None
    
class SearchResponse(BaseModel):
    """搜索响应模型"""
    search_id: int
    results: List[SearchResult]
    total_count: int
    search_time: float
    query_text: Optional[str] = None
    search_type: SearchType
    status: SearchStatus
    
    class Config:
        use_enum_values = True

class SearchHistoryResponse(BaseModel):
    """搜索历史响应模型"""
    id: int
    search_type: SearchType
    query_text: Optional[str] = None
    query_image_path: Optional[str] = None
    results_count: int
    search_time: Optional[float] = None
    status: SearchStatus
    created_at: datetime
    
    class Config:
        use_enum_values = True
        from_attributes = True

class SearchStatsResponse(BaseModel):
    """搜索统计响应模型"""
    total_searches: int
    successful_searches: int
    failed_searches: int
    average_search_time: float
    popular_queries: List[Dict[str, Any]]
    search_types_distribution: Dict[str, int]
    
class IndexUpdateRequest(BaseModel):
    """索引更新请求模型"""
    image_ids: Optional[List[int]] = None
    force_rebuild: bool = False
    update_text_features: bool = True
    update_visual_features: bool = True
    update_semantic_features: bool = True
    
class IndexStatus(BaseModel):
    """索引状态模型"""
    total_images: int
    indexed_images: int
    pending_images: int
    index_version: str
    last_updated: Optional[datetime] = None
    
    class Config:
        from_attributes = True