"""
企业级AI图像分析服务
基于LLaVA多模态模型和YOLOv8的综合视觉分析解决方案
"""

import os
import json
import time
import hashlib
import tempfile
import asyncio
import logging
from typing import Dict, Any, Optional, List, Tuple
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import torch
import numpy as np
from PIL import Image, ImageDraw
from loguru import logger

try:
    # LLaVA相关导入
    from transformers import AutoProcessor, AutoModelForVision2Seq
    LLAVA_AVAILABLE = True
except ImportError:
    logger.warning("LLaVA dependencies not installed. Install with: pip install transformers accelerate bitsandbytes")
    LLAVA_AVAILABLE = False

try:
    # YOLO相关导入
    from ultralytics import YOLO
    import supervision as sv
    YOLO_AVAILABLE = True
except ImportError:
    logger.warning("YOLO dependencies not installed. Install with: pip install ultralytics supervision")
    YOLO_AVAILABLE = False

try:
    # Redis缓存
    import redis
    REDIS_AVAILABLE = True
except ImportError:
    logger.warning("Redis not available. Install with: pip install redis")
    REDIS_AVAILABLE = False

from app.core.config import settings


class OptimalConfig:
    """自动硬件配置检测"""
    
    @staticmethod
    def get_optimal_config() -> Dict[str, Any]:
        """自动检测并返回最优配置"""
        config = {
            "llava_model": "microsoft/kosmos-2-patch14-224",  # 更轻量的替代方案
            "yolo_model": "yolo11n.pt",
            "device_map": "cpu",
            "load_in_8bit": False,
            "torch_dtype": torch.float32,
            "max_memory": {},
            "redis_enabled": REDIS_AVAILABLE,
            "redis_host": "localhost",
            "redis_port": 6379,
            "redis_db": 0
        }
        
        if torch.cuda.is_available():
            try:
                gpu_memory = torch.cuda.get_device_properties(0).total_memory / (1024**3)
                logger.info(f"检测到GPU: {torch.cuda.get_device_name(0)} ({gpu_memory:.1f}GB)")
                
                if gpu_memory > 20:  # RTX 4090级别
                    config.update({
                        "llava_model": "llava-hf/llava-1.5-13b-hf" if LLAVA_AVAILABLE else "microsoft/kosmos-2-patch14-224",
                        "yolo_model": "yolo11l.pt",
                        "device_map": "auto",
                        "torch_dtype": torch.float16,
                        "max_memory": {0: "18GB"}
                    })
                elif gpu_memory > 10:  # RTX 3060 12GB级别
                    config.update({
                        "llava_model": "llava-hf/llava-1.5-7b-hf" if LLAVA_AVAILABLE else "microsoft/kosmos-2-patch14-224",
                        "yolo_model": "yolo11m.pt",
                        "device_map": "auto",
                        "load_in_8bit": True,
                        "max_memory": {0: "9GB"}
                    })
                elif gpu_memory > 6:  # RTX 3060 8GB级别
                    config.update({
                        "llava_model": "llava-hf/llava-1.5-7b-hf" if LLAVA_AVAILABLE else "microsoft/kosmos-2-patch14-224",
                        "yolo_model": "yolo11s.pt",
                        "device_map": "auto",
                        "load_in_8bit": True,
                        "max_memory": {0: "5GB"}
                    })
                else:  # 低显存GPU
                    config.update({
                        "device_map": "cpu",
                        "yolo_model": "yolo11n.pt"
                    })
                    
            except Exception as e:
                logger.error(f"GPU配置检测失败: {e}")
                
        logger.info(f"选择配置: 模型={config['llava_model']}, YOLO={config['yolo_model']}, 设备={config['device_map']}")
        return config


