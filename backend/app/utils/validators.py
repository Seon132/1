"""
验证器工具
"""

import os
import mimetypes
from pathlib import Path
from typing import Dict, Any, List, Optional, Union
from PIL import Image
from fastapi import UploadFile

from app.core.config import settings
from app.utils.exceptions import ValidationError


def validate_image_file(file: UploadFile) -> None:
    """
    验证上传的图像文件
    
    Args:
        file: 上传的文件对象
        
    Raises:
        ValidationError: 验证失败
    """
    # 检查文件是否存在
    if not file or not file.filename:
        raise ValidationError("未提供文件", field="file")
    
    # 检查文件扩展名
    file_ext = Path(file.filename).suffix.lower()
    if file_ext not in settings.ALLOWED_IMAGE_TYPES:
        raise ValidationError(
            f"不支持的文件类型: {file_ext}，支持的类型: {', '.join(settings.ALLOWED_IMAGE_TYPES)}",
            field="file_type",
            details={"allowed_types": settings.ALLOWED_IMAGE_TYPES}
        )
    
    # 检查MIME类型
    mime_type, _ = mimetypes.guess_type(file.filename)
    if mime_type and not mime_type.startswith('image/'):
        raise ValidationError(
            f"无效的MIME类型: {mime_type}",
            field="mime_type"
        )
    
    # 检查文件大小
    if hasattr(file, 'size') and file.size:
        validate_file_size(file.size)


def validate_file_size(file_size: int) -> None:
    """
    验证文件大小
    
    Args:
        file_size: 文件大小（字节）
        
    Raises:
        ValidationError: 文件过大
    """
    if file_size > settings.MAX_FILE_SIZE:
        max_size_mb = settings.MAX_FILE_SIZE / (1024 * 1024)
        current_size_mb = file_size / (1024 * 1024)
        raise ValidationError(
            f"文件过大: {current_size_mb:.1f}MB，最大允许: {max_size_mb:.1f}MB",
            field="file_size",
            details={
                "current_size": file_size,
                "max_size": settings.MAX_FILE_SIZE,
            }
        )


def validate_image_format(file_path: str) -> Dict[str, Any]:
    """
    验证图像格式并获取基本信息
    
    Args:
        file_path: 图像文件路径
        
    Returns:
        图像信息字典
        
    Raises:
        ValidationError: 图像格式无效
    """
    try:
        with Image.open(file_path) as img:
            # 检查图像是否损坏
            img.verify()
            
        # 重新打开获取信息（verify会关闭文件）
        with Image.open(file_path) as img:
            info = {
                "width": img.width,
                "height": img.height,
                "format": img.format,
                "mode": img.mode,
                "has_transparency": img.mode in ("RGBA", "LA") or "transparency" in img.info,
            }
            
            # 检查图像尺寸
            if img.width < 1 or img.height < 1:
                raise ValidationError(
                    f"无效的图像尺寸: {img.width}x{img.height}",
                    field="image_dimensions"
                )
            
            # 检查图像是否过大
            max_pixels = 50 * 1024 * 1024  # 50MP
            if img.width * img.height > max_pixels:
                raise ValidationError(
                    f"图像像素过多: {img.width * img.height}，最大允许: {max_pixels}",
                    field="image_pixels"
                )
            
            return info
            
    except Exception as e:
        if isinstance(e, ValidationError):
            raise
        raise ValidationError(
            f"无法读取图像文件: {str(e)}",
            field="image_format"
        )


def validate_workflow_options(options: Dict[str, Any]) -> Dict[str, Any]:
    """
    验证工作流选项
    
    Args:
        options: 工作流选项字典
        
    Returns:
        验证后的选项字典
        
    Raises:
        ValidationError: 选项无效
    """
    validated = {}
    
    # 验证搜索选项
    if "search" in options:
        search_opts = options["search"]
        if not isinstance(search_opts, dict):
            raise ValidationError("搜索选项必须是字典", field="search")
        
        validated["search"] = {
            "enabled": search_opts.get("enabled", True),
            "max_results": min(max(search_opts.get("max_results", 10), 1), 50),
            "similarity_threshold": max(min(search_opts.get("similarity_threshold", 0.7), 1.0), 0.0),
        }
    
    # 验证增强选项
    if "enhancement" in options:
        enhance_opts = options["enhancement"]
        if not isinstance(enhance_opts, dict):
            raise ValidationError("增强选项必须是字典", field="enhancement")
        
        scale_factor = enhance_opts.get("scale_factor", 2)
        if not isinstance(scale_factor, (int, float)) or scale_factor < 1 or scale_factor > 8:
            raise ValidationError(
                "缩放因子必须在1-8之间",
                field="scale_factor"
            )
        
        validated["enhancement"] = {
            "enabled": enhance_opts.get("enabled", True),
            "scale_factor": scale_factor,
            "noise_reduction": enhance_opts.get("noise_reduction", True),
            "preserve_details": enhance_opts.get("preserve_details", True),
        }
    
    # 验证输出选项
    if "output" in options:
        output_opts = options["output"]
        if not isinstance(output_opts, dict):
            raise ValidationError("输出选项必须是字典", field="output")
        
        format_type = output_opts.get("format", "JPEG").upper()
        if format_type not in ["JPEG", "PNG", "WEBP"]:
            raise ValidationError(
                f"不支持的输出格式: {format_type}",
                field="output_format"
            )
        
        quality = output_opts.get("quality", 95)
        if not isinstance(quality, int) or quality < 1 or quality > 100:
            raise ValidationError(
                "图像质量必须在1-100之间",
                field="output_quality"
            )
        
        validated["output"] = {
            "format": format_type,
            "quality": quality,
            "optimize": output_opts.get("optimize", True),
        }
    
    return validated


