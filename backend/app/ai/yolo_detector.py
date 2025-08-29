"""
YOLO目标检测模块
集成Ultralytics YOLO进行实际的目标检测
"""

import os
import sys
import logging
import traceback
from typing import Dict, List, Optional, Union
from PIL import Image
import numpy as np

# 添加third_party路径到系统路径
sys.path.append(os.path.join(os.path.dirname(__file__), '../../third_party'))

logger = logging.getLogger(__name__)

class YOLODetector:
    """YOLO目标检测器"""
    
    def __init__(self, model_name: str = 'yolo11n.pt'):
        """
        初始化YOLO检测器
        
        Args:
            model_name: 模型名称，支持 yolo11n.pt, yolo11s.pt, yolo11m.pt, yolo11l.pt, yolo11x.pt
        """
        self.model_name = model_name
        self.model = None
        self._load_model()
    
    def _load_model(self):
        """加载YOLO模型"""
        try:
            from ultralytics import YOLO
            
            # 如果是第一次运行，模型会自动下载
            self.model = YOLO(self.model_name)
            logger.info(f"✅ YOLO模型 {self.model_name} 加载成功")
            
        except ImportError as e:
            logger.error(f"❌ 无法导入ultralytics: {e}")
            logger.info("请确保已正确安装ultralytics包")
            raise
        except Exception as e:
            logger.error(f"❌ YOLO模型加载失败: {e}")
            logger.error(f"错误详情: {traceback.format_exc()}")
            raise
    
    def detect_objects(self, image_path: str, confidence_threshold: float = 0.25) -> Dict:
        """
        执行目标检测
        
        Args:
            image_path: 图像路径
            confidence_threshold: 置信度阈值
            
        Returns:
            包含检测结果的字典
        """
        try:
            if self.model is None:
                raise RuntimeError("YOLO模型未正确加载")
            
            # 执行预测
            results = self.model(image_path, conf=confidence_threshold)
            
            # 解析结果
            detection_result = self._parse_results(results[0])
            
            logger.info(f"✅ 目标检测完成，检测到 {detection_result['total_objects']} 个对象")
            return detection_result
            
        except Exception as e:
            logger.error(f"❌ 目标检测失败: {e}")
            logger.error(f"错误详情: {traceback.format_exc()}")
            
            # 返回错误信息而不是空结果
            return {
                "objects": [],
                "total_objects": 0,
                "error": str(e),
                "success": False
            }
    
    def _parse_results(self, result) -> Dict:
        """解析YOLO检测结果"""
        objects = []
        
        if hasattr(result, 'boxes') and result.boxes is not None:
            boxes = result.boxes
            
            for i in range(len(boxes)):
                # 获取边界框坐标 (xyxy格式)
                bbox = boxes.xyxy[i].cpu().numpy().astype(int).tolist()
                
                # 获取置信度
                confidence = float(boxes.conf[i].cpu().numpy())
                
                # 获取类别ID和名称
                class_id = int(boxes.cls[i].cpu().numpy())
                class_name = result.names[class_id]
                
                objects.append({
                    "class": class_name,
                    "class_id": class_id,
                    "confidence": round(confidence, 3),
                    "bbox": bbox,  # [x1, y1, x2, y2]
                    "area": (bbox[2] - bbox[0]) * (bbox[3] - bbox[1])
                })
        
        return {
            "objects": objects,
            "total_objects": len(objects),
            "success": True,
            "model_used": self.model_name
        }
    
    def detect_batch(self, image_paths: List[str], confidence_threshold: float = 0.25) -> List[Dict]:
        """
        批量目标检测
        
        Args:
            image_paths: 图像路径列表
            confidence_threshold: 置信度阈值
            
        Returns:
            检测结果列表
        """
        results = []
        
        for image_path in image_paths:
            result = self.detect_objects(image_path, confidence_threshold)
            result['image_path'] = image_path
            results.append(result)
        
        return results
    
    def get_available_classes(self) -> Dict[int, str]:
        """获取支持的类别列表"""
        if self.model and hasattr(self.model, 'names'):
            return self.model.names
        return {}
    
    def get_model_info(self) -> Dict:
        """获取模型信息"""
        return {
            "model_name": self.model_name,
            "available_classes": len(self.get_available_classes()) if self.model else 0,
            "class_names": list(self.get_available_classes().values()) if self.model else [],
            "loaded": self.model is not None
        }


# 全局检测器实例
_detector_instance = None

def get_yolo_detector(model_name: str = 'yolo11n.pt') -> YOLODetector:
    """获取YOLO检测器实例（单例模式）"""
    global _detector_instance
    
    if _detector_instance is None or _detector_instance.model_name != model_name:
        _detector_instance = YOLODetector(model_name)
    
    return _detector_instance


# 便捷函数
def detect_objects(image_path: str, confidence_threshold: float = 0.25, model_name: str = 'yolo11n.pt') -> Dict:
    """
    便捷的目标检测函数
    
    Args:
        image_path: 图像路径
        confidence_threshold: 置信度阈值
        model_name: 模型名称
        
    Returns:
        检测结果字典
    """
    detector = get_yolo_detector(model_name)
    return detector.detect_objects(image_path, confidence_threshold)


if __name__ == "__main__":
    # 测试代码
    detector = YOLODetector()
    print(f"模型信息: {detector.get_model_info()}")
    
    # 使用ultralytics自带的测试图片
    test_image = os.path.join(os.path.dirname(__file__), '../../third_party/ultralytics/assets/bus.jpg')
    if os.path.exists(test_image):
        result = detector.detect_objects(test_image)
        print(f"检测结果: {result}")
    else:
        print("测试图片不存在")