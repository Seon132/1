"""
情感检测模块
使用FER库进行面部表情识别和情感分析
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

class EmotionDetector:
    """FER情感检测器"""
    
    def __init__(self, mtcnn: bool = False):
        """
        初始化情感检测器
        
        Args:
            mtcnn: 是否使用MTCNN进行人脸检测（更精确但较慢）
        """
        self.mtcnn = mtcnn
        self.detector = None
        self.emotion_labels = [
            'angry', 'disgust', 'fear', 'happy', 
            'sad', 'surprise', 'neutral'
        ]
        self._load_detector()
    
    def _load_detector(self):
        """加载FER检测器"""
        try:
            # 尝试使用官方FER库
            try:
                from fer import FER
                self.detector = FER(mtcnn=self.mtcnn)
                logger.info(f"✅ FER官方库加载成功 (MTCNN: {self.mtcnn})")
                return
            except ImportError:
                logger.info("FER官方库不可用，使用内置实现")
            
            # 回退到内置实现
            from fer.fer import FER as LocalFER
            self.detector = LocalFER(mtcnn=self.mtcnn)
            logger.info(f"✅ FER内置实现加载成功 (MTCNN: {self.mtcnn})")
            
        except ImportError as e:
            logger.error(f"❌ 无法导入FER库: {e}")
            logger.info("请确保已正确安装fer包: pip install fer")
            raise
        except Exception as e:
            logger.error(f"❌ FER检测器加载失败: {e}")
            logger.error(f"错误详情: {traceback.format_exc()}")
            raise
    
    def detect_emotions(self, image_path: str, top_emotion_only: bool = False) -> Dict:
        """
        检测图像中的情感
        
        Args:
            image_path: 图像路径
            top_emotion_only: 是否只返回最主要的情感
            
        Returns:
            包含情感检测结果的字典
        """
        try:
            if self.detector is None:
                raise RuntimeError("FER检测器未正确加载")
            
            # 使用PIL读取图像并转换为numpy数组
            image = Image.open(image_path).convert('RGB')
            img_array = np.array(image)
            
            # 执行情感检测
            result = self.detector.detect_emotions(img_array)
            
            if not result:
                # 没有检测到人脸
                return {
                    'faces_detected': 0,
                    'emotions': {},
                    'dominant_emotion': 'unknown',
                    'confidence': 0.0,
                    'faces': [],
                    'success': True,
                    'message': '图像中未检测到人脸'
                }
            
            # 处理检测结果
            faces_data = []
            all_emotions = {emotion: 0.0 for emotion in self.emotion_labels}
            
            for i, face_data in enumerate(result):
                emotions = face_data['emotions']
                box = face_data['box']
                
                # 找到最强烈的情感
                dominant_emotion = max(emotions, key=emotions.get)
                confidence = emotions[dominant_emotion]
                
                face_info = {
                    'face_id': i,
                    'box': [box[0], box[1], box[2], box[3]],  # [x, y, w, h]
                    'emotions': emotions,
                    'dominant_emotion': dominant_emotion,
                    'confidence': confidence
                }
                
                faces_data.append(face_info)
                
                # 累积所有情感分数（用于整体分析）
                for emotion, score in emotions.items():
                    all_emotions[emotion] += score
            
            # 计算整体主导情感
            if faces_data:
                # 取平均值
                num_faces = len(faces_data)
                for emotion in all_emotions:
                    all_emotions[emotion] /= num_faces
                
                overall_dominant = max(all_emotions, key=all_emotions.get)
                overall_confidence = all_emotions[overall_dominant]
            else:
                overall_dominant = 'unknown'
                overall_confidence = 0.0
            
            detection_result = {
                'faces_detected': len(faces_data),
                'emotions': all_emotions,
                'dominant_emotion': overall_dominant,
                'confidence': round(overall_confidence, 4),
                'faces': faces_data if not top_emotion_only else faces_data[:1],
                'success': True
            }
            
            logger.info(f"✅ 情感检测完成，检测到 {len(faces_data)} 张人脸，主要情感: {overall_dominant} ({overall_confidence:.3f})")
            return detection_result
            
        except Exception as e:
            logger.error(f"❌ 情感检测失败: {e}")
            logger.error(f"错误详情: {traceback.format_exc()}")
            
            return {
                'faces_detected': 0,
                'emotions': {emotion: 0.0 for emotion in self.emotion_labels},
                'dominant_emotion': 'unknown',
                'confidence': 0.0,
                'faces': [],
                'error': str(e),
                'success': False
            }
    
    def detect_emotions_batch(self, image_paths: List[str], top_emotion_only: bool = False) -> List[Dict]:
        """
        批量情感检测
        
        Args:
            image_paths: 图像路径列表
            top_emotion_only: 是否只返回最主要的情感
            
        Returns:
            情感检测结果列表
        """
        results = []
        
        for image_path in image_paths:
            result = self.detect_emotions(image_path, top_emotion_only)
            result['image_path'] = image_path
            results.append(result)
        
        return results
    
    def analyze_emotion_distribution(self, results: List[Dict]) -> Dict:
        """
        分析多个检测结果的情感分布
        
        Args:
            results: 检测结果列表
            
        Returns:
            情感分布统计
        """
        emotion_counts = {emotion: 0 for emotion in self.emotion_labels}
        total_faces = 0
        
        for result in results:
            if result.get('success', False):
                total_faces += result.get('faces_detected', 0)
                for face in result.get('faces', []):
                    dominant = face.get('dominant_emotion', 'unknown')
                    if dominant in emotion_counts:
                        emotion_counts[dominant] += 1
        
        # 计算百分比
        emotion_percentages = {}
        if total_faces > 0:
            for emotion, count in emotion_counts.items():
                emotion_percentages[emotion] = round(count / total_faces * 100, 2)
        else:
            emotion_percentages = {emotion: 0.0 for emotion in self.emotion_labels}
        
        return {
            'total_faces': total_faces,
            'emotion_counts': emotion_counts,
            'emotion_percentages': emotion_percentages,
            'most_common_emotion': max(emotion_counts, key=emotion_counts.get) if total_faces > 0 else 'unknown'
        }
    
    def get_detector_info(self) -> Dict:
        """获取检测器信息"""
        return {
            'mtcnn_enabled': self.mtcnn,
            'emotion_labels': self.emotion_labels,
            'num_emotions': len(self.emotion_labels),
            'loaded': self.detector is not None
        }


# 全局检测器实例
_detector_instance = None

def get_emotion_detector(mtcnn: bool = False) -> EmotionDetector:
    """获取情感检测器实例（单例模式）"""
    global _detector_instance
    
    if _detector_instance is None or _detector_instance.mtcnn != mtcnn:
        _detector_instance = EmotionDetector(mtcnn)
    
    return _detector_instance


# 便捷函数
def detect_emotions(image_path: str, mtcnn: bool = False, top_emotion_only: bool = False) -> Dict:
    """
    便捷的情感检测函数
    
    Args:
        image_path: 图像路径
        mtcnn: 是否使用MTCNN检测器
        top_emotion_only: 是否只返回最主要的情感
        
    Returns:
        情感检测结果字典
    """
    detector = get_emotion_detector(mtcnn)
    return detector.detect_emotions(image_path, top_emotion_only)


def analyze_facial_expression(image_path: str, mtcnn: bool = False) -> Dict:
    """
    分析面部表情（返回格式化结果）
    
    Args:
        image_path: 图像路径
        mtcnn: 是否使用MTCNN检测器
        
    Returns:
        格式化的面部表情分析结果
    """
    result = detect_emotions(image_path, mtcnn)
    
    if not result.get('success', False):
        return result
    
    # 转换为与原有格式兼容的结果
    emotions = result.get('emotions', {})
    dominant = result.get('dominant_emotion', 'unknown')
    
    return {
        'emotions': emotions,
        'dominant_emotion': dominant,
        'confidence': result.get('confidence', 0.0),
        'faces_detected': result.get('faces_detected', 0),
        'success': True
    }


if __name__ == "__main__":
    # 测试代码
    detector = EmotionDetector()
    print(f"检测器信息: {detector.get_detector_info()}")
    
    # 测试图像（使用之前的测试图片）
    test_image = os.path.join(os.path.dirname(__file__), '../../third_party/ultralytics/assets/zidane.jpg')
    if os.path.exists(test_image):
        result = detector.detect_emotions(test_image)
        print(f"情感检测结果: {result}")
    else:
        print("测试图片不存在，无法进行测试")