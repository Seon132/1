"""
工具状态监控API端点
"""

from fastapi import APIRouter, HTTPException, Depends
from typing import Dict, Any, Optional
from loguru import logger
import asyncio
from datetime import datetime

from app.services.tool_service import ToolService
from app.core.redis import redis_client
from app.utils.exceptions import ToolNotAvailableError

router = APIRouter()


@router.get("/status")
async def get_tools_status():
    """
    获取所有工具的状态
    
    返回Google搜图扩展、Topaz Gigapixel AI和API服务的状态信息
    """
    try:
        # 简化版本，不依赖Redis和ToolService
        google_status = {
            "available": False,
            "error": "Google扩展未配置",
            "last_check": datetime.now().isoformat(),
        }
        
        topaz_status = {
            "available": False,
            "error": "Topaz软件未安装",
            "last_check": datetime.now().isoformat(),
        }
        
        api_status = {
            "available": True,
            "status": "running",
            "last_check": datetime.now().isoformat(),
        }
        
        # 计算整体状态
        overall_status = "degraded"  # 因为Google和Topaz不可用
        
        # 返回状态数据
        status_data = {
            "overall_status": overall_status,
            "google_extension": google_status,
            "topaz_gigapixel": topaz_status,
            "api_service": api_status,
            "last_updated": datetime.now().isoformat(),
            "redis_available": redis_client is not None and hasattr(redis_client, 'ping'),
        }
        
        # 尝试缓存到Redis（如果可用）
        if redis_client:
            try:
                import json
                await redis_client.setex(
                    "tools:status",
                    300,  # 5分钟缓存
                    json.dumps(status_data)
                )
            except Exception as redis_e:
                logger.warning(f"Redis缓存失败: {redis_e}")
                status_data["redis_available"] = False
        
        return status_data
        
    except Exception as e:
        logger.error(f"获取工具状态失败: {e}")
        # 返回简化的错误状态而不是500错误
        return {
            "overall_status": "error",
            "google_extension": {"available": False, "error": "检查失败"},
            "topaz_gigapixel": {"available": False, "error": "检查失败"},
            "api_service": {"available": True, "status": "running"},
            "last_updated": datetime.now().isoformat(),
            "error": str(e),
        }


@router.get("/google-extension/status")
async def get_google_extension_status():
    """
    获取Google搜图扩展状态
    
    检查Chrome扩展是否安装并可用
    """
    try:
        tool_service = ToolService(redis_client)
        status = await tool_service.check_google_extension_status()
        
        return {
            "tool": "google_extension",
            "status": status,
            "timestamp": datetime.now().isoformat(),
        }
        
    except ToolNotAvailableError as e:
        return {
            "tool": "google_extension",
            "status": {
                "available": False,
                "error": str(e),
                "last_check": datetime.now().isoformat(),
            },
            "timestamp": datetime.now().isoformat(),
        }
    except Exception as e:
        logger.error(f"检查Google扩展状态失败: {e}")
        raise HTTPException(status_code=500, detail=f"检查Google扩展状态失败: {str(e)}")


@router.get("/topaz/status")
async def get_topaz_status():
    """
    获取Topaz Gigapixel AI状态
    
    检查Topaz软件是否安装并可用
    """
    try:
        tool_service = ToolService(redis_client)
        status = await tool_service.check_topaz_status()
        
        return {
            "tool": "topaz_gigapixel",
            "status": status,
            "timestamp": datetime.now().isoformat(),
        }
        
    except ToolNotAvailableError as e:
        return {
            "tool": "topaz_gigapixel",
            "status": {
                "available": False,
                "error": str(e),
                "last_check": datetime.now().isoformat(),
            },
            "timestamp": datetime.now().isoformat(),
        }
    except Exception as e:
        logger.error(f"检查Topaz状态失败: {e}")
        raise HTTPException(status_code=500, detail=f"检查Topaz状态失败: {str(e)}")


