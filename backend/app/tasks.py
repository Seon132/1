from celery import Celery
from typing import Dict, Any, Optional, List
from pathlib import Path
from PIL import Image, ImageEnhance, ImageFilter
from loguru import logger
import asyncio
import httpx
import numpy as np
import json
import os
import time
import hashlib
from datetime import datetime

from .core.config import settings
from .models import TaskStatus, TaskType

# 创建Celery应用
celery_app = Celery(
    "ai_search_agent",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.tasks"]
)

# Celery配置
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30分钟超时
    task_soft_time_limit=25 * 60,  # 25分钟软超时
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
    result_expires=3600,  # 结果保存1小时
)

# 任务进度更新函数
def update_task_progress(task_id: str, progress: int, status: str = None, result: Dict = None, error: str = None):
    """更新任务进度"""
    try:
        from .task_manager import task_manager
        
        # 使用异步函数需要在事件循环中运行
        loop = None
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        
        if loop.is_running():
            # 如果事件循环正在运行，创建任务
            asyncio.create_task(
                task_manager.update_task_progress(
                    task_id, progress, status, result, error
                )
            )
        else:
            # 如果事件循环未运行，直接运行
            loop.run_until_complete(
                task_manager.update_task_progress(
                    task_id, progress, status, result, error
                )
            )
    except Exception as e:
        logger.error(f"更新任务进度失败: {e}")

# 图像处理任务
@celery_app.task(bind=True, name="process_image")
def process_image(self, image_path: str, operations: List[Dict[str, Any]], task_id: str = None) -> Dict[str, Any]:
    """处理图像任务"""
    try:
        if not task_id:
            task_id = self.request.id
        
        logger.info(f"开始处理图像: {image_path}")
        update_task_progress(task_id, 10, "processing")
        
        # 检查文件是否存在
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"图像文件不存在: {image_path}")
        
        # 打开图像
        with Image.open(image_path) as img:
            # 转换为RGB模式
            if img.mode != 'RGB':
                img = img.convert('RGB')
            
            update_task_progress(task_id, 20)
            
            processed_img = img.copy()
            total_operations = len(operations)
            
            # 执行图像处理操作
            for i, operation in enumerate(operations):
                op_type = operation.get('type')
                params = operation.get('params', {})
                
                logger.info(f"执行操作: {op_type}")
                
                if op_type == 'resize':
                    width = params.get('width', processed_img.width)
                    height = params.get('height', processed_img.height)
                    processed_img = processed_img.resize((width, height), Image.Resampling.LANCZOS)
                
                elif op_type == 'crop':
                    x = params.get('x', 0)
                    y = params.get('y', 0)
                    width = params.get('width', processed_img.width)
                    height = params.get('height', processed_img.height)
                    processed_img = processed_img.crop((x, y, x + width, y + height))
                
                elif op_type == 'rotate':
                    angle = params.get('angle', 0)
                    processed_img = processed_img.rotate(angle, expand=True)
                
                elif op_type == 'flip':
                    direction = params.get('direction', 'horizontal')
                    if direction == 'horizontal':
                        processed_img = processed_img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                    elif direction == 'vertical':
                        processed_img = processed_img.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
                
                elif op_type == 'brightness':
                    factor = params.get('factor', 1.0)
                    enhancer = ImageEnhance.Brightness(processed_img)
                    processed_img = enhancer.enhance(factor)
                
                elif op_type == 'contrast':
                    factor = params.get('factor', 1.0)
                    enhancer = ImageEnhance.Contrast(processed_img)
                    processed_img = enhancer.enhance(factor)
                
                elif op_type == 'saturation':
                    factor = params.get('factor', 1.0)
                    enhancer = ImageEnhance.Color(processed_img)
                    processed_img = enhancer.enhance(factor)
                
                elif op_type == 'blur':
                    radius = params.get('radius', 1)
                    processed_img = processed_img.filter(ImageFilter.GaussianBlur(radius))
                
                elif op_type == 'sharpen':
                    processed_img = processed_img.filter(ImageFilter.SHARPEN)
                
                elif op_type == 'edge_enhance':
                    processed_img = processed_img.filter(ImageFilter.EDGE_ENHANCE)
                
                else:
                    logger.warning(f"未知的图像操作: {op_type}")
                
                # 更新进度
                progress = 20 + int((i + 1) / total_operations * 60)
                update_task_progress(task_id, progress)
            
            # 保存处理后的图像
            output_path = image_path.replace('.', '_processed.')
            processed_img.save(output_path, 'JPEG', quality=95)
            
            update_task_progress(task_id, 90)
            
            # 生成结果
            result = {
                'original_path': image_path,
                'processed_path': output_path,
                'operations': operations,
                'original_size': img.size,
                'processed_size': processed_img.size,
                'file_size': os.path.getsize(output_path),
                'processing_time': time.time()
            }
            
            update_task_progress(task_id, 100, "completed", result)
            logger.success(f"图像处理完成: {output_path}")
            
            return result
    
    except Exception as e:
        error_msg = f"图像处理失败: {str(e)}"
        logger.error(error_msg)
        update_task_progress(task_id, 0, "failed", None, error_msg)
        raise

