from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, desc, func
from sqlalchemy.orm import selectinload
from pydantic import BaseModel, validator
from datetime import datetime
from loguru import logger

from ..database import get_db
from ..auth import get_current_active_user, get_current_user_optional
from ..models import User, Workflow, WorkflowExecution, WorkflowStatus, ExecutionStatus
from ..task_manager import task_manager, TaskType
from ..websocket_manager import connection_manager

router = APIRouter(prefix="/workflows", tags=["工作流管理"])

# Pydantic模型
class WorkflowCreate(BaseModel):
    name: str
    description: Optional[str] = None
    config: Dict[str, Any]
    is_public: bool = False
    
    @validator('name')
    def validate_name(cls, v):
        if len(v) < 1 or len(v) > 100:
            raise ValueError('工作流名称长度必须在1-100个字符之间')
        return v
    
    @validator('config')
    def validate_config(cls, v):
        required_fields = ['steps', 'inputs', 'outputs']
        for field in required_fields:
            if field not in v:
                raise ValueError(f'工作流配置缺少必需字段: {field}')
        return v

class WorkflowUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    config: Optional[Dict[str, Any]] = None
    is_public: Optional[bool] = None
    status: Optional[str] = None

class WorkflowResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    config: Dict[str, Any]
    status: str
    is_public: bool
    version: int
    created_at: datetime
    updated_at: datetime
    user_id: int
    username: str
    execution_count: int = 0
    
    class Config:
        from_attributes = True

class WorkflowExecutionCreate(BaseModel):
    workflow_id: int
    input_data: Dict[str, Any]
    parameters: Optional[Dict[str, Any]] = None

class WorkflowExecutionResponse(BaseModel):
    id: int
    workflow_id: int
    workflow_name: str
    input_data: Dict[str, Any]
    output_data: Optional[Dict[str, Any]]
    parameters: Optional[Dict[str, Any]]
    status: str
    progress: float
    error_message: Optional[str]
    started_at: datetime
    completed_at: Optional[datetime]
    execution_time: Optional[float]
    user_id: int
    username: str
    
    class Config:
        from_attributes = True

class WorkflowListResponse(BaseModel):
    workflows: List[WorkflowResponse]
    total: int
    page: int
    size: int
    pages: int

class ExecutionListResponse(BaseModel):
    executions: List[WorkflowExecutionResponse]
    total: int
    page: int
    size: int
    pages: int

async def execute_workflow_background(execution_id: int, workflow_config: Dict[str, Any], input_data: Dict[str, Any]):
    """后台执行工作流"""
    try:
        # 创建工作流执行任务
        task = await task_manager.create_task(
            task_type=TaskType.WORKFLOW_EXECUTION,
            data={
                "execution_id": execution_id,
                "workflow_config": workflow_config,
                "input_data": input_data
            },
            user_id=None  # 系统任务
        )
        
        # 启动任务
        await task_manager.start_task(task.id)
        
        logger.info(f"工作流执行任务已创建: {task.id} for execution {execution_id}")
        
    except Exception as e:
        logger.error(f"创建工作流执行任务失败: {e}")

@router.post("/", response_model=WorkflowResponse, status_code=status.HTTP_201_CREATED)
async def create_workflow(
    workflow_data: WorkflowCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """创建工作流"""
    try:
        # 检查工作流名称是否已存在（同一用户下）
        stmt = select(Workflow).where(
            and_(
                Workflow.name == workflow_data.name,
                Workflow.user_id == current_user.id
            )
        )
        result = await db.execute(stmt)
        if result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="工作流名称已存在"
            )
        
        # 创建工作流
        workflow = Workflow(
            name=workflow_data.name,
            description=workflow_data.description,
            config=workflow_data.config,
            status=WorkflowStatus.DRAFT.value,
            is_public=workflow_data.is_public,
            user_id=current_user.id
        )
        
        db.add(workflow)
        await db.commit()
        await db.refresh(workflow)
        
        logger.info(f"工作流创建成功: {workflow.name} by {current_user.username}")
        
        return WorkflowResponse(
            id=workflow.id,
            name=workflow.name,
            description=workflow.description,
            config=workflow.config,
            status=workflow.status,
            is_public=workflow.is_public,
            version=workflow.version,
            created_at=workflow.created_at,
            updated_at=workflow.updated_at,
            user_id=workflow.user_id,
            username=current_user.username,
            execution_count=0
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"创建工作流失败: {e}")
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="创建失败"
        )

