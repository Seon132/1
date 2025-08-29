"""
工作流服务层
处理工作流的业务逻辑
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, and_, or_, func
from typing import Optional, List, Dict, Any, Tuple
from datetime import datetime, timedelta
from loguru import logger
import uuid
import json

from ..models import (
    WorkflowModel,
    ImageModel,
    WorkflowResultModel,
    WorkflowStatus,
    WorkflowStep,
    WorkflowOptions,
    WorkflowUpdate,
    WorkflowResponse,
    WorkflowResults,
)
from ..utils.exceptions import (
    WorkflowNotFoundError,
    InvalidWorkflowStateError,
    ImageNotFoundError,
)


class WorkflowService:
    """工作流服务"""
    
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def create_workflow(
        self,
        image_id: str,
        options: WorkflowOptions,
        user_id: Optional[str] = None,
    ) -> WorkflowModel:
        """
        创建新的工作流
        
        Args:
            image_id: 图像ID
            options: 工作流选项
            user_id: 用户ID
            
        Returns:
            创建的工作流模型
            
        Raises:
            ImageNotFoundError: 图像不存在
        """
        try:
            # 检查图像是否存在
            image_query = select(ImageModel).where(ImageModel.id == image_id)
            result = await self.db.execute(image_query)
            image = result.scalar_one_or_none()
            
            if not image:
                raise ImageNotFoundError(f"图像 {image_id} 不存在")
            
            # 创建工作流
            workflow = WorkflowModel(
                id=str(uuid.uuid4()),
                image_id=image_id,
                user_id=user_id,
                status=WorkflowStatus.PENDING,
                current_step=WorkflowStep.UPLOAD,
                progress=0,
                options=options.dict() if options else {},
                created_at=datetime.now(),
            )
            
            self.db.add(workflow)
            await self.db.commit()
            await self.db.refresh(workflow)
            
            logger.info(f"工作流 {workflow.id} 创建成功")
            return workflow
            
        except Exception as e:
            await self.db.rollback()
            logger.error(f"创建工作流失败: {e}")
            raise
    
    async def get_workflow(self, workflow_id: str) -> Optional[WorkflowModel]:
        """
        获取工作流
        
        Args:
            workflow_id: 工作流ID
            
        Returns:
            工作流模型或None
        """
        try:
            query = select(WorkflowModel).where(WorkflowModel.id == workflow_id)
            result = await self.db.execute(query)
            return result.scalar_one_or_none()
            
        except Exception as e:
            logger.error(f"获取工作流失败: {e}")
            raise
    
    async def get_workflow_detail(self, workflow_id: str) -> Optional[WorkflowResponse]:
        """
        获取工作流详细信息
        
        Args:
            workflow_id: 工作流ID
            
        Returns:
            工作流响应模型或None
        """
        try:
            # 联合查询工作流和图像信息
            query = (
                select(WorkflowModel, ImageModel)
                .join(ImageModel, WorkflowModel.image_id == ImageModel.id)
                .where(WorkflowModel.id == workflow_id)
            )
            result = await self.db.execute(query)
            row = result.first()
            
            if not row:
                return None
            
            workflow, image = row
            
            # 获取工作流结果
            results_query = select(WorkflowResultModel).where(
                WorkflowResultModel.workflow_id == workflow_id
            )
            results_result = await self.db.execute(results_query)
            results = results_result.scalars().all()
            
            # 构建响应
            workflow_results = None
            if results:
                # 假设只有一个结果记录
                result_record = results[0]
                workflow_results = WorkflowResults(
                    search_results=result_record.search_results or {},
                    enhanced_image=result_record.enhanced_image or {},
                    quality_metrics=result_record.quality_metrics or {},
                    processing_time=result_record.processing_time,
                )
            
            return WorkflowResponse(
                id=workflow.id,
                image_id=workflow.image_id,
                user_id=workflow.user_id,
                status=WorkflowStatus(workflow.status),
                current_step=WorkflowStep(workflow.current_step),
                progress=workflow.progress,
                options=WorkflowOptions(**workflow.options) if workflow.options else None,
                results=workflow_results,
                error_message=workflow.error_message,
                created_at=workflow.created_at,
                started_at=workflow.started_at,
                completed_at=workflow.completed_at,
                image_info={
                    "filename": image.filename,
                    "file_size": image.file_size,
                    "width": image.width,
                    "height": image.height,
                    "format": image.format,
                },
            )
            
        except Exception as e:
            logger.error(f"获取工作流详情失败: {e}")
            raise
    
    async def update_workflow(
        self,
        workflow_id: str,
        update_data: WorkflowUpdate,
    ) -> bool:
        """
        更新工作流
        
        Args:
            workflow_id: 工作流ID
            update_data: 更新数据
            
        Returns:
            是否更新成功
        """
        try:
            # 构建更新字典
            update_dict = {}
            
            if update_data.status is not None:
                update_dict["status"] = update_data.status.value
                
                # 状态变更时更新时间戳
                if update_data.status == WorkflowStatus.PROCESSING:
                    update_dict["started_at"] = datetime.now()
                elif update_data.status in [
                    WorkflowStatus.COMPLETED,
                    WorkflowStatus.FAILED,
                    WorkflowStatus.CANCELLED,
                ]:
                    update_dict["completed_at"] = datetime.now()
            
            if update_data.current_step is not None:
                update_dict["current_step"] = update_data.current_step.value
            
            if update_data.progress is not None:
                update_dict["progress"] = update_data.progress
            
            if update_data.error_message is not None:
                update_dict["error_message"] = update_data.error_message
            
            if update_data.options is not None:
                update_dict["options"] = update_data.options.dict()
            
            if not update_dict:
                return True  # 没有需要更新的字段
            
            # 执行更新
            query = (
                update(WorkflowModel)
                .where(WorkflowModel.id == workflow_id)
                .values(**update_dict)
            )
            result = await self.db.execute(query)
            await self.db.commit()
            
            return result.rowcount > 0
            
        except Exception as e:
            await self.db.rollback()
            logger.error(f"更新工作流失败: {e}")
            raise
    
    async def update_workflow_results(
        self,
        workflow_id: str,
        results: WorkflowResults,
    ) -> bool:
        """
        更新工作流结果
        
        Args:
            workflow_id: 工作流ID
            results: 工作流结果
            
        Returns:
            是否更新成功
        """
        try:
            # 检查是否已存在结果记录
            query = select(WorkflowResultModel).where(
                WorkflowResultModel.workflow_id == workflow_id
            )
            result = await self.db.execute(query)
            existing_result = result.scalar_one_or_none()
            
            if existing_result:
                # 更新现有记录
                update_query = (
                    update(WorkflowResultModel)
                    .where(WorkflowResultModel.workflow_id == workflow_id)
                    .values(
                        search_results=results.search_results.dict() if results.search_results else None,
                        enhanced_image=results.enhanced_image.dict() if results.enhanced_image else None,
                        quality_metrics=results.quality_metrics.dict() if results.quality_metrics else None,
                        processing_time=results.processing_time,
                        updated_at=datetime.now(),
                    )
                )
                await self.db.execute(update_query)
            else:
                # 创建新记录
                result_record = WorkflowResultModel(
                    id=str(uuid.uuid4()),
                    workflow_id=workflow_id,
                    search_results=results.search_results.dict() if results.search_results else None,
                    enhanced_image=results.enhanced_image.dict() if results.enhanced_image else None,
                    quality_metrics=results.quality_metrics.dict() if results.quality_metrics else None,
                    processing_time=results.processing_time,
                    created_at=datetime.now(),
                )
                self.db.add(result_record)
            
            await self.db.commit()
            return True
            
        except Exception as e:
            await self.db.rollback()
            logger.error(f"更新工作流结果失败: {e}")
            raise
    
    async def get_workflows(
        self,
        page: int = 1,
        limit: int = 10,
        filters: Optional[Dict[str, Any]] = None,
    ) -> Tuple[List[WorkflowResponse], int]:
        """
        获取工作流列表
        
        Args:
            page: 页码
            limit: 每页数量
            filters: 筛选条件
            
        Returns:
            工作流列表和总数
        """
        try:
            # 构建基础查询
            query = (
                select(WorkflowModel, ImageModel)
                .join(ImageModel, WorkflowModel.image_id == ImageModel.id)
            )
            
            # 应用筛选条件
            if filters:
                conditions = []
                
                if "status" in filters:
                    conditions.append(WorkflowModel.status == filters["status"])
                
                if "user_id" in filters:
                    conditions.append(WorkflowModel.user_id == filters["user_id"])
                
                if "start_date" in filters:
                    start_date = datetime.fromisoformat(filters["start_date"])
                    conditions.append(WorkflowModel.created_at >= start_date)
                
                if "end_date" in filters:
                    end_date = datetime.fromisoformat(filters["end_date"])
                    conditions.append(WorkflowModel.created_at <= end_date)
                
                if conditions:
                    query = query.where(and_(*conditions))
            
            # 获取总数
            count_query = select(func.count()).select_from(query.subquery())
            count_result = await self.db.execute(count_query)
            total = count_result.scalar()
            
            # 分页和排序
            offset = (page - 1) * limit
            query = (
                query
                .order_by(WorkflowModel.created_at.desc())
                .offset(offset)
                .limit(limit)
            )
            
            result = await self.db.execute(query)
            rows = result.all()
            
            # 构建响应列表
            workflows = []
            for workflow, image in rows:
                workflows.append(WorkflowResponse(
                    id=workflow.id,
                    image_id=workflow.image_id,
                    user_id=workflow.user_id,
                    status=WorkflowStatus(workflow.status),
                    current_step=WorkflowStep(workflow.current_step),
                    progress=workflow.progress,
                    options=WorkflowOptions(**workflow.options) if workflow.options else None,
                    error_message=workflow.error_message,
                    created_at=workflow.created_at,
                    started_at=workflow.started_at,
                    completed_at=workflow.completed_at,
                    image_info={
                        "filename": image.filename,
                        "file_size": image.file_size,
                        "width": image.width,
                        "height": image.height,
                        "format": image.format,
                    },
                ))
            
            return workflows, total
            
        except Exception as e:
            logger.error(f"获取工作流列表失败: {e}")
            raise
    
    async def delete_workflow(self, workflow_id: str) -> bool:
        """
        删除工作流
        
        Args:
            workflow_id: 工作流ID
            
        Returns:
            是否删除成功
        """
        try:
            # 删除工作流结果
            delete_results_query = delete(WorkflowResultModel).where(
                WorkflowResultModel.workflow_id == workflow_id
            )
            await self.db.execute(delete_results_query)
            
            # 删除工作流
            delete_workflow_query = delete(WorkflowModel).where(
                WorkflowModel.id == workflow_id
            )
            result = await self.db.execute(delete_workflow_query)
            
            await self.db.commit()
            
            return result.rowcount > 0
            
        except Exception as e:
            await self.db.rollback()
            logger.error(f"删除工作流失败: {e}")
            raise
    
    async def batch_delete_workflows(self, workflow_ids: List[str]) -> int:
        """
        批量删除工作流
        
        Args:
            workflow_ids: 工作流ID列表
            
        Returns:
            删除的数量
        """
        try:
            # 删除工作流结果
            delete_results_query = delete(WorkflowResultModel).where(
                WorkflowResultModel.workflow_id.in_(workflow_ids)
            )
            await self.db.execute(delete_results_query)
            
            # 删除工作流
            delete_workflow_query = delete(WorkflowModel).where(
                WorkflowModel.id.in_(workflow_ids)
            )
            result = await self.db.execute(delete_workflow_query)
            
            await self.db.commit()
            
            return result.rowcount
            
        except Exception as e:
            await self.db.rollback()
            logger.error(f"批量删除工作流失败: {e}")
            raise
    
    async def get_result_file_path(
        self,
        workflow_id: str,
        file_type: str,
    ) -> Optional[str]:
        """
        获取结果文件路径
        
        Args:
            workflow_id: 工作流ID
            file_type: 文件类型（original/enhanced）
            
        Returns:
            文件路径或None
        """
        try:
            if file_type == "original":
                # 获取原始图像路径
                query = (
                    select(ImageModel.file_path)
                    .join(WorkflowModel, WorkflowModel.image_id == ImageModel.id)
                    .where(WorkflowModel.id == workflow_id)
                )
                result = await self.db.execute(query)
                return result.scalar_one_or_none()
            
            elif file_type == "enhanced":
                # 获取增强图像路径
                query = select(WorkflowResultModel.enhanced_image).where(
                    WorkflowResultModel.workflow_id == workflow_id
                )
                result = await self.db.execute(query)
                enhanced_data = result.scalar_one_or_none()
                
                if enhanced_data and isinstance(enhanced_data, dict):
                    return enhanced_data.get("file_path")
            
            return None
            
        except Exception as e:
            logger.error(f"获取结果文件路径失败: {e}")
            raise
    
    async def get_workflow_statistics(
        self,
        user_id: Optional[str] = None,
        days: int = 30,
    ) -> Dict[str, Any]:
        """
        获取工作流统计信息
        
        Args:
            user_id: 用户ID（可选）
            days: 统计天数
            
        Returns:
            统计信息
        """
        try:
            # 时间范围
            start_date = datetime.now() - timedelta(days=days)
            
            # 构建基础查询条件
            conditions = [WorkflowModel.created_at >= start_date]
            if user_id:
                conditions.append(WorkflowModel.user_id == user_id)
            
            # 总工作流数
            total_query = select(func.count()).where(and_(*conditions))
            total_result = await self.db.execute(total_query)
            total_workflows = total_result.scalar()
            
            # 按状态统计
            status_query = (
                select(WorkflowModel.status, func.count())
                .where(and_(*conditions))
                .group_by(WorkflowModel.status)
            )
            status_result = await self.db.execute(status_query)
            status_stats = {status: count for status, count in status_result.all()}
            
            # 成功率
            completed_count = status_stats.get(WorkflowStatus.COMPLETED.value, 0)
            success_rate = (completed_count / total_workflows * 100) if total_workflows > 0 else 0
            
            # 平均处理时间
            avg_time_query = (
                select(func.avg(
                    func.extract('epoch', WorkflowModel.completed_at - WorkflowModel.started_at)
                ))
                .where(and_(
                    *conditions,
                    WorkflowModel.status == WorkflowStatus.COMPLETED.value,
                    WorkflowModel.started_at.isnot(None),
                    WorkflowModel.completed_at.isnot(None),
                ))
            )
            avg_time_result = await self.db.execute(avg_time_query)
            avg_processing_time = avg_time_result.scalar() or 0
            
            return {
                "total_workflows": total_workflows,
                "status_distribution": status_stats,
                "success_rate": round(success_rate, 2),
                "average_processing_time": round(avg_processing_time, 2),
                "period_days": days,
                "start_date": start_date.isoformat(),
                "end_date": datetime.now().isoformat(),
            }
            
        except Exception as e:
            logger.error(f"获取工作流统计失败: {e}")
            raise