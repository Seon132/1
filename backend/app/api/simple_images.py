"""
简化的图像管理API - 无需认证
"""
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, HTTPException, status, Query
from pydantic import BaseModel
from datetime import datetime
import os
from pathlib import Path
from loguru import logger

from ..core.config import settings

router = APIRouter(tags=["图像管理"])

# Pydantic模型
class ImageFile(BaseModel):
    file_id: str
    filename: str
    original_filename: str
    file_size: int
    content_type: str
    upload_time: str
    description: Optional[str] = None

class ImageListResponse(BaseModel):
    files: List[ImageFile]
    total: int

@router.get("/images", response_model=ImageListResponse)
async def list_images(
    page: int = Query(1, ge=1, description="页码"),
    size: int = Query(20, ge=1, le=100, description="每页数量"),
    search: Optional[str] = Query(None, description="搜索关键词")
):
    """
    获取图像文件列表
    """
    try:
        images = []
        
        # 检查上传目录是否存在
        upload_dir = Path(settings.UPLOAD_DIR)
        if not upload_dir.exists():
            logger.info(f"上传目录不存在: {upload_dir}")
            return ImageListResponse(files=[], total=0)
        
        # 支持的图像格式
        image_extensions = {'.jpg', '.jpeg', '.png', '.webp', '.bmp', '.gif', '.tiff'}
        
        # 遍历上传目录
        for root, dirs, files in os.walk(upload_dir):
            for file in files:
                file_path = Path(root) / file
                file_extension = file_path.suffix.lower()
                
                # 只处理图像文件
                if file_extension in image_extensions:
                    try:
                        # 获取文件信息
                        stat_info = file_path.stat()
                        
                        # 判断内容类型
                        content_type_map = {
                            '.jpg': 'image/jpeg',
                            '.jpeg': 'image/jpeg', 
                            '.png': 'image/png',
                            '.webp': 'image/webp',
                            '.bmp': 'image/bmp',
                            '.gif': 'image/gif',
                            '.tiff': 'image/tiff'
                        }
                        content_type = content_type_map.get(file_extension, 'image/jpeg')
                        
                        # 创建图像记录
                        image_file = ImageFile(
                            file_id=str(file_path.stem),
                            filename=file,
                            original_filename=file,
                            file_size=stat_info.st_size,
                            content_type=content_type,
                            upload_time=datetime.fromtimestamp(stat_info.st_mtime).isoformat(),
                            description=None
                        )
                        
                        # 应用搜索过滤
                        if search:
                            if search.lower() not in file.lower():
                                continue
                        
                        images.append(image_file)
                        
                    except Exception as e:
                        logger.warning(f"处理文件失败 {file_path}: {e}")
                        continue
        
        # 按上传时间排序
        images.sort(key=lambda x: x.upload_time, reverse=True)
        
        # 应用分页
        total = len(images)
        start = (page - 1) * size
        end = start + size
        paginated_images = images[start:end]
        
        logger.info(f"返回图像列表: {len(paginated_images)}/{total}")
        
        return ImageListResponse(
            files=paginated_images,
            total=total
        )
        
    except Exception as e:
        logger.error(f"获取图像列表失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取图像列表失败"
        )

@router.delete("/images/{file_id}")
async def delete_image(file_id: str):
    """
    删除图像文件
    """
    try:
        # 在上传目录中查找文件
        upload_dir = Path(settings.UPLOAD_DIR)
        deleted = False
        
        for root, dirs, files in os.walk(upload_dir):
            for file in files:
                file_path = Path(root) / file
                if file_path.stem == file_id:
                    try:
                        os.remove(file_path)
                        deleted = True
                        logger.info(f"文件已删除: {file_path}")
                        break
                    except Exception as e:
                        logger.error(f"删除文件失败 {file_path}: {e}")
                        raise HTTPException(
                            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                            detail=f"删除文件失败: {str(e)}"
                        )
        
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="文件不存在"
            )
        
        return {"message": "文件删除成功"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"删除图像失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="删除失败"
        )