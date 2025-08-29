"""
工作流管理API端点
"""

from fastapi import APIRouter, HTTPException, Depends, Query, Path, BackgroundTasks
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, List
from loguru import logger
import os

from app.core.database import get_db
from app.core.redis import redis_client
from app.models.workflow import (
    WorkflowResponse,
    WorkflowListResponse,
    StartWorkflowRequest,
    StartWorkflowResponse,
    WorkflowStatusResponse,
    WorkflowUpdate,
    WorkflowStatus,
    WorkflowStep,
)
from app.services.workflow_service import WorkflowService
from app.services.task_service import TaskService
from app.utils.exceptions import WorkflowNotFoundError, InvalidWorkflowStateError

router = APIRouter()


@router.post("/start", response_model=StartWorkflowResponse)
async def start_workflow(
    request: StartWorkflowRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    启动新的工作流
    
    - **image_id**: 已上传的图像ID
    - **options**: 工作流选项配置
    """
    try:
        workflow_service = WorkflowService(db)
        task_service = TaskService()
        
        # 创建工作流
        workflow = await workflow_service.create_workflow(
            image_id=request.image_id,
            options=request.options,
        )
        
        # 启动异步任务
        task_id = await task_service.start_workflow_task(
            workflow_id=workflow.id,
            options=request.options,
        )
        
        # 更新工作流状态
        await workflow_service.update_workflow(
            workflow_id=workflow.id,
            update_data=WorkflowUpdate(
                status=WorkflowStatus.PROCESSING,
                current_step=WorkflowStep.ANALYSIS,
            ),
        )
        
        # 存储任务ID到Redis
        await redis_client.set(
            f"workflow:{workflow.id}:task_id",
            task_id,
            ex=3600,  # 1小时过期
        )
        
        logger.info(f"工作流 {workflow.id} 已启动，任务ID: {task_id}")
        
        return StartWorkflowResponse(
            workflow_id=workflow.id,
            status=WorkflowStatus.PROCESSING,
            estimated_time=300,  # 预估5分钟
        )
        
    except Exception as e:
        logger.error(f"启动工作流失败: {e}")
        raise HTTPException(status_code=500, detail=f"启动工作流失败: {str(e)}")


@router.get("/{workflow_id}/status", response_model=WorkflowStatusResponse)
async def get_workflow_status(
    workflow_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    获取工作流状态
    
    - **workflow_id**: 工作流ID
    """
    try:
        workflow_service = WorkflowService(db)
        workflow = await workflow_service.get_workflow(workflow_id)
        
        if not workflow:
            raise WorkflowNotFoundError(f"工作流 {workflow_id} 不存在")
        
        # 计算预估剩余时间
        estimated_remaining_time = None
        if workflow.status == WorkflowStatus.PROCESSING:
            # 根据当前步骤和进度估算剩余时间
            step_times = {
                WorkflowStep.ANALYSIS: 30,
                WorkflowStep.GOOGLE_SEARCH: 60,
                WorkflowStep.TOPAZ_ENHANCEMENT: 180,
            }
            
            current_step_time = step_times.get(WorkflowStep(workflow.current_step), 60)
            remaining_progress = 100 - workflow.progress
            estimated_remaining_time = int(current_step_time * (remaining_progress / 100))
        
        return WorkflowStatusResponse(
            workflow_id=workflow.id,
            status=WorkflowStatus(workflow.status),
            current_step=WorkflowStep(workflow.current_step),
            progress=workflow.progress,
            results=workflow.results,
            error=workflow.error_message,
            start_time=workflow.started_at,
            end_time=workflow.completed_at,
            estimated_remaining_time=estimated_remaining_time,
        )
        
    except WorkflowNotFoundError:
        raise HTTPException(status_code=404, detail="工作流不存在")
    except Exception as e:
        logger.error(f"获取工作流状态失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取工作流状态失败: {str(e)}")


@router.post("/{workflow_id}/pause")
async def pause_workflow(
    workflow_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    暂停工作流
    
    - **workflow_id**: 工作流ID
    """
    try:
        workflow_service = WorkflowService(db)
        task_service = TaskService()
        
        workflow = await workflow_service.get_workflow(workflow_id)
        if not workflow:
            raise WorkflowNotFoundError(f"工作流 {workflow_id} 不存在")
        
        if workflow.status != WorkflowStatus.PROCESSING:
            raise InvalidWorkflowStateError("只能暂停正在处理的工作流")
        
        # 获取任务ID
        task_id = await redis_client.get(f"workflow:{workflow_id}:task_id")
        if task_id:
            # 暂停Celery任务
            await task_service.pause_task(task_id)
        
        # 更新工作流状态
        await workflow_service.update_workflow(
            workflow_id=workflow_id,
            update_data=WorkflowUpdate(status=WorkflowStatus.PAUSED),
        )
        
        logger.info(f"工作流 {workflow_id} 已暂停")
        
        return {"message": "工作流已暂停", "workflow_id": workflow_id}
        
    except (WorkflowNotFoundError, InvalidWorkflowStateError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"暂停工作流失败: {e}")
        raise HTTPException(status_code=500, detail=f"暂停工作流失败: {str(e)}")


@router.post("/{workflow_id}/resume")
async def resume_workflow(
    workflow_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    恢复工作流
    
    - **workflow_id**: 工作流ID
    """
    try:
        workflow_service = WorkflowService(db)
        task_service = TaskService()
        
        workflow = await workflow_service.get_workflow(workflow_id)
        if not workflow:
            raise WorkflowNotFoundError(f"工作流 {workflow_id} 不存在")
        
        if workflow.status != WorkflowStatus.PAUSED:
            raise InvalidWorkflowStateError("只能恢复已暂停的工作流")
        
        # 重新启动任务
        task_id = await task_service.resume_workflow_task(workflow_id)
        
        # 更新工作流状态
        await workflow_service.update_workflow(
            workflow_id=workflow_id,
            update_data=WorkflowUpdate(status=WorkflowStatus.PROCESSING),
        )
        
        # 更新任务ID
        await redis_client.set(
            f"workflow:{workflow_id}:task_id",
            task_id,
            ex=3600,
        )
        
        logger.info(f"工作流 {workflow_id} 已恢复")
        
        return {"message": "工作流已恢复", "workflow_id": workflow_id}
        
    except (WorkflowNotFoundError, InvalidWorkflowStateError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"恢复工作流失败: {e}")
        raise HTTPException(status_code=500, detail=f"恢复工作流失败: {str(e)}")


@router.post("/{workflow_id}/cancel")
async def cancel_workflow(
    workflow_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    取消工作流
    
    - **workflow_id**: 工作流ID
    """
    try:
        workflow_service = WorkflowService(db)
        task_service = TaskService()
        
        workflow = await workflow_service.get_workflow(workflow_id)
        if not workflow:
            raise WorkflowNotFoundError(f"工作流 {workflow_id} 不存在")
        
        if workflow.status in [WorkflowStatus.COMPLETED, WorkflowStatus.CANCELLED]:
            raise InvalidWorkflowStateError("工作流已完成或已取消")
        
        # 获取任务ID并取消
        task_id = await redis_client.get(f"workflow:{workflow_id}:task_id")
        if task_id:
            await task_service.cancel_task(task_id)
        
        # 更新工作流状态
        await workflow_service.update_workflow(
            workflow_id=workflow_id,
            update_data=WorkflowUpdate(status=WorkflowStatus.CANCELLED),
        )
        
        logger.info(f"工作流 {workflow_id} 已取消")
        
        return {"message": "工作流已取消", "workflow_id": workflow_id}
        
    except (WorkflowNotFoundError, InvalidWorkflowStateError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"取消工作流失败: {e}")
        raise HTTPException(status_code=500, detail=f"取消工作流失败: {str(e)}")


@router.get("/history", response_model=WorkflowListResponse)
async def get_workflow_history(
    page: int = Query(1, ge=1, description="页码"),
    limit: int = Query(10, ge=1, le=100, description="每页数量"),
    status: Optional[str] = Query(None, description="状态筛选"),
    user_id: Optional[str] = Query(None, description="用户ID筛选"),
    start_date: Optional[str] = Query(None, description="开始日期"),
    end_date: Optional[str] = Query(None, description="结束日期"),
    db: AsyncSession = Depends(get_db),
):
    """
    获取工作流历史记录
    
    - **page**: 页码（从1开始）
    - **limit**: 每页数量（1-100）
    - **status**: 状态筛选
    - **user_id**: 用户ID筛选
    - **start_date**: 开始日期（YYYY-MM-DD）
    - **end_date**: 结束日期（YYYY-MM-DD）
    """
    try:
        workflow_service = WorkflowService(db)
        
        # 构建筛选条件
        filters = {}
        if status:
            filters["status"] = status
        if user_id:
            filters["user_id"] = user_id
        if start_date:
            filters["start_date"] = start_date
        if end_date:
            filters["end_date"] = end_date
        
        # 获取工作流列表
        workflows, total = await workflow_service.get_workflows(
            page=page,
            limit=limit,
            filters=filters,
        )
        
        return WorkflowListResponse(
            workflows=workflows,
            total=total,
            page=page,
            limit=limit,
            has_next=(page * limit) < total,
            has_prev=page > 1,
        )
        
    except Exception as e:
        logger.error(f"获取工作流历史失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取工作流历史失败: {str(e)}")


@router.get("/{workflow_id}", response_model=WorkflowResponse)
async def get_workflow(
    workflow_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    获取工作流详情
    
    - **workflow_id**: 工作流ID
    """
    try:
        workflow_service = WorkflowService(db)
        workflow = await workflow_service.get_workflow_detail(workflow_id)
        
        if not workflow:
            raise WorkflowNotFoundError(f"工作流 {workflow_id} 不存在")
        
        return workflow
        
    except WorkflowNotFoundError:
        raise HTTPException(status_code=404, detail="工作流不存在")
    except Exception as e:
        logger.error(f"获取工作流详情失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取工作流详情失败: {str(e)}")


@router.delete("/{workflow_id}")
async def delete_workflow(
    workflow_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    删除工作流
    
    - **workflow_id**: 工作流ID
    """
    try:
        workflow_service = WorkflowService(db)
        
        success = await workflow_service.delete_workflow(workflow_id)
        if not success:
            raise WorkflowNotFoundError(f"工作流 {workflow_id} 不存在")
        
        logger.info(f"工作流 {workflow_id} 已删除")
        
        return {"message": "工作流已删除", "workflow_id": workflow_id}
        
    except WorkflowNotFoundError:
        raise HTTPException(status_code=404, detail="工作流不存在")
    except Exception as e:
        logger.error(f"删除工作流失败: {e}")
        raise HTTPException(status_code=500, detail=f"删除工作流失败: {str(e)}")


@router.post("/batch-delete")
async def batch_delete_workflows(
    workflow_ids: List[str],
    db: AsyncSession = Depends(get_db),
):
    """
    批量删除工作流
    
    - **workflow_ids**: 工作流ID列表
    """
    try:
        workflow_service = WorkflowService(db)
        
        deleted_count = await workflow_service.batch_delete_workflows(workflow_ids)
        
        logger.info(f"批量删除了 {deleted_count} 个工作流")
        
        return {
            "message": f"成功删除 {deleted_count} 个工作流",
            "deleted_count": deleted_count,
        }
        
    except Exception as e:
        logger.error(f"批量删除工作流失败: {e}")
        raise HTTPException(status_code=500, detail=f"批量删除工作流失败: {str(e)}")


@router.get("/{workflow_id}/download/{file_type}")
async def download_result(
    workflow_id: str,
    file_type: str = Path(..., regex="^(original|enhanced)$", description="文件类型"),
    db: AsyncSession = Depends(get_db),
):
    """
    下载处理结果
    
    - **workflow_id**: 工作流ID
    - **file_type**: 文件类型（original/enhanced）
    """
    try:
        workflow_service = WorkflowService(db)
        
        file_path = await workflow_service.get_result_file_path(workflow_id, file_type)
        if not file_path or not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail="文件不存在")
        
        filename = os.path.basename(file_path)
        
        return FileResponse(
            path=file_path,
            filename=filename,
            media_type="application/octet-stream",
        )
        
    except Exception as e:
        logger.error(f"下载文件失败: {e}")
        raise HTTPException(status_code=500, detail=f"下载文件失败: {str(e)}")