# 图像特征提取任务
@celery_app.task(bind=True, name="extract_image_features")
def extract_image_features(self, image_path: str, task_id: str = None) -> Dict[str, Any]:
    """提取图像特征"""
    try:
        if not task_id:
            task_id = self.request.id
        
        logger.info(f"开始提取图像特征: {image_path}")
        update_task_progress(task_id, 10, "processing")
        
        # 检查文件是否存在
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"图像文件不存在: {image_path}")
        
        with Image.open(image_path) as img:
            # 转换为RGB模式
            if img.mode != 'RGB':
                img = img.convert('RGB')
            
            update_task_progress(task_id, 30)
            
            # 基本图像信息
            basic_info = {
                'size': img.size,
                'mode': img.mode,
                'format': img.format,
                'file_size': os.path.getsize(image_path)
            }
            
            update_task_progress(task_id, 50)
            
            # 颜色直方图
            img_array = np.array(img)
            color_hist = {
                'red': np.histogram(img_array[:, :, 0], bins=256, range=(0, 256))[0].tolist(),
                'green': np.histogram(img_array[:, :, 1], bins=256, range=(0, 256))[0].tolist(),
                'blue': np.histogram(img_array[:, :, 2], bins=256, range=(0, 256))[0].tolist()
            }
            
            update_task_progress(task_id, 70)
            
            # 主要颜色
            pixels = img_array.reshape(-1, 3)
            unique_colors, counts = np.unique(pixels, axis=0, return_counts=True)
            
            # 获取前10个主要颜色
            top_indices = np.argsort(counts)[-10:]
            dominant_colors = [
                {
                    'color': unique_colors[i].tolist(),
                    'count': int(counts[i]),
                    'percentage': float(counts[i] / len(pixels) * 100)
                }
                for i in reversed(top_indices)
            ]
            
            update_task_progress(task_id, 85)
            
            # 图像统计信息
            stats = {
                'mean': np.mean(img_array, axis=(0, 1)).tolist(),
                'std': np.std(img_array, axis=(0, 1)).tolist(),
                'min': np.min(img_array, axis=(0, 1)).tolist(),
                'max': np.max(img_array, axis=(0, 1)).tolist()
            }
            
            # 生成图像哈希（用于相似性比较）
            img_hash = hashlib.md5(img_array.tobytes()).hexdigest()
            
            result = {
                'image_path': image_path,
                'basic_info': basic_info,
                'color_histogram': color_hist,
                'dominant_colors': dominant_colors,
                'statistics': stats,
                'image_hash': img_hash,
                'extraction_time': time.time()
            }
            
            update_task_progress(task_id, 100, "completed", result)
            logger.success(f"图像特征提取完成: {image_path}")
            
            return result
    
    except Exception as e:
        error_msg = f"图像特征提取失败: {str(e)}"
        logger.error(error_msg)
        update_task_progress(task_id, 0, "failed", None, error_msg)
        raise

