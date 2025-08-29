"""
图像服务层
处理图像相关的业务逻辑
"""

import os
import hashlib
import uuid
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple, BinaryIO
from datetime import datetime
from PIL import Image, ExifTags
from PIL.ExifTags import TAGS
import aiofiles
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete, func, and_
from loguru import logger

from ..models.workflow import ImageModel
from ..core.config import settings
from ..utils.exceptions import (
    ImageNotFoundError,
    InvalidImageFormatError,
    FileSizeExceededError,
    ImageProcessingError,
)


class ImageService:
    """图像服务"""
    
    def __init__(self, db: AsyncSession):
        self.db = db
        self.upload_dir = Path(settings.UPLOAD_DIR)
        self.upload_dir.mkdir(parents=True, exist_ok=True)
    
    async def save_image(
        self,
        file_content: bytes,
        filename: str,
        user_id: Optional[str] = None,
    ) -> ImageModel:
        """
        保存图像文件
        
        Args:
            file_content: 文件内容
            filename: 文件名
            user_id: 用户ID
            
        Returns:
            图像模型
            
        Raises:
            InvalidImageFormatError: 无效的图像格式
            FileSizeExceededError: 文件大小超限
            ImageProcessingError: 图像处理错误
        """
        try:
            # 验证文件大小
            if len(file_content) > settings.MAX_FILE_SIZE:
                raise FileSizeExceededError(
                    f"文件大小 {len(file_content)} 超过限制 {settings.MAX_FILE_SIZE}"
                )
            
            # 验证图像格式
            try:
                image = Image.open(io.BytesIO(file_content))
                image.verify()  # 验证图像完整性
                
                # 重新打开图像（verify后需要重新打开）
                image = Image.open(io.BytesIO(file_content))
                
                # 检查格式是否支持
                if image.format.lower() not in [fmt.lower() for fmt in settings.ALLOWED_IMAGE_TYPES]:
                    raise InvalidImageFormatError(f"不支持的图像格式: {image.format}")
                
            except Exception as e:
                raise InvalidImageFormatError(f"无效的图像文件: {e}")
            
            # 生成唯一ID和文件路径
            image_id = str(uuid.uuid4())
            file_extension = Path(filename).suffix.lower()
            if not file_extension:
                file_extension = f".{image.format.lower()}"
            
            # 按日期组织目录结构
            date_dir = datetime.now().strftime("%Y/%m/%d")
            save_dir = self.upload_dir / date_dir
            save_dir.mkdir(parents=True, exist_ok=True)
            
            file_path = save_dir / f"{image_id}{file_extension}"
            
            # 保存文件
            async with aiofiles.open(file_path, 'wb') as f:
                await f.write(file_content)
            
            # 计算文件哈希
            file_hash = hashlib.md5(file_content).hexdigest()
            
            # 获取图像元数据
            metadata = await self._extract_metadata(image)
            
            # 创建缩略图
            thumbnail_path = await self._create_thumbnail(image, save_dir, image_id)
            
            # 保存到数据库
            image_model = ImageModel(
                id=image_id,
                filename=filename,
                file_path=str(file_path),
                file_size=len(file_content),
                file_hash=file_hash,
                width=image.width,
                height=image.height,
                format=image.format,
                metadata=metadata,
                thumbnail_path=str(thumbnail_path) if thumbnail_path else None,
                user_id=user_id,
                created_at=datetime.now(),
            )
            
            self.db.add(image_model)
            await self.db.commit()
            await self.db.refresh(image_model)
            
            logger.info(f"图像 {image_id} 保存成功: {filename}")
            return image_model
            
        except Exception as e:
            await self.db.rollback()
            logger.error(f"保存图像失败: {e}")
            raise
    
    async def get_image(self, image_id: str) -> Optional[ImageModel]:
        """
        获取图像信息
        
        Args:
            image_id: 图像ID
            
        Returns:
            图像模型或None
        """
        try:
            query = select(ImageModel).where(ImageModel.id == image_id)
            result = await self.db.execute(query)
            return result.scalar_one_or_none()
            
        except Exception as e:
            logger.error(f"获取图像失败: {e}")
            raise
    
    async def get_images(
        self,
        page: int = 1,
        limit: int = 10,
        user_id: Optional[str] = None,
        filters: Optional[Dict[str, Any]] = None,
    ) -> Tuple[List[ImageModel], int]:
        """
        获取图像列表
        
        Args:
            page: 页码
            limit: 每页数量
            user_id: 用户ID
            filters: 筛选条件
            
        Returns:
            图像列表和总数
        """
        try:
            # 构建查询条件
            conditions = []
            
            if user_id:
                conditions.append(ImageModel.user_id == user_id)
            
            if filters:
                if "format" in filters:
                    conditions.append(ImageModel.format == filters["format"])
                
                if "min_size" in filters:
                    conditions.append(ImageModel.file_size >= filters["min_size"])
                
                if "max_size" in filters:
                    conditions.append(ImageModel.file_size <= filters["max_size"])
                
                if "start_date" in filters:
                    start_date = datetime.fromisoformat(filters["start_date"])
                    conditions.append(ImageModel.created_at >= start_date)
                
                if "end_date" in filters:
                    end_date = datetime.fromisoformat(filters["end_date"])
                    conditions.append(ImageModel.created_at <= end_date)
            
            # 构建查询
            query = select(ImageModel)
            if conditions:
                query = query.where(and_(*conditions))
            
            # 获取总数
            count_query = select(func.count()).select_from(query.subquery())
            count_result = await self.db.execute(count_query)
            total = count_result.scalar()
            
            # 分页和排序
            offset = (page - 1) * limit
            query = (
                query
                .order_by(ImageModel.created_at.desc())
                .offset(offset)
                .limit(limit)
            )
            
            result = await self.db.execute(query)
            images = result.scalars().all()
            
            return list(images), total
            
        except Exception as e:
            logger.error(f"获取图像列表失败: {e}")
            raise
    
    async def delete_image(self, image_id: str) -> bool:
        """
        删除图像
        
        Args:
            image_id: 图像ID
            
        Returns:
            是否删除成功
        """
        try:
            # 获取图像信息
            image = await self.get_image(image_id)
            if not image:
                return False
            
            # 删除文件
            try:
                if os.path.exists(image.file_path):
                    os.remove(image.file_path)
                
                if image.thumbnail_path and os.path.exists(image.thumbnail_path):
                    os.remove(image.thumbnail_path)
                    
            except Exception as e:
                logger.warning(f"删除文件失败: {e}")
            
            # 删除数据库记录
            delete_query = delete(ImageModel).where(ImageModel.id == image_id)
            result = await self.db.execute(delete_query)
            await self.db.commit()
            
            logger.info(f"图像 {image_id} 删除成功")
            return result.rowcount > 0
            
        except Exception as e:
            await self.db.rollback()
            logger.error(f"删除图像失败: {e}")
            raise
    
    async def batch_delete_images(self, image_ids: List[str]) -> int:
        """
        批量删除图像
        
        Args:
            image_ids: 图像ID列表
            
        Returns:
            删除的数量
        """
        try:
            deleted_count = 0
            
            for image_id in image_ids:
                if await self.delete_image(image_id):
                    deleted_count += 1
            
            return deleted_count
            
        except Exception as e:
            logger.error(f"批量删除图像失败: {e}")
            raise
    
    async def validate_image_file(self, file_content: bytes, filename: str) -> Dict[str, Any]:
        """
        验证图像文件
        
        Args:
            file_content: 文件内容
            filename: 文件名
            
        Returns:
            验证结果
            
        Raises:
            InvalidImageFormatError: 无效的图像格式
            FileSizeExceededError: 文件大小超限
        """
        try:
            # 检查文件大小
            if len(file_content) > settings.MAX_FILE_SIZE:
                raise FileSizeExceededError(
                    f"文件大小 {len(file_content)} 超过限制 {settings.MAX_FILE_SIZE}"
                )
            
            # 检查文件扩展名
            file_extension = Path(filename).suffix.lower()
            if file_extension not in [f".{fmt.lower()}" for fmt in settings.ALLOWED_IMAGE_TYPES]:
                raise InvalidImageFormatError(f"不支持的文件扩展名: {file_extension}")
            
            # 验证图像
            try:
                image = Image.open(io.BytesIO(file_content))
                image.verify()
                
                # 重新打开获取信息
                image = Image.open(io.BytesIO(file_content))
                
                return {
                    "valid": True,
                    "format": image.format,
                    "width": image.width,
                    "height": image.height,
                    "size": len(file_content),
                    "mode": image.mode,
                }
                
            except Exception as e:
                raise InvalidImageFormatError(f"无效的图像文件: {e}")
            
        except Exception as e:
            logger.error(f"验证图像文件失败: {e}")
            raise
    
    async def _extract_metadata(self, image: Image.Image) -> Dict[str, Any]:
        """
        提取图像元数据
        
        Args:
            image: PIL图像对象
            
        Returns:
            元数据字典
        """
        try:
            metadata = {
                "mode": image.mode,
                "has_transparency": image.mode in ("RGBA", "LA") or "transparency" in image.info,
            }
            
            # 提取EXIF信息
            if hasattr(image, '_getexif') and image._getexif():
                exif_data = {}
                exif = image._getexif()
                
                for tag_id, value in exif.items():
                    tag = TAGS.get(tag_id, tag_id)
                    
                    # 只保留常用的EXIF信息
                    if tag in [
                        "DateTime", "DateTimeOriginal", "DateTimeDigitized",
                        "Make", "Model", "Software",
                        "ExifImageWidth", "ExifImageHeight",
                        "Orientation", "XResolution", "YResolution",
                        "ColorSpace", "WhiteBalance", "Flash",
                        "FocalLength", "ExposureTime", "FNumber", "ISO",
                    ]:
                        # 处理特殊值类型
                        if isinstance(value, bytes):
                            try:
                                value = value.decode('utf-8', errors='ignore')
                            except:
                                continue
                        elif isinstance(value, tuple) and len(value) == 2:
                            # 处理分数值
                            if value[1] != 0:
                                value = value[0] / value[1]
                        
                        exif_data[tag] = value
                
                if exif_data:
                    metadata["exif"] = exif_data
            
            return metadata
            
        except Exception as e:
            logger.warning(f"提取元数据失败: {e}")
            return {"mode": image.mode}
    
    async def _create_thumbnail(
        self,
        image: Image.Image,
        save_dir: Path,
        image_id: str,
        size: Tuple[int, int] = (200, 200),
    ) -> Optional[Path]:
        """
        创建缩略图
        
        Args:
            image: PIL图像对象
            save_dir: 保存目录
            image_id: 图像ID
            size: 缩略图尺寸
            
        Returns:
            缩略图路径或None
        """
        try:
            # 创建缩略图目录
            thumb_dir = save_dir / "thumbnails"
            thumb_dir.mkdir(exist_ok=True)
            
            # 创建缩略图
            thumbnail = image.copy()
            thumbnail.thumbnail(size, Image.Resampling.LANCZOS)
            
            # 保存缩略图
            thumb_path = thumb_dir / f"{image_id}_thumb.jpg"
            
            # 转换为RGB模式（JPEG不支持透明度）
            if thumbnail.mode in ("RGBA", "LA", "P"):
                # 创建白色背景
                background = Image.new("RGB", thumbnail.size, (255, 255, 255))
                if thumbnail.mode == "P":
                    thumbnail = thumbnail.convert("RGBA")
                background.paste(thumbnail, mask=thumbnail.split()[-1] if thumbnail.mode == "RGBA" else None)
                thumbnail = background
            
            thumbnail.save(thumb_path, "JPEG", quality=85, optimize=True)
            
            return thumb_path
            
        except Exception as e:
            logger.warning(f"创建缩略图失败: {e}")
            return None
    
    async def get_image_statistics(
        self,
        user_id: Optional[str] = None,
        days: int = 30,
    ) -> Dict[str, Any]:
        """
        获取图像统计信息
        
        Args:
            user_id: 用户ID（可选）
            days: 统计天数
            
        Returns:
            统计信息
        """
        try:
            from datetime import timedelta
            
            # 时间范围
            start_date = datetime.now() - timedelta(days=days)
            
            # 构建查询条件
            conditions = [ImageModel.created_at >= start_date]
            if user_id:
                conditions.append(ImageModel.user_id == user_id)
            
            # 总图像数
            total_query = select(func.count()).where(and_(*conditions))
            total_result = await self.db.execute(total_query)
            total_images = total_result.scalar()
            
            # 总文件大小
            size_query = select(func.sum(ImageModel.file_size)).where(and_(*conditions))
            size_result = await self.db.execute(size_query)
            total_size = size_result.scalar() or 0
            
            # 按格式统计
            format_query = (
                select(ImageModel.format, func.count())
                .where(and_(*conditions))
                .group_by(ImageModel.format)
            )
            format_result = await self.db.execute(format_query)
            format_stats = {format_type: count for format_type, count in format_result.all()}
            
            # 平均文件大小
            avg_size = total_size / total_images if total_images > 0 else 0
            
            return {
                "total_images": total_images,
                "total_size": total_size,
                "average_size": round(avg_size, 2),
                "format_distribution": format_stats,
                "period_days": days,
                "start_date": start_date.isoformat(),
                "end_date": datetime.now().isoformat(),
            }
            
        except Exception as e:
            logger.error(f"获取图像统计失败: {e}")
            raise