from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Query, BackgroundTasks
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, desc, func
from sqlalchemy.orm import selectinload
from pydantic import BaseModel, validator
from datetime import datetime
import os
import uuid
from pathlib import Path
from loguru import logger

from ..database import get_db
from ..auth import get_current_active_user, get_current_user_optional
from ..models import User, Image, ImageStatus, ImageType
from ..db.models import SearchHistory
from ..core.config import settings
from ..task_manager import task_manager, TaskType
from ..websocket_manager import connection_manager

router = APIRouter(prefix="/images", tags=["图像管理"])

async def trigger_multi_engine_search(image_id: int, file_path: str, engines: Optional[List[str]], user_id: int):
    """触发多引擎搜索任务"""
    try:
        # 导入多引擎搜索服务
        from ..services.multi_engine_search import MultiEngineSearchService
        
        # 创建服务实例
        service = MultiEngineSearchService()
        
        # 执行搜索
        result = await service.search_by_image(
            image_path=file_path,
            engines=engines
        )
        
        # 关闭浏览器
        await service.close_browser()
        
        # 发送WebSocket通知
        if result["success"]:
            await connection_manager.send_user_message(
                user_id=user_id,
                message={
                    "type": "multi_engine_search_complete",
                    "image_id": image_id,
                    "success": True,
                    "engines_used": result["engines_used"],
                    "results_count": result["results_count"],
                    "search_time": result["search_time"],
                    "results": result["results"][:10]  # 只发送前10个结果
                }
            )
            logger.info(f"多引擎搜索完成: image_id={image_id}, results={result['results_count']}")
        else:
            await connection_manager.send_user_message(
                user_id=user_id,
                message={
                    "type": "multi_engine_search_complete",
                    "image_id": image_id,
                    "success": False,
                    "error": result.get("error", "未知错误")
                }
            )
            logger.error(f"多引擎搜索失败: image_id={image_id}, error={result.get('error')}")
            
        # 保存搜索结果到数据库
        await _save_search_results_to_db(
            user_id=user_id,
            search_type="multi_engine_image_search",
            query_image_id=str(image_id),
            search_result=result
        )
        
    except Exception as e:
        logger.error(f"触发多引擎搜索失败: {e}")
        # 发送错误通知
        await connection_manager.send_user_message(
            user_id=user_id,
            message={
                "type": "multi_engine_search_complete",
                "image_id": image_id,
                "success": False,
                "error": str(e)
            }
        )


async def _save_search_results_to_db(
    user_id: int,
    search_type: str,
    query_image_id: str,
    search_result: Dict[str, Any]
):
    """
    保存搜索结果到数据库
    
    Args:
        user_id: 用户ID
        search_type: 搜索类型（如 multi_engine_image_search）
        query_image_id: 查询图片ID
        search_result: 搜索结果字典
    """
    try:
        from ..db.session import AsyncSessionLocal
        
        async with AsyncSessionLocal() as db:
            # 创建搜索历史记录
            search_history = SearchHistory(
                user_id=user_id,
                search_type=search_type,
                query_image_id=query_image_id,
                results_count=search_result.get("results_count", 0),
                results_data={
                    "success": search_result.get("success", False),
                    "engines_used": search_result.get("engines_used", []),
                    "search_time": search_result.get("search_time", 0.0),
                    "results": search_result.get("results", [])[:50],  # 最多保存50个结果
                    "error": search_result.get("error") if not search_result.get("success") else None
                },
                processing_time=search_result.get("search_time", 0.0),
                filters={
                    "engines": search_result.get("engines_used", []),
                    "result_limit": search_result.get("results_count", 0)
                }
            )
            
            db.add(search_history)
            await db.commit()
            await db.refresh(search_history)
            
            logger.info(f"搜索结果已保存到数据库: search_id={search_history.id}, type={search_type}")
            return search_history.id
            
    except Exception as e:
        logger.error(f"保存搜索结果到数据库失败: {e}")
        # 不抛出异常，避免影响主要流程
        return None