@router.get("/", response_model=WorkflowListResponse)
async def list_workflows(
    page: int = 1,
    size: int = 20,
    search: Optional[str] = None,
    status: Optional[str] = None,
    is_public: Optional[bool] = None,
    user_id: Optional[int] = None,
    sort_by: str = "created_at",
    sort_order: str = "desc",
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """获取工作流列表"""
    try:
        # 构建查询
        stmt = select(Workflow).options(selectinload(Workflow.user))
        
        # 权限过滤
        if current_user:
            # 登录用户可以看到自己的所有工作流和其他人的公开工作流
            stmt = stmt.where(
                or_(
                    Workflow.user_id == current_user.id,
                    Workflow.is_public == True
                )
            )
        else:
            # 未登录用户只能看到公开工作流
            stmt = stmt.where(Workflow.is_public == True)
        
        # 应用过滤条件
        if search:
            stmt = stmt.where(
                or_(
                    Workflow.name.ilike(f"%{search}%"),
                    Workflow.description.ilike(f"%{search}%")
                )
            )
        
        if status:
            stmt = stmt.where(Workflow.status == status)
        
        if is_public is not None:
            stmt = stmt.where(Workflow.is_public == is_public)
        
        if user_id:
            stmt = stmt.where(Workflow.user_id == user_id)
        
        # 计算总数
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total_result = await db.execute(count_stmt)
        total = total_result.scalar()
        
        # 应用排序
        if sort_order.lower() == 'desc':
            stmt = stmt.order_by(desc(getattr(Workflow, sort_by, Workflow.created_at)))
        else:
            stmt = stmt.order_by(getattr(Workflow, sort_by, Workflow.created_at))
        
        # 应用分页
        offset = (page - 1) * size
        stmt = stmt.offset(offset).limit(size)
        
        # 执行查询
        result = await db.execute(stmt)
        workflows = result.scalars().all()
        
        # 获取执行次数统计
        execution_counts = {}
        if workflows:
            workflow_ids = [w.id for w in workflows]
            count_stmt = select(
                WorkflowExecution.workflow_id,
                func.count(WorkflowExecution.id).label('count')
            ).where(
                WorkflowExecution.workflow_id.in_(workflow_ids)
            ).group_by(WorkflowExecution.workflow_id)
            
            count_result = await db.execute(count_stmt)
            execution_counts = {row.workflow_id: row.count for row in count_result}
        
        # 构建响应
        workflow_responses = []
        for workflow in workflows:
            workflow_responses.append(WorkflowResponse(
                id=workflow.id,
                name=workflow.name,
                description=workflow.description,
                config=workflow.config,
                status=workflow.status,
                is_public=workflow.is_public,
                version=workflow.version,
                created_at=workflow.created_at,
                updated_at=workflow.updated_at,
                user_id=workflow.user_id,
                username=workflow.user.username,
                execution_count=execution_counts.get(workflow.id, 0)
            ))
        
        pages = (total + size - 1) // size
        
        return WorkflowListResponse(
            workflows=workflow_responses,
            total=total,
            page=page,
            size=size,
            pages=pages
        )
        
    except Exception as e:
        logger.error(f"获取工作流列表失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取列表失败"
        )

@router.get("/{workflow_id}", response_model=WorkflowResponse)
async def get_workflow(
    workflow_id: int,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """获取单个工作流"""
    try:
        stmt = select(Workflow).options(selectinload(Workflow.user)).where(Workflow.id == workflow_id)
        result = await db.execute(stmt)
        workflow = result.scalar_one_or_none()
        
        if not workflow:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="工作流不存在"
            )
        
        # 权限检查
        if not workflow.is_public and (not current_user or current_user.id != workflow.user_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权访问此工作流"
            )
        
        # 获取执行次数
        count_stmt = select(func.count()).where(WorkflowExecution.workflow_id == workflow_id)
        count_result = await db.execute(count_stmt)
        execution_count = count_result.scalar()
        
        return WorkflowResponse(
            id=workflow.id,
            name=workflow.name,
            description=workflow.description,
            config=workflow.config,
            status=workflow.status,
            is_public=workflow.is_public,
            version=workflow.version,
            created_at=workflow.created_at,
            updated_at=workflow.updated_at,
            user_id=workflow.user_id,
            username=workflow.user.username,
            execution_count=execution_count
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取工作流失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取失败"
        )

@router.put("/{workflow_id}", response_model=WorkflowResponse)
async def update_workflow(
    workflow_id: int,
    workflow_update: WorkflowUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """更新工作流"""
    try:
        stmt = select(Workflow).options(selectinload(Workflow.user)).where(Workflow.id == workflow_id)
        result = await db.execute(stmt)
        workflow = result.scalar_one_or_none()
        
        if not workflow:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="工作流不存在"
            )
        
        # 权限检查
        if current_user.id != workflow.user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权修改此工作流"
            )
        
        # 更新字段
        updated = False
        if workflow_update.name is not None and workflow_update.name != workflow.name:
            # 检查新名称是否已存在
            check_stmt = select(Workflow).where(
                and_(
                    Workflow.name == workflow_update.name,
                    Workflow.user_id == current_user.id,
                    Workflow.id != workflow_id
                )
            )
            check_result = await db.execute(check_stmt)
            if check_result.scalar_one_or_none():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="工作流名称已存在"
                )
            workflow.name = workflow_update.name
            updated = True
        
        if workflow_update.description is not None:
            workflow.description = workflow_update.description
            updated = True
        
        if workflow_update.config is not None:
            workflow.config = workflow_update.config
            workflow.version += 1  # 配置更新时增加版本号
            updated = True
        
        if workflow_update.is_public is not None:
            workflow.is_public = workflow_update.is_public
            updated = True
        
        if workflow_update.status is not None:
            workflow.status = workflow_update.status
            updated = True
        
        if updated:
            workflow.updated_at = datetime.utcnow()
            await db.commit()
            await db.refresh(workflow)
        
        logger.info(f"工作流更新: {workflow.name} by {current_user.username}")
        
        # 获取执行次数
        count_stmt = select(func.count()).where(WorkflowExecution.workflow_id == workflow_id)
        count_result = await db.execute(count_stmt)
        execution_count = count_result.scalar()
        
        return WorkflowResponse(
            id=workflow.id,
            name=workflow.name,
            description=workflow.description,
            config=workflow.config,
            status=workflow.status,
            is_public=workflow.is_public,
            version=workflow.version,
            created_at=workflow.created_at,
            updated_at=workflow.updated_at,
            user_id=workflow.user_id,
            username=workflow.user.username,
            execution_count=execution_count
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"更新工作流失败: {e}")
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="更新失败"
        )

