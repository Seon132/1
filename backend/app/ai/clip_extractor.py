"""
CLIP图文联合特征提取模块
使用OpenAI CLIP模型进行图像和文本的联合特征提取
"""

import os
import sys
import logging
import traceback
from typing import Dict, List, Optional, Union, Tuple, Any
import numpy as np
from PIL import Image
import torch

# 添加CLIP模块路径
clip_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'third_party', 'clip')
if clip_path not in sys.path:
    sys.path.insert(0, clip_path)

logger = logging.getLogger(__name__)

class CLIPExtractor:
    """CLIP特征提取器"""
    
    def __init__(self, 
                 model_name: str = "ViT-B/32",
                 device: Optional[str] = None):
        """
        初始化CLIP特征提取器
        
        Args:
            model_name: CLIP模型名称 (RN50, RN101, RN50x4, RN50x16, RN50x64, ViT-B/32, ViT-B/16, ViT-L/14, ViT-L/14@336px)
            device: 设备 (cuda/cpu)，默认自动选择
        """
        self.model_name = model_name
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.model = None
        self.preprocess = None
        self._load_model()
    
    def _load_model(self):
        """加载CLIP模型"""
        try:
            import clip
            
            # 加载模型
            self.model, self.preprocess = clip.load(self.model_name, device=self.device)
            self.model.eval()  # 设置为评估模式
            
            logger.info(f"✅ CLIP模型加载成功: {self.model_name} on {self.device}")
            
            # 获取模型信息
            if hasattr(self.model.visual, 'output_dim'):
                feature_dim = self.model.visual.output_dim
            elif hasattr(self.model, 'visual') and hasattr(self.model.visual, 'transformer'):
                feature_dim = self.model.visual.transformer.width
            else:
                feature_dim = 512  # 默认维度
            
            logger.info(f"✅ CLIP特征维度: {feature_dim}")
            
        except ImportError as e:
            logger.error(f"❌ 无法导入CLIP: {e}")
            logger.info("请确保已正确安装CLIP相关依赖")
            raise
        except Exception as e:
            logger.error(f"❌ CLIP模型加载失败: {e}")
            logger.error(f"错误详情: {traceback.format_exc()}")
            raise
    
    def extract_image_features(self, image_path: str, normalize: bool = True) -> Dict:
        """
        提取图像CLIP特征
        
        Args:
            image_path: 图像路径
            normalize: 是否归一化特征向量
            
        Returns:
            包含特征向量和元信息的字典
        """
        try:
            if self.model is None:
                raise RuntimeError("CLIP模型未正确加载")
            
            # 检查图片是否存在
            if not os.path.exists(image_path):
                raise FileNotFoundError(f"图像文件不存在: {image_path}")
            
            # 加载和预处理图像
            image = Image.open(image_path).convert('RGB')
            image_input = self.preprocess(image).unsqueeze(0).to(self.device)
            
            # 提取特征
            with torch.no_grad():
                image_features = self.model.encode_image(image_input)
                
                if normalize:
                    image_features = image_features / image_features.norm(dim=-1, keepdim=True)
            
            # 转换为numpy数组
            features = image_features.cpu().numpy().flatten()
            
            result = {
                'success': True,
                'features': features.tolist(),
                'feature_dim': len(features),
                'model_name': self.model_name,
                'device': str(self.device),
                'normalized': normalize,
                'image_path': image_path
            }
            
            logger.info(f"✅ CLIP图像特征提取成功: {self.model_name}, 维度: {len(features)}")
            return result
            
        except Exception as e:
            logger.error(f"❌ CLIP图像特征提取失败: {e}")
            logger.error(f"错误详情: {traceback.format_exc()}")
            
            return {
                'success': False,
                'features': [],
                'feature_dim': 0,
                'error': str(e),
                'image_path': image_path
            }
    
    def extract_text_features(self, texts: Union[str, List[str]], normalize: bool = True) -> Dict:
        """
        提取文本CLIP特征
        
        Args:
            texts: 文本或文本列表
            normalize: 是否归一化特征向量
            
        Returns:
            包含特征向量和元信息的字典
        """
        try:
            import clip
            
            if self.model is None:
                raise RuntimeError("CLIP模型未正确加载")
            
            # 处理输入文本
            if isinstance(texts, str):
                texts = [texts]
            
            # 文本分词
            text_tokens = clip.tokenize(texts).to(self.device)
            
            # 提取特征
            with torch.no_grad():
                text_features = self.model.encode_text(text_tokens)
                
                if normalize:
                    text_features = text_features / text_features.norm(dim=-1, keepdim=True)
            
            # 转换为numpy数组
            features = text_features.cpu().numpy()
            
            result = {
                'success': True,
                'features': features.tolist(),
                'feature_dim': features.shape[1],
                'num_texts': len(texts),
                'model_name': self.model_name,
                'device': str(self.device),
                'normalized': normalize,
                'texts': texts
            }
            
            logger.info(f"✅ CLIP文本特征提取成功: {len(texts)} 个文本, 维度: {features.shape[1]}")
            return result
            
        except Exception as e:
            logger.error(f"❌ CLIP文本特征提取失败: {e}")
            logger.error(f"错误详情: {traceback.format_exc()}")
            
            return {
                'success': False,
                'features': [],
                'feature_dim': 0,
                'error': str(e),
                'texts': texts if isinstance(texts, list) else [texts]
            }
    
    def compute_similarity(self, image_features: np.ndarray, text_features: np.ndarray) -> float:
        """
        计算图像和文本特征的相似度
        
        Args:
            image_features: 图像特征向量
            text_features: 文本特征向量
            
        Returns:
            相似度分数 (0-1)
        """
        try:
            # 确保特征向量是numpy数组
            if isinstance(image_features, list):
                image_features = np.array(image_features)
            if isinstance(text_features, list):
                text_features = np.array(text_features)
            
            # 计算余弦相似度
            similarity = np.dot(image_features, text_features) / (
                np.linalg.norm(image_features) * np.linalg.norm(text_features)
            )
            
            # 将相似度从[-1,1]映射到[0,1]
            similarity = (similarity + 1) / 2
            
            return float(similarity)
            
        except Exception as e:
            logger.error(f"❌ 相似度计算失败: {e}")
            return 0.0
    
    def zero_shot_classify(self, image_path: str, text_labels: List[str], temperature: float = 100.0) -> Dict:
        """
        零样本图像分类
        
        Args:
            image_path: 图像路径
            text_labels: 文本标签列表
            temperature: 温度参数
            
        Returns:
            分类结果字典
        """
        try:
            import clip
            
            if self.model is None:
                raise RuntimeError("CLIP模型未正确加载")
            
            # 加载图像
            image = Image.open(image_path).convert('RGB')
            image_input = self.preprocess(image).unsqueeze(0).to(self.device)
            
            # 处理文本标签 - 使用模板提升效果
            text_prompts = [f"a photo of a {label}" for label in text_labels]
            text_tokens = clip.tokenize(text_prompts).to(self.device)
            
            # 计算特征
            with torch.no_grad():
                image_features = self.model.encode_image(image_input)
                text_features = self.model.encode_text(text_tokens)
                
                # 归一化
                image_features = image_features / image_features.norm(dim=-1, keepdim=True)
                text_features = text_features / text_features.norm(dim=-1, keepdim=True)
                
                # 计算相似度分数
                logits_per_image = temperature * image_features @ text_features.T
                probs = logits_per_image.softmax(dim=-1).cpu().numpy()[0]
            
            # 排序结果
            sorted_indices = np.argsort(probs)[::-1]
            
            results = []
            for i, idx in enumerate(sorted_indices):
                results.append({
                    'label': text_labels[idx],
                    'probability': float(probs[idx]),
                    'rank': i + 1,
                    'confidence': float(probs[idx] * 100)
                })
            
            classification_result = {
                'success': True,
                'image_path': image_path,
                'predictions': results,
                'top_prediction': results[0] if results else None,
                'num_labels': len(text_labels),
                'model_name': self.model_name
            }
            
            logger.info(f"✅ CLIP零样本分类完成，top-1: {results[0]['label']}({results[0]['confidence']:.1f}%)")
            return classification_result
            
        except Exception as e:
            logger.error(f"❌ CLIP零样本分类失败: {e}")
            logger.error(f"错误详情: {traceback.format_exc()}")
            
            return {
                'success': False,
                'predictions': [],
                'error': str(e),
                'image_path': image_path
            }
    
    def batch_extract_features(self, image_paths: List[str], normalize: bool = True) -> List[Dict]:
        """
        批量提取图像特征
        
        Args:
            image_paths: 图像路径列表
            normalize: 是否归一化特征向量
            
        Returns:
            特征提取结果列表
        """
        results = []
        
        for image_path in image_paths:
            result = self.extract_image_features(image_path, normalize)
            results.append(result)
        
        success_count = sum(1 for r in results if r.get('success', False))
        logger.info(f"✅ CLIP批量特征提取完成: {success_count}/{len(image_paths)} 成功")
        
        return results
    
    def find_similar_images(self, query_features: np.ndarray, 
                          candidate_features: List[np.ndarray],
                          top_k: int = 10) -> List[Tuple[int, float]]:
        """
        找到最相似的图像
        
        Args:
            query_features: 查询图像特征
            candidate_features: 候选图像特征列表
            top_k: 返回前K个最相似的
            
        Returns:
            (索引, 相似度分数) 的列表，按相似度降序排列
        """
        try:
            similarities = []
            
            for i, candidate in enumerate(candidate_features):
                similarity = self.compute_similarity(query_features, candidate)
                similarities.append((i, similarity))
            
            # 按相似度降序排序
            similarities.sort(key=lambda x: x[1], reverse=True)
            
            return similarities[:top_k]
            
        except Exception as e:
            logger.error(f"❌ 相似图像搜索失败: {e}")
            return []
    
    def get_model_info(self) -> Dict:
        """获取模型信息"""
        return {
            'model_name': self.model_name,
            'device': str(self.device),
            'loaded': self.model is not None,
            'available_models': self.get_available_models() if self.model is not None else []
        }
    
    def get_available_models(self) -> List[str]:
        """获取可用的CLIP模型列表"""
        try:
            import clip
            return clip.available_models()
        except:
            return ["RN50", "RN101", "RN50x4", "RN50x16", "RN50x64", "ViT-B/32", "ViT-B/16", "ViT-L/14", "ViT-L/14@336px"]


