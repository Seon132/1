"""
图片下载和本地化存储服务
"""
import asyncio
import aiohttp
import aiofiles
import hashlib
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime
import uuid
import mimetypes
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

class ImageDownloaderService:
    """图片下载和本地存储服务"""
    
    def __init__(self, base_storage_path: str = "static/downloaded_images"):
        self.base_storage_path = Path(base_storage_path)
        self.base_storage_path.mkdir(parents=True, exist_ok=True)
        
        # 支持的图片格式
        self.supported_formats = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp'}
        
        # 下载配置
        self.max_file_size = 50 * 1024 * 1024  # 50MB
        self.timeout = 30
        self.max_concurrent_downloads = 10
        
    def get_file_extension(self, url: str, content_type: str = None) -> str:
        """根据URL和Content-Type确定文件扩展名"""
        # 先尝试从URL获取
        parsed_url = urlparse(url)
        path_ext = Path(parsed_url.path).suffix.lower()
        
        if path_ext in self.supported_formats:
            return path_ext
            
        # 从Content-Type获取
        if content_type:
            ext = mimetypes.guess_extension(content_type)
            if ext and ext.lower() in self.supported_formats:
                return ext.lower()
                
        # 默认返回jpg
        return '.jpg'
    
    def generate_filename(self, original_url: str, content_type: str = None) -> str:
        """生成唯一文件名"""
        # 使用URL哈希 + 时间戳 + 随机ID确保唯一性
        url_hash = hashlib.md5(original_url.encode()).hexdigest()[:8]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        random_id = str(uuid.uuid4())[:8]
        
        extension = self.get_file_extension(original_url, content_type)
        filename = f"{timestamp}_{url_hash}_{random_id}{extension}"
        
        return filename
    
    async def download_single_image(
        self, 
        url: str, 
        session: aiohttp.ClientSession,
        subfolder: str = None
    ) -> Dict[str, Any]:
        """下载单张图片"""
        download_result = {
            "original_url": url,
            "success": False,
            "local_path": None,
            "local_filename": None,
            "file_size": 0,
            "content_type": None,
            "error": None
        }
        
        try:
            # 设置请求头
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Referer': 'https://www.google.com/',
                'Accept': 'image/*,*/*;q=0.8',
                'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
                'Accept-Encoding': 'gzip, deflate, br',
                'Connection': 'keep-alive',
                'Sec-Fetch-Dest': 'image',
                'Sec-Fetch-Mode': 'no-cors',
                'Sec-Fetch-Site': 'cross-site'
            }
            
            async with session.get(
                url, 
                headers=headers, 
                timeout=aiohttp.ClientTimeout(total=self.timeout),
                allow_redirects=True
            ) as response:
                
                if response.status != 200:
                    download_result["error"] = f"HTTP {response.status}"
                    return download_result
                
                content_type = response.headers.get('Content-Type', '')
                content_length = response.headers.get('Content-Length')
                
                # 检查是否是图片类型
                if not content_type.startswith('image/'):
                    download_result["error"] = f"不是图片类型: {content_type}"
                    return download_result
                
                # 检查文件大小
                if content_length and int(content_length) > self.max_file_size:
                    download_result["error"] = f"文件太大: {content_length} bytes"
                    return download_result
                
                # 生成文件名和路径
                filename = self.generate_filename(url, content_type)
                
                # 创建子文件夹（如果指定）
                storage_dir = self.base_storage_path
                if subfolder:
                    storage_dir = storage_dir / subfolder
                    storage_dir.mkdir(parents=True, exist_ok=True)
                
                file_path = storage_dir / filename
                
                # 下载文件
                file_size = 0
                async with aiofiles.open(file_path, 'wb') as f:
                    async for chunk in response.content.iter_chunked(8192):
                        await f.write(chunk)
                        file_size += len(chunk)
                        
                        # 检查累计大小
                        if file_size > self.max_file_size:
                            await f.close()
                            file_path.unlink(missing_ok=True)
                            download_result["error"] = f"下载过程中文件超过大小限制: {file_size} bytes"
                            return download_result
                
                # 成功下载
                download_result.update({
                    "success": True,
                    "local_path": str(file_path),
                    "local_filename": filename,
                    "file_size": file_size,
                    "content_type": content_type,
                    "relative_path": f"downloaded_images/{subfolder}/{filename}" if subfolder else f"downloaded_images/{filename}"
                })
                
                logger.info(f"成功下载图片: {url} -> {filename} ({file_size} bytes)")
                
        except asyncio.TimeoutError:
            download_result["error"] = "下载超时"
        except aiohttp.ClientError as e:
            download_result["error"] = f"网络错误: {str(e)}"
        except Exception as e:
            download_result["error"] = f"下载异常: {str(e)}"
            
        return download_result
    
    async def download_images_batch(
        self, 
        image_urls: List[str],
        subfolder: str = None,
        max_concurrent: int = None
    ) -> List[Dict[str, Any]]:
        """批量下载图片"""
        if not image_urls:
            return []
            
        max_concurrent = max_concurrent or self.max_concurrent_downloads
        
        # 创建会话
        connector = aiohttp.TCPConnector(limit=max_concurrent, limit_per_host=5)
        timeout = aiohttp.ClientTimeout(total=self.timeout)
        
        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            # 使用信号量控制并发
            semaphore = asyncio.Semaphore(max_concurrent)
            
            async def download_with_semaphore(url):
                async with semaphore:
                    return await self.download_single_image(url, session, subfolder)
            
            # 并发下载所有图片
            logger.info(f"开始批量下载 {len(image_urls)} 张图片，并发数: {max_concurrent}")
            results = await asyncio.gather(
                *[download_with_semaphore(url) for url in image_urls],
                return_exceptions=True
            )
            
            # 处理异常结果
            processed_results = []
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    processed_results.append({
                        "original_url": image_urls[i],
                        "success": False,
                        "error": f"下载异常: {str(result)}"
                    })
                else:
                    processed_results.append(result)
            
            # 统计结果
            successful_downloads = sum(1 for r in processed_results if r["success"])
            logger.info(f"批量下载完成: {successful_downloads}/{len(image_urls)} 成功")
            
            return processed_results
    
    def get_local_image_url(self, relative_path: str, base_url: str = "http://localhost:8000") -> str:
        """获取本地图片的访问URL"""
        return f"{base_url}/static/{relative_path}"
    
    def cleanup_old_images(self, days_old: int = 7) -> int:
        """清理旧的下载图片"""
        try:
            import time
            current_time = time.time()
            cleanup_count = 0
            
            for file_path in self.base_storage_path.rglob("*"):
                if file_path.is_file():
                    file_age = current_time - file_path.stat().st_mtime
                    if file_age > (days_old * 24 * 3600):  # 转换为秒
                        file_path.unlink()
                        cleanup_count += 1
                        
            logger.info(f"清理了 {cleanup_count} 个超过 {days_old} 天的旧图片")
            return cleanup_count
            
        except Exception as e:
            logger.error(f"清理旧图片时出错: {e}")
            return 0