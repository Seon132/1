"""
图像特征提取模块
支持TIMM和CLIP两种特征提取方法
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

class FeatureExtractor:
    """TIMM特征提取器"""
    
    def __init__(self, model_name: str = 'resnet50', pretrained: bool = True, feature_layer: str = 'avg_pool'):
        """
        初始化特征提取器
        
        Args:
            model_name: 模型名称，如 'resnet50', 'efficientnet_b0', 'vit_base_patch16_224'
            pretrained: 是否使用预训练权重
            feature_layer: 特征提取层，'avg_pool'表示全局平均池化前的特征
        """
        self.model_name = model_name
        self.pretrained = pretrained
        self.feature_layer = feature_layer
        self.model = None
        self.transform = None
        self.feature_dim = None
        self._load_model()
    
    def _load_model(self):
        """加载TIMM模型并配置特征提取"""
        try:
            import timm
            from timm.data import resolve_data_config
            from timm.data.transforms_factory import create_transform
            
            # 加载模型（不要分类头）
            self.model = timm.create_model(
                self.model_name, 
                pretrained=self.pretrained,
                num_classes=0,  # 移除分类头，只保留特征提取
                global_pool=''  # 移除全局池化，获得原始特征图
            )
            self.model.eval()
            
            # 获取数据配置
            config = resolve_data_config({}, model=self.model)
            self.transform = create_transform(**config)
            
            # 获取特征维度
            self._determine_feature_dim()
            
            logger.info(f"✅ TIMM特征提取器 {self.model_name} 加载成功 (特征维度: {self.feature_dim})")
            
        except ImportError as e:
            logger.error(f"❌ 无法导入timm: {e}")
            logger.info("请确保已正确安装timm包")
            raise
        except Exception as e:
            logger.error(f"❌ TIMM特征提取器加载失败: {e}")
            logger.error(f"错误详情: {traceback.format_exc()}")
            raise
    
    def _determine_feature_dim(self):
        """确定特征维度"""
        try:
            # 创建一个测试输入来确定特征维度
            test_input = torch.randn(1, 3, 224, 224)
            with torch.no_grad():
                features = self.model(test_input)
                if len(features.shape) == 4:  # (batch, channels, height, width)
                    # 对于特征图，计算全局平均池化后的维度
                    self.feature_dim = features.shape[1]
                elif len(features.shape) == 2:  # (batch, features)
                    self.feature_dim = features.shape[1]
                else:
                    # 展平所有维度
                    self.feature_dim = features.view(features.shape[0], -1).shape[1]
                    
        except Exception as e:
            logger.warning(f"无法确定特征维度: {e}, 使用默认值512")
            self.feature_dim = 512
    
    def extract_features(self, image_path: str, normalize: bool = True) -> Dict:
        """
        提取图像特征
        
        Args:
            image_path: 图像路径
            normalize: 是否对特征进行L2归一化
            
        Returns:
            包含特征向量的字典
        """
        try:
            if self.model is None:
                raise RuntimeError("TIMM特征提取器未正确加载")
            
            # 加载和预处理图像
            image = Image.open(image_path).convert('RGB')
            input_tensor = self.transform(image).unsqueeze(0)
            
            # 执行特征提取
            with torch.no_grad():
                features = self.model(input_tensor)
                
                # 处理不同形状的特征
                if len(features.shape) == 4:  # (batch, channels, height, width)
                    # 全局平均池化
                    features = F.adaptive_avg_pool2d(features, (1, 1))
                    features = features.flatten(1)
                elif len(features.shape) > 2:
                    # 展平除了batch维度外的所有维度
                    features = features.view(features.shape[0], -1)
                
                # 转换为numpy数组
                feature_vector = features.squeeze().cpu().numpy()
                
                # L2归一化
                if normalize and np.linalg.norm(feature_vector) > 0:
                    feature_vector = feature_vector / np.linalg.norm(feature_vector)
                
                result = {
                    'features': feature_vector.tolist(),
                    'feature_dim': len(feature_vector),
                    'normalized': normalize,
                    'model_used': self.model_name,
                    'success': True
                }
                
                logger.info(f"✅ 特征提取完成，维度: {len(feature_vector)}")
                return result
                
        except Exception as e:
            logger.error(f"❌ 特征提取失败: {e}")
            logger.error(f"错误详情: {traceback.format_exc()}")
            
            return {
                'features': [0.0] * (self.feature_dim or 512),  # 返回零向量
                'feature_dim': self.feature_dim or 512,
                'normalized': normalize,
                'model_used': self.model_name,
                'error': str(e),
                'success': False
            }
    
    def extract_features_batch(self, image_paths: List[str], normalize: bool = True) -> List[Dict]:
        """
        批量特征提取
        
        Args:
            image_paths: 图像路径列表
            normalize: 是否对特征进行L2归一化
            
        Returns:
            特征结果列表
        """
        results = []
        
        for image_path in image_paths:
            result = self.extract_features(image_path, normalize)
            result['image_path'] = image_path
            results.append(result)
        
        return results
    
    def compute_similarity(self, features1: List[float], features2: List[float], 
                          method: str = 'cosine') -> float:
        """
        计算两个特征向量的相似度
        
        Args:
            features1: 特征向量1
            features2: 特征向量2 
            method: 相似度计算方法 ('cosine', 'euclidean', 'dot')
            
        Returns:
            相似度分数
        """
        try:
            f1 = np.array(features1)
            f2 = np.array(features2)
            
            if method == 'cosine':
                # 余弦相似度
                norm1 = np.linalg.norm(f1)
                norm2 = np.linalg.norm(f2)
                if norm1 == 0 or norm2 == 0:
                    return 0.0
                return float(np.dot(f1, f2) / (norm1 * norm2))
            
            elif method == 'euclidean':
                # 欧几里得距离转相似度 (0-1, 1表示最相似)
                distance = np.linalg.norm(f1 - f2)
                return float(1.0 / (1.0 + distance))
            
            elif method == 'dot':
                # 点积
                return float(np.dot(f1, f2))
            
            else:
                raise ValueError(f"不支持的相似度计算方法: {method}")
                
        except Exception as e:
            logger.error(f"相似度计算失败: {e}")
            return 0.0
    
    def find_similar_images(self, query_features: List[float], 
                           feature_database: List[Dict], 
                           top_k: int = 5, 
                           method: str = 'cosine') -> List[Dict]:
        """
        在特征数据库中查找相似图像
        
        Args:
            query_features: 查询特征向量
            feature_database: 特征数据库，每个元素包含features和metadata
            top_k: 返回前k个最相似的结果
            method: 相似度计算方法
            
        Returns:
            按相似度排序的结果列表
        """
        similarities = []
        
        for item in feature_database:
            if 'features' in item:
                similarity = self.compute_similarity(
                    query_features, item['features'], method
                )
                similarities.append({
                    'similarity': similarity,
                    'metadata': item.get('metadata', {}),
                    'features': item['features']
                })
        
        # 按相似度排序并返回top-k
        similarities.sort(key=lambda x: x['similarity'], reverse=True)
        return similarities[:top_k]
    
    def get_model_info(self) -> Dict:
        """获取模型信息"""
        return {
            'model_name': self.model_name,
            'pretrained': self.pretrained,
            'feature_layer': self.feature_layer,
            'feature_dim': self.feature_dim,
            'loaded': self.model is not None
        }


# 全局特征提取器实例
_extractor_instance = None

def get_feature_extractor(model_name: str = 'resnet50', pretrained: bool = True) -> FeatureExtractor:
    """获取特征提取器实例（单例模式）"""
    global _extractor_instance
    
    if _extractor_instance is None or _extractor_instance.model_name != model_name:
        _extractor_instance = FeatureExtractor(model_name, pretrained)
    
    return _extractor_instance


# 便捷函数
def extract_features(image_path: str, normalize: bool = True, model_name: str = 'resnet50') -> Dict:
    """
    便捷的特征提取函数
    
    Args:
        image_path: 图像路径
        normalize: 是否归一化
        model_name: 模型名称
        
    Returns:
        特征提取结果字典
    """
    extractor = get_feature_extractor(model_name)
    return extractor.extract_features(image_path, normalize)


def compute_image_similarity(image_path1: str, image_path2: str, 
                           method: str = 'cosine', model_name: str = 'resnet50') -> float:
    """
    计算两张图像的相似度
    
    Args:
        image_path1: 图像1路径
        image_path2: 图像2路径 
        method: 相似度计算方法
        model_name: 模型名称
        
    Returns:
        相似度分数
    """
    extractor = get_feature_extractor(model_name)
    
    # 提取特征
    features1 = extractor.extract_features(image_path1)
    features2 = extractor.extract_features(image_path2)
    
    if features1['success'] and features2['success']:
        return extractor.compute_similarity(
            features1['features'], features2['features'], method
        )
    else:
        return 0.0


# CLIP增强功能
def extract_features_enhanced(image_path: str, method: str = 'timm', model_name: str = 'resnet50', 
                            normalize: bool = True) -> Dict:
    """
    增强版特征提取，支持TIMM和CLIP方法
    
    Args:
        image_path: 图像路径
        method: 特征提取方法 ('timm', 'clip')
        model_name: 模型名称
        normalize: 是否归一化
        
    Returns:
        特征提取结果字典
    """
    if method.lower() == 'clip':
        try:
            from .clip_extractor import extract_image_features
            return extract_image_features(image_path, model_name, normalize)
        except ImportError:
            logger.warning("CLIP模块未可用，回退到TIMM方法")
            method = 'timm'
            # 如果从CLIP模型名切换到TIMM，需要使用合适的TIMM模型名
            if model_name in ['ViT-B/32', 'ViT-B/16', 'ViT-L/14', 'RN50', 'RN101']:
                model_name = 'resnet50'  # 回退到默认TIMM模型
    
    if method.lower() == 'timm':
        return extract_features(image_path, normalize, model_name)
    
    else:
        raise ValueError(f"不支持的特征提取方法: {method}")


def compute_similarity_enhanced(features1: List[float], features2: List[float], 
                              method: str = 'cosine') -> float:
    """
    增强版相似度计算
    
    Args:
        features1: 特征向量1
        features2: 特征向量2 
        method: 相似度计算方法
        
    Returns:
        相似度分数
    """
    try:
        f1 = np.array(features1)
        f2 = np.array(features2)
        
        if method == 'cosine':
            # 余弦相似度
            norm1 = np.linalg.norm(f1)
            norm2 = np.linalg.norm(f2)
            if norm1 == 0 or norm2 == 0:
                return 0.0
            return float(np.dot(f1, f2) / (norm1 * norm2))
        
        elif method == 'euclidean':
            # 欧几里得距离转相似度 (0-1, 1表示最相似)
            distance = np.linalg.norm(f1 - f2)
            return float(1.0 / (1.0 + distance))
        
        elif method == 'dot':
            # 点积
            return float(np.dot(f1, f2))
        
        elif method == 'manhattan':
            # 曼哈顿距离转相似度
            distance = np.sum(np.abs(f1 - f2))
            return float(1.0 / (1.0 + distance))
        
        elif method == 'pearson':
            # 皮尔逊相关系数
            return float(np.corrcoef(f1, f2)[0, 1]) if len(f1) > 1 else 0.0
        
        else:
            raise ValueError(f"不支持的相似度计算方法: {method}")
            
    except Exception as e:
        logger.error(f"相似度计算失败: {e}")
        return 0.0


def extract_and_compare(image_path1: str, image_path2: str, 
                       method: str = 'timm', model_name: str = 'resnet50') -> Dict:
    """
    提取两张图像的特征并计算相似度
    
    Args:
        image_path1: 图像1路径
        image_path2: 图像2路径
        method: 特征提取方法
        model_name: 模型名称
        
    Returns:
        比较结果字典
    """
    try:
        # 提取特征
        result1 = extract_features_enhanced(image_path1, method, model_name)
        result2 = extract_features_enhanced(image_path2, method, model_name)
        
        if not result1.get('success', False):
            return {
                'success': False,
                'error': f"图像1特征提取失败: {result1.get('error', '未知错误')}"
            }
        
        if not result2.get('success', False):
            return {
                'success': False,
                'error': f"图像2特征提取失败: {result2.get('error', '未知错误')}"
            }
        
        # 计算多种相似度
        similarities = {}
        similarity_methods = ['cosine', 'euclidean', 'dot']
        
        for sim_method in similarity_methods:
            similarities[sim_method] = compute_similarity_enhanced(
                result1['features'], result2['features'], sim_method
            )
        
        return {
            'success': True,
            'image1_path': image_path1,
            'image2_path': image_path2,
            'feature_method': method,
            'model_name': model_name,
            'feature_dim': result1.get('feature_dim', 0),
            'similarities': similarities,
            'best_similarity': max(similarities.values()) if similarities else 0.0,
            'features1': result1['features'],
            'features2': result2['features']
        }
        
    except Exception as e:
        logger.error(f"图像比较失败: {e}")
        return {
            'success': False,
            'error': str(e)
        }


if __name__ == "__main__":
    # 测试代码
    print("🧪 测试TIMM特征提取器...")
    extractor = FeatureExtractor()
    print(f"模型信息: {extractor.get_model_info()}")
    
    # 测试特征提取
    test_image = os.path.join(os.path.dirname(__file__), '../../third_party/ultralytics/assets/bus.jpg')
    if os.path.exists(test_image):
        result = extractor.extract_features(test_image)
        print(f"✅ TIMM特征提取: 维度={result['feature_dim']}, 成功={result['success']}")
        print(f"特征向量前5维: {result['features'][:5]}")
        
        # 测试增强版特征提取
        print("\n🧪 测试增强版特征提取...")
        
        # 测试TIMM方法
        enhanced_result = extract_features_enhanced(test_image, 'timm', 'resnet50')
        print(f"✅ 增强版TIMM: 成功={enhanced_result['success']}, 维度={enhanced_result.get('feature_dim', 0)}")
        
        # 测试CLIP方法
        try:
            clip_result = extract_features_enhanced(test_image, 'clip', 'ViT-B/32')
            print(f"✅ 增强版CLIP: 成功={clip_result['success']}, 维度={clip_result.get('feature_dim', 0)}")
        except:
            print("⚠️ CLIP特征提取测试跳过（依赖未安装）")
        
        # 测试图像比较
        test_image2 = os.path.join(os.path.dirname(__file__), '../../third_party/ultralytics/assets/zidane.jpg')
        if os.path.exists(test_image2):
            print(f"\n🧪 测试图像比较...")
            compare_result = extract_and_compare(test_image, test_image2, 'timm', 'resnet50')
            if compare_result['success']:
                sims = compare_result['similarities']
                print(f"✅ 图像相似度: cosine={sims['cosine']:.3f}, euclidean={sims['euclidean']:.3f}")
        
    else:
        print("❌ 测试图片不存在")