# 全局CLIP实例
_clip_instance = None

def get_clip_extractor(model_name: str = "ViT-B/32", device: Optional[str] = None) -> CLIPExtractor:
    """获取CLIP特征提取器实例（单例模式）"""
    global _clip_instance
    
    if (_clip_instance is None or 
        _clip_instance.model_name != model_name or 
        _clip_instance.device != (device or ("cuda" if torch.cuda.is_available() else "cpu"))):
        _clip_instance = CLIPExtractor(model_name=model_name, device=device)
    
    return _clip_instance


# 便捷函数
def extract_image_features(image_path: str, model_name: str = "ViT-B/32", normalize: bool = True) -> Dict:
    """
    便捷的图像特征提取函数
    
    Args:
        image_path: 图像路径
        model_name: CLIP模型名称
        normalize: 是否归一化
        
    Returns:
        特征提取结果字典
    """
    extractor = get_clip_extractor(model_name)
    return extractor.extract_image_features(image_path, normalize)


def extract_text_features(texts: Union[str, List[str]], 
                         model_name: str = "ViT-B/32", 
                         normalize: bool = True) -> Dict:
    """
    便捷的文本特征提取函数
    
    Args:
        texts: 文本或文本列表
        model_name: CLIP模型名称
        normalize: 是否归一化
        
    Returns:
        特征提取结果字典
    """
    extractor = get_clip_extractor(model_name)
    return extractor.extract_text_features(texts, normalize)