# Pydantic模型
class ImageUpload(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[List[str]] = None
    is_public: bool = True

class ImageResponse(BaseModel):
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
    status: str
    tags: Optional[List[str]]
    metadata: Optional[Dict[str, Any]]
    features: Optional[Dict[str, Any]]
    is_public: bool
    upload_time: datetime
    processed_time: Optional[datetime]
    user_id: int
    username: str
    
    class Config:
        from_attributes = True

class ImageUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[List[str]] = None
    is_public: Optional[bool] = None

class ImageSearch(BaseModel):
    query: Optional[str] = None
    tags: Optional[List[str]] = None
    image_type: Optional[str] = None
    status: Optional[str] = None
    is_public: Optional[bool] = None
    user_id: Optional[int] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    min_width: Optional[int] = None
    max_width: Optional[int] = None
    min_height: Optional[int] = None
    max_height: Optional[int] = None
    min_size: Optional[int] = None
    max_size: Optional[int] = None

class ImageSearchResponse(BaseModel):
    images: List[ImageResponse]
    total: int
    page: int
    size: int
    pages: int

class SimilarImageRequest(BaseModel):
    image_id: int
    threshold: float = 0.8
    limit: int = 10

class SimilarImageResponse(BaseModel):
    image: ImageResponse
    similarity: float

def allowed_file(filename: str) -> bool:
    """检查文件类型是否允许"""
    # 允许的文件扩展名
    allowed_extensions = ['jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp']
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in allowed_extensions

def get_file_type(mime_type: str) -> ImageType:
    """根据MIME类型确定图像类型"""
    if 'jpeg' in mime_type or 'jpg' in mime_type:
        return ImageType.PHOTO
    elif 'png' in mime_type:
        return ImageType.ILLUSTRATION
    elif 'gif' in mime_type:
        return ImageType.ANIMATION
    elif 'svg' in mime_type:
        return ImageType.VECTOR
    else:
        return ImageType.OTHER

async def save_uploaded_file(file: UploadFile, user_id: int) -> tuple[str, str]:
    """保存上传的文件"""
    # 生成唯一文件名
    file_extension = file.filename.rsplit('.', 1)[1].lower() if '.' in file.filename else ''
    unique_filename = f"{uuid.uuid4()}.{file_extension}"
    
    # 创建用户目录
    user_dir = Path(settings.UPLOAD_DIR) / str(user_id)
    user_dir.mkdir(parents=True, exist_ok=True)
    
    # 保存文件
    file_path = user_dir / unique_filename
    content = await file.read()
    
    with open(file_path, 'wb') as f:
        f.write(content)
    
    return str(file_path), unique_filename

async def process_image_background(image_id: int, file_path: str):
    """后台处理图像（提取特征、生成缩略图等）"""
    try:
        # 创建图像处理任务
        task = await task_manager.create_task(
            task_type=TaskType.IMAGE_PROCESSING,
            data={
                "image_id": image_id,
                "file_path": file_path,
                "operations": ["extract_features", "generate_thumbnail", "analyze_content"]
            },
            user_id=None  # 系统任务
        )
        
        # 启动任务
        await task_manager.start_task(task.id)
        
        logger.info(f"图像处理任务已创建: {task.id} for image {image_id}")
        
    except Exception as e:
        logger.error(f"创建图像处理任务失败: {e}")

@router.post("/upload", response_model=ImageResponse, status_code=status.HTTP_201_CREATED)
async def upload_image(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: Optional[str] = None,
    description: Optional[str] = None,
    tags: Optional[str] = None,  # 逗号分隔的标签
    is_public: bool = True,
    auto_search: bool = True,  # 新增参数：是否自动执行多引擎搜索
    search_engines: Optional[str] = None,  # 新增参数：要使用的搜索引擎（逗号分隔）
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """上传图像"""
    try:
        # 检查文件类型
        if not allowed_file(file.filename):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"不支持的文件类型。支持的类型: jpg, jpeg, png, gif, bmp, webp"
            )
        
        # 检查文件大小
        content = await file.read()
        if len(content) > settings.MAX_FILE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"文件大小超过限制 ({settings.MAX_FILE_SIZE // 1024 // 1024}MB)"
            )
        
        # 重置文件指针
        await file.seek(0)
        
        # 保存文件
        file_path, unique_filename = await save_uploaded_file(file, current_user.id)
        
        # 解析标签
        tag_list = [tag.strip() for tag in tags.split(',')] if tags else []
        
        # 创建图像记录
        image = Image(
            filename=unique_filename,
            original_filename=file.filename,
            title=title,
            file_path=str(file_path),
            file_size=len(content),
            mime_type=file.content_type,
            image_type=get_file_type(file.content_type).value,
            status=ImageStatus.UPLOADED.value,
            tags=tag_list,
            description=description,
            is_public=is_public,
            user_id=current_user.id,
            analysis_status="pending"
        )
        
        db.add(image)
        await db.commit()
        await db.refresh(image)
        
        # 添加后台处理任务
        background_tasks.add_task(process_image_background, image.id, file_path)
        
        # 如果启用自动搜索，添加多引擎搜索任务
        if auto_search:
            # 解析搜索引擎列表
            engine_list = None
            if search_engines:
                engine_list = [e.strip() for e in search_engines.split(',')]
            
            # 添加多引擎搜索任务
            background_tasks.add_task(
                trigger_multi_engine_search,
                image.id,
                file_path,
                engine_list,
                current_user.id
            )
            logger.info(f"已触发多引擎搜索任务: image_id={image.id}")
        
        logger.info(f"图像上传成功: {image.filename} by {current_user.username}")
        
        # 构建响应
        response = ImageResponse(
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
            status=image.status,
            tags=image.tags,
            metadata=image.image_metadata,
            features=image.features,
            is_public=image.is_public,
            upload_time=image.upload_time,
            processed_time=image.processed_time,
            user_id=image.user_id,
            username=current_user.username
        )
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"图像上传失败: {e}")
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="上传失败"
        )

