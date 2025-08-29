"""
图片下载服务
基于开源Python-Image-Downloader项目的核心代码实现URL图片下载功能
"""

import os
import re
import asyncio
import logging
import hashlib
import tempfile
import aiohttp
from typing import Optional, Dict, Any, Tuple
from urllib.parse import urlparse, unquote
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor

from PIL import Image
from loguru import logger

from app.core.config import settings


class URLImageDownloader:
    """URL图片下载器"""
    
    def __init__(self, timeout: int = 30, max_size: int = 50 * 1024 * 1024):
        """
        初始化下载器
        
        Args:
            timeout: 下载超时时间（秒）
            max_size: 最大文件大小（字节），默认50MB
        """
        self.timeout = timeout
        self.max_size = max_size
        self.allowed_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.svg'}
        
        # HTTP会话配置
        self.session = None
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'image/webp,image/apng,image/*,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        }
        
    async def __aenter__(self):
        """异步上下文管理器入口"""
        await self.init_session()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """异步上下文管理器出口"""
        await self.close_session()
    
    async def init_session(self):
        """初始化HTTP会话"""
        if not self.session:
            timeout = aiohttp.ClientTimeout(total=self.timeout)
            self.session = aiohttp.ClientSession(
                timeout=timeout,
                headers=self.headers
            )
    
    async def close_session(self):
        """关闭HTTP会话"""
        if self.session:
            await self.session.close()
            self.session = None
    
    def validate_url(self, url: str) -> bool:
        """
        验证URL格式是否有效
        
        Args:
            url: 要验证的URL
            
        Returns:
            bool: True如果有效，False否则
        """
        try:
            # 基本URL格式验证
            url_pattern = re.compile(
                r'^https?://'  # http:// 或 https://
                r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+(?:[A-Z]{2,6}\.?|[A-Z0-9-]{2,}\.?)|'  # 域名
                r'localhost|'  # localhost
                r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # 或IP
                r'(?::\d+)?'  # 可选端口
                r'(?:/?|[/?]\S+)$', re.IGNORECASE)
            
            if not url_pattern.match(url):
                return False
            
            # 解析URL
            parsed = urlparse(url)
            if not parsed.netloc:
                return False
                
            return True
            
        except Exception as e:
            logger.error(f"URL验证失败: {e}")
            return False
    
    def normalize_url(self, url: str) -> str:
        """
        标准化URL
        
        Args:
            url: 原始URL
            
        Returns:
            str: 标准化后的URL
        """
        # 添加协议（如果缺失）
        if not url.startswith(('http://', 'https://')):
            url = 'https://' + url
            
        # 解析并重构URL
        parsed = urlparse(url)
        return parsed.geturl()
    
    def generate_filename(self, url: str, prefix: str = "downloaded") -> str:
        """
        为URL生成唯一的文件名
        
        Args:
            url: 图片URL
            prefix: 文件名前缀
            
        Returns:
            str: 生成的文件名
        """
        try:
            # 从URL提取文件名
            parsed_url = urlparse(url)
            path = unquote(parsed_url.path)
            original_filename = os.path.basename(path)
            
            # 获取文件扩展名
            if original_filename:
                name, ext = os.path.splitext(original_filename)
                if ext.lower() in self.allowed_extensions:
                    # 使用原始文件名（截短如果过长）
                    if len(name) > 50:
                        name = name[:50]
                    return f"{prefix}_{name}_{int(datetime.utcnow().timestamp())}{ext}"
            
            # 生成基于URL哈希的文件名
            url_hash = hashlib.md5(url.encode('utf-8')).hexdigest()[:8]
            timestamp = int(datetime.utcnow().timestamp())
            
            return f"{prefix}_{url_hash}_{timestamp}.jpg"  # 默认使用.jpg
            
        except Exception as e:
            logger.error(f"生成文件名失败: {e}")
            # 降级方案
            url_hash = hashlib.md5(url.encode('utf-8')).hexdigest()[:12]
            return f"{prefix}_{url_hash}.jpg"
    
    def is_valid_image_extension(self, url: str) -> bool:
        """
        检查URL是否指向有效的图片文件
        
        Args:
            url: 图片URL
            
        Returns:
            bool: True如果是有效的图片扩展名
        """
        try:
            parsed_url = urlparse(url)
            path = unquote(parsed_url.path.lower())
            
            # 检查文件扩展名
            for ext in self.allowed_extensions:
                if path.endswith(ext):
                    return True
                    
            return False
            
        except Exception:
            return False
    
    async def download_image_to_temp(self, url: str) -> Tuple[bool, Optional[str], Optional[Dict[str, Any]]]:
        """
        下载图片到临时文件
        
        Args:
            url: 图片URL
            
        Returns:
            Tuple[bool, Optional[str], Optional[Dict[str, Any]]]: 
            (成功标志, 临时文件路径, 图片信息字典)
        """
        if not self.validate_url(url):
            return False, None, {"error": "无效的URL格式"}
        
        if not await self.init_session():
            await self.init_session()
        
        try:
            logger.info(f"开始下载图片: {url}")
            
            async with self.session.get(url) as response:
                # 检查响应状态
                if response.status != 200:
                    return False, None, {"error": f"HTTP {response.status}: {response.reason}"}
                
                # 检查Content-Type
                content_type = response.headers.get('content-type', '').lower()
                if not content_type.startswith('image/'):
                    # 如果没有明确的content-type，但URL扩展名是图片，仍然尝试
                    if not self.is_valid_image_extension(url):
                        return False, None, {"error": f"不是图片文件 (Content-Type: {content_type})"}
                
                # 检查文件大小
                content_length = response.headers.get('content-length')
                if content_length and int(content_length) > self.max_size:
                    return False, None, {"error": f"文件过大: {int(content_length)} bytes"}
                
                # 创建临时文件
                temp_dir = tempfile.gettempdir()
                filename = self.generate_filename(url, "temp_img")
                temp_path = os.path.join(temp_dir, filename)
                
                # 下载并保存
                total_size = 0
                with open(temp_path, 'wb') as f:
                    async for chunk in response.content.iter_chunked(8192):
                        total_size += len(chunk)
                        # 检查下载过程中的大小限制
                        if total_size > self.max_size:
                            f.close()
                            os.remove(temp_path)
                            return False, None, {"error": f"文件过大: {total_size} bytes"}
                        f.write(chunk)
                
                # 验证图片文件
                try:
                    with Image.open(temp_path) as img:
                        img.verify()  # 验证是否为有效图片
                        
                    # 重新打开获取信息（verify后无法继续使用）
                    with Image.open(temp_path) as img:
                        width, height = img.size
                        format_type = img.format
                        mode = img.mode
                    
                    image_info = {
                        "url": url,
                        "filepath": temp_path,
                        "size": total_size,
                        "width": width,
                        "height": height,
                        "format": format_type,
                        "mode": mode,
                        "content_type": content_type,
                        "filename": filename
                    }
                    
                    logger.info(f"图片下载成功: {url} -> {temp_path} ({total_size} bytes, {width}x{height})")
                    return True, temp_path, image_info
                    
                except Exception as e:
                    # 不是有效的图片文件，删除临时文件
                    if os.path.exists(temp_path):
                        os.remove(temp_path)
                    return False, None, {"error": f"无效的图片文件: {str(e)}"}
                
        except asyncio.TimeoutError:
            return False, None, {"error": "下载超时"}
        except aiohttp.ClientError as e:
            return False, None, {"error": f"网络错误: {str(e)}"}
        except Exception as e:
            return False, None, {"error": f"下载失败: {str(e)}"}
    
    async def download_and_save(self, url: str, save_path: str) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """
        下载图片并保存到指定路径
        
        Args:
            url: 图片URL
            save_path: 保存路径
            
        Returns:
            Tuple[bool, Optional[Dict[str, Any]]]: (成功标志, 图片信息字典)
        """
        success, temp_path, image_info = await self.download_image_to_temp(url)
        
        if not success or not temp_path:
            return False, image_info
        
        try:
            # 确保保存目录存在
            save_dir = os.path.dirname(save_path)
            os.makedirs(save_dir, exist_ok=True)
            
            # 移动临时文件到目标位置
            if os.path.exists(save_path):
                os.remove(save_path)  # 删除已存在的文件
            
            os.rename(temp_path, save_path)
            
            # 更新文件路径信息
            if image_info:
                image_info["filepath"] = save_path
                image_info["saved"] = True
            
            logger.info(f"图片保存成功: {save_path}")
            return True, image_info
            
        except Exception as e:
            # 清理临时文件
            if os.path.exists(temp_path):
                os.remove(temp_path)
            return False, {"error": f"保存文件失败: {str(e)}"}


# 全局下载器实例
_downloader_instance = None

async def get_image_downloader() -> URLImageDownloader:
    """获取全局图片下载器实例"""
    global _downloader_instance
    if _downloader_instance is None:
        _downloader_instance = URLImageDownloader()
        await _downloader_instance.init_session()
    return _downloader_instance

async def download_image_from_url(url: str, save_to_temp: bool = True) -> Tuple[bool, Optional[str], Optional[Dict[str, Any]]]:
    """
    便捷函数：下载单张图片
    
    Args:
        url: 图片URL
        save_to_temp: 是否保存到临时目录
        
    Returns:
        Tuple[bool, Optional[str], Optional[Dict[str, Any]]]: 
        (成功标志, 文件路径, 图片信息)
    """
    downloader = await get_image_downloader()
    
    if save_to_temp:
        return await downloader.download_image_to_temp(url)
    else:
        # 保存到项目上传目录
        filename = downloader.generate_filename(url, "url_download")
        save_path = os.path.join(settings.UPLOAD_DIR, filename)
        success, image_info = await downloader.download_and_save(url, save_path)
        file_path = save_path if success else None
        return success, file_path, image_info

# 导出
__all__ = ['URLImageDownloader', 'get_image_downloader', 'download_image_from_url']