def compute_image_text_similarity(image_path: str, text: str, model_name: str = "ViT-B/32") -> float:
    """
    计算图像和文本的相似度
    
    Args:
        image_path: 图像路径
        text: 文本
        model_name: CLIP模型名称
        
    Returns:
        相似度分数 (0-1)
    """
    extractor = get_clip_extractor(model_name)
    
    # 提取图像特征
    image_result = extractor.extract_image_features(image_path)
    if not image_result.get('success', False):
        return 0.0
    
    # 提取文本特征
    text_result = extractor.extract_text_features(text)
    if not text_result.get('success', False):
        return 0.0
    
    # 计算相似度
    image_features = np.array(image_result['features'])
    text_features = np.array(text_result['features'][0])  # 单个文本
    
    return extractor.compute_similarity(image_features, text_features)


if __name__ == "__main__":
    # 测试代码
    extractor = CLIPExtractor()
    print(f"CLIP模型信息: {extractor.get_model_info()}")
    
    # 如果有测试图片，可以进行测试
    test_image = os.path.join(os.path.dirname(__file__), '../../third_party/ultralytics/assets/zidane.jpg')
    if os.path.exists(test_image):
        # 测试图像特征提取
        result = extractor.extract_image_features(test_image)
        print(f"图像特征提取结果: 成功={result.get('success')}, 维度={result.get('feature_dim')}")
        
        # 测试文本特征提取
        text_result = extractor.extract_text_features(["a photo of a person", "a soccer player"])
        print(f"文本特征提取结果: 成功={text_result.get('success')}, 维度={text_result.get('feature_dim')}")
        
        # 测试零样本分类
        labels = ["person", "car", "dog", "cat", "soccer", "football", "sport"]
        classify_result = extractor.zero_shot_classify(test_image, labels)
        if classify_result.get('success', False):
            top_pred = classify_result['top_prediction']
            print(f"零样本分类结果: {top_pred['label']} ({top_pred['confidence']:.1f}%)")
    else:
        print("测试图片不存在，无法进行CLIP测试")