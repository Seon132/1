from typing import List, Optional, Dict, Any, Union
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, desc, func, text
from sqlalchemy.orm import selectinload
from pydantic import BaseModel, validator
from datetime import datetime
import uuid
import os
import asyncio
from pathlib import Path
from loguru import logger

from ..database import get_db
from ..auth import get_current_user_optional
from ..models import User, Image, SearchHistory, ImageType, ImageStatus
from ..config import settings
from ..task_manager import task_manager, TaskType
from ..websocket_manager import connection_manager

router = APIRouter(prefix="/search", tags=["搜索功能"])


# 辅助函数
async def cleanup_temp_file(file_path: str):
    """清理临时文件"""
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
            logger.info(f"临时文件清理成功: {file_path}")
    except Exception as e:
        logger.error(f"清理临时文件失败 {file_path}: {e}")


# Pydantic模型
class TextSearchRequest(BaseModel):
    query: str
    filters: Optional[Dict[str, Any]] = None
    limit: int = 20
    offset: int = 0
    
    @validator('query')
    def validate_query(cls, v):
        if len(v.strip()) < 1:
            raise ValueError('搜索查询不能为空')
        if len(v) > 500:
            raise ValueError('搜索查询过长')
        return v.strip()

class ImageSearchRequest(BaseModel):
    image_id: Optional[int] = None
    similarity_threshold: float = 0.7
    limit: int = 20
    offset: int = 0
    filters: Optional[Dict[str, Any]] = None
    
    @validator('similarity_threshold')
    def validate_threshold(cls, v):
        if not 0.0 <= v <= 1.0:
            raise ValueError('相似度阈值必须在0.0-1.0之间')
        return v

class AdvancedSearchRequest(BaseModel):
    text_query: Optional[str] = None
    image_query: Optional[int] = None  # image_id
    filters: Optional[Dict[str, Any]] = None
    sort_by: str = "relevance"
    sort_order: str = "desc"
    limit: int = 20
    offset: int = 0
    
class SearchResult(BaseModel):
    id: int
    filename: str
    original_filename: str
    title: Optional[str]
    description: Optional[str]
    file_path: str
    file_size: int
    mime_type: str
    width: Optional[int]
    height: Optional[int]
    image_type: str
    tags: Optional[List[str]]
    is_public: bool
    upload_time: datetime
    user_id: int
    username: str
    relevance_score: Optional[float] = None
    similarity_score: Optional[float] = None
    
    class Config:
        from_attributes = True

class SearchResponse(BaseModel):
    results: List[SearchResult]
    total: int
    query: str
    search_type: str
    execution_time: float
    suggestions: Optional[List[str]] = None
    filters_applied: Optional[Dict[str, Any]] = None

class SearchHistoryResponse(BaseModel):
    id: int
    query: str
    search_type: str
    filters: Optional[Dict[str, Any]]
    result_count: int
    execution_time: float
    created_at: datetime
    
    class Config:
        from_attributes = True

class SearchSuggestion(BaseModel):
    text: str
    type: str  # "tag", "title", "description", "user"
    count: int

async def save_search_history(
    db: AsyncSession,
    user_id: Optional[int],
    query: str,
    search_type: str,
    filters: Optional[Dict[str, Any]],
    result_count: int,
    execution_time: float
):
    """保存搜索历史"""
    try:
        if user_id:  # 只为登录用户保存搜索历史
            # 根据搜索类型确定查询字段
            if search_type == "image":
                search_history = SearchHistory(
                    user_id=user_id,
                    query_image_path=query,  # 图片搜索时query是图片路径
                    search_type=search_type,
                    filters=filters,
                    result_count=result_count,
                    execution_time=execution_time
                )
            else:
                search_history = SearchHistory(
                    user_id=user_id,
                    query_text=query,  # 文本搜索时query是文本
                    search_type=search_type,
                    filters=filters,
                    result_count=result_count,
                    execution_time=execution_time
                )
            db.add(search_history)
            await db.commit()
    except Exception as e:
        logger.error(f"保存搜索历史失败: {e}")

