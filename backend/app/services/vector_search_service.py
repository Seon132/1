"""
向量数据库图像相似性搜索服务
基于Qdrant实现高性能向量搜索
"""

import os
import sys
import logging
import traceback
import uuid
from typing import Dict, List, Optional, Tuple, Any
import numpy as np
from datetime import datetime

logger = logging.getLogger(__name__)

class VectorSearchService:
    """Qdrant向量搜索服务"""
    
    def __init__(self, 
                 host: str = "localhost", 
                 port: int = 6333,
                 collection_name: str = "image_embeddings"):
        """
        初始化向量搜索服务
        
        Args:
            host: Qdrant服务器地址
            port: Qdrant端口
            collection_name: 集合名称
        """
        self.host = host
        self.port = port
        self.collection_name = collection_name
        self.client = None
        self.vector_dim = 512  # CLIP向量维度
        self._initialize_client()
    
    def _initialize_client(self):
        """初始化Qdrant客户端"""
        try:
            from qdrant_client import QdrantClient
            from qdrant_client.models import Distance, VectorParams, PointStruct
            
            # 连接Qdrant
            self.client = QdrantClient(host=self.host, port=self.port)
            
            # 检查集合是否存在，不存在则创建
            try:
                collection_info = self.client.get_collection(self.collection_name)
                logger.info(f"✅ 向量集合已存在: {self.collection_name}")
            except:
                # 创建集合
                self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(
                        size=self.vector_dim,
                        distance=Distance.COSINE  # 余弦相似度
                    )
                )
                logger.info(f"✅ 创建向量集合: {self.collection_name}")
            
            logger.info(f"✅ Qdrant向量搜索服务初始化成功: {self.host}:{self.port}")
            
        except ImportError as e:
            logger.error(f"❌ 无法导入qdrant-client: {e}")
            logger.info("请安装: pip install qdrant-client")
            raise
        except Exception as e:
            logger.error(f"❌ Qdrant连接失败: {e}")
            logger.error(f"请确保Qdrant服务运行在 {self.host}:{self.port}")
            logger.info("启动Qdrant: docker run -p 6333:6333 qdrant/qdrant")
            # 不抛出异常，允许服务降级运行
            self.client = None
    
    def add_image_embedding(self, 
                          image_id: str, 
                          embedding: np.ndarray, 
                          metadata: Optional[Dict] = None) -> bool:
        """
        添加图像特征向量到数据库
        
        Args:
            image_id: 图像ID
            embedding: CLIP特征向量
            metadata: 额外元数据
            
        Returns:
            是否成功添加
        """
        if not self.client:
            logger.warning("Qdrant客户端未初始化，跳过向量存储")
            return False
        
        try:
            from qdrant_client.models import PointStruct
            
            # 验证向量维度
            if embedding.shape[0] != self.vector_dim:
                logger.error(f"向量维度不匹配: {embedding.shape[0]} != {self.vector_dim}")
                return False
            
            # 构建点数据
            point_id = str(uuid.uuid4())
            payload = {
                "image_id": image_id,
                "created_at": datetime.utcnow().isoformat(),
                **(metadata or {})
            }
            
            point = PointStruct(
                id=point_id,
                vector=embedding.flatten().tolist(),
                payload=payload
            )
            
            # 存储到Qdrant
            operation_info = self.client.upsert(
                collection_name=self.collection_name,
                points=[point]
            )
            
            logger.info(f"✅ 成功添加向量: image_id={image_id}, point_id={point_id}")
            return True
            
        except Exception as e:
            logger.error(f"❌ 添加向量失败: {e}")
            logger.error(f"错误详情: {traceback.format_exc()}")
            return False
    
    def search_similar_images(self, 
                            query_embedding: np.ndarray, 
                            limit: int = 10,
                            score_threshold: float = 0.5) -> List[Dict]:
        """
        搜索相似图像
        
        Args:
            query_embedding: 查询向量
            limit: 返回结果数量
            score_threshold: 相似度阈值
            
        Returns:
            相似图像列表
        """
        if not self.client:
            logger.warning("Qdrant客户端未初始化，返回空结果")
            return []
        
        try:
            # 验证向量维度
            if query_embedding.shape[0] != self.vector_dim:
                logger.error(f"查询向量维度不匹配: {query_embedding.shape[0]} != {self.vector_dim}")
                return []
            
            # 执行向量搜索
            search_result = self.client.search(
                collection_name=self.collection_name,
                query_vector=query_embedding.flatten().tolist(),
                limit=limit,
                score_threshold=score_threshold
            )
            
            # 构建结果
            results = []
            for hit in search_result:
                result = {
                    "image_id": hit.payload.get("image_id"),
                    "score": hit.score,
                    "point_id": hit.id,
                    "metadata": {k: v for k, v in hit.payload.items() 
                               if k not in ["image_id", "created_at"]},
                    "created_at": hit.payload.get("created_at")
                }
                results.append(result)
            
            logger.info(f"✅ 相似搜索完成: 找到 {len(results)} 个结果")
            return results
            
        except Exception as e:
            logger.error(f"❌ 向量搜索失败: {e}")
            logger.error(f"错误详情: {traceback.format_exc()}")
            return []
    
    def delete_image_embedding(self, image_id: str) -> bool:
        """
        删除图像向量
        
        Args:
            image_id: 图像ID
            
        Returns:
            是否成功删除
        """
        if not self.client:
            return False
        
        try:
            from qdrant_client.models import Filter, FieldCondition, MatchValue
            
            # 根据image_id过滤删除
            delete_result = self.client.delete(
                collection_name=self.collection_name,
                points_selector=Filter(
                    must=[
                        FieldCondition(
                            key="image_id",
                            match=MatchValue(value=image_id)
                        )
                    ]
                )
            )
            
            logger.info(f"✅ 删除图像向量: {image_id}")
            return True
            
        except Exception as e:
            logger.error(f"❌ 删除向量失败: {e}")
            return False
    
    def get_collection_info(self) -> Optional[Dict]:
        """获取集合信息"""
        if not self.client:
            return None
        
        try:
            info = self.client.get_collection(self.collection_name)
            return {
                "name": self.collection_name,
                "vectors_count": info.vectors_count,
                "points_count": info.points_count,
                "status": info.status,
                "optimizer_status": info.optimizer_status,
                "disk_data_size": info.disk_data_size,
                "ram_data_size": info.ram_data_size,
            }
        except Exception as e:
            logger.error(f"❌ 获取集合信息失败: {e}")
            return None
    
    def batch_add_embeddings(self, 
                           embeddings_data: List[Tuple[str, np.ndarray, Optional[Dict]]],
                           batch_size: int = 100) -> Dict[str, int]:
        """
        批量添加向量
        
        Args:
            embeddings_data: [(image_id, embedding, metadata), ...]
            batch_size: 批次大小
            
        Returns:
            添加结果统计
        """
        if not self.client:
            return {"success": 0, "failed": 0, "total": len(embeddings_data)}
        
        success_count = 0
        failed_count = 0
        
        try:
            from qdrant_client.models import PointStruct
            
            # 分批处理
            for i in range(0, len(embeddings_data), batch_size):
                batch = embeddings_data[i:i + batch_size]
                points = []
                
                for image_id, embedding, metadata in batch:
                    try:
                        point_id = str(uuid.uuid4())
                        payload = {
                            "image_id": image_id,
                            "created_at": datetime.utcnow().isoformat(),
                            **(metadata or {})
                        }
                        
                        point = PointStruct(
                            id=point_id,
                            vector=embedding.flatten().tolist(),
                            payload=payload
                        )
                        points.append(point)
                        
                    except Exception as e:
                        logger.error(f"构建点数据失败: {image_id}, {e}")
                        failed_count += 1
                
                # 批量插入
                if points:
                    try:
                        self.client.upsert(
                            collection_name=self.collection_name,
                            points=points
                        )
                        success_count += len(points)
                        logger.info(f"批量插入成功: {len(points)} 个向量")
                    except Exception as e:
                        logger.error(f"批量插入失败: {e}")
                        failed_count += len(points)
            
            result = {
                "success": success_count,
                "failed": failed_count,
                "total": len(embeddings_data)
            }
            
            logger.info(f"✅ 批量添加完成: {result}")
            return result
            
        except Exception as e:
            logger.error(f"❌ 批量添加向量失败: {e}")
            return {
                "success": success_count,
                "failed": len(embeddings_data) - success_count,
                "total": len(embeddings_data)
            }
    
    def health_check(self) -> Dict[str, Any]:
        """健康检查"""
        if not self.client:
            return {
                "status": "unhealthy",
                "client_initialized": False,
                "error": "Qdrant客户端未初始化"
            }
        
        try:
            # 尝试获取集合信息
            collection_info = self.get_collection_info()
            
            return {
                "status": "healthy",
                "client_initialized": True,
                "host": self.host,
                "port": self.port,
                "collection": self.collection_name,
                "collection_info": collection_info
            }
            
        except Exception as e:
            return {
                "status": "unhealthy", 
                "client_initialized": True,
                "error": str(e)
            }