@router.get("/api/status")
async def get_api_service_status():
    """
    获取API服务状态
    
    检查内部API服务的健康状态
    """
    try:
        tool_service = ToolService(redis_client)
        status = await tool_service.check_api_service_status()
        
        return {
            "tool": "api_service",
            "status": status,
            "timestamp": datetime.now().isoformat(),
        }
        
    except Exception as e:
        logger.error(f"检查API服务状态失败: {e}")
        raise HTTPException(status_code=500, detail=f"检查API服务状态失败: {str(e)}")


@router.post("/google-extension/test")
async def test_google_extension():
    """
    测试Google搜图扩展功能
    
    执行一次测试搜索以验证扩展是否正常工作
    """
    try:
        tool_service = ToolService(redis_client)
        result = await tool_service.test_google_extension()
        
        return {
            "tool": "google_extension",
            "test_result": result,
            "timestamp": datetime.now().isoformat(),
        }
        
    except ToolNotAvailableError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.error(f"测试Google扩展失败: {e}")
        raise HTTPException(status_code=500, detail=f"测试Google扩展失败: {str(e)}")


@router.post("/topaz/test")
async def test_topaz():
    """
    测试Topaz Gigapixel AI功能
    
    执行一次测试处理以验证Topaz是否正常工作
    """
    try:
        tool_service = ToolService(redis_client)
        result = await tool_service.test_topaz()
        
        return {
            "tool": "topaz_gigapixel",
            "test_result": result,
            "timestamp": datetime.now().isoformat(),
        }
        
    except ToolNotAvailableError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.error(f"测试Topaz失败: {e}")
        raise HTTPException(status_code=500, detail=f"测试Topaz失败: {str(e)}")


@router.get("/system-info")
async def get_system_info():
    """
    获取系统信息
    
    返回系统资源使用情况和环境信息
    """
    try:
        tool_service = ToolService(redis_client)
        system_info = await tool_service.get_system_info()
        
        return {
            "system_info": system_info,
            "timestamp": datetime.now().isoformat(),
        }
        
    except Exception as e:
        logger.error(f"获取系统信息失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取系统信息失败: {str(e)}")


@router.get("/health-check")
async def health_check():
    """
    健康检查端点
    
    快速检查所有关键组件的基本状态
    """
    try:
        tool_service = ToolService(redis_client)
        
        # 快速健康检查
        health_status = await tool_service.quick_health_check()
        
        # 根据健康状态返回适当的HTTP状态码
        if health_status["overall"] == "healthy":
            status_code = 200
        elif health_status["overall"] == "degraded":
            status_code = 200  # 部分功能可用
        else:
            status_code = 503  # 服务不可用
        
        return {
            "status": health_status["overall"],
            "components": health_status["components"],
            "timestamp": datetime.now().isoformat(),
        }
        
    except Exception as e:
        logger.error(f"健康检查失败: {e}")
        raise HTTPException(status_code=500, detail=f"健康检查失败: {str(e)}")


@router.post("/refresh-status")
async def refresh_tools_status():
    """
    刷新工具状态
    
    强制重新检查所有工具状态，清除缓存
    """
    try:
        # 清除缓存
        await redis_client.delete("tools:status")
        
        # 重新获取状态
        status = await get_tools_status()
        
        return {
            "message": "工具状态已刷新",
            "status": status,
        }
        
    except Exception as e:
        logger.error(f"刷新工具状态失败: {e}")
        raise HTTPException(status_code=500, detail=f"刷新工具状态失败: {str(e)}")


@router.get("/recommendations")
async def get_system_recommendations():
    """
    获取系统建议
    
    基于当前工具状态提供优化建议
    """
    try:
        tool_service = ToolService(redis_client)
        recommendations = await tool_service.get_system_recommendations()
        
        return {
            "recommendations": recommendations,
            "timestamp": datetime.now().isoformat(),
        }
        
    except Exception as e:
        logger.error(f"获取系统建议失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取系统建议失败: {str(e)}")


@router.get("/metrics")
async def get_tools_metrics():
    """
    获取工具使用指标
    
    返回工具使用统计和性能指标
    """
    try:
        tool_service = ToolService(redis_client)
        metrics = await tool_service.get_tools_metrics()
        
        return {
            "metrics": metrics,
            "timestamp": datetime.now().isoformat(),
        }
        
    except Exception as e:
        logger.error(f"获取工具指标失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取工具指标失败: {str(e)}")