@router.delete("/{workflow_id}")
async def delete_workflow(
    workflow_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """删除工作流"""
    try:
        stmt = select(Workflow).where(Workflow.id == workflow_id)
        result = await db.execute(stmt)
        workflow = result.scalar_one_or_none()
        
        if not workflow:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="工作流不存在"
            )
        
        # 权限检查
        if current_user.id != workflow.user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权删除此工作流"
            )
        
        # 检查是否有正在执行的任务
        exec_stmt = select(WorkflowExecution).where(
            and_(
                WorkflowExecution.workflow_id == workflow_id,
                WorkflowExecution.status.in_([ExecutionStatus.PENDING.value, ExecutionStatus.RUNNING.value])
            )
        )
        exec_result = await db.execute(exec_stmt)
        if exec_result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="工作流有正在执行的任务，无法删除"
            )
        
        # 删除工作流（级联删除执行记录）
        await db.delete(workflow)
        await db.commit()
        
        logger.info(f"工作流删除: {workflow.name} by {current_user.username}")
        
        return {"message": "删除成功"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"删除工作流失败: {e}")
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="删除失败"
        )

@router.post("/{workflow_id}/execute", response_model=WorkflowExecutionResponse, status_code=status.HTTP_201_CREATED)
async def execute_workflow(
    workflow_id: int,
    execution_data: WorkflowExecutionCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """执行工作流"""
    try:
        # 获取工作流
        stmt = select(Workflow).options(selectinload(Workflow.user)).where(Workflow.id == workflow_id)
        result = await db.execute(stmt)
        workflow = result.scalar_one_or_none()
        
        if not workflow:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="工作流不存在"
            )
        
        # 权限检查
        if not workflow.is_public and current_user.id != workflow.user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权执行此工作流"
            )
        
        # 检查工作流状态
        if workflow.status != WorkflowStatus.ACTIVE.value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="工作流未激活，无法执行"
            )
        
        # 创建执行记录
        execution = WorkflowExecution(
            workflow_id=workflow_id,
            input_data=execution_data.input_data,
            parameters=execution_data.parameters,
            status=ExecutionStatus.PENDING.value,
            progress=0.0,
            user_id=current_user.id
        )
        
        db.add(execution)
        await db.commit()
        await db.refresh(execution)
        
        # 添加后台执行任务
        background_tasks.add_task(
            execute_workflow_background,
            execution.id,
            workflow.config,
            execution_data.input_data
        )
        
        logger.info(f"工作流执行开始: {workflow.name} by {current_user.username}")
        
        return WorkflowExecutionResponse(
            id=execution.id,
            workflow_id=execution.workflow_id,
            workflow_name=workflow.name,
            input_data=execution.input_data,
            output_data=execution.output_data,
            parameters=execution.parameters,
            status=execution.status,
            progress=execution.progress,
            error_message=execution.error_message,
            started_at=execution.started_at,
            completed_at=execution.completed_at,
            execution_time=execution.execution_time,
            user_id=execution.user_id,
            username=current_user.username
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"执行工作流失败: {e}")
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="执行失败"
        )

