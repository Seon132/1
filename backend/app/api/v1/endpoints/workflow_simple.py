"""
简化的工作流API端点 - 返回mock数据避免数据库错误
"""

from fastapi import APIRouter, Query
from typing import Optional
from datetime import datetime

router = APIRouter()


@router.get("/list")
async def list_workflows(
    page: int = Query(1, ge=1, description="页码"),
    limit: int = Query(10, ge=1, le=100, description="每页数量"),
    status: Optional[str] = Query(None, description="状态筛选"),
    user_id: Optional[str] = Query(None, description="用户ID筛选"),
):
    """
    获取工作流列表 - 简化版本
    
    - **page**: 页码（从1开始）
    - **limit**: 每页数量（1-100）
    - **status**: 状态筛选
    - **user_id**: 用户ID筛选
    """
    # 使用真实数据库查询替换mock数据
    try:
        from sqlalchemy import select, func
        from app.db.session import AsyncSessionLocal
        from app.db.models import Workflow, User
        from sqlalchemy.orm import selectinload
        
        async with AsyncSessionLocal() as db:
            # 构建查询
            query = select(Workflow).options(selectinload(Workflow.user))
            
            # 用户过滤
            if user_id:
                query = query.where(Workflow.user_id == user_id)
            
            # 分页
            offset = (page - 1) * limit
            paginated_query = query.offset(offset).limit(limit).order_by(Workflow.created_at.desc())
            
            # 执行查询
            result = await db.execute(paginated_query)
            workflows = result.scalars().all()
            
            # 获取总数
            count_query = select(func.count(Workflow.id))
            if user_id:
                count_query = count_query.where(Workflow.user_id == user_id)
            
            total_result = await db.execute(count_query)
            total = total_result.scalar() or 0
            
            # 构建响应数据
            workflow_list = []
            for workflow in workflows:
                workflow_data = {
                    "workflow_id": str(workflow.id),
                    "name": workflow.name,
                    "description": workflow.description,
                    "status": workflow.status,
                    "current_step": workflow.current_step,
                    "progress": workflow.progress,
                    "created_at": workflow.created_at.isoformat() if workflow.created_at else None,
                    "updated_at": workflow.updated_at.isoformat() if workflow.updated_at else None,
                    "started_at": workflow.started_at.isoformat() if workflow.started_at else None,
                    "completed_at": workflow.completed_at.isoformat() if workflow.completed_at else None,
                    "user_id": str(workflow.user_id) if workflow.user_id else None,
                    "user": {
                        "id": str(workflow.user.id),
                        "username": workflow.user.username
                    } if workflow.user else None,
                    "config": workflow.config,
                    "results": workflow.results,
                    "error_message": workflow.error_message
                }
                workflow_list.append(workflow_data)
            
            return {
                "workflows": workflow_list,
                "total": total,
                "page": page,
                "limit": limit,
                "has_next": total > page * limit,
                "has_prev": page > 1,
                "notice": "数据来自PostgreSQL数据库"
            }
            
    except Exception as e:
        # 数据库连接失败时的降级处理
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"工作流数据库查询失败，返回示例数据: {e}")
        
        # 返回示例数据作为降级方案
        mock_workflows = []
        if page == 1:
            mock_workflows = [
                {
                    "workflow_id": "demo_workflow_1",
                    "name": "示例工作流",
                    "description": "这是一个示例工作流",
                    "status": "completed",
                    "current_step": "completed",
                    "progress": 100,
                    "created_at": datetime.now().isoformat(),
                    "updated_at": datetime.now().isoformat(),
                    "user_id": user_id or "demo_user",
                    "config": {"demo": True},
                    "results": {"status": "demo"}
                }
            ]
        
        total = len(mock_workflows) if page == 1 else 0
        
        return {
            "workflows": mock_workflows,
            "total": total,
            "page": page,
            "limit": limit,
            "has_next": False,
            "has_prev": page > 1,
            "notice": "数据库连接失败，显示示例数据。请检查PostgreSQL连接。"
        }


@router.get("/{workflow_id}")
async def get_workflow(workflow_id: str):
    """
    获取工作流详情 - 简化版本
    """
    return {
        "workflow_id": workflow_id,
        "status": "completed",
        "progress": 100,
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat(),
        "user_id": "demo_user",
        "original_image_path": "/demo/original.jpg",
        "enhanced_image_path": "/demo/enhanced.jpg",
        "notice": "当前为示例数据，完整功能需要数据库支持"
    }


@router.post("/start")
async def start_workflow():
    """
    启动工作流 - 简化版本
    """
    return {
        "message": "工作流功能暂时不可用",
        "status": "disabled",
        "notice": "需要完整的数据库和Redis支持"
    }


@router.get("/{workflow_id}/status")
async def get_workflow_status(workflow_id: str):
    """
    获取工作流状态 - 简化版本
    """
    return {
        "workflow_id": workflow_id,
        "status": "completed",
        "progress": 100,
        "current_step": "completed",
        "created_at": datetime.now().isoformat(),
        "notice": "当前为示例数据"
    }
