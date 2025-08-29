"""
图像分类模块
使用TIMM库进行图像分类和场景识别
"""

import os
import sys
import logging
import traceback
from typing import Dict, List, Optional, Union, Tuple
from PIL import Image
import torch
import torch.nn.functional as F
import numpy as np

# 添加third_party路径到系统路径
sys.path.append(os.path.join(os.path.dirname(__file__), '../../third_party'))

logger = logging.getLogger(__name__)

class ImageClassifier:
    """TIMM图像分类器"""
    
    def __init__(self, model_name: str = 'resnet50', pretrained: bool = True):
        """
        初始化图像分类器
        
        Args:
            model_name: 模型名称，如 'resnet50', 'efficientnet_b0', 'vit_base_patch16_224'
            pretrained: 是否使用预训练权重
        """
        self.model_name = model_name
        self.pretrained = pretrained
        self.model = None
        self.transform = None
        self.imagenet_classes = None
        self._load_model()
    
    def _load_model(self):
        """加载TIMM模型"""
        try:
            import timm
            from timm.data import resolve_data_config
            from timm.data.transforms_factory import create_transform
            
            # 加载模型
            self.model = timm.create_model(
                self.model_name, 
                pretrained=self.pretrained,
                num_classes=1000  # ImageNet类别数
            )
            self.model.eval()
            
            # 获取数据配置
            config = resolve_data_config({}, model=self.model)
            self.transform = create_transform(**config)
            
            # 加载ImageNet类别名称
            self._load_imagenet_classes()
            
            logger.info(f"✅ TIMM模型 {self.model_name} 加载成功 (预训练: {self.pretrained})")
            
        except ImportError as e:
            logger.error(f"❌ 无法导入timm: {e}")
            logger.info("请确保已正确安装timm包")
            raise
        except Exception as e:
            logger.error(f"❌ TIMM模型加载失败: {e}")
            logger.error(f"错误详情: {traceback.format_exc()}")
            raise
    
    def _load_imagenet_classes(self):
        """加载ImageNet类别名称"""
        try:
            # 从timm数据目录加载ImageNet类别
            classes_file = os.path.join(
                os.path.dirname(__file__), 
                '../../third_party/timm/data/_info/imagenet_synsets.txt'
            )
            
            if os.path.exists(classes_file):
                with open(classes_file, 'r') as f:
                    self.imagenet_classes = [line.strip() for line in f.readlines()]
            else:
                # 使用基本的ImageNet类别
                self.imagenet_classes = self._get_basic_imagenet_classes()
                logger.warning("使用基本ImageNet类别列表")
                
        except Exception as e:
            logger.warning(f"加载ImageNet类别失败: {e}, 使用基本类别")
            self.imagenet_classes = self._get_basic_imagenet_classes()
    
    def _get_basic_imagenet_classes(self) -> List[str]:
        """获取基本的ImageNet类别（前100个常见类别）"""
        return [
            'person', 'bicycle', 'car', 'motorcycle', 'airplane', 'bus', 'train', 'truck', 'boat',
            'traffic_light', 'fire_hydrant', 'stop_sign', 'parking_meter', 'bench', 'bird',
            'cat', 'dog', 'horse', 'sheep', 'cow', 'elephant', 'bear', 'zebra', 'giraffe',
            'backpack', 'umbrella', 'handbag', 'tie', 'suitcase', 'frisbee', 'skis', 'snowboard',
            'sports_ball', 'kite', 'baseball_bat', 'baseball_glove', 'skateboard', 'surfboard',
            'tennis_racket', 'bottle', 'wine_glass', 'cup', 'fork', 'knife', 'spoon', 'bowl',
            'banana', 'apple', 'sandwich', 'orange', 'broccoli', 'carrot', 'hot_dog', 'pizza',
            'donut', 'cake', 'chair', 'couch', 'potted_plant', 'bed', 'dining_table', 'toilet',
            'tv', 'laptop', 'mouse', 'remote', 'keyboard', 'cell_phone', 'microwave', 'oven',
            'toaster', 'sink', 'refrigerator', 'book', 'clock', 'vase', 'scissors', 'teddy_bear',
            'hair_drier', 'toothbrush', 'airplane', 'automobile', 'bird', 'cat', 'deer', 'dog',
            'frog', 'horse', 'ship', 'truck', 'outdoor', 'indoor', 'nature', 'urban', 'beach',
            'mountain', 'forest', 'building', 'street', 'room', 'kitchen', 'bedroom', 'bathroom'
        ] + [f'class_{i}' for i in range(100, 1000)]  # 补齐到1000类
    
    def classify_image(self, image_path: str, top_k: int = 5) -> Dict:
        """
        执行图像分类
        
        Args:
            image_path: 图像路径
            top_k: 返回前k个预测结果
            
        Returns:
            包含分类结果的字典
        """
        try:
            if self.model is None:
                raise RuntimeError("TIMM模型未正确加载")
            
            # 加载和预处理图像
            image = Image.open(image_path).convert('RGB')
            input_tensor = self.transform(image).unsqueeze(0)
            
            # 执行推理
            with torch.no_grad():
                outputs = self.model(input_tensor)
                probabilities = F.softmax(outputs, dim=1)
                
                # 获取top-k预测
                top_prob, top_classes = torch.topk(probabilities, top_k)
                
                # 构建结果
                predictions = []
                for i in range(top_k):
                    class_idx = top_classes[0][i].item()
                    prob = top_prob[0][i].item()
                    class_name = self.imagenet_classes[class_idx] if class_idx < len(self.imagenet_classes) else f'class_{class_idx}'
                    
                    predictions.append({
                        'class': class_name,
                        'class_id': class_idx,
                        'confidence': round(prob, 4)
                    })
                
                # 确定主要类别和场景类型
                primary_prediction = predictions[0]
                scene_type = self._determine_scene_type(predictions)
                
                result = {
                    'primary_class': primary_prediction['class'],
                    'primary_confidence': primary_prediction['confidence'],
                    'scene': scene_type,
                    'confidence': primary_prediction['confidence'],
                    'predictions': predictions,
                    'categories': {pred['class']: pred['confidence'] for pred in predictions},
                    'success': True,
                    'model_used': self.model_name
                }
                
                logger.info(f"✅ 图像分类完成，主要类别: {primary_prediction['class']} ({primary_prediction['confidence']:.3f})")
                return result
                
        except Exception as e:
            logger.error(f"❌ 图像分类失败: {e}")
            logger.error(f"错误详情: {traceback.format_exc()}")
            
            return {
                'primary_class': 'unknown',
                'primary_confidence': 0.0,
                'scene': 'unknown',
                'confidence': 0.0,
                'predictions': [],
                'categories': {},
                'error': str(e),
                'success': False,
                'model_used': self.model_name
            }
    
    def _determine_scene_type(self, predictions: List[Dict]) -> str:
        """根据分类结果确定场景类型"""
        outdoor_keywords = ['beach', 'mountain', 'forest', 'street', 'outdoor', 'sky', 'tree', 'grass']
        indoor_keywords = ['room', 'kitchen', 'bedroom', 'bathroom', 'indoor', 'furniture', 'table', 'chair']
        urban_keywords = ['car', 'bus', 'building', 'street', 'urban', 'city', 'road']
        nature_keywords = ['bird', 'animal', 'tree', 'flower', 'nature', 'forest', 'mountain']
        
        # 分析top predictions中的关键词
        all_classes = ' '.join([pred['class'].lower() for pred in predictions])
        
        if any(word in all_classes for word in outdoor_keywords):
            return 'outdoor'
        elif any(word in all_classes for word in indoor_keywords):
            return 'indoor' 
        elif any(word in all_classes for word in urban_keywords):
            return 'urban'
        elif any(word in all_classes for word in nature_keywords):
            return 'nature'
        else:
            return 'general'
    
    def classify_batch(self, image_paths: List[str], top_k: int = 5) -> List[Dict]:
        """
        批量图像分类
        
        Args:
            image_paths: 图像路径列表
            top_k: 每张图像返回前k个预测结果
            
        Returns:
            分类结果列表
        """
        results = []
        
        for image_path in image_paths:
            result = self.classify_image(image_path, top_k)
            result['image_path'] = image_path
            results.append(result)
        
        return results
    
    def get_model_info(self) -> Dict:
        """获取模型信息"""
        return {
            'model_name': self.model_name,
            'pretrained': self.pretrained,
            'num_classes': len(self.imagenet_classes) if self.imagenet_classes else 1000,
            'loaded': self.model is not None
        }