# 图像相似性搜索任务
@celery_app.task(bind=True, name="search_similar_images")
def search_similar_images(self, query_image_path: str, image_database: List[Dict], threshold: float = 0.8, task_id: str = None) -> Dict[str, Any]:
    """搜索相似图像"""
    try:
        if not task_id:
            task_id = self.request.id
        
        logger.info(f"开始搜索相似图像: {query_image_path}")
        update_task_progress(task_id, 10, "processing")
        
        # 提取查询图像特征
        query_features = extract_image_features.apply_async(
            args=[query_image_path],
            kwargs={'task_id': f"{task_id}_query"}
        ).get()
        
        update_task_progress(task_id, 30)
        
        query_hist = query_features['color_histogram']
        query_colors = query_features['dominant_colors']
        
        similar_images = []
        total_images = len(image_database)
        
        # 比较每个图像
        for i, db_image in enumerate(image_database):
            try:
                # 计算颜色直方图相似度
                hist_similarity = calculate_histogram_similarity(
                    query_hist, db_image.get('color_histogram', {})
                )
                
                # 计算主要颜色相似度
                color_similarity = calculate_color_similarity(
                    query_colors, db_image.get('dominant_colors', [])
                )
                
                # 综合相似度
                overall_similarity = (hist_similarity * 0.6 + color_similarity * 0.4)
                
                if overall_similarity >= threshold:
                    similar_images.append({
                        'image_id': db_image.get('id'),
                        'image_path': db_image.get('path'),
                        'similarity': overall_similarity,
                        'hist_similarity': hist_similarity,
                        'color_similarity': color_similarity,
                        'metadata': db_image.get('metadata', {})
                    })
                
                # 更新进度
                progress = 30 + int((i + 1) / total_images * 60)
                update_task_progress(task_id, progress)
                
            except Exception as e:
                logger.warning(f"比较图像失败 {db_image.get('path', 'unknown')}: {e}")
                continue
        
        # 按相似度排序
        similar_images.sort(key=lambda x: x['similarity'], reverse=True)
        
        result = {
            'query_image': query_image_path,
            'query_features': query_features,
            'similar_images': similar_images[:50],  # 最多返回50个结果
            'total_found': len(similar_images),
            'threshold': threshold,
            'search_time': time.time()
        }
        
        update_task_progress(task_id, 100, "completed", result)
        logger.success(f"相似图像搜索完成，找到 {len(similar_images)} 个相似图像")
        
        return result
    
    except Exception as e:
        error_msg = f"相似图像搜索失败: {str(e)}"
        logger.error(error_msg)
        update_task_progress(task_id, 0, "failed", None, error_msg)
        raise

# AI图像分析任务
@celery_app.task(bind=True, name="analyze_image_with_ai")
def analyze_image_with_ai(self, image_path: str, analysis_type: str = "general", task_id: str = None) -> Dict[str, Any]:
    """使用AI分析图像"""
    try:
        if not task_id:
            task_id = self.request.id
        
        logger.info(f"开始AI图像分析: {image_path}")
        update_task_progress(task_id, 10, "processing")
        
        # 检查OpenAI API配置
        if not settings.OPENAI_API_KEY:
            raise ValueError("未配置OpenAI API密钥")
        
        # 读取图像并转换为base64
        import base64
        with open(image_path, "rb") as image_file:
            image_data = base64.b64encode(image_file.read()).decode('utf-8')
        
        update_task_progress(task_id, 30)
        
        # 根据分析类型构建提示词
        prompts = {
            "general": "请详细描述这张图片的内容，包括主要对象、场景、颜色、风格等。",
            "objects": "请识别并列出图片中的所有对象和物品。",
            "scene": "请描述图片的场景和环境。",
            "style": "请分析图片的艺术风格、色彩搭配和视觉特征。",
            "text": "请提取图片中的所有文字内容。",
            "emotion": "请分析图片传达的情感和氛围。"
        }
        
        prompt = prompts.get(analysis_type, prompts["general"])
        
        # 调用OpenAI API
        async def call_openai_api():
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": "gpt-4-vision-preview",
                        "messages": [
                            {
                                "role": "user",
                                "content": [
                                    {"type": "text", "text": prompt},
                                    {
                                        "type": "image_url",
                                        "image_url": {
                                            "url": f"data:image/jpeg;base64,{image_data}"
                                        }
                                    }
                                ]
                            }
                        ],
                        "max_tokens": 1000
                    }
                )
                return response.json()
        
        # 运行异步API调用
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        api_response = loop.run_until_complete(call_openai_api())
        loop.close()
        
        update_task_progress(task_id, 80)
        
        # 解析API响应
        if "error" in api_response:
            raise ValueError(f"OpenAI API错误: {api_response['error']['message']}")
        
        analysis_result = api_response["choices"][0]["message"]["content"]
        
        # 提取基本图像信息
        with Image.open(image_path) as img:
            basic_info = {
                'size': img.size,
                'mode': img.mode,
                'format': img.format,
                'file_size': os.path.getsize(image_path)
            }
        
        result = {
            'image_path': image_path,
            'analysis_type': analysis_type,
            'analysis_result': analysis_result,
            'basic_info': basic_info,
            'api_usage': api_response.get('usage', {}),
            'analysis_time': time.time()
        }
        
        update_task_progress(task_id, 100, "completed", result)
        logger.success(f"AI图像分析完成: {image_path}")
        
        return result
    
    except Exception as e:
        error_msg = f"AI图像分析失败: {str(e)}"
        logger.error(error_msg)
        update_task_progress(task_id, 0, "failed", None, error_msg)
        raise

