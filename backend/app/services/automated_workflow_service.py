"""
自动化图像搜索+增强工作流服务
整合多引擎搜索和Topaz增强为一个自动化流水线
"""
import asyncio
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.workflow import (
    WorkflowModel, WorkflowStatus, WorkflowStep, 
    ImageModel, WorkflowResultModel
)
from .multi_engine_search import MultiEngineSearchService
from .topaz_service import TopazService
# from .image_service import ImageService

logger = logging.getLogger(__name__)

class AutomatedWorkflowService:
    """自动化图像搜索增强工作流服务"""
    
    def __init__(self):
        self.search_service = MultiEngineSearchService()
        self.topaz_service = TopazService()
        # self.image_service = ImageService()
        
        # 工作流步骤映射（仅包含实现的步骤）
        self.step_map = {
            WorkflowStep.ANALYSIS: self._step_analysis,
            "MULTI_SEARCH": self._step_multi_search,
            "RESULT_DISPLAY": self._step_result_display,
            "AI_ENHANCE": self._step_ai_enhance,
            WorkflowStep.COMPLETED: self._step_completed
        }
    
    async def _get_image_info_simple(self, image_path: str) -> Dict[str, Any]:
        """简单的图像信息获取方法"""
        try:
            from PIL import Image
            import os
            
            # 获取文件基本信息
            file_stat = os.stat(image_path)
            file_size = file_stat.st_size
            
            # 获取图像尺寸
            with Image.open(image_path) as img:
                width, height = img.size
                format_name = img.format
                
            return {
                "file_size": file_size,
                "mime_type": f"image/{format_name.lower() if format_name else 'jpeg'}",
                "width": width,
                "height": height,
                "format": format_name or "JPEG"
            }
        except Exception as e:
            logger.warning(f"获取图像信息失败: {e}")
            return {
                "file_size": 0,
                "mime_type": "image/jpeg",
                "width": None,
                "height": None,
                "format": "JPEG"
            }
    
    def create_workflow(self, db: Session, user_id: str = None, 
                            options: Dict[str, Any] = None) -> Dict[str, Any]:
        """创建新的自动化工作流"""
        try:
            # 创建工作流记录
            workflow = WorkflowModel(
                user_id=user_id,
                status=WorkflowStatus.IDLE,
                current_step=WorkflowStep.UPLOAD,
                progress=0.0,
                options=options or {
                    "enable_google_search": True,
                    "enable_topaz_enhancement": True,
                    "enhancement_scale": 2.0,
                    "search_limit": 20,
                    "search_engines": ["google_lens", "bing_visual", "tineye"],
                    "search_mode": "parallel"
                }
            )
            
            db.add(workflow)
            db.commit()
            db.refresh(workflow)
            
            logger.info(f"创建自动化工作流: {workflow.id}")
            
            return {
                "success": True,
                "workflow_id": workflow.id,
                "status": workflow.status,
                "current_step": workflow.current_step,
                "message": "自动化工作流已创建"
            }
            
        except Exception as e:
            logger.error(f"创建工作流失败: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def start_workflow(self, workflow_id: str, 
                           image_path: str) -> Dict[str, Any]:
        """启动自动化工作流"""
        try:
            db = next(get_db())
            workflow = db.query(WorkflowModel).filter(
                WorkflowModel.id == workflow_id
            ).first()
            
            if not workflow:
                return {"success": False, "error": "工作流不存在"}
            
            # 更新工作流状态
            workflow.status = WorkflowStatus.PROCESSING
            workflow.started_at = datetime.utcnow()
            workflow.current_step = WorkflowStep.ANALYSIS
            workflow.progress = 10.0
            db.commit()
            
            # 异步执行工作流
            asyncio.create_task(self._execute_workflow(workflow_id, image_path))
            
            return {
                "success": True,
                "workflow_id": workflow_id,
                "status": WorkflowStatus.PROCESSING,
                "message": "自动化工作流已启动"
            }
            
        except Exception as e:
            logger.error(f"启动工作流失败: {e}")
            return {"success": False, "error": str(e)}
    
    async def _execute_workflow(self, workflow_id: str, image_path: str):
        """执行完整的自动化工作流"""
        db = next(get_db())
        workflow = db.query(WorkflowModel).filter(
            WorkflowModel.id == workflow_id
        ).first()
        
        if not workflow:
            logger.error(f"工作流不存在: {workflow_id}")
            return
        
        try:
            # 步骤1: 图像分析
            await self._update_workflow_progress(workflow_id, "ANALYSIS", 20.0)
            analysis_result = await self._step_analysis(workflow_id, image_path)
            
            if not analysis_result["success"]:
                await self._mark_workflow_error(workflow_id, analysis_result["error"])
                return
            
            # 步骤2: 多引擎搜索
            await self._update_workflow_progress(workflow_id, "MULTI_SEARCH", 40.0)
            search_result = await self._step_multi_search(workflow_id, image_path)
            
            if not search_result["success"]:
                await self._mark_workflow_error(workflow_id, search_result["error"])
                return
            
            # 步骤3: 等待用户选择最佳图像
            await self._update_workflow_progress(workflow_id, "RESULT_DISPLAY", 60.0)
            await self._step_result_display(workflow_id, search_result["results"])
            
            logger.info(f"工作流 {workflow_id} 进入等待用户选择阶段")
            
        except Exception as e:
            logger.error(f"执行工作流失败 {workflow_id}: {e}")
            await self._mark_workflow_error(workflow_id, str(e))
    
    async def user_select_image(self, workflow_id: str, 
                              selected_image_url: str) -> Dict[str, Any]:
        """用户选择最佳图像后继续工作流"""
        try:
            db = next(get_db())
            workflow = db.query(WorkflowModel).filter(
                WorkflowModel.id == workflow_id
            ).first()
            
            if not workflow:
                return {"success": False, "error": "工作流不存在"}
            
            # 继续执行增强步骤
            await self._update_workflow_progress(workflow_id, "AI_ENHANCE", 80.0)
            enhance_result = await self._step_ai_enhance(workflow_id, selected_image_url)
            
            if enhance_result["success"]:
                await self._update_workflow_progress(workflow_id, "COMPLETED", 100.0)
                await self._step_completed(workflow_id, enhance_result)
                return {
                    "success": True,
                    "enhanced_image_path": enhance_result["enhanced_image_path"],
                    "message": "图像增强完成"
                }
            else:
                await self._mark_workflow_error(workflow_id, enhance_result["error"])
                return {"success": False, "error": enhance_result["error"]}
                
        except Exception as e:
            logger.error(f"用户选择图像处理失败: {e}")
            await self._mark_workflow_error(workflow_id, str(e))
            return {"success": False, "error": str(e)}
    
    async def _step_analysis(self, workflow_id: str, image_path: str) -> Dict[str, Any]:
        """图像分析步骤"""
        try:
            logger.info(f"工作流 {workflow_id}: 开始图像分析")
            
            # 分析图像基本信息
            image_info = await self._get_image_info_simple(image_path)
            
            # 保存图像记录
            db = next(get_db())
            workflow = db.query(WorkflowModel).filter(
                WorkflowModel.id == workflow_id
            ).first()
            
            image_record = ImageModel(
                workflow_id=workflow_id,
                filename=Path(image_path).name,
                original_filename=Path(image_path).name,
                file_path=image_path,
                file_size=image_info.get("file_size", 0),
                mime_type=image_info.get("mime_type", "image/jpeg"),
                width=image_info.get("width"),
                height=image_info.get("height"),
                format=image_info.get("format"),
                image_metadata=image_info
            )
            
            db.add(image_record)
            db.commit()
            
            return {
                "success": True,
                "image_info": image_info,
                "message": "图像分析完成"
            }
            
        except Exception as e:
            logger.error(f"图像分析失败: {e}")
            return {"success": False, "error": str(e)}
    
    async def _step_multi_search(self, workflow_id: str, image_path: str) -> Dict[str, Any]:
        """多引擎搜索步骤"""
        try:
            logger.info(f"工作流 {workflow_id}: 开始多引擎搜索")
            
            # 获取工作流配置
            db = next(get_db())
            workflow = db.query(WorkflowModel).filter(
                WorkflowModel.id == workflow_id
            ).first()
            
            options = workflow.options or {}
            search_engines = options.get("search_engines", ["google_lens", "bing_visual", "tineye"])
            search_mode = options.get("search_mode", "parallel")
            
            # 执行搜索
            search_result = await self.search_service.search_by_image(
                image_path=image_path,
                engines=search_engines,
                search_mode=search_mode
            )
            
            if search_result["success"]:
                # 保存搜索结果
                results_record = WorkflowResultModel(
                    workflow_id=workflow_id,
                    search_query=f"image_search_{Path(image_path).name}",
                    search_results=search_result["results"][:20],  # 限制20个结果
                    search_total_results=search_result["results_count"],
                    search_processing_time=search_result["search_time"]
                )
                
                db.add(results_record)
                db.commit()
                
                return {
                    "success": True,
                    "results": search_result["results"][:20],
                    "total_results": search_result["results_count"],
                    "processing_time": search_result["search_time"],
                    "message": f"搜索完成，找到 {len(search_result['results'])} 个结果"
                }
            else:
                return {"success": False, "error": search_result.get("error", "搜索失败")}
                
        except Exception as e:
            logger.error(f"多引擎搜索失败: {e}")
            return {"success": False, "error": str(e)}
    
    async def _step_result_display(self, workflow_id: str, results: List[Dict]) -> Dict[str, Any]:
        """结果展示步骤"""
        try:
            logger.info(f"工作流 {workflow_id}: 展示搜索结果")
            
            # 更新工作流状态为等待用户选择
            db = next(get_db())
            workflow = db.query(WorkflowModel).filter(
                WorkflowModel.id == workflow_id
            ).first()
            
            workflow.current_step = "RESULT_DISPLAY"
            workflow.status = WorkflowStatus.PAUSED  # 暂停等待用户选择
            db.commit()
            
            return {
                "success": True,
                "results": results,
                "message": "请选择要增强的图像"
            }
            
        except Exception as e:
            logger.error(f"结果展示步骤失败: {e}")
            return {"success": False, "error": str(e)}
    
    async def _step_ai_enhance(self, workflow_id: str, image_url: str) -> Dict[str, Any]:
        """AI增强步骤"""
        try:
            logger.info(f"工作流 {workflow_id}: 开始AI增强")
            
            # 下载选中的图像
            temp_dir = Path("storage/temp")
            temp_dir.mkdir(parents=True, exist_ok=True)
            
            input_path = temp_dir / f"selected_{workflow_id}.jpg"
            
            # 下载图像
            import aiohttp
            async with aiohttp.ClientSession() as session:
                async with session.get(image_url) as response:
                    if response.status == 200:
                        with open(input_path, 'wb') as f:
                            f.write(await response.read())
                    else:
                        return {"success": False, "error": "下载选中图像失败"}
            
            # 准备输出路径
            enhanced_dir = Path("storage/enhanced")
            enhanced_dir.mkdir(parents=True, exist_ok=True)
            output_path = enhanced_dir / f"enhanced_{workflow_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
            
            # 获取工作流配置
            db = next(get_db())
            workflow = db.query(WorkflowModel).filter(
                WorkflowModel.id == workflow_id
            ).first()
            
            options = workflow.options or {}
            scale = options.get("enhancement_scale", 2.0)
            
            # 执行增强
            enhance_result = await self.topaz_service.enhance_image(
                input_path=str(input_path),
                output_path=str(output_path),
                scale=int(scale)
            )
            
            if enhance_result["success"]:
                # 更新结果记录
                results_record = db.query(WorkflowResultModel).filter(
                    WorkflowResultModel.workflow_id == workflow_id
                ).first()
                
                if results_record:
                    results_record.enhanced_image_path = str(output_path)
                    results_record.enhancement_scale = scale
                    results_record.enhancement_processing_time = enhance_result.get("processing_time", 0)
                    results_record.enhancement_settings = {
                        "scale": scale,
                        "input_url": image_url,
                        "model": "Standard"
                    }
                    db.commit()
                
                return {
                    "success": True,
                    "enhanced_image_path": str(output_path),
                    "processing_time": enhance_result.get("processing_time", 0),
                    "message": "图像增强完成"
                }
            else:
                return {"success": False, "error": enhance_result.get("error", "增强失败")}
                
        except Exception as e:
            logger.error(f"AI增强失败: {e}")
            return {"success": False, "error": str(e)}
    
    async def _step_completed(self, workflow_id: str, enhance_result: Dict[str, Any]):
        """工作流完成步骤"""
        try:
            db = next(get_db())
            workflow = db.query(WorkflowModel).filter(
                WorkflowModel.id == workflow_id
            ).first()
            
            workflow.status = WorkflowStatus.COMPLETED
            workflow.current_step = WorkflowStep.COMPLETED
            workflow.progress = 100.0
            workflow.completed_at = datetime.utcnow()
            db.commit()
            
            logger.info(f"工作流 {workflow_id} 已完成")
            
        except Exception as e:
            logger.error(f"完成工作流步骤失败: {e}")
    
    async def _update_workflow_progress(self, workflow_id: str, 
                                      step: str, progress: float):
        """更新工作流进度"""
        try:
            db = next(get_db())
            workflow = db.query(WorkflowModel).filter(
                WorkflowModel.id == workflow_id
            ).first()
            
            if workflow:
                workflow.current_step = step
                workflow.progress = progress
                workflow.updated_at = datetime.utcnow()
                db.commit()
                
        except Exception as e:
            logger.error(f"更新工作流进度失败: {e}")
    
    async def _mark_workflow_error(self, workflow_id: str, error_message: str):
        """标记工作流错误"""
        try:
            db = next(get_db())
            workflow = db.query(WorkflowModel).filter(
                WorkflowModel.id == workflow_id
            ).first()
            
            if workflow:
                workflow.status = WorkflowStatus.ERROR
                workflow.error_message = error_message
                workflow.updated_at = datetime.utcnow()
                db.commit()
                
        except Exception as e:
            logger.error(f"标记工作流错误失败: {e}")
    
    async def get_workflow_status(self, workflow_id: str) -> Dict[str, Any]:
        """获取工作流状态"""
        try:
            db = next(get_db())
            workflow = db.query(WorkflowModel).filter(
                WorkflowModel.id == workflow_id
            ).first()
            
            if not workflow:
                return {"success": False, "error": "工作流不存在"}
            
            # 获取关联的结果
            results = db.query(WorkflowResultModel).filter(
                WorkflowResultModel.workflow_id == workflow_id
            ).first()
            
            return {
                "success": True,
                "workflow_id": workflow.id,
                "status": workflow.status,
                "current_step": workflow.current_step,
                "progress": workflow.progress,
                "error_message": workflow.error_message,
                "created_at": workflow.created_at.isoformat() if workflow.created_at else None,
                "started_at": workflow.started_at.isoformat() if workflow.started_at else None,
                "completed_at": workflow.completed_at.isoformat() if workflow.completed_at else None,
                "search_results": results.search_results if results else None,
                "enhanced_image_path": results.enhanced_image_path if results else None
            }
            
        except Exception as e:
            logger.error(f"获取工作流状态失败: {e}")
            return {"success": False, "error": str(e)}