@router.get("/", response_model=ImageSearchResponse)
async def list_images(
    page: int = Query(1, ge=1, description="页码"),
    size: int = Query(20, ge=1, le=100, description="每页数量"),
    query: Optional[str] = Query(None, description="搜索关键词"),
    tags: Optional[str] = Query(None, description="标签过滤（逗号分隔）"),
    image_type: Optional[str] = Query(None, description="图像类型"),
    image_status: Optional[str] = Query(None, description="状态"),
    user_id: Optional[int] = Query(None, description="用户ID"),
    sort_by: str = Query("upload_time", description="排序字段"),
    sort_order: str = Query("desc", description="排序方向"),
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """获取图像列表"""
    try:
        # 构建查询
        stmt = select(Image).options(selectinload(Image.user))
        
        # 权限过滤
        if current_user:
            # 登录用户可以看到自己的所有图像和其他人的公开图像
            stmt = stmt.where(
                or_(
                    Image.user_id == current_user.id,
                    Image.is_public == True
                )
            )
        else:
            # 未登录用户只能看到公开图像
            stmt = stmt.where(Image.is_public == True)
        
        # 应用过滤条件
        if query:
            stmt = stmt.where(
                or_(
                    Image.title.ilike(f"%{query}%"),
                    Image.description.ilike(f"%{query}%"),
                    Image.original_filename.ilike(f"%{query}%")
                )
            )
        
        if tags:
            tag_list = [tag.strip() for tag in tags.split(',')]
            for tag in tag_list:
                stmt = stmt.where(Image.tags.contains([tag]))
        
        if image_type:
            stmt = stmt.where(Image.image_type == image_type)
        
        if image_status:
            stmt = stmt.where(Image.status == image_status)
        
        if user_id:
            stmt = stmt.where(Image.user_id == user_id)
        
        # 计算总数
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total_result = await db.execute(count_stmt)
        total = total_result.scalar()
        
        # 应用排序
        if sort_order.lower() == 'desc':
            stmt = stmt.order_by(desc(getattr(Image, sort_by, Image.upload_time)))
        else:
            stmt = stmt.order_by(getattr(Image, sort_by, Image.upload_time))
        
        # 应用分页
        offset = (page - 1) * size
        stmt = stmt.offset(offset).limit(size)
        
        # 执行查询
        result = await db.execute(stmt)
        images = result.scalars().all()
        
        # 构建响应
        image_responses = []
        for image in images:
            image_responses.append(ImageResponse(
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
                status=image.status,
                tags=image.tags,
                metadata=image.image_metadata,
                features=image.features,
                is_public=image.is_public,
                upload_time=image.upload_time,
                processed_time=image.processed_time,
                user_id=image.user_id,
                username=image.user.username
            ))
        
        pages = (total + size - 1) // size
        
        return ImageSearchResponse(
            images=image_responses,
            total=total,
            page=page,
            size=size,
            pages=pages
        )
        
    except Exception as e:
        logger.error(f"获取图像列表失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取列表失败"
        )

@router.get("/{image_id}", response_model=ImageResponse)
async def get_image(
    image_id: int,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """获取单个图像信息"""
    try:
        stmt = select(Image).options(selectinload(Image.user)).where(Image.id == image_id)
        result = await db.execute(stmt)
        image = result.scalar_one_or_none()
        
        if not image:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="图像不存在"
            )
        
        # 权限检查
        if not image.is_public and (not current_user or current_user.id != image.user_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权访问此图像"
            )
        
        return ImageResponse(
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
            status=image.status,
            tags=image.tags,
            metadata=image.image_metadata,
            features=image.features,
            is_public=image.is_public,
            upload_time=image.upload_time,
            processed_time=image.processed_time,
            user_id=image.user_id,
            username=image.user.username
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取图像信息失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取失败"
        )

@router.put("/{image_id}", response_model=ImageResponse)
async def update_image(
    image_id: int,
    image_update: ImageUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """更新图像信息"""
    try:
        stmt = select(Image).options(selectinload(Image.user)).where(Image.id == image_id)
        result = await db.execute(stmt)
        image = result.scalar_one_or_none()
        
        if not image:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="图像不存在"
            )
        
        # 权限检查
        if current_user.id != image.user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权修改此图像"
            )
        
        # 更新字段
        if image_update.title is not None:
            image.title = image_update.title
        if image_update.description is not None:
            image.description = image_update.description
        if image_update.tags is not None:
            image.tags = image_update.tags
        if image_update.is_public is not None:
            image.is_public = image_update.is_public
        
        await db.commit()
        await db.refresh(image)
        
        logger.info(f"图像信息更新: {image.filename} by {current_user.username}")
        
        return ImageResponse(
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
            status=image.status,
            tags=image.tags,
            metadata=image.image_metadata,
            features=image.features,
            is_public=image.is_public,
            upload_time=image.upload_time,
            processed_time=image.processed_time,
            user_id=image.user_id,
            username=image.user.username
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"更新图像信息失败: {e}")
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="更新失败"
        )

