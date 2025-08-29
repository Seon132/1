"""
图像处理任务
"""

import asyncio
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
import os
import shutil
from pathlib import Path

from ..services.image_service import ImageService
from ..services.ai_service import AIService
from ..core.redis_client import redis_client
from ..websocket.handlers import broadcast_notification

logger = logging.getLogger(__name__)

class ImageProcessor:
    """图像处理器"""
    
    def __init__(self):
        # 延迟初始化服务，避免数据库依赖问题
        self.image_service = None
        self.ai_service = None
    
    async def _ensure_services(self):
        """确保服务已初始化"""
        if self.image_service is None:
            from ..database import get_db
            from ..services.image_service import ImageService
            from ..services.ai_service import AIService
            
            # 获取数据库会话
            db = next(get_db())
            self.image_service = ImageService(db)
            self.ai_service = AIService()
    
    async def process_upload(self, task_data: dict) -> dict:
        """处理图像上传任务"""
        try:
            # 确保服务已初始化
            await self._ensure_services()
            
            files = task_data.get('files', [])
            user_id = task_data.get('user_id')
            processing_options = task_data.get('processing_options', {})
            
            results = []
            total_files = len(files)
            
            for i, file_info in enumerate(files):
                try:
                    # 更新进度
                    progress = int((i / total_files) * 100)
                    await self._update_progress(task_data.get('task_id'), progress)
                    
                    # 处理单个文件
                    result = await self._process_single_upload(file_info, user_id, processing_options)
                    results.append(result)
                    
                    # 发送进度通知
                    await broadcast_notification({
                        'type': 'upload_progress',
                        'progress': progress,
                        'current_file': file_info.get('filename'),
                        'total_files': total_files
                    }, user_id)
                    
                except Exception as e:
                    logger.error(f"处理文件失败 {file_info.get('filename')}: {e}")
                    results.append({
                        'filename': file_info.get('filename'),
                        'status': 'failed',
                        'error': str(e)
                    })
            
            # 发送完成通知
            await broadcast_notification({
                'type': 'upload_completed',
                'total_files': total_files,
                'successful': len([r for r in results if r.get('status') == 'success']),
                'failed': len([r for r in results if r.get('status') == 'failed'])
            }, user_id)
            
            return {
                'status': 'completed',
                'results': results,
                'total_files': total_files,
                'successful': len([r for r in results if r.get('status') == 'success']),
                'failed': len([r for r in results if r.get('status') == 'failed'])
            }
            
        except Exception as e:
            logger.error(f"图像上传任务失败: {e}")
            raise
    
    async def _process_single_upload(self, file_info: dict, user_id: str, processing_options: dict) -> dict:
        """处理单个文件上传"""
        try:
            filename = file_info.get('filename')
            file_path = file_info.get('file_path')
            description = file_info.get('description', '')
            tags = file_info.get('tags', [])
            
            # 创建图像记录
            image_data = {
                'filename': filename,
                'description': description,
                'tags': tags,
                'user_id': user_id,
                'processing_options': processing_options
            }
            
            # 保存到数据库
            image = await self.image_service.create_image(image_data, file_path)
            
            # 如果启用了AI处理
            if processing_options.get('enable_ai_analysis'):
                try:
                    # 生成图像描述
                    ai_description = await self.ai_service.generate_image_description(file_path)
                    
                    # 提取特征向量
                    features = await self.ai_service.extract_image_features(file_path)
                    
                    # 更新图像信息
                    await self.image_service.update_image(image.id, {
                        'ai_description': ai_description,
                        'features': features
                    })
                    
                except Exception as e:
                    logger.warning(f"AI处理失败 {filename}: {e}")
            
            return {
                'filename': filename,
                'image_id': image.id,
                'status': 'success',
                'url': image.url,
                'thumbnail_url': image.thumbnail_url
            }
            
        except Exception as e:
            logger.error(f"处理单个文件失败: {e}")
            return {
                'filename': file_info.get('filename'),
                'status': 'failed',
                'error': str(e)
            }
    
    async def process_search(self, task_data: dict) -> dict:
        """处理图像搜索任务"""
        try:
            # 确保服务已初始化
            await self._ensure_services()
            
            search_type = task_data.get('search_type')  # text, image, hybrid
            query = task_data.get('query')
            image_path = task_data.get('image_path')
            user_id = task_data.get('user_id')
            options = task_data.get('options', {})
            
            results = []
            
            if search_type == 'text':
                # 文本搜索
                results = await self._text_search(query, options)
                
            elif search_type == 'image':
                # 以图搜图
                results = await self._image_search(image_path, options)
                
            elif search_type == 'hybrid':
                # 混合搜索
                text_results = await self._text_search(query, options)
                image_results = await self._image_search(image_path, options)
                
                # 合并和排序结果
                results = await self._merge_search_results(text_results, image_results, options)
            
            # 发送搜索完成通知
            await broadcast_notification({
                'type': 'search_completed',
                'search_type': search_type,
                'results_count': len(results)
            }, user_id)
            
            return {
                'status': 'completed',
                'search_type': search_type,
                'results': results,
                'total_results': len(results)
            }
            
        except Exception as e:
            logger.error(f"图像搜索任务失败: {e}")
            raise
    
    async def _text_search(self, query: str, options: dict) -> List[dict]:
        """文本搜索"""
        try:
            # 使用AI服务进行语义搜索
            query_embedding = await self.ai_service.generate_text_embedding(query)
            
            # 在数据库中搜索相似图像
            results = await self.image_service.search_by_embedding(
                query_embedding,
                limit=options.get('limit', 50),
                threshold=options.get('threshold', 0.7)
            )
            
            return results
            
        except Exception as e:
            logger.error(f"文本搜索失败: {e}")
            return []
    
    async def _image_search(self, image_path: str, options: dict) -> List[dict]:
        """以图搜图"""
        try:
            # 提取查询图像的特征
            query_features = await self.ai_service.extract_image_features(image_path)
            
            # 在数据库中搜索相似图像
            results = await self.image_service.search_by_features(
                query_features,
                limit=options.get('limit', 50),
                threshold=options.get('threshold', 0.8)
            )
            
            return results
            
        except Exception as e:
            logger.error(f"以图搜图失败: {e}")
            return []
    
    async def _merge_search_results(self, text_results: List[dict], 
                                  image_results: List[dict], options: dict) -> List[dict]:
        """合并搜索结果"""
        try:
            # 创建结果字典，以image_id为键
            merged_results = {}
            
            # 添加文本搜索结果
            for result in text_results:
                image_id = result['id']
                merged_results[image_id] = result
                merged_results[image_id]['text_score'] = result.get('similarity', 0)
                merged_results[image_id]['image_score'] = 0
            
            # 添加图像搜索结果
            for result in image_results:
                image_id = result['id']
                if image_id in merged_results:
                    merged_results[image_id]['image_score'] = result.get('similarity', 0)
                else:
                    merged_results[image_id] = result
                    merged_results[image_id]['text_score'] = 0
                    merged_results[image_id]['image_score'] = result.get('similarity', 0)
            
            # 计算综合得分
            text_weight = options.get('text_weight', 0.5)
            image_weight = options.get('image_weight', 0.5)
            
            for result in merged_results.values():
                result['combined_score'] = (
                    result['text_score'] * text_weight + 
                    result['image_score'] * image_weight
                )
            
            # 按综合得分排序
            sorted_results = sorted(
                merged_results.values(),
                key=lambda x: x['combined_score'],
                reverse=True
            )
            
            # 应用阈值过滤
            threshold = options.get('combined_threshold', 0.5)
            filtered_results = [
                result for result in sorted_results 
                if result['combined_score'] >= threshold
            ]
            
            return filtered_results[:options.get('limit', 50)]
            
        except Exception as e:
            logger.error(f"合并搜索结果失败: {e}")
            return text_results + image_results
    
    async def process_enhancement(self, task_data: dict) -> dict:
        """处理图像增强任务"""
        try:
            # 确保服务已初始化
            await self._ensure_services()
            
            image_id = task_data.get('image_id')
            enhancement_type = task_data.get('enhancement_type')
            parameters = task_data.get('parameters', {})
            user_id = task_data.get('user_id')
            
            # 获取原始图像
            image = await self.image_service.get_image(image_id)
            if not image:
                raise ValueError(f"图像不存在: {image_id}")
            
            # 执行图像增强
            enhanced_path = await self.ai_service.enhance_image(
                image.file_path,
                enhancement_type,
                parameters
            )
            
            # 创建增强后的图像记录
            enhanced_data = {
                'filename': f"enhanced_{image.filename}",
                'description': f"增强版本 - {enhancement_type}",
                'tags': image.tags + [f"enhanced_{enhancement_type}"],
                'user_id': user_id,
                'original_image_id': image_id,
                'enhancement_type': enhancement_type,
                'enhancement_parameters': parameters
            }
            
            enhanced_image = await self.image_service.create_image(enhanced_data, enhanced_path)
            
            # 发送增强完成通知
            await broadcast_notification({
                'type': 'enhancement_completed',
                'original_image_id': image_id,
                'enhanced_image_id': enhanced_image.id,
                'enhancement_type': enhancement_type
            }, user_id)
            
            return {
                'status': 'completed',
                'original_image_id': image_id,
                'enhanced_image_id': enhanced_image.id,
                'enhanced_url': enhanced_image.url,
                'enhancement_type': enhancement_type
            }
            
        except Exception as e:
            logger.error(f"图像增强任务失败: {e}")
            raise
    
    async def _update_progress(self, task_id: str, progress: int):
        """更新任务进度"""
        try:
            if task_id:
                task_info = await redis_client.get_json(f"task_data:{task_id}")
                if task_info:
                    task_info['progress'] = progress
                    await redis_client.set_json(f"task_data:{task_id}", task_info, ex=86400)
        except Exception as e:
            logger.error(f"更新任务进度失败: {e}")
    
    async def cleanup_temp_files(self, file_paths: List[str]):
        """清理临时文件"""
        for file_path in file_paths:
            try:
                if os.path.exists(file_path):
                    os.remove(file_path)
                    logger.info(f"已删除临时文件: {file_path}")
            except Exception as e:
                logger.error(f"删除临时文件失败 {file_path}: {e}")