# 全局向量搜索服务实例
_vector_search_instance = None

def get_vector_search_service() -> VectorSearchService:
    """获取向量搜索服务实例（单例模式）"""
    global _vector_search_instance
    
    if _vector_search_instance is None:
        _vector_search_instance = VectorSearchService()
    
    return _vector_search_instance


# 便捷函数
def add_image_vector(image_id: str, embedding: np.ndarray, metadata: Optional[Dict] = None) -> bool:
    """便捷的添加图像向量函数"""
    service = get_vector_search_service()
    return service.add_image_embedding(image_id, embedding, metadata)


def search_similar_images(query_embedding: np.ndarray, 
                         limit: int = 10, 
                         score_threshold: float = 0.5) -> List[Dict]:
    """便捷的相似图像搜索函数"""
    service = get_vector_search_service()
    return service.search_similar_images(query_embedding, limit, score_threshold)


def delete_image_vector(image_id: str) -> bool:
    """便捷的删除图像向量函数"""
    service = get_vector_search_service()
    return service.delete_image_embedding(image_id)


if __name__ == "__main__":
    # 测试代码
    service = VectorSearchService()
    health = service.health_check()
    print(f"健康检查: {health}")
    
    # 如果连接成功，测试基本功能
    if health["status"] == "healthy":
        # 创建测试向量
        test_embedding = np.random.rand(512).astype(np.float32)
        test_metadata = {"filename": "test.jpg", "width": 800, "height": 600}
        
        # 测试添加
        success = service.add_image_embedding("test_image_1", test_embedding, test_metadata)
        print(f"添加测试向量: {success}")
        
        # 测试搜索
        similar = service.search_similar_images(test_embedding, limit=5)
        print(f"相似搜索结果: {len(similar)} 个")
        
        # 获取集合信息
        info = service.get_collection_info()
        print(f"集合信息: {info}")
    else:
        print("Qdrant服务未运行，请启动: docker run -p 6333:6333 qdrant/qdrant")