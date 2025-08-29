"""
搜索处理Worker - 处理图像搜索和索引任务
"""

import asyncio
import logging
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
import json
import numpy as np
from celery import Task

from ..core.celery_app import celery_app, TaskStatus, TaskPriority
from ..core.redis import redis_client
from ..websocket.websocket_routes import notify_task_result
from ..models.image import ImageModel
from ..models.search import SearchHistoryModel, SearchIndexModel
from ..database import get_db

logger = logging.getLogger(__name__)


class SearchWorker:
    """搜索处理Worker类"""
    
    @staticmethod
    @celery_app.task(
        bind=True,
        name="search.image_similarity",
        queue="search_queue",
        priority=TaskPriority.HIGH
    )
    def search_similar_images(self: Task, task_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        相似图像搜索
        
        Args:
            task_data: 搜索数据
            
        Returns:
            搜索结果
        """
        try:
            query_image_id = task_data.get("query_image_id")
            query_features = task_data.get("query_features")
            similarity_threshold = task_data.get("similarity_threshold", 0.8)
            max_results = task_data.get("max_results", 50)
            user_id = task_data.get("user_id")
            
            # 更新任务状态
            self.update_state(
                state=TaskStatus.PROCESSING,
                meta={"message": "开始相似图像搜索", "progress": 0}
            )
            
            # 执行搜索
            result = asyncio.run(SearchWorker._search_similar_images_async(
                query_image_id, query_features, similarity_threshold, 
                max_results, user_id, self
            ))
            
            return result
            
        except Exception as e:
            logger.error(f"相似图像搜索失败: {e}")
            self.update_state(
                state=TaskStatus.FAILED,
                meta={"error": str(e)}
            )
            raise


# 新增的Celery任务，与celery_app.py中的路由配置对应

@celery_app.task(
    bind=True,
    name="search_similarity_task",
    queue="search_queue",
    priority=TaskPriority.HIGH
)
def search_similarity_task(self: Task, query_image_id: str, query_features: List[float], similarity_threshold: float, max_results: int, user_id: str) -> Dict[str, Any]:
    """相似图像搜索任务"""
    try:
        # 更新任务状态
        self.update_state(
            state=TaskStatus.PROCESSING,
            meta={"message": "开始相似图像搜索", "progress": 0}
        )
        
        # 执行相似图像搜索
        result = asyncio.run(SearchWorker._search_similar_images_async(
            query_image_id, query_features, similarity_threshold, max_results, user_id, self
        ))
        
        # 通知客户端任务完成
        asyncio.run(notify_task_result(
            user_id=user_id,
            task_id=self.request.id,
            task_type="search_similarity",
            status="completed",
            result=result
        ))
        
        return result
        
    except Exception as e:
        logger.error(f"相似图像搜索任务失败: {e}")
        self.update_state(
            state=TaskStatus.FAILED,
            meta={"error": str(e)}
        )
        
        # 通知客户端任务失败
        asyncio.run(notify_task_result(
            user_id=user_id,
            task_id=self.request.id,
            task_type="search_similarity",
            status="failed",
            error=str(e)
        ))
        
        raise


@celery_app.task(
    bind=True,
    name="search_text_task",
    queue="search_queue",
    priority=TaskPriority.NORMAL
)
def search_text_task(self: Task, query_text: str, search_type: str, filters: Dict[str, Any], max_results: int, user_id: str) -> Dict[str, Any]:
    """文本搜索任务"""
    try:
        # 更新任务状态
        self.update_state(
            state=TaskStatus.PROCESSING,
            meta={"message": "开始文本搜索", "progress": 0}
        )
        
        # 执行文本搜索
        result = asyncio.run(SearchWorker._search_by_text_async(
            query_text, search_type, filters, max_results, user_id, self
        ))
        
        # 通知客户端任务完成
        asyncio.run(notify_task_result(
            user_id=user_id,
            task_id=self.request.id,
            task_type="search_text",
            status="completed",
            result=result
        ))
        
        return result
        
    except Exception as e:
        logger.error(f"文本搜索任务失败: {e}")
        self.update_state(
            state=TaskStatus.FAILED,
            meta={"error": str(e)}
        )
        
        # 通知客户端任务失败
        asyncio.run(notify_task_result(
            user_id=user_id,
            task_id=self.request.id,
            task_type="search_text",
            status="failed",
            error=str(e)
        ))
        
        raise


@celery_app.task(
    bind=True,
    name="search_index_task",
    queue="search_queue",
    priority=TaskPriority.LOW
)
def search_index_task(self: Task, index_type: str, force_rebuild: bool, user_id: str) -> Dict[str, Any]:
    """搜索索引构建任务"""
    try:
        # 更新任务状态
        self.update_state(
            state=TaskStatus.PROCESSING,
            meta={"message": "开始构建搜索索引", "progress": 0}
        )
        
        # 执行索引构建
        task_data = {
            "index_type": index_type,
            "force_rebuild": force_rebuild
        }
        result = asyncio.run(SearchWorker._build_search_index_async(
            task_data, user_id, self
        ))
        
        # 通知客户端任务完成
        asyncio.run(notify_task_result(
            user_id=user_id,
            task_id=self.request.id,
            task_type="search_index",
            status="completed",
            result=result
        ))
        
        return result
        
    except Exception as e:
        logger.error(f"搜索索引构建任务失败: {e}")
        self.update_state(
            state=TaskStatus.FAILED,
            meta={"error": str(e)}
        )
        
        # 通知客户端任务失败
        asyncio.run(notify_task_result(
            user_id=user_id,
            task_id=self.request.id,
            task_type="search_index",
            status="failed",
            error=str(e)
        ))
        
        raise
    
    @staticmethod
    async def _search_similar_images_async(
        query_image_id: Optional[str],
        query_features: Optional[List[float]],
        similarity_threshold: float,
        max_results: int,
        user_id: str,
        task: Task
    ) -> Dict[str, Any]:
        """异步相似图像搜索"""
        
        try:
            # 获取查询特征向量
            if query_features is None and query_image_id:
                async with get_db() as db:
                    query_image = await db.query(ImageModel).filter(
                        ImageModel.id == query_image_id
                    ).first()
                    
                    if not query_image or not query_image.features:
                        raise ValueError("查询图像不存在或缺少特征向量")
                    
                    query_features = json.loads(query_image.features)
            
            if not query_features:
                raise ValueError("缺少查询特征向量")
            
            query_vector = np.array(query_features)
            
            # 更新进度
            task.update_state(
                state=TaskStatus.PROCESSING,
                meta={"message": "计算相似度", "progress": 20}
            )
            
            # 从数据库获取所有图像特征
            similar_images = []
            async with get_db() as db:
                images = await db.query(ImageModel).filter(
                    ImageModel.features.isnot(None),
                    ImageModel.status == "completed"
                ).all()
                
                total_images = len(images)
                
                for i, image in enumerate(images):
                    # 跳过查询图像本身
                    if query_image_id and image.id == query_image_id:
                        continue
                    
                    # 更新进度
                    progress = 20 + int((i / total_images) * 60) if total_images > 0 else 80
                    task.update_state(
                        state=TaskStatus.PROCESSING,
                        meta={
                            "message": f"处理图像 {i+1}/{total_images}",
                            "progress": progress
                        }
                    )
                    
                    try:
                        # 计算相似度
                        image_features = json.loads(image.features)
                        image_vector = np.array(image_features)
                        
                        similarity = SearchWorker._calculate_cosine_similarity(
                            query_vector, image_vector
                        )
                        
                        if similarity >= similarity_threshold:
                            similar_images.append({
                                "image_id": image.id,
                                "filename": image.filename,
                                "file_path": image.file_path,
                                "similarity": float(similarity),
                                "metadata": image.image_metadata,
                                "created_at": image.created_at.isoformat()
                            })
                    
                    except Exception as e:
                        logger.error(f"处理图像 {image.id} 时出错: {e}")
                        continue
            
            # 按相似度排序
            similar_images.sort(key=lambda x: x["similarity"], reverse=True)
            
            # 限制结果数量
            similar_images = similar_images[:max_results]
            
            # 保存搜索历史
            search_history = SearchHistoryModel(
                user_id=user_id,
                query_type="similarity",
                query_data={
                    "query_image_id": query_image_id,
                    "similarity_threshold": similarity_threshold,
                    "max_results": max_results
                },
                results_count=len(similar_images),
                created_at=datetime.utcnow()
            )
            
            async with get_db() as db:
                db.add(search_history)
                await db.commit()
                await db.refresh(search_history)
            
            # 发送WebSocket通知
            # await manager.send_user_message(user_id, {
            #     "type": "search_completed",
            #     "search_id": search_history.id,
            #     "results_count": len(similar_images),
            #     "query_type": "similarity"
            # })
            
            return {
                "status": "success",
                "search_id": search_history.id,
                "query_image_id": query_image_id,
                "similarity_threshold": similarity_threshold,
                "results_count": len(similar_images),
                "results": similar_images
            }
            
        except Exception as e:
            logger.error(f"相似图像搜索失败: {e}")
            raise
    
    @staticmethod
    def _calculate_cosine_similarity(vector1: np.ndarray, vector2: np.ndarray) -> float:
        """计算余弦相似度"""
        
        # 归一化向量
        norm1 = np.linalg.norm(vector1)
        norm2 = np.linalg.norm(vector2)
        
        if norm1 == 0 or norm2 == 0:
            return 0.0
        
        # 计算余弦相似度
        similarity = np.dot(vector1, vector2) / (norm1 * norm2)
        return float(similarity)


    @staticmethod
    @celery_app.task(
        bind=True,
        name="search.text_query",
        queue="search_queue",
        priority=TaskPriority.NORMAL
    )
    def search_by_text(self: Task, task_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        文本查询搜索
        
        Args:
            task_data: 搜索数据
            
        Returns:
            搜索结果
        """
        try:
            query_text = task_data.get("query_text", "")
            search_fields = task_data.get("search_fields", ["filename", "tags", "description"])
            max_results = task_data.get("max_results", 50)
            user_id = task_data.get("user_id")
            
            # 更新任务状态
            self.update_state(
                state=TaskStatus.PROCESSING,
                meta={"message": "开始文本搜索", "progress": 0}
            )
            
            # 执行搜索
            result = asyncio.run(SearchWorker._search_by_text_async(
                query_text, search_fields, max_results, user_id, self
            ))
            
            return result
            
        except Exception as e:
            logger.error(f"文本搜索失败: {e}")
            self.update_state(
                state=TaskStatus.FAILED,
                meta={"error": str(e)}
            )
            raise
    
    @staticmethod
    async def _search_by_text_async(
        query_text: str,
        search_fields: List[str],
        max_results: int,
        user_id: str,
        task: Task
    ) -> Dict[str, Any]:
        """异步文本搜索"""
        
        try:
            # 构建搜索条件
            search_terms = query_text.lower().split()
            
            # 更新进度
            task.update_state(
                state=TaskStatus.PROCESSING,
                meta={"message": "构建搜索查询", "progress": 20}
            )
            
            matching_images = []
            async with get_db() as db:
                images = await db.query(ImageModel).filter(
                    ImageModel.status == "completed"
                ).all()
                
                total_images = len(images)
                
                for i, image in enumerate(images):
                    # 更新进度
                    progress = 20 + int((i / total_images) * 60) if total_images > 0 else 80
                    task.update_state(
                        state=TaskStatus.PROCESSING,
                        meta={
                            "message": f"搜索图像 {i+1}/{total_images}",
                            "progress": progress
                        }
                    )
                    
                    # 计算匹配分数
                    score = SearchWorker._calculate_text_match_score(
                        image, search_terms, search_fields
                    )
                    
                    if score > 0:
                        matching_images.append({
                            "image_id": image.id,
                            "filename": image.filename,
                            "file_path": image.file_path,
                            "score": score,
                            "metadata": image.image_metadata,
                            "created_at": image.created_at.isoformat()
                        })
            
            # 按分数排序
            matching_images.sort(key=lambda x: x["score"], reverse=True)
            
            # 限制结果数量
            matching_images = matching_images[:max_results]
            
            # 保存搜索历史
            search_history = SearchHistoryModel(
                user_id=user_id,
                query_type="text",
                query_data={
                    "query_text": query_text,
                    "search_fields": search_fields,
                    "max_results": max_results
                },
                results_count=len(matching_images),
                created_at=datetime.utcnow()
            )
            
            async with get_db() as db:
                db.add(search_history)
                await db.commit()
                await db.refresh(search_history)
            
            # 发送WebSocket通知
            # await manager.send_user_message(user_id, {
            #     "type": "search_completed",
            #     "search_id": search_history.id,
            #     "results_count": len(matching_images),
            #     "query_type": "text"
            # })
            
            return {
                "status": "success",
                "search_id": search_history.id,
                "query_text": query_text,
                "results_count": len(matching_images),
                "results": matching_images
            }
            
        except Exception as e:
            logger.error(f"文本搜索失败: {e}")
            raise
    
    @staticmethod
    def _calculate_text_match_score(
        image: ImageModel,
        search_terms: List[str],
        search_fields: List[str]
    ) -> float:
        """计算文本匹配分数"""
        
        score = 0.0
        
        # 获取搜索内容
        search_content = []
        
        if "filename" in search_fields and image.filename:
            search_content.append(image.filename.lower())
        
        if "description" in search_fields and image.image_metadata:
            metadata = json.loads(image.image_metadata) if isinstance(image.image_metadata, str) else image.image_metadata
            description = metadata.get("description", "")
            if description:
                search_content.append(description.lower())
        
        if "tags" in search_fields and image.image_metadata:
            metadata = json.loads(image.image_metadata) if isinstance(image.image_metadata, str) else image.image_metadata
            tags = metadata.get("tags", [])
            if tags:
                search_content.extend([tag.lower() for tag in tags])
        
        # 计算匹配分数
        content_text = " ".join(search_content)
        
        for term in search_terms:
            if term in content_text:
                # 完全匹配得分更高
                if term in search_content:
                    score += 2.0
                else:
                    score += 1.0
        
        return score


    @staticmethod
    @celery_app.task(
        bind=True,
        name="search.build_index",
        queue="search_queue",
        priority=TaskPriority.LOW
    )
    def build_search_index(self: Task, task_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        构建搜索索引
        
        Args:
            task_data: 索引配置
            
        Returns:
            构建结果
        """
        try:
            index_type = task_data.get("index_type", "full")  # full, incremental
            force_rebuild = task_data.get("force_rebuild", False)
            
            # 更新任务状态
            self.update_state(
                state=TaskStatus.PROCESSING,
                meta={"message": "开始构建搜索索引", "progress": 0}
            )
            
            # 执行索引构建
            result = asyncio.run(SearchWorker._build_search_index_async(
                index_type, force_rebuild, self
            ))
            
            return result
            
        except Exception as e:
            logger.error(f"构建搜索索引失败: {e}")
            self.update_state(
                state=TaskStatus.FAILED,
                meta={"error": str(e)}
            )
            raise
    
    @staticmethod
    async def _build_search_index_async(
        index_type: str,
        force_rebuild: bool,
        task: Task
    ) -> Dict[str, Any]:
        """异步构建搜索索引"""
        
        try:
            # redis_ops = await get_redis_ops()
            
            # 检查是否需要重建
            if not force_rebuild and index_type == "incremental":
                last_index_time = await redis_client.get("search_index:last_build")
                if last_index_time:
                    last_time = datetime.fromisoformat(last_index_time.decode() if isinstance(last_index_time, bytes) else last_index_time)
                    # 如果最近1小时内已构建，跳过
                    if (datetime.utcnow() - last_time).seconds < 3600:
                        return {
                            "status": "skipped",
                            "message": "索引最近已构建，跳过此次构建"
                        }
            
            # 清理旧索引（如果是完全重建）
            if index_type == "full" or force_rebuild:
                await redis_client.delete("search_index:features")
                await redis_client.delete("search_index:text")
                await redis_client.delete("search_index:metadata")
            
            # 获取需要索引的图像
            indexed_count = 0
            async with get_db() as db:
                query = db.query(ImageModel).filter(
                    ImageModel.status == "completed"
                )
                
                # 增量索引只处理新图像
                if index_type == "incremental" and not force_rebuild:
                    last_index_time = await redis_client.get("search_index:last_build")
                    if last_index_time:
                        last_time = datetime.fromisoformat(last_index_time.decode() if isinstance(last_index_time, bytes) else last_index_time)
                        query = query.filter(ImageModel.created_at > last_time)
                
                images = await query.all()
                total_images = len(images)
                
                for i, image in enumerate(images):
                    # 更新进度
                    progress = int((i / total_images) * 90) if total_images > 0 else 90
                    task.update_state(
                        state=TaskStatus.PROCESSING,
                        meta={
                            "message": f"索引图像 {i+1}/{total_images}",
                            "progress": progress
                        }
                    )
                    
                    try:
                        # 构建特征索引
                        if image.features:
                            await redis_client.hset(
                                "search_index:features",
                                image.id,
                                image.features
                            )
                        
                        # 构建文本索引
                        text_content = []
                        if image.filename:
                            text_content.append(image.filename.lower())
                        
                        if image.image_metadata:
                            metadata = json.loads(image.image_metadata) if isinstance(image.image_metadata, str) else image.image_metadata
                            
                            # 添加描述
                            description = metadata.get("description", "")
                            if description:
                                text_content.append(description.lower())
                            
                            # 添加标签
                            tags = metadata.get("tags", [])
                            if tags:
                                text_content.extend([tag.lower() for tag in tags])
                        
                        if text_content:
                            await redis_client.hset(
                                "search_index:text",
                                image.id,
                                " ".join(text_content)
                            )
                        
                        # 构建元数据索引
                        if image.image_metadata:
                            await redis_client.hset(
                                "search_index:metadata",
                                image.id,
                                image.image_metadata
                            )
                        
                        indexed_count += 1
                        
                    except Exception as e:
                        logger.error(f"索引图像 {image.id} 失败: {e}")
                        continue
            
            # 更新索引构建时间
            await redis_client.set(
                "search_index:last_build",
                datetime.utcnow().isoformat()
            )
            
            # 保存索引统计
            index_stats = {
                "total_indexed": indexed_count,
                "index_type": index_type,
                "build_time": datetime.utcnow().isoformat(),
                "force_rebuild": force_rebuild
            }
            
            await redis_client.set_json("search_index:stats", index_stats)
            
            # 保存到数据库
            async with get_db() as db:
                search_index = SearchIndexModel(
                    index_type=index_type,
                    total_documents=indexed_count,
                    build_duration=0,  # 可以计算实际耗时
                    status="completed",
                    created_at=datetime.utcnow()
                )
                db.add(search_index)
                await db.commit()
            
            return {
                "status": "completed",
                "index_type": index_type,
                "indexed_count": indexed_count,
                "force_rebuild": force_rebuild,
                "build_time": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"构建搜索索引失败: {e}")
            raise


    @staticmethod
    @celery_app.task(
        bind=True,
        name="search.advanced_query",
        queue="search_queue",
        priority=TaskPriority.NORMAL
    )
    def advanced_search(self: Task, task_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        高级搜索（组合多种搜索条件）
        
        Args:
            task_data: 搜索数据
            
        Returns:
            搜索结果
        """
        try:
            query_params = task_data.get("query_params", {})
            user_id = task_data.get("user_id")
            
            # 更新任务状态
            self.update_state(
                state=TaskStatus.PROCESSING,
                meta={"message": "开始高级搜索", "progress": 0}
            )
            
            # 执行搜索
            result = asyncio.run(SearchWorker._advanced_search_async(
                query_params, user_id, self
            ))
            
            return result
            
        except Exception as e:
            logger.error(f"高级搜索失败: {e}")
            self.update_state(
                state=TaskStatus.FAILED,
                meta={"error": str(e)}
            )
            raise
    
    @staticmethod
    async def _advanced_search_async(
        query_params: Dict[str, Any],
        user_id: str,
        task: Task
    ) -> Dict[str, Any]:
        """异步高级搜索"""
        
        try:
            # 解析搜索参数
            text_query = query_params.get("text")
            similarity_image_id = query_params.get("similarity_image_id")
            similarity_features = query_params.get("similarity_features")
            similarity_threshold = query_params.get("similarity_threshold", 0.7)
            
            date_range = query_params.get("date_range", {})
            file_types = query_params.get("file_types", [])
            tags = query_params.get("tags", [])
            size_range = query_params.get("size_range", {})
            
            max_results = query_params.get("max_results", 50)
            
            # 获取基础图像集合
            async with get_db() as db:
                query = db.query(ImageModel).filter(
                    ImageModel.status == "completed"
                )
                
                # 应用日期过滤
                if date_range.get("start"):
                    start_date = datetime.fromisoformat(date_range["start"])
                    query = query.filter(ImageModel.created_at >= start_date)
                
                if date_range.get("end"):
                    end_date = datetime.fromisoformat(date_range["end"])
                    query = query.filter(ImageModel.created_at <= end_date)
                
                # 应用文件类型过滤
                if file_types:
                    # 这里需要根据实际的文件类型字段进行过滤
                    pass
                
                images = await query.all()
            
            # 更新进度
            task.update_state(
                state=TaskStatus.PROCESSING,
                meta={"message": "应用搜索条件", "progress": 30}
            )
            
            # 应用各种搜索条件
            scored_results = []
            total_images = len(images)
            
            for i, image in enumerate(images):
                # 更新进度
                progress = 30 + int((i / total_images) * 50) if total_images > 0 else 80
                task.update_state(
                    state=TaskStatus.PROCESSING,
                    meta={
                        "message": f"评估图像 {i+1}/{total_images}",
                        "progress": progress
                    }
                )
                
                total_score = 0.0
                score_components = {}
                
                # 文本搜索评分
                if text_query:
                    text_score = SearchWorker._calculate_text_match_score(
                        image, text_query.lower().split(), 
                        ["filename", "tags", "description"]
                    )
                    total_score += text_score * 0.4  # 权重40%
                    score_components["text"] = text_score
                
                # 相似度搜索评分
                if (similarity_image_id or similarity_features) and image.features:
                    try:
                        if similarity_features is None and similarity_image_id:
                            # 获取参考图像特征
                            async with get_db() as db:
                                ref_image = await db.query(ImageModel).filter(
                                    ImageModel.id == similarity_image_id
                                ).first()
                                if ref_image and ref_image.features:
                                    similarity_features = json.loads(ref_image.features)
                        
                        if similarity_features:
                            query_vector = np.array(similarity_features)
                            image_vector = np.array(json.loads(image.features))
                            
                            similarity = SearchWorker._calculate_cosine_similarity(
                                query_vector, image_vector
                            )
                            
                            if similarity >= similarity_threshold:
                                total_score += similarity * 0.6  # 权重60%
                                score_components["similarity"] = similarity
                    
                    except Exception as e:
                        logger.error(f"计算相似度失败: {e}")
                
                # 标签匹配评分
                if tags and image.image_metadata:
                    # 从元数据中获取标签
                    metadata = json.loads(image.image_metadata) if isinstance(image.image_metadata, str) else image.image_metadata
                    image_tags = metadata.get("tags", [])
                    
                    matching_tags = set(tags) & set(image_tags)
                    tag_score = len(matching_tags) / len(tags) if tags else 0
                    
                    total_score += tag_score * 0.3  # 额外权重30%
                    score_components["tags"] = tag_score
                
                # 只保留有分数的结果
                if total_score > 0:
                    scored_results.append({
                        "image_id": image.id,
                        "filename": image.filename,
                        "file_path": image.file_path,
                        "total_score": total_score,
                        "score_components": score_components,
                        "metadata": image.image_metadata,
                        "created_at": image.created_at.isoformat()
                    })
            
            # 按总分排序
            scored_results.sort(key=lambda x: x["total_score"], reverse=True)
            
            # 限制结果数量
            scored_results = scored_results[:max_results]
            
            # 保存搜索历史
            search_history = SearchHistoryModel(
                user_id=user_id,
                query_type="advanced",
                query_data=query_params,
                results_count=len(scored_results),
                created_at=datetime.utcnow()
            )
            
            async with get_db() as db:
                db.add(search_history)
                await db.commit()
                await db.refresh(search_history)
            
            # 发送WebSocket通知
            # await manager.send_user_message(user_id, {
            #     "type": "search_completed",
            #     "search_id": search_history.id,
            #     "results_count": len(scored_results),
            #     "query_type": "advanced"
            # })
            
            return {
                "status": "success",
                "search_id": search_history.id,
                "query_params": query_params,
                "results_count": len(scored_results),
                "results": scored_results
            }
            
        except Exception as e:
            logger.error(f"高级搜索失败: {e}")
            raise


    @staticmethod
    @celery_app.task(
        bind=True,
        name="search.cleanup_history",
        queue="system_queue",
        priority=TaskPriority.LOW
    )
    def cleanup_search_history(self: Task, task_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        清理搜索历史
        
        Args:
            task_data: 清理配置
            
        Returns:
            清理结果
        """
        try:
            days_old = task_data.get("days_old", 90)
            dry_run = task_data.get("dry_run", False)
            
            # 更新任务状态
            self.update_state(
                state=TaskStatus.PROCESSING,
                meta={"message": "开始清理搜索历史", "progress": 0}
            )
            
            # 执行清理
            result = asyncio.run(SearchWorker._cleanup_search_history_async(
                days_old, dry_run, self
            ))
            
            return result
            
        except Exception as e:
            logger.error(f"清理搜索历史失败: {e}")
            self.update_state(
                state=TaskStatus.FAILED,
                meta={"error": str(e)}
            )
            raise
    
    @staticmethod
    async def _cleanup_search_history_async(
        days_old: int,
        dry_run: bool,
        task: Task
    ) -> Dict[str, Any]:
        """异步清理搜索历史"""
        from datetime import timedelta
        
        cutoff_date = datetime.utcnow() - timedelta(days=days_old)
        cleaned_count = 0
        
        try:
            async with get_db() as db:
                # 查找过期搜索历史
                expired_searches = await db.query(SearchHistoryModel).filter(
                    SearchHistoryModel.created_at < cutoff_date
                ).all()
                
                total_searches = len(expired_searches)
                
                for i, search in enumerate(expired_searches):
                    # 更新进度
                    progress = int((i / total_searches) * 100) if total_searches > 0 else 100
                    task.update_state(
                        state=TaskStatus.PROCESSING,
                        meta={
                            "message": f"清理搜索记录 {i+1}/{total_searches}",
                            "progress": progress
                        }
                    )
                    
                    if not dry_run:
                        await db.delete(search)
                    
                    cleaned_count += 1
                
                if not dry_run:
                    await db.commit()
                
                return {
                    "status": "completed",
                    "cleaned_count": cleaned_count,
                    "dry_run": dry_run,
                    "cutoff_date": cutoff_date.isoformat()
                }
                
        except Exception as e:
            logger.error(f"清理过程中出错: {e}")
            raise


# 新增的Celery任务，与celery_app.py中的路由配置对应

@celery_app.task(
    bind=True,
    name="search_worker.image_search",
    queue="search_processing",
    priority=TaskPriority.HIGH
)
def image_search_task(self, query_image_path: str, user_id: str = None, search_params: dict = None):
    """图像搜索任务"""
    try:
        self.update_state(
            state=TaskStatus.PROCESSING,
            meta={"message": "开始图像搜索", "progress": 0}
        )
        
        # 提取查询图像特征
        from PIL import Image
        import json
        
        if not Path(query_image_path).exists():
            raise ValueError(f"查询图像不存在: {query_image_path}")
        
        # 使用增强版特征提取（支持TIMM和CLIP）
        try:
            from app.ai.feature_extractor import extract_features_enhanced
            
            # 获取特征提取参数
            feature_method = search_params.get("feature_method", "timm") if search_params else "timm"
            if feature_method == "timm":
                model_name = search_params.get("feature_model", "resnet50") if search_params else "resnet50"
            else:  # CLIP
                model_name = search_params.get("feature_model", "ViT-B/32") if search_params else "ViT-B/32"
            
            normalize = search_params.get("normalize_features", True) if search_params else True
            
            # 使用增强版特征提取
            feature_result = extract_features_enhanced(
                query_image_path, 
                method=feature_method,
                model_name=model_name,
                normalize=normalize
            )
            
            if feature_result.get('success', True):
                query_features = feature_result['features']
                logger.info(f"✅ 查询图像特征提取完成 (方法:{feature_method}, 模型:{model_name}, 维度:{len(query_features)})")
            else:
                # 如果特征提取失败，使用零向量
                logger.warning(f"特征提取失败: {feature_result.get('error')}")
                default_dim = 512 if feature_method == "clip" else 2048
                query_features = [0.0] * (feature_result.get('feature_dim', default_dim))
                
        except Exception as e:
            logger.error(f"特征提取异常: {e}")
            # 使用零向量作为fallback
            query_features = [0.0] * 512
        
        task_data = {
            "query_features": query_features,
            "similarity_threshold": search_params.get("similarity_threshold", 0.8) if search_params else 0.8,
            "max_results": search_params.get("max_results", 50) if search_params else 50,
            "user_id": user_id
        }
        
        result = SearchWorker.search_similar_images(task_data)
        
        # 通知WebSocket客户端
        if user_id:
            asyncio.run(notify_task_result(
                self.request.id,
                result,
                "completed"
            ))
        
        return result
        
    except Exception as e:
        logger.error(f"图像搜索任务失败: {e}")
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
    name="search_worker.text_search",
    queue="search_processing",
    priority=TaskPriority.NORMAL
)
def text_search_task(self, query_text: str, user_id: str = None, search_params: dict = None):
    """文本搜索任务"""
    try:
        self.update_state(
            state=TaskStatus.PROCESSING,
            meta={"message": "开始文本搜索", "progress": 0}
        )
        
        task_data = {
            "query_text": query_text,
            "search_fields": search_params.get("search_fields", ["filename", "tags", "description"]) if search_params else ["filename", "tags", "description"],
            "max_results": search_params.get("max_results", 50) if search_params else 50,
            "user_id": user_id
        }
        
        result = SearchWorker.search_by_text(task_data)
        
        # 通知WebSocket客户端
        if user_id:
            asyncio.run(notify_task_result(
                self.request.id,
                result,
                "completed"
            ))
        
        return result
        
    except Exception as e:
        logger.error(f"文本搜索任务失败: {e}")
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
    name="search_worker.advanced_search",
    queue="search_processing",
    priority=TaskPriority.NORMAL
)
def advanced_search_task(self, query_params: dict, user_id: str = None):
    """高级搜索任务"""
    try:
        self.update_state(
            state=TaskStatus.PROCESSING,
            meta={"message": "开始高级搜索", "progress": 0}
        )
        
        task_data = {
            "query_params": query_params,
            "user_id": user_id
        }
        
        result = SearchWorker.advanced_search(task_data)
        
        # 通知WebSocket客户端
        if user_id:
            asyncio.run(notify_task_result(
                self.request.id,
                result,
                "completed"
            ))
        
        return result
        
    except Exception as e:
        logger.error(f"高级搜索任务失败: {e}")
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
    name="search_worker.build_index",
    queue="index_building",
    priority=TaskPriority.LOW
)
def build_index_task(self, index_params: dict = None):
    """构建搜索索引任务"""
    try:
        self.update_state(
            state=TaskStatus.PROCESSING,
            meta={"message": "开始构建搜索索引", "progress": 0}
        )
        
        task_data = {
            "index_type": index_params.get("index_type", "full") if index_params else "full",
            "force_rebuild": index_params.get("force_rebuild", False) if index_params else False
        }
        
        result = SearchWorker.build_search_index(task_data)
        
        return result
        
    except Exception as e:
        logger.error(f"构建索引任务失败: {e}")
        self.update_state(
            state=TaskStatus.FAILED,
            meta={"error": str(e)}
        )
        
        raise