"""文件处理工具模块"""

import hashlib
import os
from typing import Dict, Any, Optional, Tuple
from PIL import Image, ExifTags
from fastapi import UploadFile, HTTPException

# 可选依赖
try:
    import magic
    HAS_MAGIC = True
except ImportError:
    HAS_MAGIC = False

# 支持的图像格式
SUPPORTED_IMAGE_FORMATS = {
    'image/jpeg', 'image/jpg', 'image/png', 'image/gif', 
    'image/bmp', 'image/webp', 'image/tiff'
}

# 最大文件大小 (10MB)
MAX_FILE_SIZE = 10 * 1024 * 1024


def validate_image_file(file: UploadFile) -> bool:
    """验证上传的图像文件
    
    Args:
        file: 上传的文件对象
        
    Returns:
        bool: 验证是否通过
        
    Raises:
        HTTPException: 验证失败时抛出异常
    """
    # 检查文件大小
    if hasattr(file, 'size') and file.size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"文件大小超过限制 ({MAX_FILE_SIZE // (1024*1024)}MB)"
        )
    
    # 检查文件类型
    if file.content_type not in SUPPORTED_IMAGE_FORMATS:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件格式: {file.content_type}"
        )
    
    return True


def get_file_hash(file_content: bytes, algorithm: str = 'md5') -> str:
    """计算文件哈希值
    
    Args:
        file_content: 文件内容字节
        algorithm: 哈希算法 ('md5', 'sha1', 'sha256')
        
    Returns:
        str: 文件哈希值
    """
    if algorithm == 'md5':
        hash_obj = hashlib.md5()
    elif algorithm == 'sha1':
        hash_obj = hashlib.sha1()
    elif algorithm == 'sha256':
        hash_obj = hashlib.sha256()
    else:
        raise ValueError(f"不支持的哈希算法: {algorithm}")
    
    hash_obj.update(file_content)
    return hash_obj.hexdigest()


def create_thumbnail(image_path: str, thumbnail_path: str, size: Tuple[int, int] = (200, 200)) -> bool:
    """创建图像缩略图
    
    Args:
        image_path: 原图像路径
        thumbnail_path: 缩略图保存路径
        size: 缩略图尺寸 (width, height)
        
    Returns:
        bool: 是否创建成功
    """
    try:
        with Image.open(image_path) as img:
            # 保持宽高比
            img.thumbnail(size, Image.Resampling.LANCZOS)
            
            # 确保目录存在
            os.makedirs(os.path.dirname(thumbnail_path), exist_ok=True)
            
            # 保存缩略图
            img.save(thumbnail_path, optimize=True, quality=85)
            return True
    except Exception as e:
        print(f"创建缩略图失败: {e}")
        return False


def get_image_metadata(image_path: str) -> Dict[str, Any]:
    """获取图像元数据
    
    Args:
        image_path: 图像文件路径
        
    Returns:
        Dict[str, Any]: 图像元数据信息
    """
    metadata = {
        'width': 0,
        'height': 0,
        'format': '',
        'mode': '',
        'size_bytes': 0,
        'exif': {},
        'has_transparency': False
    }
    
    try:
        # 获取文件大小
        metadata['size_bytes'] = os.path.getsize(image_path)
        
        with Image.open(image_path) as img:
            metadata['width'] = img.width
            metadata['height'] = img.height
            metadata['format'] = img.format or ''
            metadata['mode'] = img.mode or ''
            metadata['has_transparency'] = img.mode in ('RGBA', 'LA') or 'transparency' in img.info
            
            # 提取EXIF信息
            if hasattr(img, '_getexif') and img._getexif() is not None:
                exif_data = img._getexif()
                if exif_data:
                    for tag_id, value in exif_data.items():
                        tag = ExifTags.TAGS.get(tag_id, tag_id)
                        # 只保留常用的EXIF信息
                        if tag in ['DateTime', 'Make', 'Model', 'Software', 'Orientation']:
                            metadata['exif'][tag] = str(value)
                            
    except Exception as e:
        print(f"获取图像元数据失败: {e}")
    
    return metadata


def get_safe_filename(filename: str) -> str:
    """获取安全的文件名
    
    Args:
        filename: 原始文件名
        
    Returns:
        str: 安全的文件名
    """
    # 移除危险字符
    import re
    safe_name = re.sub(r'[^\w\-_\.]', '_', filename)
    
    # 限制长度
    if len(safe_name) > 100:
        name, ext = os.path.splitext(safe_name)
        safe_name = name[:95] + ext
    
    return safe_name


def ensure_upload_dir(upload_dir: str) -> str:
    """确保上传目录存在
    
    Args:
        upload_dir: 上传目录路径
        
    Returns:
        str: 绝对路径
    """
    abs_path = os.path.abspath(upload_dir)
    os.makedirs(abs_path, exist_ok=True)
    return abs_path