@router.get("/{workflow_id}/executions", response_model=ExecutionListResponse)
async def list_workflow_executions(
    workflow_id: int,
    page: int = 1,
    size: int = 20,
    status: Optional[str] = None,
    sort_by: str = "started_at",
    sort_order: str = "desc",
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """获取工作流执行记录"""
    try:
        # 获取工作流
        workflow_stmt = select(Workflow).where(Workflow.id == workflow_id)
        workflow_result = await db.execute(workflow_stmt)
        workflow = workflow_result.scalar_one_or_none()
        
        if not workflow:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="工作流不存在"
            )
        
        # 权限检查
        if not workflow.is_public and (not current_user or current_user.id != workflow.user_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权访问此工作流的执行记录"
            )
        
        # 构建查询
        stmt = select(WorkflowExecution).options(
            selectinload(WorkflowExecution.user),
            selectinload(WorkflowExecution.workflow)
        ).where(WorkflowExecution.workflow_id == workflow_id)
        
        # 应用过滤条件
        if status:
            stmt = stmt.where(WorkflowExecution.status == status)
        
        # 计算总数
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total_result = await db.execute(count_stmt)
        total = total_result.scalar()
        
        # 应用排序
        if sort_order.lower() == 'desc':
            stmt = stmt.order_by(desc(getattr(WorkflowExecution, sort_by, WorkflowExecution.started_at)))
        else:
            stmt = stmt.order_by(getattr(WorkflowExecution, sort_by, WorkflowExecution.started_at))
        
        # 应用分页
        offset = (page - 1) * size
        stmt = stmt.offset(offset).limit(size)
        
        # 执行查询
        result = await db.execute(stmt)
        executions = result.scalars().all()
        
        # 构建响应
        execution_responses = []
        for execution in executions:
            execution_responses.append(WorkflowExecutionResponse(
                id=execution.id,
                workflow_id=execution.workflow_id,
                workflow_name=execution.workflow.name,
                input_data=execution.input_data,
                output_data=execution.output_data,
                parameters=execution.parameters,
                status=execution.status,
                progress=execution.progress,
                error_message=execution.error_message,
                started_at=execution.started_at,
                completed_at=execution.completed_at,
                execution_time=execution.execution_time,
                user_id=execution.user_id,
                username=execution.user.username
            ))
        
        pages = (total + size - 1) // size
        
        return ExecutionListResponse(
            executions=execution_responses,
            total=total,
            page=page,
            size=size,
            pages=pages
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取执行记录失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取失败"
        )