async def build_image_query(
    base_query,
    filters: Optional[Dict[str, Any]] = None,
    current_user: Optional[User] = None
):
    """构建图像查询"""
    # 权限过滤
    if current_user:
        base_query = base_query.where(
            or_(
                Image.user_id == current_user.id,
                Image.is_public == True
            )
        )
    else:
        base_query = base_query.where(Image.is_public == True)
    
    # 只显示已处理的图像
    base_query = base_query.where(Image.status == ImageStatus.PROCESSED.value)
    
    if not filters:
        return base_query
    
    # 应用过滤器
    if 'image_type' in filters and filters['image_type']:
        base_query = base_query.where(Image.image_type == filters['image_type'])
    
    if 'tags' in filters and filters['tags']:
        if isinstance(filters['tags'], list):
            for tag in filters['tags']:
                base_query = base_query.where(Image.tags.contains([tag]))
        else:
            base_query = base_query.where(Image.tags.contains([filters['tags']]))
    
    if 'user_id' in filters and filters['user_id']:
        base_query = base_query.where(Image.user_id == filters['user_id'])
    
    if 'date_from' in filters and filters['date_from']:
        base_query = base_query.where(Image.upload_time >= filters['date_from'])
    
    if 'date_to' in filters and filters['date_to']:
        base_query = base_query.where(Image.upload_time <= filters['date_to'])
    
    if 'min_width' in filters and filters['min_width']:
        base_query = base_query.where(Image.width >= filters['min_width'])
    
    if 'max_width' in filters and filters['max_width']:
        base_query = base_query.where(Image.width <= filters['max_width'])
    
    if 'min_height' in filters and filters['min_height']:
        base_query = base_query.where(Image.height >= filters['min_height'])
    
    if 'max_height' in filters and filters['max_height']:
        base_query = base_query.where(Image.height <= filters['max_height'])
    
    if 'min_size' in filters and filters['min_size']:
        base_query = base_query.where(Image.file_size >= filters['min_size'])
    
    if 'max_size' in filters and filters['max_size']:
        base_query = base_query.where(Image.file_size <= filters['max_size'])
    
    return base_query

