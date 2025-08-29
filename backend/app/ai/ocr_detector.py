"""
OCR文字识别模块
使用PaddleOCR进行多语言文字识别
"""

import os
import sys
import logging
import traceback
from typing import Dict, List, Optional, Union, Tuple
from PIL import Image
import numpy as np

logger = logging.getLogger(__name__)

class OCRDetector:
    """PaddleOCR文字识别器"""
    
    def __init__(self, 
                 lang: str = 'ch', 
                 use_angle_cls: bool = True):
        """
        初始化OCR识别器
        
        Args:
            lang: 语言类型 ('ch', 'en', 'fr', 'german', 'korean', 'japan'等)
            use_angle_cls: 是否使用方向分类器（映射到use_textline_orientation）
        """
        self.lang = lang
        self.use_angle_cls = use_angle_cls
        self.ocr = None
        self._load_ocr()
    
    def _load_ocr(self):
        """加载PaddleOCR模型"""
        try:
            from paddleocr import PaddleOCR
            
            # 使用新版PaddleOCR API
            init_params = {
                'lang': self.lang
            }
            
            # 如果需要使用方向分类，映射到新参数
            if self.use_angle_cls:
                init_params['use_textline_orientation'] = True
            
            self.ocr = PaddleOCR(**init_params)
            
            logger.info(f"✅ PaddleOCR加载成功 (语言: {self.lang})")
            
        except ImportError as e:
            logger.error(f"❌ 无法导入PaddleOCR: {e}")
            logger.info("请确保已正确安装PaddleOCR: pip install paddlepaddle paddleocr")
            raise
        except Exception as e:
            logger.error(f"❌ PaddleOCR初始化失败: {e}")
            logger.error(f"错误详情: {traceback.format_exc()}")
            raise
    
    def recognize_text(self, image_path: str, cls: bool = True) -> Dict:
        """
        识别图像中的文字
        
        Args:
            image_path: 图像路径
            cls: 是否进行文字方向分类
            
        Returns:
            包含文字识别结果的字典
        """
        try:
            if self.ocr is None:
                raise RuntimeError("PaddleOCR未正确加载")
            
            # 检查图片是否存在
            if not os.path.exists(image_path):
                raise FileNotFoundError(f"图像文件不存在: {image_path}")
            
            # 执行OCR识别 (新版本移除了cls参数)
            result = self.ocr.predict(image_path)
            
            if not result or not result[0]:
                # 没有检测到文字
                return {
                    'text_detected': False,
                    'text': '',
                    'confidence': 0.0,
                    'regions': [],
                    'total_regions': 0,
                    'success': True,
                    'message': '图像中未检测到文字'
                }
            
            # 处理识别结果
            regions = []
            all_text = []
            total_confidence = 0.0
            
            for line in result[0]:
                if line:
                    # 解析每行结果: [坐标, (文字, 置信度)]
                    bbox = line[0]  # 四个点的坐标
                    text_info = line[1]  # (文字, 置信度)
                    
                    if text_info and len(text_info) >= 2:
                        text = text_info[0]
                        confidence = float(text_info[1])
                        
                        # 计算边界框 [x_min, y_min, x_max, y_max]
                        x_coords = [point[0] for point in bbox]
                        y_coords = [point[1] for point in bbox]
                        x_min, x_max = min(x_coords), max(x_coords)
                        y_min, y_max = min(y_coords), max(y_coords)
                        
                        region_info = {
                            'text': text,
                            'confidence': round(confidence, 4),
                            'bbox': [int(x_min), int(y_min), int(x_max), int(y_max)],
                            'polygon': [[int(point[0]), int(point[1])] for point in bbox],
                            'area': (x_max - x_min) * (y_max - y_min)
                        }
                        
                        regions.append(region_info)
                        all_text.append(text)
                        total_confidence += confidence
            
            # 计算整体置信度
            overall_confidence = total_confidence / len(regions) if regions else 0.0
            
            # 合并所有文字
            combined_text = ' '.join(all_text) if all_text else ''
            
            recognition_result = {
                'text_detected': len(regions) > 0,
                'text': combined_text,
                'confidence': round(overall_confidence, 4),
                'regions': regions,
                'total_regions': len(regions),
                'success': True,
                'lang': self.lang
            }
            
            logger.info(f"✅ OCR识别完成，检测到 {len(regions)} 个文字区域，置信度: {overall_confidence:.3f}")
            return recognition_result
            
        except Exception as e:
            logger.error(f"❌ OCR识别失败: {e}")
            logger.error(f"错误详情: {traceback.format_exc()}")
            
            return {
                'text_detected': False,
                'text': '',
                'confidence': 0.0,
                'regions': [],
                'total_regions': 0,
                'error': str(e),
                'success': False
            }
    
    def recognize_batch(self, image_paths: List[str], cls: bool = True) -> List[Dict]:
        """
        批量文字识别
        
        Args:
            image_paths: 图像路径列表
            cls: 是否进行文字方向分类
            
        Returns:
            识别结果列表
        """
        results = []
        
        for image_path in image_paths:
            result = self.recognize_text(image_path, cls)
            result['image_path'] = image_path
            results.append(result)
        
        return results
    
    def extract_structured_info(self, result: Dict) -> Dict:
        """
        从OCR结果中提取结构化信息
        
        Args:
            result: OCR识别结果
            
        Returns:
            结构化信息字典
        """
        if not result.get('success') or not result.get('text_detected'):
            return {
                'has_numbers': False,
                'has_chinese': False,
                'has_english': False,
                'has_punctuation': False,
                'line_count': 0,
                'word_count': 0,
                'avg_confidence': 0.0
            }
        
        text = result.get('text', '')
        regions = result.get('regions', [])
        
        # 文本分析
        has_numbers = any(char.isdigit() for char in text)
        has_chinese = any('\u4e00' <= char <= '\u9fff' for char in text)
        has_english = any(char.isalpha() and ord(char) < 128 for char in text)
        has_punctuation = any(not char.isalnum() and not char.isspace() for char in text)
        
        # 统计信息
        line_count = len(regions)
        word_count = len(text.split()) if text else 0
        avg_confidence = sum(region.get('confidence', 0) for region in regions) / line_count if line_count > 0 else 0.0
        
        return {
            'has_numbers': has_numbers,
            'has_chinese': has_chinese,
            'has_english': has_english,
            'has_punctuation': has_punctuation,
            'line_count': line_count,
            'word_count': word_count,
            'avg_confidence': round(avg_confidence, 4),
            'text_length': len(text),
            'dominant_language': self._detect_dominant_language(text)
        }
    
    def _detect_dominant_language(self, text: str) -> str:
        """检测文本的主要语言"""
        if not text:
            return 'unknown'
        
        chinese_count = sum(1 for char in text if '\u4e00' <= char <= '\u9fff')
        english_count = sum(1 for char in text if char.isalpha() and ord(char) < 128)
        digit_count = sum(1 for char in text if char.isdigit())
        
        total_chars = len([char for char in text if not char.isspace()])
        
        if total_chars == 0:
            return 'unknown'
        
        chinese_ratio = chinese_count / total_chars
        english_ratio = english_count / total_chars
        digit_ratio = digit_count / total_chars
        
        if chinese_ratio > 0.3:
            return 'chinese'
        elif english_ratio > 0.5:
            return 'english'
        elif digit_ratio > 0.5:
            return 'numeric'
        else:
            return 'mixed'
    
    def search_text(self, image_path: str, target_text: str, fuzzy: bool = False) -> Dict:
        """
        在图像中搜索特定文字
        
        Args:
            image_path: 图像路径
            target_text: 目标文字
            fuzzy: 是否模糊匹配
            
        Returns:
            搜索结果字典
        """
        result = self.recognize_text(image_path)
        
        if not result.get('success') or not result.get('text_detected'):
            return {
                'found': False,
                'matches': [],
                'total_matches': 0,
                'ocr_result': result
            }
        
        matches = []
        regions = result.get('regions', [])
        
        for region in regions:
            region_text = region.get('text', '')
            
            if fuzzy:
                # 模糊匹配（包含关系）
                if target_text.lower() in region_text.lower():
                    matches.append({
                        'matched_text': region_text,
                        'region': region,
                        'match_type': 'fuzzy'
                    })
            else:
                # 精确匹配
                if target_text == region_text:
                    matches.append({
                        'matched_text': region_text,
                        'region': region,
                        'match_type': 'exact'
                    })
        
        return {
            'found': len(matches) > 0,
            'matches': matches,
            'total_matches': len(matches),
            'target_text': target_text,
            'ocr_result': result
        }
    
    def get_ocr_info(self) -> Dict:
        """获取OCR配置信息"""
        return {
            'use_angle_cls': self.use_angle_cls,
            'lang': self.lang,
            'loaded': self.ocr is not None
        }