@router.delete("/{image_id}")
async def delete_image(
    image_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """删除图像"""
    try:
        stmt = select(Image).where(Image.id == image_id)
        result = await db.execute(stmt)
        image = result.scalar_one_or_none()
        
        if not image:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="图像不存在"
            )
        
        # 权限检查
        if current_user.id != image.user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权删除此图像"
            )
        
        # 删除文件
        try:
            if os.path.exists(image.file_path):
                os.remove(image.file_path)
        except Exception as e:
            logger.warning(f"删除文件失败: {e}")
        
        # 删除数据库记录
        await db.delete(image)
        await db.commit()
        
        logger.info(f"图像删除: {image.filename} by {current_user.username}")
        
        return {"message": "删除成功"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"删除图像失败: {e}")
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="删除失败"
        )

@router.get("/{image_id}/file")
async def get_image_file(
    image_id: int,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """获取图像文件"""
    try:
        stmt = select(Image).where(Image.id == image_id)
        result = await db.execute(stmt)
        image = result.scalar_one_or_none()
        
        if not image:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="图像不存在"
            )
        
        # 权限检查
        if not image.is_public and (not current_user or current_user.id != image.user_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权访问此图像"
            )
        
        # 检查文件是否存在
        if not os.path.exists(image.file_path):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="图像文件不存在"
            )
        
        return FileResponse(
            path=image.file_path,
            media_type=image.mime_type,
            filename=image.original_filename
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取图像文件失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取失败"
        )