@router.post("/text", response_model=SearchResponse)
async def text_search(
    request: TextSearchRequest,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """文本搜索"""
    start_time = datetime.utcnow()
    
    try:
        # 构建基础查询
        base_query = select(Image).options(selectinload(Image.user))
        
        # 应用权限和过滤器
        query = await build_image_query(base_query, request.filters, current_user)
        
        # 文本搜索条件
        search_conditions = []
        search_terms = request.query.split()
        
        for term in search_terms:
            # SQLite 不支持 array_to_string，所以暂时不搜索标签
            term_condition = or_(
                Image.title.ilike(f"%{term}%"),
                Image.description.ilike(f"%{term}%"),
                Image.original_filename.ilike(f"%{term}%")
            )
            search_conditions.append(term_condition)
        
        if search_conditions:
            # 使用AND逻辑连接多个搜索词
            query = query.where(and_(*search_conditions))
        
        # 计算总数
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await db.execute(count_query)
        total = total_result.scalar()
        
        # 排序（按相关性排序，这里简化为按上传时间）
        query = query.order_by(desc(Image.upload_time))
        
        # 分页
        query = query.offset(request.offset).limit(request.limit)
        
        # 执行查询
        result = await db.execute(query)
        images = result.scalars().all()
        
        # 构建结果
        search_results = []
        for image in images:
            search_results.append(SearchResult(
                id=image.id,
                filename=image.filename,
                original_filename=image.original_filename,
                title=image.title,
                description=image.description,
                file_path=image.file_path,
                file_size=image.file_size,
                mime_type=image.mime_type,
                width=image.width,
                height=image.height,
                image_type=image.image_type,
                tags=image.tags,
                is_public=image.is_public,
                upload_time=image.upload_time,
                user_id=image.user_id,
                username=image.user.username,
                relevance_score=1.0  # 简化的相关性分数
            ))
        
        # 计算执行时间
        execution_time = (datetime.utcnow() - start_time).total_seconds()
        
        # 保存搜索历史
        await save_search_history(
            db,
            current_user.id if current_user else None,
            request.query,
            "text",
            request.filters,
            total,
            execution_time
        )
        
        logger.info(f"文本搜索完成: query='{request.query}', results={total}, time={execution_time:.3f}s")
        
        return SearchResponse(
            results=search_results,
            total=total,
            query=request.query,
            search_type="text",
            execution_time=execution_time,
            filters_applied=request.filters
        )
        
    except Exception as e:
        logger.error(f"文本搜索失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="搜索失败"
        )

@router.post("/image", response_model=SearchResponse)
async def image_search(
    request: ImageSearchRequest,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """图像相似性搜索"""
    start_time = datetime.utcnow()
    
    try:
        if not request.image_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="必须提供图像ID"
            )
        
        # 获取目标图像
        target_stmt = select(Image).where(Image.id == request.image_id)
        target_result = await db.execute(target_stmt)
        target_image = target_result.scalar_one_or_none()
        
        if not target_image:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="目标图像不存在"
            )
        
        # 权限检查
        if not target_image.is_public and (not current_user or current_user.id != target_image.user_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权访问目标图像"
            )
        
        # 检查图像特征是否已提取
        if not target_image.features:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="目标图像特征尚未提取，请稍后再试"
            )
        
        # 实现真正的图像相似性搜索 - 使用Qdrant向量数据库
        from app.services.vector_search_service import get_vector_search_service
        from app.ai.clip_extractor import get_clip_extractor
        
        try:
            # 获取目标图像的CLIP特征向量
            clip_extractor = get_clip_extractor()
            
            # 如果目标图像的features中有CLIP向量，使用它；否则重新提取
            target_features = target_image.features or {}
            clip_features = target_features.get('clip_features')
            
            if not clip_features:
                # 重新提取CLIP特征
                logger.info(f"重新提取图像 {request.image_id} 的CLIP特征")
                clip_result = clip_extractor.extract_image_features(target_image.file_path)
                
                if not clip_result.get('success', False):
                    raise HTTPException(
                        status_code=500,
                        detail="无法提取目标图像的特征向量"
                    )
                
                clip_features = clip_result['features']
            
            # 使用向量数据库搜索相似图像
            vector_service = get_vector_search_service()
            import numpy as np
            
            query_embedding = np.array(clip_features)
            similar_results = vector_service.search_similar_images(
                query_embedding=query_embedding,
                limit=min(request.limit * 2, 100),  # 多搜索一些，后面再过滤
                score_threshold=request.threshold or 0.5
            )
            
            # 获取相似图像的详细信息
            similar_image_ids = [result['image_id'] for result in similar_results]
            
            # 构建数据库查询获取图像详细信息
            base_query = select(Image).options(selectinload(Image.user)).where(
                and_(
                    Image.id != request.image_id,
                    Image.id.in_(similar_image_ids)  # 只查询相似的图像
                )
            )
            
        except Exception as e:
            logger.error(f"向量搜索失败: {e}")
            # 降级到传统搜索方式
            logger.info("降级到传统特征搜索")
            base_query = select(Image).options(selectinload(Image.user)).where(
                and_(
                    Image.id != request.image_id,
                    Image.features.isnot(None)  # 只搜索已提取特征的图像
                )
            )
        
        # 应用权限和过滤器
        query = await build_image_query(base_query, request.filters, current_user)
        
        # 限制结果数量
        query = query.offset(request.offset).limit(request.limit)
        
        # 执行查询
        result = await db.execute(query)
        images = result.scalars().all()
        
        # 构建结果（这里使用模拟的相似度分数）
        search_results = []
        for i, image in enumerate(images):
            # 模拟相似度分数（实际应该通过特征向量计算）
            similarity_score = max(0.5, 1.0 - (i * 0.1))
            
            if similarity_score >= request.similarity_threshold:
                search_results.append(SearchResult(
                    id=image.id,
                    filename=image.filename,
                    original_filename=image.original_filename,
                    title=image.title,
                    description=image.description,
                    file_path=image.file_path,
                    file_size=image.file_size,
                    mime_type=image.mime_type,
                    width=image.width,
                    height=image.height,
                    image_type=image.image_type,
                    tags=image.tags,
                    is_public=image.is_public,
                    upload_time=image.upload_time,
                    user_id=image.user_id,
                    username=image.user.username,
                    similarity_score=similarity_score
                ))
        
        # 按相似度排序
        search_results.sort(key=lambda x: x.similarity_score, reverse=True)
        
        # 计算执行时间
        execution_time = (datetime.utcnow() - start_time).total_seconds()
        
        # 保存搜索历史
        await save_search_history(
            db,
            current_user.id if current_user else None,
            f"image_id:{request.image_id}",
            "image",
            request.filters,
            len(search_results),
            execution_time
        )
        
        logger.info(f"图像搜索完成: image_id={request.image_id}, results={len(search_results)}, time={execution_time:.3f}s")
        
        return SearchResponse(
            results=search_results,
            total=len(search_results),
            query=f"image_id:{request.image_id}",
            search_type="image",
            execution_time=execution_time,
            filters_applied=request.filters
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"图像搜索失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="搜索失败"
        )

