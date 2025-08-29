"""
向量搜索API端点
提供向量数据库管理和搜索功能
"""

from fastapi import APIRouter, HTTPException, Depends, status, Query
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime
import logging

from app.services.vector_search_service import get_vector_search_service
from app.core.auth import get_current_user_optional
from app.models.auth import User

logger = logging.getLogger(__name__)
router = APIRouter()


# Pydantic 模型
class VectorSearchRequest(BaseModel):
    """向量搜索请求"""
    image_id: str = Field(..., description="图像ID")
    limit: int = Field(default=10, ge=1, le=100, description="返回结果数量")
    score_threshold: float = Field(default=0.5, ge=0.0, le=1.0, description="相似度阈值")


class VectorSearchResult(BaseModel):
    """向量搜索结果"""
    image_id: str
    score: float
    point_id: str
    metadata: Dict[str, Any]
    created_at: Optional[str] = None


class VectorSearchResponse(BaseModel):
    """向量搜索响应"""
    query_image_id: str
    results: List[VectorSearchResult]
    total_results: int
    search_time: float
    status: str = "success"


class CollectionInfo(BaseModel):
    """集合信息"""
    name: str
    vectors_count: int
    points_count: int
    status: str
    disk_data_size: int
    ram_data_size: int


class HealthCheckResponse(BaseModel):
    """健康检查响应"""
    status: str
    client_initialized: bool
    host: str
    port: int
    collection: str
    collection_info: Optional[CollectionInfo] = None
    error: Optional[str] = None


@router.get("/health", response_model=HealthCheckResponse)
async def vector_search_health_check():
    """
    向量搜索服务健康检查
    """
    try:
        vector_service = get_vector_search_service()
        health = vector_service.health_check()
        
        # 转换集合信息格式
        if health.get("collection_info"):
            collection_info = CollectionInfo(**health["collection_info"])
            health["collection_info"] = collection_info
        
        return HealthCheckResponse(**health)
        
    except Exception as e:
        logger.error(f"健康检查失败: {e}")
        return HealthCheckResponse(
            status="error",
            client_initialized=False,
            host="unknown",
            port=0,
            collection="unknown",
            error=str(e)
        )


@router.post("/search", response_model=VectorSearchResponse)
async def search_vectors(
    request: VectorSearchRequest,
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """
    根据图像ID搜索相似向量
    """
    start_time = datetime.utcnow()
    
    try:
        # 这里应该从数据库获取image_id对应的CLIP特征
        # 为了演示，我们暂时跳过这一步
        raise HTTPException(
            status_code=501,
            detail="此端点需要完整的数据库集成支持"
        )
        
    except Exception as e:
        logger.error(f"向量搜索失败: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"搜索失败: {str(e)}"
        )


@router.get("/collection/info", response_model=CollectionInfo)
async def get_collection_info(
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """
    获取向量集合信息
    """
    try:
        vector_service = get_vector_search_service()
        info = vector_service.get_collection_info()
        
        if not info:
            raise HTTPException(
                status_code=503,
                detail="向量数据库服务不可用"
            )
        
        return CollectionInfo(**info)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取集合信息失败: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"获取集合信息失败: {str(e)}"
        )


@router.delete("/vectors/{image_id}")
async def delete_vector(
    image_id: str,
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """
    删除指定图像的向量
    """
    try:
        vector_service = get_vector_search_service()
        success = vector_service.delete_image_embedding(image_id)
        
        if success:
            return {"message": f"成功删除图像 {image_id} 的向量"}
        else:
            raise HTTPException(
                status_code=404,
                detail=f"未找到图像 {image_id} 的向量"
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"删除向量失败: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"删除失败: {str(e)}"
        )


@router.get("/stats")
async def get_vector_stats(
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """
    获取向量数据库统计信息
    """
    try:
        vector_service = get_vector_search_service()
        
        # 健康检查
        health = vector_service.health_check()
        
        if health["status"] != "healthy":
            return {
                "status": "unhealthy",
                "error": health.get("error", "服务不可用"),
                "statistics": None
            }
        
        # 获取统计信息
        collection_info = vector_service.get_collection_info()
        
        stats = {
            "status": "healthy",
            "service_info": {
                "host": vector_service.host,
                "port": vector_service.port,
                "collection_name": vector_service.collection_name,
                "vector_dimension": vector_service.vector_dim
            },
            "collection_stats": collection_info,
            "performance_metrics": {
                "client_initialized": True,
                "last_check": datetime.utcnow().isoformat()
            }
        }
        
        return stats
        
    except Exception as e:
        logger.error(f"获取统计信息失败: {e}")
        return {
            "status": "error",
            "error": str(e),
            "statistics": None
        }


# 测试端点（仅开发环境）
@router.post("/test/add-random-vector")
async def add_test_vector():
    """
    添加测试向量（仅用于开发测试）
    """
    try:
        import numpy as np
        import uuid
        
        vector_service = get_vector_search_service()
        
        # 创建随机向量
        test_embedding = np.random.rand(512).astype(np.float32)
        test_image_id = f"test_{str(uuid.uuid4())[:8]}"
        test_metadata = {
            "filename": f"test_{test_image_id}.jpg",
            "width": 800,
            "height": 600,
            "test": True,
            "created_for": "development_testing"
        }
        
        success = vector_service.add_image_embedding(
            image_id=test_image_id,
            embedding=test_embedding,
            metadata=test_metadata
        )
        
        if success:
            return {
                "message": "测试向量添加成功",
                "image_id": test_image_id,
                "vector_dim": len(test_embedding),
                "metadata": test_metadata
            }
        else:
            raise HTTPException(
                status_code=500,
                detail="测试向量添加失败"
            )
            
    except Exception as e:
        logger.error(f"添加测试向量失败: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"测试失败: {str(e)}"
        )


@router.post("/test/search-random")
async def test_random_search():
    """
    使用随机向量进行搜索测试
    """
    try:
        import numpy as np
        
        vector_service = get_vector_search_service()
        
        # 创建随机查询向量
        query_embedding = np.random.rand(512).astype(np.float32)
        
        # 执行搜索
        results = vector_service.search_similar_images(
            query_embedding=query_embedding,
            limit=5,
            score_threshold=0.0  # 降低阈值以获得更多结果
        )
        
        return {
            "message": "随机向量搜索测试",
            "query_vector_dim": len(query_embedding),
            "results_count": len(results),
            "results": results[:3] if results else [],  # 只返回前3个结果
            "search_successful": len(results) > 0
        }
        
    except Exception as e:
        logger.error(f"随机搜索测试失败: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"测试失败: {str(e)}"
        )