class EnterpriseVisionAnalyzer:
    """企业级图像分析服务"""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or OptimalConfig.get_optimal_config()
        self.redis_client = None
        self.llava_model = None
        self.llava_processor = None
        self.yolo_model = None
        self.thread_pool = ThreadPoolExecutor(max_workers=2)
        
        # 初始化Redis缓存
        if self.config.get("redis_enabled", False) and REDIS_AVAILABLE:
            try:
                self.redis_client = redis.Redis(
                    host=self.config.get('redis_host', 'localhost'),
                    port=self.config.get('redis_port', 6379),
                    db=self.config.get('redis_db', 0),
                    socket_timeout=5,
                    socket_connect_timeout=5
                )
                # 测试连接
                self.redis_client.ping()
                logger.info("Redis缓存连接成功")
            except Exception as e:
                logger.warning(f"Redis连接失败: {e}")
                self.redis_client = None
        
        # 延迟加载模型
        self._models_loaded = False
        
    def _initialize_models(self):
        """延迟初始化AI模型"""
        if self._models_loaded:
            return
            
        try:
            logger.info("正在初始化AI模型...")
            
            # 初始化LLaVA多模态模型
            if LLAVA_AVAILABLE:
                try:
                    model_name = self.config.get('llava_model')
                    logger.info(f"加载LLaVA模型: {model_name}")
                    
                    self.llava_processor = AutoProcessor.from_pretrained(model_name)
                    
                    model_kwargs = {
                        "torch_dtype": self.config.get("torch_dtype", torch.float32)
                    }
                    
                    if self.config.get("device_map") != "cpu":
                        model_kwargs.update({
                            "device_map": self.config.get("device_map", "auto"),
                            "load_in_8bit": self.config.get("load_in_8bit", False),
                        })
                        
                        if self.config.get("max_memory"):
                            model_kwargs["max_memory"] = self.config["max_memory"]
                    
                    self.llava_model = AutoModelForVision2Seq.from_pretrained(
                        model_name,
                        **model_kwargs
                    )
                    
                    logger.info("LLaVA模型加载完成")
                    
                except Exception as e:
                    logger.error(f"LLaVA模型加载失败: {e}")
                    self.llava_model = None
                    self.llava_processor = None
            
            # 初始化YOLO检测模型
            if YOLO_AVAILABLE:
                try:
                    yolo_model_name = self.config.get('yolo_model', 'yolo11n.pt')
                    logger.info(f"加载YOLO模型: {yolo_model_name}")
                    
                    self.yolo_model = YOLO(yolo_model_name)
                    logger.info("YOLO模型加载完成")
                    
                except Exception as e:
                    logger.error(f"YOLO模型加载失败: {e}")
                    self.yolo_model = None
            
            self._models_loaded = True
            logger.info("AI模型初始化完成")
            
        except Exception as e:
            logger.error(f"模型初始化失败: {e}")
            raise
    
    async def analyze_image(self, 
                          image_path: str, 
                          analysis_type: str = "comprehensive",
                          custom_prompt: Optional[str] = None) -> Dict[str, Any]:
        """
        综合图像分析功能
        
        Args:
            image_path: 图片路径
            analysis_type: 分析类型 ('comprehensive', 'detection', 'description', 'ocr')
            custom_prompt: 自定义分析提示
        
        Returns:
            分析结果字典
        """
        
        # 确保模型已加载
        if not self._models_loaded:
            self._initialize_models()
        
        # 验证图片文件
        if not os.path.exists(image_path):
            return {"error": True, "message": f"图片文件不存在: {image_path}"}
        
        # 生成缓存key
        cache_key = self._generate_cache_key(image_path, analysis_type, custom_prompt)
        
        # 检查缓存
        if self.redis_client:
            try:
                cached_result = self.redis_client.get(cache_key)
                if cached_result:
                    logger.info(f"返回缓存结果: {cache_key[:16]}...")
                    return json.loads(cached_result)
            except Exception as e:
                logger.warning(f"缓存读取失败: {e}")
        
        start_time = time.time()
        
        try:
            # 执行对应类型的分析
            if analysis_type == "comprehensive":
                result = await self._comprehensive_analysis(image_path, custom_prompt)
            elif analysis_type == "detection":
                result = await self._object_detection(image_path)
            elif analysis_type == "description":
                result = await self._generate_description(image_path, custom_prompt)
            elif analysis_type == "ocr":
                result = await self._extract_text_ocr(image_path)
            else:
                result = await self._comprehensive_analysis(image_path, custom_prompt)
            
            # 添加总体信息
            result.update({
                "analysis_type": analysis_type,
                "image_path": image_path,
                "total_processing_time_ms": (time.time() - start_time) * 1000,
                "models_used": self._get_models_info(),
                "success": True
            })
            
            # 缓存结果
            if self.redis_client:
                try:
                    self.redis_client.setex(
                        cache_key,
                        3600,  # 1小时过期
                        json.dumps(result, ensure_ascii=False, default=str)
                    )
                except Exception as e:
                    logger.warning(f"缓存保存失败: {e}")
            
            logger.info(f"图像分析完成: {analysis_type} ({(time.time() - start_time) * 1000:.0f}ms)")
            return result
            
        except Exception as e:
            logger.error(f"图像分析失败: {e}")
            return {
                "error": True,
                "message": f"分析失败: {str(e)}",
                "analysis_type": analysis_type,
                "image_path": image_path,
                "total_processing_time_ms": (time.time() - start_time) * 1000,
                "success": False
            }
    
    async def _comprehensive_analysis(self, 
                                    image_path: str, 
                                    custom_prompt: Optional[str]) -> Dict[str, Any]:
        """综合分析：结合多模态理解和对象检测"""
        
        # 并发执行多种分析
        tasks = []
        
        if self.llava_model or self.yolo_model:
            if self.llava_model:
                tasks.append(self._generate_description(image_path, custom_prompt))
            if self.yolo_model:
                tasks.append(self._object_detection(image_path))
        
        if not tasks:
            # 降级到基础图像分析
            return await self._basic_image_analysis(image_path)
        
        try:
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # 合并结果
            comprehensive_result = {
                "description": "",
                "objects": [],
                "object_count": 0,
                "detected_text": "",
                "confidence_score": 0.0,
                "processing_components": []
            }
            
            for result in results:
                if isinstance(result, dict) and not result.get("error", False):
                    if "description" in result:
                        comprehensive_result["description"] = result["description"]
                        comprehensive_result["processing_components"].append("description")
                    if "objects" in result:
                        comprehensive_result["objects"] = result["objects"]
                        comprehensive_result["object_count"] = result.get("object_count", 0)
                        comprehensive_result["processing_components"].append("detection")
                    if "text" in result:
                        comprehensive_result["detected_text"] = result["text"]
                        comprehensive_result["processing_components"].append("ocr")
            
            # 计算综合置信度
            confidences = [r.get("confidence", 0.0) for r in results if isinstance(r, dict) and "confidence" in r]
            if confidences:
                comprehensive_result["confidence_score"] = sum(confidences) / len(confidences)
            
            return comprehensive_result
            
        except Exception as e:
            logger.error(f"综合分析失败: {e}")
            return await self._basic_image_analysis(image_path)
    
    async def _generate_description(self, 
                                  image_path: str, 
                                  custom_prompt: Optional[str]) -> Dict[str, Any]:
        """使用LLaVA生成图片描述"""
        
        if not self.llava_model or not self.llava_processor:
            return await self._basic_image_description(image_path)
        
        start_time = time.time()
        
        try:
            # 使用线程池执行计算密集型任务
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                self.thread_pool,
                self._generate_description_sync,
                image_path,
                custom_prompt
            )
            
            processing_time = (time.time() - start_time) * 1000
            result["processing_time_ms"] = processing_time
            
            return result
            
        except Exception as e:
            logger.error(f"描述生成失败: {e}")
            return {
                "description": f"描述生成失败: {str(e)}",
                "confidence": 0.0,
                "processing_time_ms": (time.time() - start_time) * 1000,
                "error": True
            }
    
    def _generate_description_sync(self, image_path: str, custom_prompt: Optional[str]) -> Dict[str, Any]:
        """同步版本的描述生成（在线程池中执行）"""
        
        try:
            # 加载图片
            image = Image.open(image_path).convert('RGB')
            
            # 构建prompt
            if custom_prompt:
                prompt = custom_prompt
            else:
                prompt = "请详细描述这张图片的内容，包括主要对象、场景、颜色和其他重要细节。"
            
            # 处理输入
            inputs = self.llava_processor(
                text=prompt,
                images=image,
                return_tensors="pt"
            )
            
            # 移动到正确的设备
            if torch.cuda.is_available() and self.config.get("device_map") != "cpu":
                inputs = {k: v.cuda() if isinstance(v, torch.Tensor) else v for k, v in inputs.items()}
            
            # 生成响应
            with torch.no_grad():
                outputs = self.llava_model.generate(
                    **inputs,
                    max_new_tokens=256,
                    do_sample=True,
                    temperature=0.7,
                    top_p=0.9,
                    pad_token_id=self.llava_processor.tokenizer.eos_token_id
                )
            
            # 解码结果
            generated_text = self.llava_processor.decode(outputs[0], skip_special_tokens=True)
            
            # 提取回答部分
            if prompt in generated_text:
                description = generated_text.split(prompt)[-1].strip()
            else:
                description = generated_text.strip()
            
            return {
                "description": description,
                "confidence": 0.85,  # LLaVA典型置信度
                "error": False
            }
            
        except Exception as e:
            logger.error(f"同步描述生成失败: {e}")
            return {
                "description": f"生成失败: {str(e)}",
                "confidence": 0.0,
                "error": True
            }
    
    async def _object_detection(self, image_path: str) -> Dict[str, Any]:
        """YOLOv8对象检测"""
        
        if not self.yolo_model:
            return await self._basic_object_detection(image_path)
        
        start_time = time.time()
        
        try:
            # 使用线程池执行检测
            loop = asyncio.get_event_loop()
            results = await loop.run_in_executor(
                self.thread_pool,
                lambda: self.yolo_model(image_path, verbose=False)
            )
            
            result = results[0]
            
            # 解析检测结果
            objects = []
            if result.boxes is not None:
                for i, box in enumerate(result.boxes):
                    objects.append({
                        "class": result.names[int(box.cls)],
                        "confidence": float(box.conf),
                        "bbox": box.xyxy[0].cpu().tolist(),  # [x1, y1, x2, y2]
                        "area": float((box.xyxy[0][2] - box.xyxy[0][0]) * 
                                    (box.xyxy[0][3] - box.xyxy[0][1]))
                    })
            
            processing_time = (time.time() - start_time) * 1000
            avg_confidence = float(np.mean([obj["confidence"] for obj in objects])) if objects else 0.0
            
            return {
                "objects": objects,
                "object_count": len(objects),
                "confidence": avg_confidence,
                "processing_time_ms": processing_time,
                "error": False
            }
            
        except Exception as e:
            logger.error(f"对象检测失败: {e}")
            return {
                "objects": [],
                "object_count": 0,
                "confidence": 0.0,
                "processing_time_ms": (time.time() - start_time) * 1000,
                "error": True,
                "message": str(e)
            }
    
    async def _extract_text_ocr(self, image_path: str) -> Dict[str, Any]:
        """OCR文字识别（使用LLaVA的OCR能力）"""
        
        if not self.llava_model:
            return await self._basic_text_extraction(image_path)
        
        ocr_prompt = "请识别并提取图片中的所有文字内容，按从左到右、从上到下的顺序列出。如果没有文字，请回答'无文字内容'。"
        result = await self._generate_description(image_path, ocr_prompt)
        
        return {
            "text": result.get("description", ""),
            "confidence": result.get("confidence", 0.0),
            "processing_time_ms": result.get("processing_time_ms", 0),
            "error": result.get("error", False)
        }
    
    async def _basic_image_analysis(self, image_path: str) -> Dict[str, Any]:
        """基础图像分析（无AI模型时的降级方案）"""
        
        try:
            with Image.open(image_path) as img:
                width, height = img.size
                mode = img.mode
                format_type = img.format
                
                # 计算图像统计信息
                img_array = np.array(img)
                if len(img_array.shape) == 3:
                    avg_color = img_array.mean(axis=(0, 1))
                    brightness = np.mean(avg_color)
                else:
                    brightness = img_array.mean()
                    avg_color = [brightness] * 3
                
                return {
                    "description": f"这是一张{width}×{height}像素的{format_type}格式图片，色彩模式为{mode}。",
                    "image_info": {
                        "width": width,
                        "height": height,
                        "format": format_type,
                        "mode": mode,
                        "avg_color": avg_color.tolist() if hasattr(avg_color, 'tolist') else list(avg_color),
                        "brightness": float(brightness)
                    },
                    "objects": [],
                    "object_count": 0,
                    "detected_text": "",
                    "confidence_score": 0.1,  # 基础分析置信度较低
                    "fallback": True
                }
                
        except Exception as e:
            return {
                "description": f"图像基础分析失败: {str(e)}",
                "error": True,
                "fallback": True
            }
    
    async def _basic_image_description(self, image_path: str) -> Dict[str, Any]:
        """基础图像描述（无LLaVA时的降级方案）"""
        return {
            "description": f"图像文件: {os.path.basename(image_path)}",
            "confidence": 0.1,
            "fallback": True
        }
    
    async def _basic_object_detection(self, image_path: str) -> Dict[str, Any]:
        """基础对象检测（无YOLO时的降级方案）"""
        return {
            "objects": [],
            "object_count": 0,
            "confidence": 0.0,
            "fallback": True
        }
    
    async def _basic_text_extraction(self, image_path: str) -> Dict[str, Any]:
        """基础文字提取（无OCR时的降级方案）"""
        return {
            "text": "",
            "confidence": 0.0,
            "fallback": True
        }
    
    def _generate_cache_key(self, 
                          image_path: str, 
                          analysis_type: str, 
                          custom_prompt: Optional[str]) -> str:
        """生成缓存键"""
        try:
            # 计算图片文件hash
            with open(image_path, 'rb') as f:
                image_hash = hashlib.md5(f.read()).hexdigest()
        except:
            image_hash = hashlib.md5(image_path.encode()).hexdigest()
        
        prompt_hash = hashlib.md5((custom_prompt or "").encode()).hexdigest()
        model_info = f"{self.config.get('llava_model', 'none')}:{self.config.get('yolo_model', 'none')}"
        model_hash = hashlib.md5(model_info.encode()).hexdigest()[:8]
        
        return f"vision_analysis:{model_hash}:{image_hash[:16]}:{analysis_type}:{prompt_hash[:8]}"
    
    def _get_models_info(self) -> Dict[str, str]:
        """获取当前使用的模型信息"""
        return {
            "llava": self.config.get('llava_model', 'none') if self.llava_model else 'unavailable',
            "yolo": self.config.get('yolo_model', 'none') if self.yolo_model else 'unavailable',
            "device": self.config.get('device_map', 'cpu')
        }
    
    def cleanup(self):
        """清理资源"""
        if self.redis_client:
            try:
                self.redis_client.close()
            except:
                pass
        
        if self.thread_pool:
            self.thread_pool.shutdown(wait=False)
        
        # 清理GPU缓存
        if torch.cuda.is_available():
            torch.cuda.empty_cache()


# 全局分析器实例
_analyzer_instance = None

def get_vision_analyzer(config: Optional[Dict[str, Any]] = None) -> EnterpriseVisionAnalyzer:
    """获取全局视觉分析器实例"""
    global _analyzer_instance
    if _analyzer_instance is None:
        _analyzer_instance = EnterpriseVisionAnalyzer(config)
    return _analyzer_instance

async def analyze_image_comprehensive(image_path: str, 
                                   analysis_type: str = "comprehensive",
                                   custom_prompt: Optional[str] = None) -> Dict[str, Any]:
    """
    便捷函数：综合图像分析
    
    Args:
        image_path: 图片路径
        analysis_type: 分析类型
        custom_prompt: 自定义提示
    
    Returns:
        分析结果
    """
    analyzer = get_vision_analyzer()
    return await analyzer.analyze_image(image_path, analysis_type, custom_prompt)

# 导出
__all__ = [
    'EnterpriseVisionAnalyzer',
    'OptimalConfig', 
    'get_vision_analyzer',
    'analyze_image_comprehensive'
]