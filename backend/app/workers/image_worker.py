"""
图像处理Worker - 处理图像相关的异步任务
"""

import asyncio
import logging
from typing import Dict, Any, List, Optional
from pathlib import Path
import aiofiles
from PIL import Image
import numpy as np
from celery import Task

from ..core.celery_app import celery_app, TaskStatus, TaskPriority
from ..core.redis import redis_client
from ..websocket.connection_manager import manager
from ..websocket.websocket_routes import notify_task_result
from ..models.image import ImageModel
from ..models.task import TaskModel
from ..database import get_db

logger = logging.getLogger(__name__)


class ImageWorker:
    """图像处理Worker类"""
    
    @staticmethod
    @celery_app.task(
        bind=True,
        name="image.process",
        queue="image_queue",
        priority=TaskPriority.NORMAL
    )
    def process_image(self: Task, task_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理图像任务
        
        Args:
            task_data: 任务数据，包含image_path, operations等
            
        Returns:
            处理结果字典
        """
        try:
            # 更新任务状态
            self.update_state(
                state=TaskStatus.PROCESSING,
                meta={"message": "开始处理图像", "progress": 0}
            )
            
            image_path = task_data.get("image_path")
            operations = task_data.get("operations", [])
            user_id = task_data.get("user_id")
            
            if not image_path or not Path(image_path).exists():
                raise ValueError(f"图像文件不存在: {image_path}")
            
            # 执行图像处理
            result = asyncio.run(ImageWorker._process_image_async(
                image_path, operations, user_id, self
            ))
            
            # 发送WebSocket通知
            if user_id:
                asyncio.run(manager.send_user_message(
                    user_id,
                    {
                        "type": "image_processed",
                        "task_id": self.request.id,
                        "result": result
                    }
                ))
            
            return result
            
        except Exception as e:
            logger.error(f"图像处理失败: {e}")
            self.update_state(
                state=TaskStatus.FAILED,
                meta={"error": str(e)}
            )
            raise
    
    @staticmethod
    async def _process_image_async(
        image_path: str, 
        operations: List[Dict], 
        user_id: Optional[str],
        task: Task
    ) -> Dict[str, Any]:
        """异步图像处理逻辑"""
        
        results = []
        total_ops = len(operations)
        
        # 加载图像
        async with aiofiles.open(image_path, 'rb') as f:
            image_data = await f.read()
        
        image = Image.open(image_path)
        
        for i, operation in enumerate(operations):
            op_type = operation.get("type")
            params = operation.get("params", {})
            
            # 更新进度
            progress = int((i / total_ops) * 100)
            task.update_state(
                state=TaskStatus.PROCESSING,
                meta={"message": f"执行操作: {op_type}", "progress": progress}
            )
            
            # 执行具体操作
            if op_type == "resize":
                image = await ImageWorker._resize_image(image, params)
            elif op_type == "crop":
                image = await ImageWorker._crop_image(image, params)
            elif op_type == "filter":
                image = await ImageWorker._apply_filter(image, params)
            elif op_type == "enhance":
                image = await ImageWorker._enhance_image(image, params)
            elif op_type == "extract_features":
                features = await ImageWorker._extract_features(image, params)
                results.append({"operation": op_type, "result": features})
                continue
            
            # 保存中间结果
            if operation.get("save_intermediate"):
                output_path = await ImageWorker._save_image(image, image_path, f"_{op_type}")
                results.append({"operation": op_type, "output_path": output_path})
        
        # 保存最终结果
        final_path = await ImageWorker._save_image(image, image_path, "_processed")
        
        # 更新数据库记录
        await ImageWorker._update_image_record(image_path, final_path, results)
        
        return {
            "status": "success",
            "original_path": image_path,
            "processed_path": final_path,
            "operations": results,
            "metadata": {
                "width": image.width,
                "height": image.height,
                "format": image.format,
                "mode": image.mode
            }
        }
    
    @staticmethod
    async def _resize_image(image: Image.Image, params: Dict) -> Image.Image:
        """调整图像大小"""
        width = params.get("width")
        height = params.get("height")
        maintain_aspect = params.get("maintain_aspect", True)
        
        if maintain_aspect and width and height:
            image.thumbnail((width, height), Image.Resampling.LANCZOS)
        elif width and height:
            image = image.resize((width, height), Image.Resampling.LANCZOS)
        
        return image
    
    @staticmethod
    async def _crop_image(image: Image.Image, params: Dict) -> Image.Image:
        """裁剪图像"""
        x = params.get("x", 0)
        y = params.get("y", 0)
        width = params.get("width", image.width)
        height = params.get("height", image.height)
        
        box = (x, y, x + width, y + height)
        return image.crop(box)
    
    @staticmethod
    async def _apply_filter(image: Image.Image, params: Dict) -> Image.Image:
        """应用滤镜"""
        filter_type = params.get("filter_type", "none")
        
        if filter_type == "blur":
            from PIL import ImageFilter
            radius = params.get("radius", 1)
            image = image.filter(ImageFilter.GaussianBlur(radius=radius))
        elif filter_type == "sharpen":
            from PIL import ImageFilter
            image = image.filter(ImageFilter.SHARPEN)
        elif filter_type == "edge":
            from PIL import ImageFilter
            image = image.filter(ImageFilter.FIND_EDGES)
        
        return image
    
    @staticmethod
    async def _enhance_image(image: Image.Image, params: Dict) -> Image.Image:
        """图像增强"""
        from PIL import ImageEnhance
        
        # 亮度调整
        if "brightness" in params:
            enhancer = ImageEnhance.Brightness(image)
            image = enhancer.enhance(params["brightness"])
        
        # 对比度调整
        if "contrast" in params:
            enhancer = ImageEnhance.Contrast(image)
            image = enhancer.enhance(params["contrast"])
        
        # 饱和度调整
        if "saturation" in params:
            enhancer = ImageEnhance.Color(image)
            image = enhancer.enhance(params["saturation"])
        
        # 锐度调整
        if "sharpness" in params:
            enhancer = ImageEnhance.Sharpness(image)
            image = enhancer.enhance(params["sharpness"])
        
        return image
    
    @staticmethod
    async def _extract_features(image: Image.Image, params: Dict) -> Dict[str, Any]:
        """
        提取图像特征 - 支持传统特征和AI深度特征
        """
        features = {}
        
        # 基础统计特征
        if params.get("basic_stats", True):
            img_array = np.array(image)
            features["basic_stats"] = {
                "mean": float(np.mean(img_array)),
                "std": float(np.std(img_array)),
                "min": int(np.min(img_array)),
                "max": int(np.max(img_array))
            }
        
        # 颜色直方图
        if params.get("color_histogram", True):
            if image.mode == "RGB":
                hist_r = image.split()[0].histogram()
                hist_g = image.split()[1].histogram()
                hist_b = image.split()[2].histogram()
                features["color_histogram"] = {
                    "red": hist_r[:10],  # 只保存前10个bin作为示例
                    "green": hist_g[:10],
                    "blue": hist_b[:10]
                }
        
        # 图像尺寸信息
        features["dimensions"] = {
            "width": image.width,
            "height": image.height,
            "aspect_ratio": image.width / image.height
        }
        
        # AI深度特征提取
        if params.get("deep_features", True):
            try:
                # 首先保存临时图像文件
                import tempfile
                import os
                
                with tempfile.NamedTemporaryFile(suffix='.jpg', delete=False) as tmp_file:
                    temp_path = tmp_file.name
                    image.save(temp_path, 'JPEG')
                
                try:
                    # 获取特征提取方法和模型
                    feature_method = params.get('feature_method', 'timm')  # 'timm' 或 'clip'
                    model_name = params.get('model_name', 'resnet50' if feature_method == 'timm' else 'ViT-B/32')
                    
                    # 使用增强版特征提取
                    from app.ai.feature_extractor import extract_features_enhanced
                    
                    feature_result = extract_features_enhanced(
                        temp_path, 
                        method=feature_method, 
                        model_name=model_name,
                        normalize=True
                    )
                    
                    if feature_result.get('success', False):
                        features["deep_features"] = {
                            "method": feature_method,
                            "model_name": model_name,
                            "feature_vector": feature_result['features'],
                            "feature_dim": feature_result.get('feature_dim', 0),
                            "normalized": feature_result.get('normalized', True)
                        }
                        
                        # 如果是CLIP特征，存储到向量数据库用于相似性搜索
                        if feature_method == 'clip':
                            try:
                                from app.services.vector_search_service import get_vector_search_service
                                import numpy as np
                                
                                vector_service = get_vector_search_service()
                                embedding = np.array(feature_result['features'])
                                
                                # 构建元数据
                                vector_metadata = {
                                    "filename": params.get('filename', 'unknown.jpg'),
                                    "model_name": model_name,
                                    "width": image.width,
                                    "height": image.height,
                                    "feature_dim": feature_result.get('feature_dim', 0)
                                }
                                
                                # 使用临时image_id，实际应用中会从参数获取
                                image_id = params.get('image_id', f'temp_{hash(temp_path)}')
                                
                                success = vector_service.add_image_embedding(
                                    image_id=image_id,
                                    embedding=embedding,
                                    metadata=vector_metadata
                                )
                                
                                if success:
                                    features["vector_stored"] = True
                                    logger.info(f"✅ CLIP向量已存储到数据库: {image_id}")
                                else:
                                    features["vector_stored"] = False
                                    logger.warning(f"⚠️ CLIP向量存储失败: {image_id}")
                                    
                            except Exception as e:
                                logger.warning(f"向量存储异常: {e}")
                                features["vector_stored"] = False
                        
                        # 如果是CLIP方法，还可以提供零样本分类
                        if feature_method == 'clip' and params.get('clip_labels'):
                            try:
                                from app.ai.clip_extractor import get_clip_extractor
                                
                                clip_extractor = get_clip_extractor(model_name)
                                clip_labels = params['clip_labels']
                                
                                classify_result = clip_extractor.zero_shot_classify(
                                    temp_path, clip_labels
                                )
                                
                                if classify_result.get('success', False):
                                    features["clip_classification"] = {
                                        "predictions": classify_result['predictions'][:5],  # Top 5
                                        "top_prediction": classify_result['top_prediction'],
                                        "labels_used": clip_labels
                                    }
                            except Exception as e:
                                logger.warning(f"CLIP零样本分类失败: {e}")
                    else:
                        logger.warning(f"深度特征提取失败: {feature_result.get('error', '未知错误')}")
                        features["deep_features"] = {
                            "error": feature_result.get('error', '深度特征提取失败'),
                            "fallback": True
                        }
                
                finally:
                    # 清理临时文件
                    if os.path.exists(temp_path):
                        os.unlink(temp_path)
                
            except Exception as e:
                logger.error(f"AI特征提取异常: {e}")
                features["deep_features"] = {
                    "error": f"AI特征提取异常: {str(e)}",
                    "fallback": True
                }
        
        return features
    
    @staticmethod
    async def _save_image(image: Image.Image, original_path: str, suffix: str) -> str:
        """保存图像"""
        path_obj = Path(original_path)
        output_path = path_obj.parent / f"{path_obj.stem}{suffix}{path_obj.suffix}"
        
        # 确保输出目录存在
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # 保存图像
        image.save(str(output_path), quality=95, optimize=True)
        
        return str(output_path)
    
    @staticmethod
    async def _update_image_record(
        original_path: str, 
        processed_path: str, 
        operations: List[Dict]
    ):
        """更新数据库中的图像记录"""
        try:
            async with get_db() as db:
                # 查找原始图像记录
                image_record = await db.query(ImageModel).filter(
                    ImageModel.file_path == original_path
                ).first()
                
                if image_record:
                    # 更新处理结果
                    image_record.processed_path = processed_path
                    image_record.processing_status = "completed"
                    image_record.processing_results = {
                        "operations": operations,
                        "processed_at": asyncio.get_event_loop().time()
                    }
                    
                    await db.commit()
                    logger.info(f"已更新图像记录: {image_record.id}")
                
        except Exception as e:
            logger.error(f"更新图像记录失败: {e}")


    @staticmethod
    @celery_app.task(
        bind=True,
        name="image.batch_process",
        queue="image_queue",
        priority=TaskPriority.LOW
    )
    def batch_process_images(self: Task, task_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        批量处理图像
        
        Args:
            task_data: 包含image_paths和operations的任务数据
            
        Returns:
            批量处理结果
        """
        try:
            image_paths = task_data.get("image_paths", [])
            operations = task_data.get("operations", [])
            user_id = task_data.get("user_id")
            
            total_images = len(image_paths)
            results = []
            
            for i, image_path in enumerate(image_paths):
                # 更新进度
                progress = int((i / total_images) * 100)
                self.update_state(
                    state=TaskStatus.PROCESSING,
                    meta={
                        "message": f"处理图像 {i+1}/{total_images}",
                        "progress": progress
                    }
                )
                
                # 处理单个图像
                try:
                    result = asyncio.run(ImageWorker._process_image_async(
                        image_path, operations, user_id, self
                    ))
                    results.append(result)
                except Exception as e:
                    logger.error(f"处理图像失败 {image_path}: {e}")
                    results.append({
                        "status": "error",
                        "image_path": image_path,
                        "error": str(e)
                    })
            
            # 发送完成通知
            if user_id:
                asyncio.run(manager.send_user_message(
                    user_id,
                    {
                        "type": "batch_process_completed",
                        "task_id": self.request.id,
                        "total": total_images,
                        "successful": len([r for r in results if r.get("status") == "success"]),
                        "failed": len([r for r in results if r.get("status") == "error"])
                    }
                ))
            
            return {
                "status": "completed",
                "total_images": total_images,
                "results": results
            }
            
        except Exception as e:
            logger.error(f"批量图像处理失败: {e}")
            self.update_state(
                state=TaskStatus.FAILED,
                meta={"error": str(e)}
            )
            raise


    @staticmethod
    @celery_app.task(
        bind=True,
        name="image.cleanup",
        queue="system_queue",
        priority=TaskPriority.LOW
    )
    def cleanup_processed_images(self: Task, task_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        清理过期的处理图像
        
        Args:
            task_data: 包含cleanup_config的任务数据
            
        Returns:
            清理结果
        """
        try:
            days_old = task_data.get("days_old", 7)
            dry_run = task_data.get("dry_run", False)
            
            return asyncio.run(ImageWorker._cleanup_images_async(days_old, dry_run, self))
            
        except Exception as e:
            logger.error(f"图像清理失败: {e}")
            self.update_state(
                state=TaskStatus.FAILED,
                meta={"error": str(e)}
            )
            raise
    
    @staticmethod
    async def _cleanup_images_async(days_old: int, dry_run: bool, task: Task) -> Dict[str, Any]:
        """异步清理图像"""
        from datetime import datetime, timedelta
        
        cutoff_date = datetime.utcnow() - timedelta(days=days_old)
        cleaned_files = []
        total_size = 0
        
        try:
            async with get_db() as db:
                # 查找过期的处理图像
                expired_images = await db.query(ImageModel).filter(
                    ImageModel.created_at < cutoff_date,
                    ImageModel.processed_path.isnot(None)
                ).all()
                
                total_files = len(expired_images)
                
                for i, image_record in enumerate(expired_images):
                    # 更新进度
                    progress = int((i / total_files) * 100) if total_files > 0 else 100
                    task.update_state(
                        state=TaskStatus.PROCESSING,
                        meta={
                            "message": f"清理文件 {i+1}/{total_files}",
                            "progress": progress
                        }
                    )
                    
                    if image_record.processed_path and Path(image_record.processed_path).exists():
                        file_size = Path(image_record.processed_path).stat().st_size
                        
                        if not dry_run:
                            Path(image_record.processed_path).unlink()
                            image_record.processed_path = None
                            
                        cleaned_files.append({
                            "path": image_record.processed_path,
                            "size": file_size
                        })
                        total_size += file_size
                
                if not dry_run:
                    await db.commit()
                
                return {
                    "status": "completed",
                    "cleaned_files": len(cleaned_files),
                    "total_size_mb": round(total_size / (1024 * 1024), 2),
                    "dry_run": dry_run,
                    "files": cleaned_files[:10]  # 只返回前10个文件作为示例
                }
                
        except Exception as e:
            logger.error(f"清理过程中出错: {e}")
            raise


# 新增的Celery任务，与celery_app.py中的路由配置对应

@celery_app.task(
    bind=True,
    name="image_worker.process_image",
    queue="image_processing",
    priority=TaskPriority.HIGH
)
def process_image_task(self, image_path: str, user_id: str = None, operations: list = None):
    """图像处理任务"""
    try:
        self.update_state(
            state=TaskStatus.PROCESSING,
            meta={"message": "开始处理图像", "progress": 0}
        )
        
        task_data = {
            "image_path": image_path,
            "operations": operations or [],
            "user_id": user_id
        }
        
        result = ImageWorker.process_image(task_data)
        
        # 通知WebSocket客户端
        if user_id:
            asyncio.run(notify_task_result(
                self.request.id,
                result,
                "completed"
            ))
        
        return result
        
    except Exception as e:
        logger.error(f"图像处理任务失败: {e}")
        self.update_state(
            state=TaskStatus.FAILED,
            meta={"error": str(e)}
        )
        
        # 通知失败
        if user_id:
            asyncio.run(notify_task_result(
                self.request.id,
                {"error": str(e)},
                "failed"
            ))
        
        raise


@celery_app.task(
    bind=True,
    name="image_worker.extract_features",
    queue="feature_extraction",
    priority=TaskPriority.NORMAL
)
def extract_features_task(self, image_path: str, user_id: str = None, feature_types: list = None):
    """特征提取任务"""
    try:
        self.update_state(
            state=TaskStatus.PROCESSING,
            meta={"message": "开始提取图像特征", "progress": 0}
        )
        
        # 加载图像
        if not Path(image_path).exists():
            raise ValueError(f"图像文件不存在: {image_path}")
        
        image = Image.open(image_path)
        
        # 提取特征
        feature_params = {
            "basic_stats": True,
            "color_histogram": True,
            "texture_features": feature_types and "texture" in feature_types,
            "shape_features": feature_types and "shape" in feature_types
        }
        
        features = asyncio.run(ImageWorker._extract_features(image, feature_params))
        
        # 保存特征到Redis
        feature_key = f"image_features:{Path(image_path).stem}"
        asyncio.run(redis_client.set_json(feature_key, features, expire=86400))  # 24小时过期
        
        result = {
            "status": "success",
            "image_path": image_path,
            "features": features,
            "feature_key": feature_key
        }
        
        # 通知WebSocket客户端
        if user_id:
            asyncio.run(notify_task_result(
                self.request.id,
                result,
                "completed"
            ))
        
        return result
        
    except Exception as e:
        logger.error(f"特征提取任务失败: {e}")
        self.update_state(
            state=TaskStatus.FAILED,
            meta={"error": str(e)}
        )
        
        # 通知失败
        if user_id:
            asyncio.run(notify_task_result(
                self.request.id,
                {"error": str(e)},
                "failed"
            ))
        
        raise


@celery_app.task(
    bind=True,
    name="image_worker.batch_process",
    queue="batch_processing",
    priority=TaskPriority.LOW
)
def batch_process_task(self, image_paths: list, user_id: str = None, operations: list = None):
    """批量处理任务"""
    try:
        self.update_state(
            state=TaskStatus.PROCESSING,
            meta={"message": "开始批量处理图像", "progress": 0}
        )
        
        task_data = {
            "image_paths": image_paths,
            "operations": operations or [],
            "user_id": user_id
        }
        
        result = ImageWorker.batch_process_images(task_data)
        
        # 通知WebSocket客户端
        if user_id:
            asyncio.run(notify_task_result(
                self.request.id,
                result,
                "completed"
            ))
        
        return result
        
    except Exception as e:
        logger.error(f"批量处理任务失败: {e}")
        self.update_state(
            state=TaskStatus.FAILED,
            meta={"error": str(e)}
        )
        
        # 通知失败
        if user_id:
            asyncio.run(notify_task_result(
                self.request.id,
                {"error": str(e)},
                "failed"
            ))
        
        raise


@celery_app.task(
    bind=True,
    name="image_worker.ai_analysis",
    queue="ai_analysis",
    priority=TaskPriority.NORMAL
)
def ai_analysis_task(self, image_path: str, analysis_type: str, user_id: str = None, params: dict = None):
    """AI图像分析任务"""
    try:
        self.update_state(
            state=TaskStatus.PROCESSING,
            meta={"message": f"开始AI分析: {analysis_type}", "progress": 0}
        )
        
        if not Path(image_path).exists():
            raise ValueError(f"图像文件不存在: {image_path}")
        
        # 模拟AI分析过程
        result = asyncio.run(_perform_ai_analysis(image_path, analysis_type, params or {}))
        
        # 保存分析结果到Redis
        analysis_key = f"ai_analysis:{Path(image_path).stem}:{analysis_type}"
        asyncio.run(redis_client.set_json(analysis_key, result, expire=86400))
        
        final_result = {
            "status": "success",
            "image_path": image_path,
            "analysis_type": analysis_type,
            "result": result,
            "analysis_key": analysis_key
        }
        
        # 通知WebSocket客户端
        if user_id:
            asyncio.run(notify_task_result(
                self.request.id,
                final_result,
                "completed"
            ))
        
        return final_result
        
    except Exception as e:
        logger.error(f"AI分析任务失败: {e}")
        self.update_state(
            state=TaskStatus.FAILED,
            meta={"error": str(e)}
        )
        
        # 通知失败
        if user_id:
            asyncio.run(notify_task_result(
                self.request.id,
                {"error": str(e)},
                "failed"
            ))
        
        raise


async def _perform_ai_analysis(image_path: str, analysis_type: str, params: dict) -> dict:
    """执行AI分析"""
    # 导入YOLO检测器
    from app.ai.yolo_detector import detect_objects
    
    image = Image.open(image_path)
    
    if analysis_type == "object_detection":
        # 真实的目标检测使用YOLO
        try:
            # 获取置信度阈值，默认0.25
            confidence_threshold = params.get('confidence_threshold', 0.25)
            model_name = params.get('model_name', 'yolo11n.pt')
            
            # 执行YOLO检测
            result = detect_objects(image_path, confidence_threshold, model_name)
            
            if result.get('success', True):
                return result
            else:
                # 如果YOLO检测失败，返回错误但不中断流程
                logger.warning(f"YOLO检测失败: {result.get('error')}")
                return {
                    "objects": [],
                    "total_objects": 0,
                    "error": f"目标检测失败: {result.get('error')}",
                    "fallback": True
                }
        except Exception as e:
            logger.error(f"YOLO检测异常: {e}")
            return {
                "objects": [],
                "total_objects": 0,
                "error": f"目标检测异常: {str(e)}",
                "fallback": True
            }
    
    elif analysis_type == "scene_classification":
        # 真实的场景分类使用TIMM图像分类
        try:
            from app.ai.image_classifier import classify_image
            
            # 获取分类参数
            top_k = params.get('top_k', 5)
            model_name = params.get('model_name', 'resnet50')
            
            # 执行图像分类
            result = classify_image(image_path, top_k, model_name)
            
            if result.get('success', True):
                # 返回场景分类格式的结果
                return {
                    "scene": result.get('scene', 'unknown'),
                    "confidence": result.get('confidence', 0.0),
                    "categories": result.get('categories', {}),
                    "primary_class": result.get('primary_class', 'unknown'),
                    "predictions": result.get('predictions', []),
                    "model_used": result.get('model_used', model_name),
                    "success": True
                }
            else:
                # 如果分类失败，返回错误但不中断流程
                logger.warning(f"图像分类失败: {result.get('error')}")
                return {
                    "scene": "unknown",
                    "confidence": 0.0,
                    "categories": {},
                    "error": f"场景分类失败: {result.get('error')}",
                    "fallback": True
                }
        except Exception as e:
            logger.error(f"场景分类异常: {e}")
            return {
                "scene": "unknown", 
                "confidence": 0.0,
                "categories": {},
                "error": f"场景分类异常: {str(e)}",
                "fallback": True
            }
    
    elif analysis_type == "emotion_detection":
        # 真实的情感检测使用FER库
        try:
            from app.ai.emotion_detector import analyze_facial_expression
            
            # 获取检测参数
            mtcnn = params.get('mtcnn', False)
            top_emotion_only = params.get('top_emotion_only', False)
            
            # 执行情感检测
            result = analyze_facial_expression(image_path, mtcnn)
            
            if result.get('success', True):
                return result
            else:
                # 如果情感检测失败，返回错误但不中断流程
                logger.warning(f"情感检测失败: {result.get('error')}")
                return {
                    "emotions": {
                        "angry": 0.0, "disgust": 0.0, "fear": 0.0, "happy": 0.0,
                        "sad": 0.0, "surprise": 0.0, "neutral": 1.0
                    },
                    "dominant_emotion": "neutral",
                    "confidence": 0.0,
                    "faces_detected": 0,
                    "error": f"情感检测失败: {result.get('error')}",
                    "fallback": True
                }
        except Exception as e:
            logger.error(f"情感检测异常: {e}")
            return {
                "emotions": {
                    "angry": 0.0, "disgust": 0.0, "fear": 0.0, "happy": 0.0,
                    "sad": 0.0, "surprise": 0.0, "neutral": 1.0
                },
                "dominant_emotion": "neutral",
                "confidence": 0.0,
                "faces_detected": 0,
                "error": f"情感检测异常: {str(e)}",
                "fallback": True
            }
    
    elif analysis_type == "text_recognition":
        # 真实的文字识别使用PaddleOCR
        try:
            from app.ai.ocr_detector import recognize_text
            
            # 获取OCR参数
            lang = params.get('lang', 'ch')  # 语言类型
            cls = params.get('cls', True)    # 是否进行方向分类
            
            # 执行OCR识别
            result = recognize_text(image_path, lang, cls)
            
            if result.get('success', True):
                return result
            else:
                # 如果OCR识别失败，返回错误但不中断流程
                logger.warning(f"OCR识别失败: {result.get('error')}")
                return {
                    "text_detected": False,
                    "text": "",
                    "confidence": 0.0,
                    "regions": [],
                    "total_regions": 0,
                    "error": f"文字识别失败: {result.get('error')}",
                    "fallback": True
                }
        except Exception as e:
            logger.error(f"OCR识别异常: {e}")
            return {
                "text_detected": False,
                "text": "",
                "confidence": 0.0,
                "regions": [],
                "total_regions": 0,
                "error": f"文字识别异常: {str(e)}",
                "fallback": True
            }
    
    else:
        return {
            "error": f"不支持的分析类型: {analysis_type}",
            "supported_types": ["object_detection", "scene_classification", "emotion_detection", "text_recognition"]
        }


# 新增的Celery任务，与celery_app.py中的路由配置对应

@celery_app.task(
    bind=True,
    name="image_process_task",
    queue="image_queue",
    priority=TaskPriority.NORMAL
)
def image_process_task(self: Task, image_path: str, operations: List[Dict[str, Any]], user_id: str) -> Dict[str, Any]:
    """图像处理任务"""
    try:
        # 更新任务状态
        self.update_state(
            state=TaskStatus.PROCESSING,
            meta={"message": "开始处理图像", "progress": 0}
        )
        
        # 执行图像处理
        result = asyncio.run(ImageWorker._process_image_async(
            image_path, operations, user_id, self
        ))
        
        # 通知客户端任务完成
        asyncio.run(notify_task_result(
            user_id=user_id,
            task_id=self.request.id,
            task_type="image_process",
            status="completed",
            result=result
        ))
        
        return result
        
    except Exception as e:
        logger.error(f"图像处理任务失败: {e}")
        self.update_state(
            state=TaskStatus.FAILED,
            meta={"error": str(e)}
        )
        
        # 通知客户端任务失败
        asyncio.run(notify_task_result(
            user_id=user_id,
            task_id=self.request.id,
            task_type="image_process",
            status="failed",
            error=str(e)
        ))
        
        raise


@celery_app.task(
    bind=True,
    name="image_analysis_task",
    queue="image_queue",
    priority=TaskPriority.NORMAL
)
def image_analysis_task(self: Task, image_path: str, analysis_type: str, params: Dict[str, Any], user_id: str) -> Dict[str, Any]:
    """图像分析任务"""
    try:
        # 更新任务状态
        self.update_state(
            state=TaskStatus.PROCESSING,
            meta={"message": "开始分析图像", "progress": 0}
        )
        
        # 执行图像分析
        result = asyncio.run(ImageWorker._analyze_image_async(
            image_path, analysis_type, params, user_id, self
        ))
        
        # 通知客户端任务完成
        asyncio.run(notify_task_result(
            user_id=user_id,
            task_id=self.request.id,
            task_type="image_analysis",
            status="completed",
            result=result
        ))
        
        return result
        
    except Exception as e:
        logger.error(f"图像分析任务失败: {e}")
        self.update_state(
            state=TaskStatus.FAILED,
            meta={"error": str(e)}
        )
        
        # 通知客户端任务失败
        asyncio.run(notify_task_result(
            user_id=user_id,
            task_id=self.request.id,
            task_type="image_analysis",
            status="failed",
            error=str(e)
        ))
        
        raise


@celery_app.task(
    bind=True,
    name="image_batch_task",
    queue="image_queue",
    priority=TaskPriority.LOW
)
def image_batch_task(self: Task, image_paths: List[str], operations: List[Dict[str, Any]], user_id: str) -> Dict[str, Any]:
    """批量图像处理任务"""
    try:
        # 更新任务状态
        self.update_state(
            state=TaskStatus.PROCESSING,
            meta={"message": "开始批量处理图像", "progress": 0}
        )
        
        # 执行批量图像处理
        result = asyncio.run(ImageWorker._batch_process_images_async(
            image_paths, operations, user_id, self
        ))
        
        # 通知客户端任务完成
        asyncio.run(notify_task_result(
            user_id=user_id,
            task_id=self.request.id,
            task_type="image_batch",
            status="completed",
            result=result
        ))
        
        return result
        
    except Exception as e:
        logger.error(f"批量图像处理任务失败: {e}")
        self.update_state(
            state=TaskStatus.FAILED,
            meta={"error": str(e)}
        )
        
        # 通知客户端任务失败
        asyncio.run(notify_task_result(
            user_id=user_id,
            task_id=self.request.id,
            task_type="image_batch",
            status="failed",
            error=str(e)
        ))
        
        raise