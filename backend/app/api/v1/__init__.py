"""
API v1 路由模块 - 已禁用以避免与同步路由冲突
"""

# 禁用所有v1异步路由，使用主应用中的同步路由
# from fastapi import APIRouter
# from app.api.v1.endpoints import upload, tools, health
# from app.api.v1.endpoints import workflow_simple as workflow
# from app.api import auth

# 创建空的API路由器以保持兼容性
from fastapi import APIRouter
api_router = APIRouter()

# 所有路由已禁用
# api_router.include_router(health.router, prefix="/health", tags=["健康检查"])
# api_router.include_router(auth.router, prefix="/auth", tags=["认证"])
# api_router.include_router(upload.router, prefix="/upload", tags=["文件上传"])
# api_router.include_router(workflow.router, prefix="/workflow", tags=["工作流管理"])
# api_router.include_router(tools.router, prefix="/tools", tags=["工具状态"])