# 全局分类器实例
_classifier_instance = None

def get_image_classifier(model_name: str = 'resnet50', pretrained: bool = True) -> ImageClassifier:
    """获取图像分类器实例（单例模式）"""
    global _classifier_instance
    
    if _classifier_instance is None or _classifier_instance.model_name != model_name:
        _classifier_instance = ImageClassifier(model_name, pretrained)
    
    return _classifier_instance


# 便捷函数
def classify_image(image_path: str, top_k: int = 5, model_name: str = 'resnet50') -> Dict:
    """
    便捷的图像分类函数
    
    Args:
        image_path: 图像路径
        top_k: 返回前k个预测结果
        model_name: 模型名称
        
    Returns:
        分类结果字典
    """
    classifier = get_image_classifier(model_name)
    return classifier.classify_image(image_path, top_k)


if __name__ == "__main__":
    # 测试代码
    classifier = ImageClassifier()
    print(f"模型信息: {classifier.get_model_info()}")
    
    # 使用ultralytics的测试图片测试分类
    test_image = os.path.join(os.path.dirname(__file__), '../../third_party/ultralytics/assets/bus.jpg')
    if os.path.exists(test_image):
        result = classifier.classify_image(test_image, top_k=3)
        print(f"分类结果: {result}")
    else:
        print("测试图片不存在")