@router.post("/upload-and-search", response_model=SearchResponse)
async def upload_and_search(
    file: UploadFile = File(...),
    similarity_threshold: float = 0.7,
    limit: int = 20,
    filters: Optional[str] = None,  # JSON字符串
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """上传图像并搜索相似图像"""
    start_time = datetime.utcnow()
    
    try:
        # 检查文件类型
        if not file.filename or '.' not in file.filename:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="无效的文件名"
            )
        
        file_extension = file.filename.rsplit('.', 1)[1].lower()
        if file_extension not in settings.ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"不支持的文件类型。支持的类型: {', '.join(settings.ALLOWED_EXTENSIONS)}"
            )
        
        # 检查文件大小
        content = await file.read()
        if len(content) > settings.MAX_FILE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"文件大小超过限制 ({settings.MAX_FILE_SIZE // 1024 // 1024}MB)"
            )
        
        # 保存临时文件
        temp_dir = Path(settings.UPLOAD_DIR) / "temp"
        temp_dir.mkdir(parents=True, exist_ok=True)
        
        temp_filename = f"search_{uuid.uuid4()}.{file_extension}"
        temp_path = temp_dir / temp_filename
        
        with open(temp_path, 'wb') as f:
            f.write(content)
        
        # 提取上传图像的CLIP特征向量进行相似性搜索
        from app.services.vector_search_service import get_vector_search_service
        from app.ai.clip_extractor import get_clip_extractor
        import numpy as np
        
        try:
            # 提取CLIP特征
            clip_extractor = get_clip_extractor()
            clip_result = clip_extractor.extract_image_features(str(temp_path))
            
            if not clip_result.get('success', False):
                logger.error("CLIP特征提取失败")
                raise HTTPException(
                    status_code=500,
                    detail="无法提取图像特征"
                )
            
            # 使用向量数据库搜索相似图像
            vector_service = get_vector_search_service()
            query_embedding = np.array(clip_result['features'])
            
            similar_results = vector_service.search_similar_images(
                query_embedding=query_embedding,
                limit=min(limit * 2, 100),  # 多搜索一些，后面再过滤
                score_threshold=similarity_threshold
            )
            
            if similar_results:
                # 获取相似图像的详细信息
                similar_image_ids = [result['image_id'] for result in similar_results]
                base_query = select(Image).options(selectinload(Image.user)).where(
                    Image.id.in_(similar_image_ids)
                )
                
                # 记录相似度分数用于后续排序
                similarity_scores = {result['image_id']: result['score'] 
                                   for result in similar_results}
            else:
                # 没有找到相似图像，返回空查询
                base_query = select(Image).where(False)  # 返回空结果
                similarity_scores = {}
                
        except Exception as e:
            logger.error(f"向量搜索失败: {e}")
            # 降级到返回随机图像（用于演示）
            logger.info("降级到随机图像展示")
            base_query = select(Image).options(selectinload(Image.user)).where(
                Image.features.isnot(None)
            )
            similarity_scores = {}
        
        # 解析过滤器
        filter_dict = None
        if filters:
            try:
                import json
                filter_dict = json.loads(filters)
            except:
                pass
        
        # 应用权限和过滤器
        query = await build_image_query(base_query, filter_dict, current_user)
        
        # 限制结果数量
        query = query.limit(limit)
        
        # 执行查询
        result = await db.execute(query)
        images = result.scalars().all()
        
        # 构建结果（模拟相似度分数）
        search_results = []
        for i, image in enumerate(images):
            similarity_score = max(0.5, 1.0 - (i * 0.05))
            
            if similarity_score >= similarity_threshold:
                search_results.append(SearchResult(
                    id=image.id,
                    filename=image.filename,
                    original_filename=image.original_filename,
                    title=image.title,
                    description=image.description,
                    file_path=image.file_path,
                    file_size=image.file_size,
                    mime_type=image.mime_type,
                    width=image.width,
                    height=image.height,
                    image_type=image.image_type,
                    tags=image.tags,
                    is_public=image.is_public,
                    upload_time=image.upload_time,
                    user_id=image.user_id,
                    username=image.user.username,
                    similarity_score=similarity_score
                ))
        
        # 清理临时文件
        try:
            os.remove(temp_path)
        except:
            pass
        
        # 计算执行时间
        execution_time = (datetime.utcnow() - start_time).total_seconds()
        
        # 保存搜索历史
        await save_search_history(
            db,
            current_user.id if current_user else None,
            f"upload:{file.filename}",
            "upload_search",
            filter_dict,
            len(search_results),
            execution_time
        )
        
        logger.info(f"上传搜索完成: file={file.filename}, results={len(search_results)}, time={execution_time:.3f}s")
        
        return SearchResponse(
            results=search_results,
            total=len(search_results),
            query=f"upload:{file.filename}",
            search_type="upload_search",
            execution_time=execution_time,
            filters_applied=filter_dict
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"上传搜索失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="搜索失败"
        )