@router.post("/search-similar", response_model=List[SimilarImageResponse])
async def search_similar_images(
    request: SimilarImageRequest,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """搜索相似图像"""
    try:
        # 获取目标图像
        stmt = select(Image).where(Image.id == request.image_id)
        result = await db.execute(stmt)
        target_image = result.scalar_one_or_none()
        
        if not target_image:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="目标图像不存在"
            )
        
        # 权限检查
        if not target_image.is_public and (not current_user or current_user.id != target_image.user_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权访问此图像"
            )
        
        # 检查图像是否已处理
        if not target_image.features:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="图像特征尚未提取，请稍后再试"
            )
        
        # 实现相似图像搜索算法 - 使用Qdrant向量数据库
        from app.services.vector_search_service import get_vector_search_service
        from app.ai.clip_extractor import get_clip_extractor
        import numpy as np
        
        try:
            # 获取目标图像的CLIP特征向量
            target_features = target_image.features or {}
            clip_features = target_features.get('clip_features')
            
            if not clip_features:
                # 重新提取CLIP特征
                logger.info(f"提取图像 {request.image_id} 的CLIP特征")
                clip_extractor = get_clip_extractor()
                clip_result = clip_extractor.extract_image_features(target_image.file_path)
                
                if not clip_result.get('success', False):
                    logger.error("CLIP特征提取失败")
                    return []
                
                clip_features = clip_result['features']
            
            # 使用向量数据库搜索相似图像
            vector_service = get_vector_search_service()
            query_embedding = np.array(clip_features)
            
            similar_results = vector_service.search_similar_images(
                query_embedding=query_embedding,
                limit=50,  # 搜索更多结果
                score_threshold=request.threshold
            )
            
            if not similar_results:
                logger.info(f"未找到相似图像: image_id={request.image_id}")
                return []
            
            # 获取相似图像的数据库记录
            similar_image_ids = [result['image_id'] for result in similar_results]
            similar_images_query = select(Image).options(selectinload(Image.user)).where(
                and_(
                    Image.id.in_(similar_image_ids),
                    Image.id != request.image_id  # 排除自己
                )
            )
            
            # 应用权限过滤
            if current_user and not current_user.is_admin:
                similar_images_query = similar_images_query.where(
                    or_(
                        Image.user_id == current_user.id,
                        Image.is_public == True
                    )
                )
            
            result = await db.execute(similar_images_query)
            images = result.scalars().all()
            
            # 构建结果，包含相似度分数
            similarity_scores = {result['image_id']: result['score'] 
                               for result in similar_results}
            
            search_results = []
            for image in images:
                similarity_score = similarity_scores.get(image.id, 0.0)
                
                search_results.append({
                    "image_id": image.id,
                    "filename": image.filename,
                    "file_path": image.file_path,
                    "similarity_score": similarity_score,
                    "confidence": similarity_score * 100,
                    "width": image.width,
                    "height": image.height,
                    "file_size": image.file_size,
                    "upload_time": image.created_at.isoformat() if image.created_at else None,
                    "user": {
                        "id": image.user.id,
                        "username": image.user.username
                    } if image.user else None
                })
            
            # 按相似度分数排序
            search_results.sort(key=lambda x: x['similarity_score'], reverse=True)
            
            logger.info(f"相似图像搜索完成: image_id={request.image_id}, 找到 {len(search_results)} 个结果")
            return search_results
            
        except Exception as e:
            logger.error(f"相似图像搜索失败: {e}")
            logger.error(f"错误详情: {traceback.format_exc()}")
            return []
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"相似图像搜索失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="搜索失败"
        )

@router.get("/stats/overview")
async def get_image_stats(
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """获取图像统计信息"""
    try:
        # 构建基础查询
        base_stmt = select(Image)
        
        # 权限过滤
        if current_user:
            base_stmt = base_stmt.where(
                or_(
                    Image.user_id == current_user.id,
                    Image.is_public == True
                )
            )
        else:
            base_stmt = base_stmt.where(Image.is_public == True)
        
        # 总数统计
        total_stmt = select(func.count()).select_from(base_stmt.subquery())
        total_result = await db.execute(total_stmt)
        total_images = total_result.scalar()
        
        # 按类型统计
        type_stmt = select(
            Image.image_type,
            func.count(Image.id).label('count')
        ).select_from(base_stmt.subquery()).group_by(Image.image_type)
        type_result = await db.execute(type_stmt)
        type_stats = {row.image_type: row.count for row in type_result}
        
        # 按状态统计
        status_stmt = select(
            Image.status,
            func.count(Image.id).label('count')
        ).select_from(base_stmt.subquery()).group_by(Image.status)
        status_result = await db.execute(status_stmt)
        status_stats = {row.status: row.count for row in status_result}
        
        return {
            "total_images": total_images,
            "by_type": type_stats,
            "by_status": status_stats
        }
        
    except Exception as e:
        logger.error(f"获取图像统计失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取统计失败"
        )