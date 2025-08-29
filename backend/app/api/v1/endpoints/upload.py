"""
文件上传API端点
"""

from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, List
from loguru import logger
import os
import uuid
import aiofiles
from PIL import Image
import hashlib

from app.core.database import get_db
from app.core.config import settings
from app.models.workflow import (
    UploadImageRequest,
    UploadImageResponse,
    ImageInfo,
)
from app.services.image_service import ImageService
from app.utils.file_utils import (
    validate_image_file,
    get_file_hash,
    create_thumbnail,
    get_image_metadata,
)
from app.utils.exceptions import (
    InvalidFileTypeError,
    FileSizeExceededError,
    ImageProcessingError,
)

router = APIRouter()


@router.post("/image", response_model=UploadImageResponse)
async def upload_image(
    file: UploadFile = File(..., description="图像文件"),
    user_id: Optional[str] = Form(None, description="用户ID"),
    db: AsyncSession = Depends(get_db),
):
    """
    上传图像文件
    
    - **file**: 图像文件（支持 JPG, PNG, WEBP, BMP, TIFF）
    - **user_id**: 用户ID（可选）
    
    返回上传的图像信息，包括文件ID、路径、元数据等
    """
    try:
        # 验证文件类型和大小
        await validate_image_file(file)
        
        # 生成唯一文件ID
        file_id = str(uuid.uuid4())
        
        # 获取文件扩展名
        file_extension = os.path.splitext(file.filename)[1].lower()
        if not file_extension:
            file_extension = ".jpg"  # 默认扩展名
        
        # 构建文件路径
        upload_dir = settings.UPLOAD_DIR
        os.makedirs(upload_dir, exist_ok=True)
        
        file_path = os.path.join(upload_dir, f"{file_id}{file_extension}")
        
        # 保存文件
        async with aiofiles.open(file_path, "wb") as f:
            content = await file.read()
            await f.write(content)
        
        # 计算文件哈希
        file_hash = await get_file_hash(file_path)
        
        # 获取图像元数据
        metadata = await get_image_metadata(file_path)
        
        # 创建缩略图
        thumbnail_path = await create_thumbnail(file_path, file_id)
        
        # 保存到数据库
        image_service = ImageService(db)
        image_record = await image_service.create_image(
            file_id=file_id,
            filename=file.filename,
            file_path=file_path,
            file_size=len(content),
            file_hash=file_hash,
            width=metadata["width"],
            height=metadata["height"],
            format=metadata["format"],
            color_mode=metadata.get("mode"),
            user_id=user_id,
            thumbnail_path=thumbnail_path,
        )
        
        logger.info(f"图像上传成功: {file_id}, 文件名: {file.filename}")
        
        return UploadImageResponse(
            image_id=file_id,
            filename=file.filename,
            file_size=len(content),
            image_info=ImageInfo(
                width=metadata["width"],
                height=metadata["height"],
                format=metadata["format"],
                color_mode=metadata.get("mode"),
                file_size=len(content),
                file_path=file_path,
                thumbnail_path=thumbnail_path,
            ),
            upload_time=image_record.created_at,
        )
        
    except (InvalidFileTypeError, FileSizeExceededError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ImageProcessingError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        logger.error(f"图像上传失败: {e}")
        # 清理已上传的文件
        if 'file_path' in locals() and os.path.exists(file_path):
            try:
                os.remove(file_path)
            except:
                pass
        raise HTTPException(status_code=500, detail=f"图像上传失败: {str(e)}")


@router.post("/batch", response_model=List[UploadImageResponse])
async def upload_batch_images(
    files: List[UploadFile] = File(..., description="图像文件列表"),
    user_id: Optional[str] = Form(None, description="用户ID"),
    db: AsyncSession = Depends(get_db),
):
    """
    批量上传图像文件
    
    - **files**: 图像文件列表（最多10个文件）
    - **user_id**: 用户ID（可选）
    
    返回所有上传成功的图像信息列表
    """
    if len(files) > 10:
        raise HTTPException(status_code=400, detail="最多只能同时上传10个文件")
    
    results = []
    failed_files = []
    
    for file in files:
        try:
            # 重用单个文件上传逻辑
            result = await upload_image(file, user_id, db)
            results.append(result)
            
        except HTTPException as e:
            failed_files.append({
                "filename": file.filename,
                "error": e.detail,
            })
            logger.warning(f"文件 {file.filename} 上传失败: {e.detail}")
    
    if failed_files:
        logger.warning(f"批量上传完成，{len(failed_files)} 个文件失败")
    
    return results


@router.get("/image/{image_id}")
async def get_image_info(
    image_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    获取图像信息
    
    - **image_id**: 图像ID
    """
    try:
        image_service = ImageService(db)
        image = await image_service.get_image(image_id)
        
        if not image:
            raise HTTPException(status_code=404, detail="图像不存在")
        
        return {
            "image_id": image.id,
            "filename": image.filename,
            "file_size": image.file_size,
            "width": image.width,
            "height": image.height,
            "format": image.format,
            "color_mode": image.color_mode,
            "file_hash": image.file_hash,
            "upload_time": image.created_at,
            "user_id": image.user_id,
        }
        
    except Exception as e:
        logger.error(f"获取图像信息失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取图像信息失败: {str(e)}")


@router.delete("/image/{image_id}")
async def delete_image(
    image_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    删除图像
    
    - **image_id**: 图像ID
    """
    try:
        image_service = ImageService(db)
        
        # 获取图像信息
        image = await image_service.get_image(image_id)
        if not image:
            raise HTTPException(status_code=404, detail="图像不存在")
        
        # 删除文件
        if os.path.exists(image.file_path):
            os.remove(image.file_path)
        
        # 删除缩略图
        if image.thumbnail_path and os.path.exists(image.thumbnail_path):
            os.remove(image.thumbnail_path)
        
        # 从数据库删除记录
        await image_service.delete_image(image_id)
        
        logger.info(f"图像 {image_id} 已删除")
        
        return {"message": "图像已删除", "image_id": image_id}
        
    except Exception as e:
        logger.error(f"删除图像失败: {e}")
        raise HTTPException(status_code=500, detail=f"删除图像失败: {str(e)}")


@router.get("/images")
async def list_images(
    user_id: Optional[str] = None,
    page: int = 1,
    limit: int = 20,
):
    """
    获取图像列表 - 简化版本
    
    - **user_id**: 用户ID筛选（可选）
    - **page**: 页码（从1开始）
    - **limit**: 每页数量（1-100）
    """
    # 使用真实数据库查询替换mock数据
    from fastapi import Depends
    from sqlalchemy.ext.asyncio import AsyncSession
    from sqlalchemy import select, func
    from app.db.session import get_db
    from app.db.models import Image, User
    from sqlalchemy.orm import selectinload
    
    # 获取数据库会话
    try:
        # 这里需要从依赖注入获取数据库会话
        # 暂时使用直接导入方式，实际使用时应该通过依赖注入
        from app.db.session import AsyncSessionLocal
        
        async with AsyncSessionLocal() as db:
            # 构建查询
            query = select(Image).options(selectinload(Image.user))
            
            # 用户过滤
            if user_id:
                query = query.where(Image.user_id == user_id)
            
            # 分页
            offset = (page - 1) * limit
            paginated_query = query.offset(offset).limit(limit).order_by(Image.created_at.desc())
            
            # 执行查询
            result = await db.execute(paginated_query)
            images = result.scalars().all()
            
            # 获取总数
            count_query = select(func.count(Image.id))
            if user_id:
                count_query = count_query.where(Image.user_id == user_id)
            
            total_result = await db.execute(count_query)
            total = total_result.scalar() or 0
            
            # 构建响应数据
            image_list = []
            for image in images:
                image_data = {
                    "image_id": str(image.id),
                    "filename": image.filename,
                    "original_filename": image.original_filename,
                    "file_size": image.file_size,
                    "width": image.width,
                    "height": image.height,
                    "format": image.format,
                    "upload_time": image.created_at.isoformat() if image.created_at else None,
                    "status": image.status,
                    "is_public": image.is_public,
                    "user_id": str(image.user_id) if image.user_id else None,
                    "user": {
                        "id": str(image.user.id),
                        "username": image.user.username
                    } if image.user else None
                }
                image_list.append(image_data)
            
            return {
                "images": image_list,
                "total": total,
                "page": page,
                "limit": limit,
                "has_next": total > page * limit,
                "has_prev": page > 1,
                "notice": "数据来自PostgreSQL数据库"
            }
            
    except Exception as e:
        # 数据库连接失败时的降级处理
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"数据库查询失败，返回示例数据: {e}")
        
        # 返回示例数据作为降级方案
        from datetime import datetime
        
        if limit > 100:
            limit = 100
        
        mock_images = []
        if page == 1:
            mock_images = [
                {
                    "image_id": "demo_1",
                    "filename": "demo_image_1.jpg",
                    "file_size": 1024000,
                    "width": 1920,
                    "height": 1080,
                    "format": "JPEG",
                    "upload_time": datetime.now().isoformat(),
                    "user_id": user_id or "demo_user",
                    "status": "uploaded",
                    "is_public": False
                }
            ]
        
        total = len(mock_images) if page == 1 else 0
        
        return {
            "images": mock_images,
            "total": total,
            "page": page,
            "limit": limit,
            "has_next": False,
            "has_prev": page > 1,
            "notice": "数据库连接失败，显示示例数据。请检查PostgreSQL连接。"
        }


@router.post("/validate")
async def validate_image_upload(
    file: UploadFile = File(..., description="要验证的图像文件"),
):
    """
    验证图像文件是否符合上传要求
    
    - **file**: 图像文件
    
    返回验证结果和文件信息
    """
    try:
        # 验证文件
        await validate_image_file(file)
        
        # 获取文件信息
        content = await file.read()
        file_size = len(content)
        
        # 重置文件指针
        await file.seek(0)
        
        # 尝试打开图像获取基本信息
        try:
            with Image.open(file.file) as img:
                width, height = img.size
                format_name = img.format
                mode = img.mode
        except Exception as e:
            raise ImageProcessingError(f"无法解析图像: {str(e)}")
        
        return {
            "valid": True,
            "filename": file.filename,
            "file_size": file_size,
            "width": width,
            "height": height,
            "format": format_name,
            "color_mode": mode,
            "message": "文件验证通过",
        }
        
    except (InvalidFileTypeError, FileSizeExceededError, ImageProcessingError) as e:
        return {
            "valid": False,
            "filename": file.filename,
            "error": str(e),
            "message": "文件验证失败",
        }
    except Exception as e:
        logger.error(f"文件验证失败: {e}")
        return {
            "valid": False,
            "filename": file.filename,
            "error": f"验证过程出错: {str(e)}",
            "message": "文件验证失败",
        }