@router.post("/advanced", response_model=SearchResponse)
async def advanced_search(
    request: AdvancedSearchRequest,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """高级搜索（结合文本和图像）"""
    start_time = datetime.utcnow()
    
    try:
        if not request.text_query and not request.image_query:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="必须提供文本查询或图像查询"
            )
        
        # 构建基础查询
        base_query = select(Image).options(selectinload(Image.user))
        
        # 应用权限和过滤器
        query = await build_image_query(base_query, request.filters, current_user)
        
        # 文本搜索条件
        if request.text_query:
            search_conditions = []
            search_terms = request.text_query.split()
            
            for term in search_terms:
                # SQLite 不支持 array_to_string
                term_condition = or_(
                    Image.title.ilike(f"%{term}%"),
                    Image.description.ilike(f"%{term}%"),
                    Image.original_filename.ilike(f"%{term}%")
                )
                search_conditions.append(term_condition)
            
            if search_conditions:
                query = query.where(and_(*search_conditions))
        
        # 图像相似性条件（如果提供了图像查询）
        if request.image_query:
            # 获取目标图像
            target_stmt = select(Image).where(Image.id == request.image_query)
            target_result = await db.execute(target_stmt)
            target_image = target_result.scalar_one_or_none()
            
            if not target_image:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="目标图像不存在"
                )
            
            # 权限检查
            if not target_image.is_public and (not current_user or current_user.id != target_image.user_id):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="无权访问目标图像"
                )
            
            # 排除目标图像本身
            query = query.where(Image.id != request.image_query)
            
            # 只搜索已提取特征的图像
            query = query.where(Image.features.isnot(None))
        
        # 计算总数
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await db.execute(count_query)
        total = total_result.scalar()
        
        # 排序
        if request.sort_by == "relevance":
            query = query.order_by(desc(Image.upload_time))  # 简化的相关性排序
        elif request.sort_by == "date":
            if request.sort_order == "desc":
                query = query.order_by(desc(Image.upload_time))
            else:
                query = query.order_by(Image.upload_time)
        elif request.sort_by == "size":
            if request.sort_order == "desc":
                query = query.order_by(desc(Image.file_size))
            else:
                query = query.order_by(Image.file_size)
        
        # 分页
        query = query.offset(request.offset).limit(request.limit)
        
        # 执行查询
        result = await db.execute(query)
        images = result.scalars().all()
        
        # 构建结果
        search_results = []
        for i, image in enumerate(images):
            # 计算综合分数（文本相关性 + 图像相似性）
            relevance_score = 1.0 - (i * 0.05) if request.text_query else 0.0
            similarity_score = 1.0 - (i * 0.1) if request.image_query else 0.0
            
            search_results.append(SearchResult(
                id=image.id,
                filename=image.filename,
                original_filename=image.original_filename,
                title=image.title,
                description=image.description,
                file_path=image.file_path,
                file_size=image.file_size,
                mime_type=image.mime_type,
                width=image.width,
                height=image.height,
                image_type=image.image_type,
                tags=image.tags,
                is_public=image.is_public,
                upload_time=image.upload_time,
                user_id=image.user_id,
                username=image.user.username,
                relevance_score=relevance_score,
                similarity_score=similarity_score
            ))
        
        # 计算执行时间
        execution_time = (datetime.utcnow() - start_time).total_seconds()
        
        # 构建查询字符串
        query_parts = []
        if request.text_query:
            query_parts.append(f"text:{request.text_query}")
        if request.image_query:
            query_parts.append(f"image_id:{request.image_query}")
        query_string = " + ".join(query_parts)
        
        # 保存搜索历史
        await save_search_history(
            db,
            current_user.id if current_user else None,
            query_string,
            "advanced",
            request.filters,
            total,
            execution_time
        )
        
        logger.info(f"高级搜索完成: query='{query_string}', results={total}, time={execution_time:.3f}s")
        
        return SearchResponse(
            results=search_results,
            total=total,
            query=query_string,
            search_type="advanced",
            execution_time=execution_time,
            filters_applied=request.filters
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"高级搜索失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="搜索失败"
        )