# 批量图像处理任务
@celery_app.task(bind=True, name="batch_process_images")
def batch_process_images(self, image_paths: List[str], operations: List[Dict[str, Any]], task_id: str = None) -> Dict[str, Any]:
    """批量处理图像"""
    try:
        if not task_id:
            task_id = self.request.id
        
        logger.info(f"开始批量处理 {len(image_paths)} 张图像")
        update_task_progress(task_id, 5, "processing")
        
        results = []
        errors = []
        total_images = len(image_paths)
        
        for i, image_path in enumerate(image_paths):
            try:
                # 处理单张图像
                result = process_image.apply_async(
                    args=[image_path, operations],
                    kwargs={'task_id': f"{task_id}_img_{i}"}
                ).get()
                
                results.append({
                    'image_path': image_path,
                    'status': 'success',
                    'result': result
                })
                
            except Exception as e:
                error_msg = f"处理图像失败 {image_path}: {str(e)}"
                logger.error(error_msg)
                
                errors.append({
                    'image_path': image_path,
                    'error': error_msg
                })
                
                results.append({
                    'image_path': image_path,
                    'status': 'failed',
                    'error': error_msg
                })
            
            # 更新进度
            progress = 5 + int((i + 1) / total_images * 90)
            update_task_progress(task_id, progress)
        
        # 统计结果
        successful = len([r for r in results if r['status'] == 'success'])
        failed = len([r for r in results if r['status'] == 'failed'])
        
        final_result = {
            'total_images': total_images,
            'successful': successful,
            'failed': failed,
            'success_rate': successful / total_images * 100 if total_images > 0 else 0,
            'results': results,
            'errors': errors,
            'operations': operations,
            'processing_time': time.time()
        }
        
        update_task_progress(task_id, 100, "completed", final_result)
        logger.success(f"批量图像处理完成: {successful}/{total_images} 成功")
        
        return final_result
    
    except Exception as e:
        error_msg = f"批量图像处理失败: {str(e)}"
        logger.error(error_msg)
        update_task_progress(task_id, 0, "failed", None, error_msg)
        raise

# 辅助函数
def calculate_histogram_similarity(hist1: Dict, hist2: Dict) -> float:
    """计算颜色直方图相似度"""
    try:
        if not hist1 or not hist2:
            return 0.0
        
        # 计算每个颜色通道的相似度
        similarities = []
        for channel in ['red', 'green', 'blue']:
            if channel in hist1 and channel in hist2:
                h1 = np.array(hist1[channel])
                h2 = np.array(hist2[channel])
                
                # 使用巴氏距离计算相似度
                similarity = np.sum(np.sqrt(h1 * h2)) / np.sqrt(np.sum(h1) * np.sum(h2))
                similarities.append(similarity)
        
        return np.mean(similarities) if similarities else 0.0
    
    except Exception:
        return 0.0

def calculate_color_similarity(colors1: List[Dict], colors2: List[Dict]) -> float:
    """计算主要颜色相似度"""
    try:
        if not colors1 or not colors2:
            return 0.0
        
        # 取前5个主要颜色
        top_colors1 = colors1[:5]
        top_colors2 = colors2[:5]
        
        similarities = []
        
        for c1 in top_colors1:
            max_sim = 0.0
            for c2 in top_colors2:
                # 计算颜色距离
                color_dist = np.linalg.norm(
                    np.array(c1['color']) - np.array(c2['color'])
                )
                # 转换为相似度（0-1）
                sim = max(0, 1 - color_dist / (255 * np.sqrt(3)))
                max_sim = max(max_sim, sim)
            
            similarities.append(max_sim)
        
        return np.mean(similarities) if similarities else 0.0
    
    except Exception:
        return 0.0

# Celery信号处理
@celery_app.task_prerun.connect
def task_prerun_handler(sender=None, task_id=None, task=None, args=None, kwargs=None, **kwds):
    """任务开始前的处理"""
    logger.info(f"任务开始: {task.name} [{task_id}]")

@celery_app.task_postrun.connect
def task_postrun_handler(sender=None, task_id=None, task=None, args=None, kwargs=None, retval=None, state=None, **kwds):
    """任务完成后的处理"""
    logger.info(f"任务完成: {task.name} [{task_id}] - 状态: {state}")

@celery_app.task_failure.connect
def task_failure_handler(sender=None, task_id=None, exception=None, traceback=None, einfo=None, **kwds):
    """任务失败处理"""
    logger.error(f"任务失败: {sender.name} [{task_id}] - 异常: {exception}")

if __name__ == "__main__":
    # 启动Celery worker
    celery_app.start()