@router.get("/executions/{execution_id}", response_model=WorkflowExecutionResponse)
async def get_workflow_execution(
    execution_id: int,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    """获取单个执行记录"""
    try:
        stmt = select(WorkflowExecution).options(
            selectinload(WorkflowExecution.user),
            selectinload(WorkflowExecution.workflow)
        ).where(WorkflowExecution.id == execution_id)
        result = await db.execute(stmt)
        execution = result.scalar_one_or_none()
        
        if not execution:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="执行记录不存在"
            )
        
        # 权限检查
        if not execution.workflow.is_public and (not current_user or current_user.id != execution.user_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权访问此执行记录"
            )
        
        return WorkflowExecutionResponse(
            id=execution.id,
            workflow_id=execution.workflow_id,
            workflow_name=execution.workflow.name,
            input_data=execution.input_data,
            output_data=execution.output_data,
            parameters=execution.parameters,
            status=execution.status,
            progress=execution.progress,
            error_message=execution.error_message,
            started_at=execution.started_at,
            completed_at=execution.completed_at,
            execution_time=execution.execution_time,
            user_id=execution.user_id,
            username=execution.user.username
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取执行记录失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取失败"
        )

@router.post("/executions/{execution_id}/cancel")
async def cancel_workflow_execution(
    execution_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """取消工作流执行"""
    try:
        stmt = select(WorkflowExecution).where(WorkflowExecution.id == execution_id)
        result = await db.execute(stmt)
        execution = result.scalar_one_or_none()
        
        if not execution:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="执行记录不存在"
            )
        
        # 权限检查
        if current_user.id != execution.user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权取消此执行"
            )
        
        # 检查状态
        if execution.status not in [ExecutionStatus.PENDING.value, ExecutionStatus.RUNNING.value]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="只能取消待执行或正在执行的任务"
            )
        
        # 更新状态
        execution.status = ExecutionStatus.CANCELLED.value
        execution.completed_at = datetime.utcnow()
        
        await db.commit()
        
        # 通知任务管理器取消任务
        if execution.task_id:
            try:
                from app.core.celery_app import celery_app, revoke_task
                # 撤销Celery任务
                revoke_success = revoke_task(execution.task_id, terminate=True)
                if revoke_success:
                    logger.info(f"Celery任务已撤销: {execution.task_id}")
                else:
                    logger.warning(f"撤销Celery任务失败: {execution.task_id}")
            except Exception as e:
                logger.error(f"撤销任务时发生错误: {e}")
        
        logger.info(f"工作流执行已取消: {execution_id} by {current_user.username}")
        
        return {"message": "取消成功"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"取消执行失败: {e}")
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="取消失败"
        )