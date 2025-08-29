"""
辅助工具函数
"""

import os
import re
import hashlib
import uuid
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Union, Dict, Any, BinaryIO
from PIL import Image, ImageOps
import aiofiles
from loguru import logger

from app.core.config import settings


def generate_unique_id() -> str:
    """
    生成唯一ID
    
    Returns:
        UUID字符串
    """
    return str(uuid.uuid4())


def calculate_file_hash(file_path: Union[str, Path], algorithm: str = "md5") -> str:
    """
    计算文件哈希值
    
    Args:
        file_path: 文件路径
        algorithm: 哈希算法 (md5, sha1, sha256)
        
    Returns:
        哈希值字符串
    """
    hash_func = getattr(hashlib, algorithm)()
    
    with open(file_path, 'rb') as f:
        for chunk in iter(lambda: f.read(4096), b""):
            hash_func.update(chunk)
    
    return hash_func.hexdigest()


async def calculate_file_hash_async(
    file_content: bytes,
    algorithm: str = "md5"
) -> str:
    """
    异步计算文件哈希值
    
    Args:
        file_content: 文件内容
        algorithm: 哈希算法
        
    Returns:
        哈希值字符串
    """
    hash_func = getattr(hashlib, algorithm)()
    hash_func.update(file_content)
    return hash_func.hexdigest()


def create_thumbnail(
    image_path: Union[str, Path],
    size: tuple = (200, 200),
    output_path: Optional[Union[str, Path]] = None,
) -> str:
    """
    创建图像缩略图
    
    Args:
        image_path: 原始图像路径
        size: 缩略图尺寸
        output_path: 输出路径，如果为None则自动生成
        
    Returns:
        缩略图路径
    """
    try:
        with Image.open(image_path) as img:
            # 创建缩略图
            img.thumbnail(size, Image.Resampling.LANCZOS)
            
            # 如果是RGBA模式，转换为RGB
            if img.mode in ("RGBA", "LA"):
                background = Image.new("RGB", img.size, (255, 255, 255))
                if img.mode == "RGBA":
                    background.paste(img, mask=img.split()[-1])
                else:
                    background.paste(img)
                img = background
            
            # 生成输出路径
            if output_path is None:
                input_path = Path(image_path)
                output_path = input_path.parent / f"{input_path.stem}_thumb.jpg"
            
            # 保存缩略图
            img.save(output_path, "JPEG", quality=85, optimize=True)
            
            return str(output_path)
            
    except Exception as e:
        logger.error(f"创建缩略图失败: {e}")
        raise


def format_file_size(size_bytes: int) -> str:
    """
    格式化文件大小
    
    Args:
        size_bytes: 文件大小（字节）
        
    Returns:
        格式化的文件大小字符串
    """
    if size_bytes == 0:
        return "0 B"
    
    size_names = ["B", "KB", "MB", "GB", "TB"]
    i = 0
    size = float(size_bytes)
    
    while size >= 1024.0 and i < len(size_names) - 1:
        size /= 1024.0
        i += 1
    
    return f"{size:.1f} {size_names[i]}"


def format_duration(seconds: float) -> str:
    """
    格式化持续时间
    
    Args:
        seconds: 秒数
        
    Returns:
        格式化的时间字符串
    """
    if seconds < 60:
        return f"{seconds:.1f}秒"
    elif seconds < 3600:
        minutes = seconds / 60
        return f"{minutes:.1f}分钟"
    else:
        hours = seconds / 3600
        return f"{hours:.1f}小时"


def safe_filename(filename: str) -> str:
    """
    生成安全的文件名
    
    Args:
        filename: 原始文件名
        
    Returns:
        安全的文件名
    """
    # 移除或替换不安全的字符
    safe_chars = re.sub(r'[^\w\-_\.]', '_', filename)
    
    # 限制长度
    if len(safe_chars) > 100:
        name, ext = os.path.splitext(safe_chars)
        safe_chars = name[:100-len(ext)] + ext
    
    return safe_chars


def ensure_directory(directory: Union[str, Path]) -> Path:
    """
    确保目录存在
    
    Args:
        directory: 目录路径
        
    Returns:
        Path对象
    """
    path = Path(directory)
    path.mkdir(parents=True, exist_ok=True)
    return path


async def save_upload_file(
    file: BinaryIO,
    destination: Union[str, Path],
) -> int:
    """
    异步保存上传文件
    
    Args:
        file: 文件对象
        destination: 目标路径
        
    Returns:
        文件大小
    """
    size = 0
    
    async with aiofiles.open(destination, 'wb') as f:
        while chunk := file.read(8192):
            size += len(chunk)
            await f.write(chunk)
    
    return size


def get_image_metadata(image_path: Union[str, Path]) -> Dict[str, Any]:
    """
    获取图像元数据
    
    Args:
        image_path: 图像路径
        
    Returns:
        元数据字典
    """
    try:
        with Image.open(image_path) as img:
            metadata = {
                "width": img.width,
                "height": img.height,
                "format": img.format,
                "mode": img.mode,
                "has_transparency": img.mode in ("RGBA", "LA") or "transparency" in img.info,
            }
            
            # 获取EXIF数据
            if hasattr(img, '_getexif') and img._getexif():
                exif = img._getexif()
                if exif:
                    metadata["exif"] = {
                        str(k): str(v) for k, v in exif.items()
                        if isinstance(v, (str, int, float))
                    }
            
            # 获取其他信息
            if img.info:
                metadata["info"] = {
                    k: str(v) for k, v in img.info.items()
                    if isinstance(v, (str, int, float))
                }
            
            return metadata
            
    except Exception as e:
        logger.error(f"获取图像元数据失败: {e}")
        return {}