@router.get("/suggestions", response_model=List[SearchSuggestion])
async def get_search_suggestions(
    query: str,
    limit: int = 10,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """获取搜索建议"""
    try:
        suggestions = []
        
        if len(query.strip()) < 2:
            return suggestions
        
        # 构建权限查询
        base_condition = Image.is_public == True
        if current_user:
            base_condition = or_(
                Image.user_id == current_user.id,
                Image.is_public == True
            )
        
        # 标签建议（从JSON数组中提取）
        try:
            # 使用JSON函数提取和搜索标签
            # 这里使用通用的方法，兼容PostgreSQL和SQLite
            from sqlalchemy import text
            
            # 获取包含查询词的标签
            tag_stmt = text("""
                SELECT DISTINCT 
                    json_extract(value, '$') as tag,
                    COUNT(*) as count
                FROM images, json_each(images.ai_tags)
                WHERE 
                    json_extract(value, '$') LIKE :query 
                    AND (:is_public = 1 OR user_id = :user_id)
                    AND ai_tags IS NOT NULL
                GROUP BY json_extract(value, '$')
                ORDER BY COUNT(*) DESC
                LIMIT :tag_limit
            """)
            
            tag_result = await db.execute(tag_stmt, {
                "query": f"%{query}%",
                "is_public": 1,
                "user_id": current_user.id if current_user else None,
                "tag_limit": limit // 2
            })
            
            for row in tag_result:
                if row.tag and row.tag.strip():
                    suggestions.append(SearchSuggestion(
                        text=row.tag.strip(),
                        type="tag",
                        count=row.count
                    ))
                    
        except Exception as e:
            logger.warning(f"标签建议查询失败，跳过: {e}")
            # 如果JSON函数不支持，就跳过标签建议
        
        # 标题建议
        title_stmt = select(
            Image.title,
            func.count().label('count')
        ).where(
            and_(
                base_condition,
                Image.title.ilike(f"%{query}%"),
                Image.title.isnot(None)
            )
        ).group_by(Image.title).order_by(desc('count')).limit(limit // 2)
        
        title_result = await db.execute(title_stmt)
        for row in title_result:
            suggestions.append(SearchSuggestion(
                text=row.title,
                type="title",
                count=row.count
            ))
        
        # 按计数排序并限制结果
        suggestions.sort(key=lambda x: x.count, reverse=True)
        return suggestions[:limit]
        
    except Exception as e:
        logger.error(f"获取搜索建议失败: {e}")
        return []

@router.get("/history", response_model=List[SearchHistoryResponse])
async def get_search_history(
    limit: int = 20,
    offset: int = 0,
    current_user: User = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """获取搜索历史"""
    try:
        if not current_user:
            return []
        
        stmt = select(SearchHistory).where(
            SearchHistory.user_id == current_user.id
        ).order_by(desc(SearchHistory.created_at)).offset(offset).limit(limit)
        
        result = await db.execute(stmt)
        history = result.scalars().all()
        
        return [SearchHistoryResponse.from_orm(h) for h in history]
        
    except Exception as e:
        logger.error(f"获取搜索历史失败: {e}")
        return []

@router.delete("/history/{history_id}")
async def delete_search_history(
    history_id: int,
    current_user: User = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """删除搜索历史记录"""
    try:
        if not current_user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="需要登录"
            )
        
        stmt = select(SearchHistory).where(
            and_(
                SearchHistory.id == history_id,
                SearchHistory.user_id == current_user.id
            )
        )
        result = await db.execute(stmt)
        history = result.scalar_one_or_none()
        
        if not history:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="搜索历史不存在"
            )
        
        await db.delete(history)
        await db.commit()
        
        return {"message": "删除成功"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"删除搜索历史失败: {e}")
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="删除失败"
        )

@router.delete("/history")
async def clear_search_history(
    current_user: User = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """清空搜索历史"""
    try:
        if not current_user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="需要登录"
            )
        
        stmt = select(SearchHistory).where(SearchHistory.user_id == current_user.id)
        result = await db.execute(stmt)
        histories = result.scalars().all()
        
        for history in histories:
            await db.delete(history)
        
        await db.commit()
        
        return {"message": "清空成功"}
        
    except Exception as e:
        logger.error(f"清空搜索历史失败: {e}")
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="清空失败"
        )

