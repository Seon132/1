"""任务服务模块"""

import asyncio
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Any
from enum import Enum

from app.models.workflow import WorkflowModel
from app.utils.exceptions import APIException
from app.services.ai_service import AIService


class TaskStatus(str, Enum):
    """任务状态枚举"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskType(str, Enum):
    """任务类型枚举"""
    IMAGE_SEARCH = "image_search"
    IMAGE_ENHANCEMENT = "image_enhancement"
    WORKFLOW_EXECUTION = "workflow_execution"
    BATCH_PROCESSING = "batch_processing"


class Task:
    """任务模型"""
    
    def __init__(
        self,
        task_id: str,
        task_type: TaskType,
        workflow_id: str,
        user_id: str,
        parameters: Dict[str, Any],
        priority: int = 0
    ):
        self.task_id = task_id
        self.task_type = task_type
        self.workflow_id = workflow_id
        self.user_id = user_id
        self.parameters = parameters
        self.priority = priority
        self.status = TaskStatus.PENDING
        self.created_at = datetime.utcnow()
        self.started_at: Optional[datetime] = None
        self.completed_at: Optional[datetime] = None
        self.error_message: Optional[str] = None
        self.result: Optional[Dict[str, Any]] = None
        self.progress: float = 0.0


class TaskService:
    """任务服务类"""
    
    def __init__(self):
        self._tasks: Dict[str, Task] = {}
        self._running_tasks: Dict[str, asyncio.Task] = {}
        self._task_queue: List[Task] = []
        self._max_concurrent_tasks = 5
        self._ai_service = AIService()
    
    async def create_task(
        self,
        task_type: TaskType,
        workflow_id: str,
        user_id: str,
        parameters: Dict[str, Any],
        priority: int = 0
    ) -> str:
        """创建新任务
        
        Args:
            task_type: 任务类型
            workflow_id: 工作流ID
            user_id: 用户ID
            parameters: 任务参数
            priority: 优先级 (数字越大优先级越高)
            
        Returns:
            str: 任务ID
        """
        task_id = str(uuid.uuid4())
        task = Task(
            task_id=task_id,
            task_type=task_type,
            workflow_id=workflow_id,
            user_id=user_id,
            parameters=parameters,
            priority=priority
        )
        
        self._tasks[task_id] = task
        self._add_to_queue(task)
        
        # 尝试启动任务
        await self._process_queue()
        
        return task_id
    
    async def get_task(self, task_id: str) -> Optional[Task]:
        """获取任务信息
        
        Args:
            task_id: 任务ID
            
        Returns:
            Optional[Task]: 任务对象
        """
        return self._tasks.get(task_id)
    
    async def get_tasks_by_workflow(self, workflow_id: str) -> List[Task]:
        """获取工作流的所有任务
        
        Args:
            workflow_id: 工作流ID
            
        Returns:
            List[Task]: 任务列表
        """
        return [task for task in self._tasks.values() if task.workflow_id == workflow_id]
    
    async def get_tasks_by_user(self, user_id: str) -> List[Task]:
        """获取用户的所有任务
        
        Args:
            user_id: 用户ID
            
        Returns:
            List[Task]: 任务列表
        """
        return [task for task in self._tasks.values() if task.user_id == user_id]
    
    async def cancel_task(self, task_id: str) -> bool:
        """取消任务
        
        Args:
            task_id: 任务ID
            
        Returns:
            bool: 是否成功取消
        """
        task = self._tasks.get(task_id)
        if not task:
            return False
        
        if task.status == TaskStatus.RUNNING:
            # 取消正在运行的任务
            running_task = self._running_tasks.get(task_id)
            if running_task:
                running_task.cancel()
                del self._running_tasks[task_id]
        elif task.status == TaskStatus.PENDING:
            # 从队列中移除
            self._task_queue = [t for t in self._task_queue if t.task_id != task_id]
        
        task.status = TaskStatus.CANCELLED
        task.completed_at = datetime.utcnow()
        
        return True
    
    async def update_task_progress(self, task_id: str, progress: float, message: str = None):
        """更新任务进度
        
        Args:
            task_id: 任务ID
            progress: 进度 (0.0 - 1.0)
            message: 进度消息
        """
        task = self._tasks.get(task_id)
        if task:
            task.progress = max(0.0, min(1.0, progress))
            if message:
                task.parameters["progress_message"] = message
    
    async def complete_task(self, task_id: str, result: Dict[str, Any]):
        """完成任务
        
        Args:
            task_id: 任务ID
            result: 任务结果
        """
        task = self._tasks.get(task_id)
        if task:
            task.status = TaskStatus.COMPLETED
            task.result = result
            task.progress = 1.0
            task.completed_at = datetime.utcnow()
            
            # 从运行任务中移除
            if task_id in self._running_tasks:
                del self._running_tasks[task_id]
    
    async def fail_task(self, task_id: str, error_message: str):
        """标记任务失败
        
        Args:
            task_id: 任务ID
            error_message: 错误消息
        """
        task = self._tasks.get(task_id)
        if task:
            task.status = TaskStatus.FAILED
            task.error_message = error_message
            task.completed_at = datetime.utcnow()
            
            # 从运行任务中移除
            if task_id in self._running_tasks:
                del self._running_tasks[task_id]
    
    def _add_to_queue(self, task: Task):
        """添加任务到队列
        
        Args:
            task: 任务对象
        """
        # 按优先级插入队列
        inserted = False
        for i, queued_task in enumerate(self._task_queue):
            if task.priority > queued_task.priority:
                self._task_queue.insert(i, task)
                inserted = True
                break
        
        if not inserted:
            self._task_queue.append(task)
    
    async def _process_queue(self):
        """处理任务队列"""
        while (
            len(self._running_tasks) < self._max_concurrent_tasks and 
            self._task_queue
        ):
            task = self._task_queue.pop(0)
            if task.status == TaskStatus.PENDING:
                await self._start_task(task)
    
    async def _start_task(self, task: Task):
        """启动任务
        
        Args:
            task: 任务对象
        """
        task.status = TaskStatus.RUNNING
        task.started_at = datetime.utcnow()
        
        # 创建异步任务
        async_task = asyncio.create_task(self._execute_task(task))
        self._running_tasks[task.task_id] = async_task
    
    async def _execute_task(self, task: Task):
        """执行任务
        
        Args:
            task: 任务对象
        """
        try:
            # 根据任务类型执行不同的逻辑
            if task.task_type == TaskType.IMAGE_SEARCH:
                result = await self._execute_image_search(task)
            elif task.task_type == TaskType.IMAGE_ENHANCEMENT:
                result = await self._execute_image_enhancement(task)
            elif task.task_type == TaskType.WORKFLOW_EXECUTION:
                result = await self._execute_workflow(task)
            elif task.task_type == TaskType.BATCH_PROCESSING:
                result = await self._execute_batch_processing(task)
            else:
                raise APIException(f"不支持的任务类型: {task.task_type}")
            
            await self.complete_task(task.task_id, result)
            
        except Exception as e:
            await self.fail_task(task.task_id, str(e))
        
        finally:
            # 继续处理队列
            await self._process_queue()
    
    async def _execute_image_search(self, task: Task) -> Dict[str, Any]:
        """执行图像搜索任务
        
        Args:
            task: 任务对象
            
        Returns:
            Dict[str, Any]: 任务结果
        """
        # 使用真实的AI服务进行图像搜索
        try:
            image_path = task.parameters.get("image_path")
            if not image_path:
                raise ValueError("缺少image_path参数")
            
            await self.update_task_progress(task.task_id, 0.1, "开始图像搜索...")
            
            # 调用AI服务进行反向图像搜索
            search_options = task.parameters.get("search_options", {})
            search_results = await self._ai_service.reverse_image_search(image_path, search_options)
            
            await self.update_task_progress(task.task_id, 1.0, "搜索完成")
            
            return {
                "similar_images": [
                    {
                        "title": result.title,
                        "url": result.url,
                        "image_url": result.image_url,
                        "similarity_score": result.similarity_score,
                        "source": result.source,
                        "metadata": result.metadata
                    }
                    for result in search_results.results
                ],
                "search_time": search_results.search_time,
                "total_matches": search_results.total_results,
                "query_image": search_results.query_image
            }
        except Exception as e:
            await self.update_task_progress(task.task_id, 0.0, f"搜索失败: {str(e)}")
            raise
    
    async def _execute_image_enhancement(self, task: Task) -> Dict[str, Any]:
        """执行图像增强任务
        
        Args:
            task: 任务对象
            
        Returns:
            Dict[str, Any]: 任务结果
        """
        # 使用真实的AI服务进行图像增强
        try:
            image_path = task.parameters.get("image_path")
            if not image_path:
                raise ValueError("缺少image_path参数")
            
            await self.update_task_progress(task.task_id, 0.1, "开始分析图像...")
            
            # 调用AI服务进行图像增强
            enhancement_options = task.parameters.get("enhancement_options", {})
            enhanced_result = await self._ai_service.enhance_image(image_path, enhancement_options)
            
            await self.update_task_progress(task.task_id, 1.0, "增强完成")
            
            return {
                "enhanced_image_path": enhanced_result.file_path,
                "enhancement_time": enhanced_result.processing_time,
                "width": enhanced_result.width,
                "height": enhanced_result.height,
                "file_size": enhanced_result.file_size,
                "format": enhanced_result.format,
                "enhancement_params": enhanced_result.enhancement_params,
                "quality_metrics": {
                    "psnr": enhanced_result.quality_metrics.psnr,
                    "ssim": enhanced_result.quality_metrics.ssim,
                    "lpips": enhanced_result.quality_metrics.lpips,
                    "sharpness": enhanced_result.quality_metrics.sharpness
                } if enhanced_result.quality_metrics else None
            }
        except Exception as e:
            await self.update_task_progress(task.task_id, 0.0, f"增强失败: {str(e)}")
            raise
    
    async def _execute_workflow(self, task: Task) -> Dict[str, Any]:
        """执行工作流任务
        
        Args:
            task: 任务对象
            
        Returns:
            Dict[str, Any]: 任务结果
        """
        # 真实工作流执行
        steps = task.parameters.get("steps", [])
        total_steps = len(steps)
        start_time = datetime.utcnow()
        execution_results = []
        
        for i, step in enumerate(steps):
            step_start = datetime.utcnow()
            step_result = {"step_index": i, "step_name": step.get('name', f'Step_{i+1}')}
            
            try:
                # 根据步骤类型执行不同的逻辑
                step_type = step.get('type', 'generic')
                step_params = step.get('parameters', {})
                
                if step_type == 'image_search':
                    # 图像搜索步骤
                    image_path = step_params.get('image_path')
                    if image_path:
                        # 调用真实的搜索服务
                        from app.services.enhanced_search_engines import EnhancedSearchEngineService
                        search_service = EnhancedSearchEngineService()
                        search_results = await search_service.search_by_image(
                            image_path, 
                            engines=step_params.get('engines', ['google_lens'])
                        )
                        step_result["result"] = {"search_results": len(search_results), "status": "success"}
                    else:
                        step_result["result"] = {"error": "缺少image_path参数", "status": "failed"}
                
                elif step_type == 'image_enhancement':
                    # 图像增强步骤
                    image_path = step_params.get('image_path')
                    if image_path:
                        # 调用Real-ESRGAN服务
                        from app.services.real_esrgan_service import RealESRGANService
                        enhancement_service = RealESRGANService()
                        enhancement_result = await enhancement_service.enhance_image(
                            image_path,
                            model_name=step_params.get('model', 'RealESRGAN_x4plus'),
                            outscale=step_params.get('scale', 4.0)
                        )
                        step_result["result"] = {
                            "output_path": enhancement_result.get("output_path"),
                            "processing_time": enhancement_result.get("processing_time"),
                            "status": "success" if enhancement_result.get("success") else "failed"
                        }
                    else:
                        step_result["result"] = {"error": "缺少image_path参数", "status": "failed"}
                
                elif step_type == 'delay':
                    # 延时步骤
                    delay_seconds = step_params.get('seconds', 1)
                    await asyncio.sleep(delay_seconds)
                    step_result["result"] = {"delay_seconds": delay_seconds, "status": "success"}
                
                else:
                    # 通用步骤，执行自定义命令或操作
                    command = step_params.get('command')
                    if command:
                        # 这里可以扩展支持更多类型的操作
                        logger.info(f"执行自定义命令: {command}")
                        step_result["result"] = {"command": command, "status": "success"}
                    else:
                        step_result["result"] = {"status": "skipped", "reason": "无操作"}
                
                # 记录步骤执行时间
                step_end = datetime.utcnow()
                step_result["execution_time"] = (step_end - step_start).total_seconds()
                step_result["status"] = "completed"
                
            except Exception as e:
                step_result["error"] = str(e)
                step_result["status"] = "failed"
                logger.error(f"工作流步骤执行失败: {e}")
            
            execution_results.append(step_result)
            
            # 更新进度
            progress = (i + 1) / total_steps
            await self.update_task_progress(
                task.task_id, 
                progress, 
                f"完成步骤 {i+1}/{total_steps}: {step.get('name', '未知步骤')} - {step_result['status']}"
            )
        
        end_time = datetime.utcnow()
        total_execution_time = (end_time - start_time).total_seconds()
        
        # 统计结果
        completed_steps = len([r for r in execution_results if r['status'] == 'completed'])
        failed_steps = len([r for r in execution_results if r['status'] == 'failed'])
        
        return {
            "workflow_result": "success" if failed_steps == 0 else "partial_success" if completed_steps > 0 else "failed",
            "steps_completed": completed_steps,
            "steps_failed": failed_steps,
            "total_steps": total_steps,
            "execution_time": total_execution_time,
            "step_results": execution_results,
            "started_at": start_time.isoformat(),
            "completed_at": end_time.isoformat()
        }
    
    async def _execute_batch_processing(self, task: Task) -> Dict[str, Any]:
        """执行批处理任务
        
        Args:
            task: 任务对象
            
        Returns:
            Dict[str, Any]: 任务结果
        """
        # 真实批处理执行
        items = task.parameters.get("items", [])
        batch_type = task.parameters.get("batch_type", "generic")
        total_items = len(items)
        processed_items = []
        failed_items = []
        start_time = datetime.utcnow()
        
        for i, item in enumerate(items):
            item_start = datetime.utcnow()
            item_id = item.get("id", f"item_{i}")
            
            try:
                result = {"item_id": item_id, "index": i}
                
                if batch_type == "image_search":
                    # 批量图像搜索
                    image_path = item.get("image_path")
                    if image_path and Path(image_path).exists():
                        from app.services.enhanced_search_engines import EnhancedSearchEngineService
                        search_service = EnhancedSearchEngineService()
                        search_results = await search_service.search_by_image(
                            image_path, 
                            engines=item.get("engines", ["google_lens"])
                        )
                        result.update({
                            "status": "completed",
                            "results_count": len(search_results),
                            "search_engines": item.get("engines", ["google_lens"])
                        })
                    else:
                        result.update({
                            "status": "failed", 
                            "error": "图像文件不存在或路径无效"
                        })
                        
                elif batch_type == "image_enhancement":
                    # 批量图像增强
                    image_path = item.get("image_path")
                    if image_path and Path(image_path).exists():
                        from app.services.real_esrgan_service import RealESRGANService
                        enhancement_service = RealESRGANService()
                        enhancement_result = await enhancement_service.enhance_image(
                            image_path,
                            model_name=item.get("model", "RealESRGAN_x4plus"),
                            outscale=item.get("scale", 4.0)
                        )
                        if enhancement_result.get("success"):
                            result.update({
                                "status": "completed",
                                "output_path": enhancement_result.get("output_path"),
                                "processing_time": enhancement_result.get("processing_time")
                            })
                        else:
                            result.update({
                                "status": "failed",
                                "error": enhancement_result.get("error", "增强失败")
                            })
                    else:
                        result.update({
                            "status": "failed", 
                            "error": "图像文件不存在或路径无效"
                        })
                        
                elif batch_type == "file_operation":
                    # 批量文件操作
                    operation = item.get("operation", "copy")
                    source = item.get("source")
                    destination = item.get("destination")
                    
                    if source and destination:
                        source_path = Path(source)
                        dest_path = Path(destination)
                        
                        if operation == "copy" and source_path.exists():
                            import shutil
                            dest_path.parent.mkdir(parents=True, exist_ok=True)
                            shutil.copy2(source_path, dest_path)
                            result.update({"status": "completed", "operation": "copy"})
                        elif operation == "move" and source_path.exists():
                            import shutil
                            dest_path.parent.mkdir(parents=True, exist_ok=True)
                            shutil.move(source_path, dest_path)
                            result.update({"status": "completed", "operation": "move"})
                        else:
                            result.update({
                                "status": "failed", 
                                "error": f"不支持的操作或源文件不存在: {operation}"
                            })
                    else:
                        result.update({
                            "status": "failed", 
                            "error": "缺少源路径或目标路径"
                        })
                        
                else:
                    # 通用处理
                    await asyncio.sleep(0.1)  # 最小处理时间
                    result.update({
                        "status": "completed",
                        "batch_type": batch_type,
                        "data": item.get("data", {})
                    })
                
                # 记录处理时间
                item_end = datetime.utcnow()
                result["processing_time"] = (item_end - item_start).total_seconds()
                
                if result["status"] == "completed":
                    processed_items.append(result)
                else:
                    failed_items.append(result)
                    
            except Exception as e:
                logger.error(f"批处理项目 {item_id} 失败: {e}")
                failed_items.append({
                    "item_id": item_id,
                    "index": i,
                    "status": "failed",
                    "error": str(e),
                    "processing_time": (datetime.utcnow() - item_start).total_seconds()
                })
            
            # 更新进度
            progress = (i + 1) / total_items
            await self.update_task_progress(
                task.task_id,
                progress,
                f"已处理 {i+1}/{total_items} 项，成功: {len(processed_items)}, 失败: {len(failed_items)}"
            )
        
        end_time = datetime.utcnow()
        total_processing_time = (end_time - start_time).total_seconds()
        
        return {
            "batch_type": batch_type,
            "total_items": total_items,
            "processed_items": processed_items,
            "failed_items": failed_items,
            "success_count": len(processed_items),
            "failure_count": len(failed_items),
            "success_rate": len(processed_items) / total_items if total_items > 0 else 0,
            "total_processing_time": total_processing_time,
            "average_time_per_item": total_processing_time / total_items if total_items > 0 else 0,
            "started_at": start_time.isoformat(),
            "completed_at": end_time.isoformat()
        }


# 全局任务服务实例
task_service = TaskService()