def validate_pagination_params(
    page: int = 1,
    size: int = 20,
    max_size: int = 100,
) -> Dict[str, int]:
    """
    验证分页参数
    
    Args:
        page: 页码
        size: 每页大小
        max_size: 最大每页大小
        
    Returns:
        验证后的分页参数
        
    Raises:
        ValidationError: 参数无效
    """
    if page < 1:
        raise ValidationError("页码必须大于0", field="page")
    
    if size < 1:
        raise ValidationError("每页大小必须大于0", field="size")
    
    if size > max_size:
        raise ValidationError(
            f"每页大小不能超过{max_size}",
            field="size"
        )
    
    return {
        "page": page,
        "size": size,
        "offset": (page - 1) * size,
    }


def validate_sort_params(
    sort_by: Optional[str] = None,
    sort_order: str = "desc",
    allowed_fields: Optional[List[str]] = None,
) -> Dict[str, str]:
    """
    验证排序参数
    
    Args:
        sort_by: 排序字段
        sort_order: 排序顺序
        allowed_fields: 允许的排序字段
        
    Returns:
        验证后的排序参数
        
    Raises:
        ValidationError: 参数无效
    """
    if sort_order not in ["asc", "desc"]:
        raise ValidationError(
            "排序顺序必须是'asc'或'desc'",
            field="sort_order"
        )
    
    if sort_by and allowed_fields and sort_by not in allowed_fields:
        raise ValidationError(
            f"不支持的排序字段: {sort_by}，支持的字段: {', '.join(allowed_fields)}",
            field="sort_by"
        )
    
    return {
        "sort_by": sort_by or "created_at",
        "sort_order": sort_order,
    }


def validate_filter_params(
    filters: Dict[str, Any],
    allowed_filters: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    验证过滤参数
    
    Args:
        filters: 过滤条件字典
        allowed_filters: 允许的过滤字段
        
    Returns:
        验证后的过滤参数
        
    Raises:
        ValidationError: 参数无效
    """
    validated = {}
    
    for key, value in filters.items():
        if allowed_filters and key not in allowed_filters:
            continue  # 忽略不支持的过滤字段
        
        # 验证特定字段
        if key == "status" and value:
            valid_statuses = ["pending", "running", "completed", "failed", "cancelled"]
            if value not in valid_statuses:
                raise ValidationError(
                    f"无效的状态: {value}，支持的状态: {', '.join(valid_statuses)}",
                    field="status"
                )
        
        if key in ["created_after", "created_before"] and value:
            try:
                from datetime import datetime
                if isinstance(value, str):
                    datetime.fromisoformat(value.replace('Z', '+00:00'))
            except ValueError:
                raise ValidationError(
                    f"无效的日期格式: {value}",
                    field=key
                )
        
        validated[key] = value
    
    return validated


def validate_id_list(
    ids: List[str],
    max_count: int = 100,
) -> List[str]:
    """
    验证ID列表
    
    Args:
        ids: ID列表
        max_count: 最大数量
        
    Returns:
        验证后的ID列表
        
    Raises:
        ValidationError: 参数无效
    """
    if not ids:
        raise ValidationError("ID列表不能为空", field="ids")
    
    if len(ids) > max_count:
        raise ValidationError(
            f"ID数量不能超过{max_count}",
            field="ids"
        )
    
    # 验证ID格式（假设使用UUID）
    import re
    uuid_pattern = re.compile(
        r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
        re.IGNORECASE
    )
    
    for id_str in ids:
        if not isinstance(id_str, str) or not uuid_pattern.match(id_str):
            raise ValidationError(
                f"无效的ID格式: {id_str}",
                field="ids"
            )
    
    return list(set(ids))  # 去重


def validate_file_path(file_path: Union[str, Path]) -> Path:
    """
    验证文件路径
    
    Args:
        file_path: 文件路径
        
    Returns:
        验证后的Path对象
        
    Raises:
        ValidationError: 路径无效
    """
    path = Path(file_path)
    
    # 检查路径是否存在
    if not path.exists():
        raise ValidationError(
            f"文件不存在: {file_path}",
            field="file_path"
        )
    
    # 检查是否是文件
    if not path.is_file():
        raise ValidationError(
            f"路径不是文件: {file_path}",
            field="file_path"
        )
    
    # 检查文件是否可读
    if not os.access(path, os.R_OK):
        raise ValidationError(
            f"文件不可读: {file_path}",
            field="file_path"
        )
    
    return path