# 全局OCR检测器实例
_ocr_instance = None

def get_ocr_detector(lang: str = 'ch') -> OCRDetector:
    """获取OCR检测器实例（单例模式）"""
    global _ocr_instance
    
    if _ocr_instance is None or _ocr_instance.lang != lang:
        _ocr_instance = OCRDetector(lang=lang)
    
    return _ocr_instance


# 便捷函数
def recognize_text(image_path: str, lang: str = 'ch', cls: bool = True) -> Dict:
    """
    便捷的文字识别函数
    
    Args:
        image_path: 图像路径
        lang: 语言类型
        cls: 是否进行方向分类
        
    Returns:
        文字识别结果字典
    """
    detector = get_ocr_detector(lang)
    return detector.recognize_text(image_path, cls)


def extract_text_simple(image_path: str, lang: str = 'ch') -> str:
    """
    简单提取图像中的文字
    
    Args:
        image_path: 图像路径
        lang: 语言类型
        
    Returns:
        提取的文字字符串
    """
    result = recognize_text(image_path, lang)
    return result.get('text', '') if result.get('success', False) else ''


if __name__ == "__main__":
    # 测试代码
    detector = OCRDetector()
    print(f"OCR配置信息: {detector.get_ocr_info()}")
    
    # 如果有测试图片，可以进行测试
    test_image = os.path.join(os.path.dirname(__file__), '../../third_party/ultralytics/assets/zidane.jpg')
    if os.path.exists(test_image):
        result = detector.recognize_text(test_image)
        print(f"OCR识别结果: {result}")
        
        # 提取结构化信息
        struct_info = detector.extract_structured_info(result)
        print(f"结构化信息: {struct_info}")
    else:
        print("测试图片不存在，无法进行OCR测试")