def create_temp_file(suffix: str = "", prefix: str = "temp_") -> str:
    """
    创建临时文件
    
    Args:
        suffix: 文件后缀
        prefix: 文件前缀
        
    Returns:
        临时文件路径
    """
    fd, path = tempfile.mkstemp(suffix=suffix, prefix=prefix)
    os.close(fd)  # 关闭文件描述符，但保留文件
    return path


def cleanup_temp_files(pattern: str = "temp_*") -> int:
    """
    清理临时文件
    
    Args:
        pattern: 文件模式
        
    Returns:
        清理的文件数量
    """
    temp_dir = Path(tempfile.gettempdir())
    count = 0
    
    try:
        for file_path in temp_dir.glob(pattern):
            if file_path.is_file():
                # 检查文件是否超过1小时
                if datetime.now().timestamp() - file_path.stat().st_mtime > 3600:
                    file_path.unlink()
                    count += 1
    except Exception as e:
        logger.error(f"清理临时文件失败: {e}")
    
    return count


def validate_url(url: str) -> bool:
    """
    验证URL格式
    
    Args:
        url: URL字符串
        
    Returns:
        是否有效
    """
    url_pattern = re.compile(
        r'^https?://'  # http:// or https://
        r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|'  # domain...
        r'localhost|'  # localhost...
        r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # ...or ip
        r'(?::\d+)?'  # optional port
        r'(?:/?|[/?]\S+)$', re.IGNORECASE)
    
    return url_pattern.match(url) is not None


def extract_domain(url: str) -> Optional[str]:
    """
    从URL中提取域名
    
    Args:
        url: URL字符串
        
    Returns:
        域名或None
    """
    try:
        from urllib.parse import urlparse
        parsed = urlparse(url)
        return parsed.netloc
    except Exception:
        return None


def generate_filename(
    original_name: str,
    prefix: str = "",
    suffix: str = "",
    add_timestamp: bool = True,
) -> str:
    """
    生成新的文件名
    
    Args:
        original_name: 原始文件名
        prefix: 前缀
        suffix: 后缀
        add_timestamp: 是否添加时间戳
        
    Returns:
        新文件名
    """
    name, ext = os.path.splitext(original_name)
    
    # 清理文件名
    clean_name = safe_filename(name)
    
    # 构建新文件名
    parts = []
    if prefix:
        parts.append(prefix)
    
    parts.append(clean_name)
    
    if add_timestamp:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        parts.append(timestamp)
    
    if suffix:
        parts.append(suffix)
    
    new_name = "_".join(parts) + ext
    return new_name


def get_file_extension(filename: str) -> str:
    """
    获取文件扩展名
    
    Args:
        filename: 文件名
        
    Returns:
        扩展名（包含点号）
    """
    return os.path.splitext(filename)[1].lower()


def is_image_file(filename: str) -> bool:
    """
    检查是否是图像文件
    
    Args:
        filename: 文件名
        
    Returns:
        是否是图像文件
    """
    ext = get_file_extension(filename)
    return ext in settings.ALLOWED_IMAGE_TYPES


def calculate_aspect_ratio(width: int, height: int) -> float:
    """
    计算宽高比
    
    Args:
        width: 宽度
        height: 高度
        
    Returns:
        宽高比
    """
    if height == 0:
        return 0.0
    return width / height


def resize_dimensions(
    original_width: int,
    original_height: int,
    max_width: int,
    max_height: int,
    maintain_aspect: bool = True,
) -> tuple:
    """
    计算调整后的尺寸
    
    Args:
        original_width: 原始宽度
        original_height: 原始高度
        max_width: 最大宽度
        max_height: 最大高度
        maintain_aspect: 是否保持宽高比
        
    Returns:
        (新宽度, 新高度)
    """
    if not maintain_aspect:
        return (max_width, max_height)
    
    # 计算缩放比例
    width_ratio = max_width / original_width
    height_ratio = max_height / original_height
    
    # 选择较小的比例以确保图像适合限制
    ratio = min(width_ratio, height_ratio)
    
    new_width = int(original_width * ratio)
    new_height = int(original_height * ratio)
    
    return (new_width, new_height)


def format_timestamp(
    timestamp: Union[datetime, float, int],
    format_str: str = "%Y-%m-%d %H:%M:%S",
) -> str:
    """
    格式化时间戳
    
    Args:
        timestamp: 时间戳
        format_str: 格式字符串
        
    Returns:
        格式化的时间字符串
    """
    if isinstance(timestamp, (int, float)):
        dt = datetime.fromtimestamp(timestamp)
    else:
        dt = timestamp
    
    return dt.strftime(format_str)


def parse_size_string(size_str: str) -> int:
    """
    解析大小字符串（如 "10MB", "1.5GB"）
    
    Args:
        size_str: 大小字符串
        
    Returns:
        字节数
    """
    size_str = size_str.upper().strip()
    
    # 提取数字和单位
    match = re.match(r'^([\d.]+)\s*([KMGT]?B?)$', size_str)
    if not match:
        raise ValueError(f"无效的大小格式: {size_str}")
    
    number, unit = match.groups()
    number = float(number)
    
    # 转换单位
    multipliers = {
        'B': 1,
        'KB': 1024,
        'MB': 1024 ** 2,
        'GB': 1024 ** 3,
        'TB': 1024 ** 4,
    }
    
    multiplier = multipliers.get(unit, 1)
    return int(number * multiplier)