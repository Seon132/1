"""
本地图片相似度搜索服务
使用图片特征进行相似度匹配
"""
import numpy as np
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime
import logging
from PIL import Image
import imagehash
import json

logger = logging.getLogger(__name__)

class LocalImageSearchService:
    """本地图片搜索服务"""
    
    def __init__(self, feature_db_path: str = "image_features.json"):
        self.feature_db_path = feature_db_path
        self.features_db = self._load_features()
    
    def _load_features(self) -> Dict[str, Any]:
        """加载特征数据库"""
        db_path = Path(self.feature_db_path)
        if db_path.exists():
            with open(db_path, 'r') as f:
                return json.load(f)
        return {}
    
    def _save_features(self):
        """保存特征数据库"""
        with open(self.feature_db_path, 'w') as f:
            json.dump(self.features_db, f, indent=2)
    
    def extract_features(self, image_path: str) -> Dict[str, Any]:
        """提取图片特征"""
        try:
            img = Image.open(image_path)
            
            # 计算多种哈希值
            features = {
                "path": str(image_path),
                "size": img.size,
                "mode": img.mode,
                "average_hash": str(imagehash.average_hash(img)),
                "phash": str(imagehash.phash(img)),
                "dhash": str(imagehash.dhash(img)),
                "whash": str(imagehash.whash(img)),
                "colorhash": str(imagehash.colorhash(img)),
                "extracted_at": datetime.now().isoformat()
            }
            
            return features
            
        except Exception as e:
            logger.error(f"特征提取失败: {e}")
            return None
    
    def add_image(self, image_path: str, image_id: str = None) -> bool:
        """添加图片到索引"""
        try:
            features = self.extract_features(image_path)
            if features:
                if not image_id:
                    image_id = Path(image_path).stem
                    
                self.features_db[image_id] = features
                self._save_features()
                logger.info(f"图片已添加到索引: {image_id}")
                return True
                
        except Exception as e:
            logger.error(f"添加图片失败: {e}")
        
        return False
    
    def search_similar(self, query_image_path: str, max_results: int = 10) -> List[Dict[str, Any]]:
        """搜索相似图片"""
        try:
            # 提取查询图片特征
            query_features = self.extract_features(query_image_path)
            if not query_features:
                return []
            
            # 计算相似度
            results = []
            
            for image_id, features in self.features_db.items():
                # 计算哈希差异
                similarity_scores = {
                    "average_hash": 1 - (imagehash.hex_to_hash(query_features["average_hash"]) - 
                                       imagehash.hex_to_hash(features["average_hash"])) / 64.0,
                    "phash": 1 - (imagehash.hex_to_hash(query_features["phash"]) - 
                                imagehash.hex_to_hash(features["phash"])) / 64.0,
                    "dhash": 1 - (imagehash.hex_to_hash(query_features["dhash"]) - 
                                imagehash.hex_to_hash(features["dhash"])) / 64.0,
                }
                
                # 综合相似度
                avg_similarity = sum(similarity_scores.values()) / len(similarity_scores)
                
                if avg_similarity > 0.5:  # 相似度阈值
                    results.append({
                        "image_id": image_id,
                        "path": features["path"],
                        "similarity": avg_similarity,
                        "scores": similarity_scores,
                        "size": features["size"]
                    })
            
            # 按相似度排序
            results.sort(key=lambda x: x["similarity"], reverse=True)
            
            return results[:max_results]
            
        except Exception as e:
            logger.error(f"搜索失败: {e}")
            return []
    
    def build_index(self, image_dir: str) -> int:
        """构建图片索引"""
        try:
            image_dir = Path(image_dir)
            if not image_dir.exists():
                logger.error(f"目录不存在: {image_dir}")
                return 0
            
            count = 0
            for img_path in image_dir.rglob("*"):
                if img_path.suffix.lower() in ['.jpg', '.jpeg', '.png', '.gif', '.bmp']:
                    if self.add_image(str(img_path)):
                        count += 1
            
            logger.info(f"索引构建完成，共添加 {count} 张图片")
            return count
            
        except Exception as e:
            logger.error(f"构建索引失败: {e}")
            return 0


# 使用示例
if __name__ == "__main__":
    # 初始化服务
    service = LocalImageSearchService()
    
    # 构建索引（扫描uploads目录）
    indexed = service.build_index("uploads")
    print(f"已索引 {indexed} 张图片")
    
    # 搜索相似图片
    test_image = "uploads/5/234c4088-535c-43d6-bc59-faac5692096f.jpg"
    if Path(test_image).exists():
        results = service.search_similar(test_image, max_results=5)
        
        print(f"\n搜索结果 ({len(results)} 个):")
        for i, result in enumerate(results, 1):
            print(f"\n{i}. 图片ID: {result['image_id']}")
            print(f"   路径: {result['path']}")
            print(f"   相似度: {result['similarity']:.2%}")
            print(f"   尺寸: {result['size']}")