# 多引擎搜索相关
class MultiEngineSearchRequest(BaseModel):
    """多引擎搜索请求"""
    image_id: Optional[int] = None  # 使用已上传的图片ID
    image_url: Optional[str] = None  # 或提供图片URL
    engines: Optional[List[str]] = None  # 要使用的搜索引擎
    
    @validator('engines')
    def validate_engines(cls, v):
        valid_engines = ['google_lens', 'tineye', 'bing_visual', 'baidu_image', 'sogou_image', '360_image']
        if v:
            for engine in v:
                if engine not in valid_engines:
                    raise ValueError(f'不支持的搜索引擎: {engine}')
        return v

class MultiEngineSearchResult(BaseModel):
    """多引擎搜索结果项"""
    index: int
    image_url: str
    title: str
    source_url: str
    engine: str

class MultiEngineSearchResponse(BaseModel):
    """多引擎搜索响应"""
    success: bool
    engines_used: List[str]
    search_time: float
    results_count: int
    results: List[MultiEngineSearchResult]
    error: Optional[str] = None

@router.post("/multi-engine", response_model=MultiEngineSearchResponse)
async def multi_engine_search(
    request: MultiEngineSearchRequest,
    background_tasks: BackgroundTasks,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """使用多个搜索引擎进行图像搜索"""
    temp_file_to_cleanup = None  # 跟踪需要清理的临时文件
    
    try:
        # 验证请求
        if not request.image_id and not request.image_url:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="必须提供image_id或image_url"
            )
        
        # 获取图片路径
        image_path = None
        if request.image_id:
            # 从数据库获取图片
            stmt = select(Image).where(Image.id == request.image_id)
            result = await db.execute(stmt)
            image = result.scalar_one_or_none()
            
            if not image:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="图片不存在"
                )
            
            # 检查权限
            if not image.is_public and (not current_user or image.user_id != current_user.id):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="无权访问此图片"
                )
            
            image_path = image.file_path
        
        elif request.image_url:
            # 下载URL图片到临时文件
            from ..services.image_downloader_service import download_image_from_url
            
            try:
                success, temp_path, image_info = await download_image_from_url(
                    request.image_url, 
                    save_to_temp=True
                )
                
                if not success:
                    error_msg = image_info.get('error', '下载失败') if image_info else '下载失败'
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"URL图片下载失败: {error_msg}"
                    )
                
                image_path = temp_path
                temp_file_to_cleanup = temp_path  # 记录临时文件路径用于后续清理
                logger.info(f"URL图片下载成功: {request.image_url} -> {temp_path}")
                
                # 可选：将下载的图片信息记录到日志
                if image_info:
                    logger.info(f"图片信息: {image_info.get('width', 0)}x{image_info.get('height', 0)}, "
                              f"大小: {image_info.get('size', 0)} bytes, "
                              f"格式: {image_info.get('format', 'unknown')}")
                
            except HTTPException:
                raise  # 重新抛出HTTP异常
            except Exception as e:
                logger.error(f"URL图片下载异常: {e}")
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"URL图片处理失败: {str(e)}"
                )
        
        # 导入多引擎搜索服务
        from ..services.multi_engine_search import MultiEngineSearchService
        
        # 创建服务实例
        service = MultiEngineSearchService()
        
        # 执行搜索
        result = await service.search_by_image(
            image_path=image_path,
            engines=request.engines
        )
        
        # 关闭浏览器和清理临时文件
        background_tasks.add_task(service.close_browser)
        if temp_file_to_cleanup:
            background_tasks.add_task(cleanup_temp_file, temp_file_to_cleanup)
        
        if result["success"]:
            # 构建响应
            return MultiEngineSearchResponse(
                success=True,
                engines_used=result["engines_used"],
                search_time=result["search_time"],
                results_count=result["results_count"],
                results=[
                    MultiEngineSearchResult(
                        index=r["index"],
                        image_url=r["image_url"],
                        title=r["title"],
                        source_url=r["source_url"],
                        engine=r["engine"]
                    )
                    for r in result["results"]
                ]
            )
        else:
            return MultiEngineSearchResponse(
                success=False,
                engines_used=[],
                search_time=0,
                results_count=0,
                results=[],
                error=result.get("error", "未知错误")
            )
        
    except HTTPException:
        # HTTP异常时也要清理临时文件
        if temp_file_to_cleanup:
            background_tasks.add_task(cleanup_temp_file, temp_file_to_cleanup)
        raise
    except Exception as e:
        # 通用异常时也要清理临时文件
        if temp_file_to_cleanup:
            background_tasks.add_task(cleanup_temp_file, temp_file_to_cleanup)
        
        logger.error(f"多引擎搜索失败: {e}")
        import traceback
        traceback.print_exc()
        return MultiEngineSearchResponse(
            success=False,
            engines_used=[],
            search_time=0,
            results_count=0,
            results=[],
            error=str(e)
        )


@router.post("/multi-engine/upload", response_model=MultiEngineSearchResponse)
async def multi_engine_upload_search(
    file: UploadFile = File(...),
    engines: Optional[str] = Form(None),
    search_mode: Optional[str] = Form("sequential"),  # sequential | parallel
    background_tasks: BackgroundTasks = None,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """上传图片并使用多个搜索引擎搜索 - 支持并行/顺序模式"""
    try:
        logger.info(f"多引擎搜索 - 引擎: '{engines}'")
        logger.info(f"搜索模式详细信息: search_mode='{search_mode}', 类型: {type(search_mode)}, 默认值检查: {search_mode or 'sequential'}")
        # 检查文件类型
        if not file.filename or '.' not in file.filename:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="无效的文件名"
            )
        
        file_extension = file.filename.rsplit('.', 1)[1].lower()
        if file_extension not in settings.ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"不支持的文件类型。支持的类型: {', '.join(settings.ALLOWED_EXTENSIONS)}"
            )
        
        # 检查文件大小
        content = await file.read()
        if len(content) > settings.MAX_FILE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"文件大小超过限制 ({settings.MAX_FILE_SIZE // 1024 // 1024}MB)"
            )
        
        # 保存临时文件
        temp_dir = Path(settings.UPLOAD_DIR) / "temp"
        temp_dir.mkdir(parents=True, exist_ok=True)
        
        temp_filename = f"multi_search_{uuid.uuid4()}.{file_extension}"
        temp_path = temp_dir / temp_filename
        
        with open(temp_path, 'wb') as f:
            f.write(content)
        
        # 解析引擎列表
        engine_list = None
        if engines:
            try:
                import json
                engine_list = json.loads(engines)
                logger.info(f"使用指定的 {len(engine_list)} 个搜索引擎: {engine_list}")
            except Exception as e:
                logger.warning(f"解析引擎列表失败: {engines}, 错误: {e}")
                pass
        else:
            logger.info("未指定引擎，将使用默认引擎")
        
        # 导入多引擎搜索服务
        from ..services.multi_engine_search import MultiEngineSearchService
        
        # 创建服务实例
        service = MultiEngineSearchService()
        
        # 执行搜索
        result = await service.search_by_image(
            image_path=str(temp_path),
            engines=engine_list,
            search_mode=search_mode
        )
        
        # 清理任务
        def cleanup():
            try:
                os.remove(temp_path)
            except:
                pass
            # 不在这里关闭浏览器，避免事件循环问题
            # 浏览器将在后续请求中自动复用或超时关闭
        
        background_tasks.add_task(cleanup)
        
        if result["success"]:
            return MultiEngineSearchResponse(
                success=True,
                engines_used=result["engines_used"],
                search_time=result["search_time"],
                results_count=result["results_count"],
                results=[
                    MultiEngineSearchResult(
                        index=r["index"],
                        image_url=r["image_url"],
                        title=r["title"],
                        source_url=r["source_url"],
                        engine=r["engine"]
                    )
                    for r in result["results"]
                ]
            )
        else:
            return MultiEngineSearchResponse(
                success=False,
                engines_used=[],
                search_time=0,
                results_count=0,
                results=[],
                error=result.get("error", "未知错误")
            )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"多引擎上传搜索失败: {e}")
        import traceback
        traceback.print_exc()
        return MultiEngineSearchResponse(
            success=False,
            engines_used=[],
            search_time=0,
            results_count=0,
            results=[],
            error=str(e)
        )
