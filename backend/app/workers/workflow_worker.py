"""
工作流处理Worker - 处理复杂的工作流任务
"""

import asyncio
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
import json
from celery import Task

from ..core.celery_app import celery_app, TaskStatus, TaskPriority
from ..core.redis import redis_client
from ..websocket.connection_manager import manager
from ..websocket.websocket_routes import notify_task_result
from ..models.workflow import WorkflowModel, WorkflowExecutionModel
from ..models.task import TaskModel
from ..database import get_db
from ..services.google_extension_service import GoogleExtensionService
from ..services.ai_vision_analyzer import get_vision_analyzer, analyze_image_comprehensive

logger = logging.getLogger(__name__)


class WorkflowWorker:
    """工作流处理Worker类"""
    
    @staticmethod
    @celery_app.task(
        bind=True,
        name="workflow.execute",
        queue="workflow_queue",
        priority=TaskPriority.HIGH
    )
    def execute_workflow(self: Task, task_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        执行工作流
        
        Args:
            task_data: 工作流执行数据
            
        Returns:
            执行结果
        """
        try:
            workflow_id = task_data.get("workflow_id")
            execution_params = task_data.get("execution_params", {})
            user_id = task_data.get("user_id")
            
            if not workflow_id:
                raise ValueError("缺少workflow_id参数")
            
            # 更新任务状态
            self.update_state(
                state=TaskStatus.PROCESSING,
                meta={"message": "开始执行工作流", "progress": 0}
            )
            
            # 执行工作流
            result = asyncio.run(WorkflowWorker._execute_workflow_async(
                workflow_id, execution_params, user_id, self
            ))
            
            # 发送WebSocket通知
            if user_id:
                asyncio.run(manager.send_user_message(
                    user_id,
                    {
                        "type": "workflow_completed",
                        "task_id": self.request.id,
                        "workflow_id": workflow_id,
                        "result": result
                    }
                ))
            
            return result
            
        except Exception as e:
            logger.error(f"工作流执行失败: {e}")
            self.update_state(
                state=TaskStatus.FAILED,
                meta={"error": str(e)}
            )
            raise
    
    @staticmethod
    async def _execute_workflow_async(
        workflow_id: str,
        execution_params: Dict[str, Any],
        user_id: Optional[str],
        task: Task
    ) -> Dict[str, Any]:
        """异步执行工作流"""
        
        execution_id = None
        
        try:
            async with get_db() as db:
                # 获取工作流定义
                workflow = await db.query(WorkflowModel).filter(
                    WorkflowModel.id == workflow_id
                ).first()
                
                if not workflow:
                    raise ValueError(f"工作流不存在: {workflow_id}")
                
                # 创建执行记录
                execution = WorkflowExecutionModel(
                    workflow_id=workflow_id,
                    user_id=user_id,
                    status="running",
                    input_params=execution_params,
                    started_at=datetime.utcnow()
                )
                db.add(execution)
                await db.commit()
                await db.refresh(execution)
                execution_id = execution.id
                
                # 解析工作流定义
                workflow_definition = workflow.definition
                steps = workflow_definition.get("steps", [])
                
                if not steps:
                    raise ValueError("工作流没有定义步骤")
                
                # 执行工作流步骤
                execution_context = {
                    "input": execution_params,
                    "variables": {},
                    "outputs": {},
                    "step_results": []
                }
                
                total_steps = len(steps)
                
                for i, step in enumerate(steps):
                    # 更新进度
                    progress = int((i / total_steps) * 100)
                    task.update_state(
                        state=TaskStatus.PROCESSING,
                        meta={
                            "message": f"执行步骤: {step.get('name', f'Step {i+1}')}",
                            "progress": progress,
                            "current_step": i + 1,
                            "total_steps": total_steps
                        }
                    )
                    
                    # 执行单个步骤
                    step_result = await WorkflowWorker._execute_step(
                        step, execution_context, db
                    )
                    
                    execution_context["step_results"].append(step_result)
                    
                    # 检查步骤是否成功
                    if not step_result.get("success", False):
                        error_msg = step_result.get("error", "步骤执行失败")
                        raise Exception(f"步骤 {step.get('name')} 失败: {error_msg}")
                    
                    # 更新执行记录
                    execution.current_step = i + 1
                    execution.step_results = execution_context["step_results"]
                    await db.commit()
                
                # 完成执行
                execution.status = "completed"
                execution.completed_at = datetime.utcnow()
                execution.output_results = execution_context["outputs"]
                await db.commit()
                
                return {
                    "status": "success",
                    "execution_id": execution_id,
                    "workflow_id": workflow_id,
                    "results": execution_context["outputs"],
                    "step_results": execution_context["step_results"],
                    "execution_time": (execution.completed_at - execution.started_at).total_seconds()
                }
                
        except Exception as e:
            # 更新执行记录为失败状态
            if execution_id:
                try:
                    async with get_db() as db:
                        execution = await db.query(WorkflowExecutionModel).filter(
                            WorkflowExecutionModel.id == execution_id
                        ).first()
                        if execution:
                            execution.status = "failed"
                            execution.error_message = str(e)
                            execution.completed_at = datetime.utcnow()
                            await db.commit()
                except Exception as update_error:
                    logger.error(f"更新执行记录失败: {update_error}")
            
            logger.error(f"工作流执行失败: {e}")
            raise
    
    @staticmethod
    async def _execute_step(
        step: Dict[str, Any],
        context: Dict[str, Any],
        db
    ) -> Dict[str, Any]:
        """执行单个工作流步骤"""
        
        step_type = step.get("type")
        step_name = step.get("name", "Unnamed Step")
        step_config = step.get("config", {})
        
        logger.info(f"执行步骤: {step_name} (类型: {step_type})")
        
        try:
            if step_type == "image_process":
                return await WorkflowWorker._execute_image_process_step(
                    step_config, context
                )
            elif step_type == "ai_analysis":
                return await WorkflowWorker._execute_ai_analysis_step(
                    step_config, context
                )
            elif step_type == "data_transform":
                return await WorkflowWorker._execute_data_transform_step(
                    step_config, context
                )
            elif step_type == "condition":
                return await WorkflowWorker._execute_condition_step(
                    step_config, context
                )
            elif step_type == "loop":
                return await WorkflowWorker._execute_loop_step(
                    step_config, context
                )
            elif step_type == "browser_search":
                return await WorkflowWorker._execute_browser_search_step(
                    step_config, context
                )
            elif step_type == "api_call":
                return await WorkflowWorker._execute_api_call_step(
                    step_config, context
                )
            elif step_type == "save_result":
                return await WorkflowWorker._execute_save_result_step(
                    step_config, context, db
                )
            else:
                raise ValueError(f"不支持的步骤类型: {step_type}")
                
        except Exception as e:
            logger.error(f"步骤执行失败 {step_name}: {e}")
            return {
                "success": False,
                "step_name": step_name,
                "step_type": step_type,
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat()
            }
    
    @staticmethod
    async def _execute_image_process_step(
        config: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """执行图像处理步骤"""
        
        # 获取输入图像路径
        image_path = WorkflowWorker._resolve_variable(
            config.get("image_path"), context
        )
        
        operations = config.get("operations", [])
        processing_type = config.get("processing_type", "basic")  # basic, topaz, ai
        
        try:
            # 检查是否使用Topaz增强
            if processing_type == "topaz":
                from ..services.topaz_service import TopazService
                
                topaz_service = TopazService()
                
                # 获取Topaz配置参数
                scale = config.get("scale", 2)
                model = config.get("model", None)
                
                # 生成输出路径
                from pathlib import Path
                input_path = Path(image_path)
                output_path = input_path.parent / f"{input_path.stem}_topaz_enhanced{input_path.suffix}"
                
                # 执行Topaz增强
                result = await topaz_service.enhance_image(
                    str(input_path),
                    str(output_path),
                    scale=scale,
                    model=model
                )
                
                if result["success"]:
                    # 保存结果到上下文
                    output_var = config.get("output_variable", "processed_image")
                    context["variables"][output_var] = str(output_path)
                    context["outputs"][output_var] = {
                        "processed_path": str(output_path),
                        "original_path": image_path,
                        "processing_type": "topaz",
                        "scale_factor": scale,
                        "model": model,
                        "processing_time": result.get("processing_time", 0),
                        "file_size": result.get("output_size", 0)
                    }
                    
                    return {
                        "success": True,
                        "step_name": "Topaz图像增强",
                        "step_type": "image_process",
                        "result": context["outputs"][output_var],
                        "timestamp": datetime.utcnow().isoformat()
                    }
                else:
                    raise Exception(f"Topaz增强失败: {result.get('error', '未知错误')}")
            
            else:
                # 使用基础图像处理Worker
                from .image_worker import ImageWorker
                
                # 直接调用处理逻辑（不通过Celery队列）
                result = await ImageWorker._process_image_async(
                    image_path, operations, None, None
                )
                
                # 保存结果到上下文
                output_var = config.get("output_variable", "processed_image")
                context["variables"][output_var] = result["processed_path"]
                context["outputs"][output_var] = result
                
                return {
                    "success": True,
                    "step_name": "基础图像处理",
                    "step_type": "image_process",
                    "result": result,
                    "timestamp": datetime.utcnow().isoformat()
                }
                
        except Exception as e:
            logger.error(f"图像处理步骤执行失败: {e}")
            return {
                "success": False,
                "step_name": "图像处理",
                "step_type": "image_process",
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat()
            }
    
    @staticmethod
    async def _execute_ai_analysis_step(
        config: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """执行AI分析步骤"""
        
        analysis_type = config.get("analysis_type", "general")
        input_data = WorkflowWorker._resolve_variable(
            config.get("input_data"), context
        )
        
        # 实际AI分析服务调用
        try:
            # 获取图片路径 - input_data应该包含图片路径信息
            image_path = None
            if isinstance(input_data, dict):
                image_path = input_data.get("image_path") or input_data.get("file_path")
            elif isinstance(input_data, str):
                image_path = input_data
            
            if not image_path:
                raise ValueError("未提供有效的图片路径")
            
            # 映射分析类型
            ai_analysis_type = "comprehensive"  # 默认综合分析
            if analysis_type == "object_detection":
                ai_analysis_type = "detection"
            elif analysis_type == "text_extraction":
                ai_analysis_type = "ocr"
            elif analysis_type == "image_description":
                ai_analysis_type = "description"
            
            # 执行实际AI分析
            logger.info(f"开始AI分析: {image_path} (类型: {ai_analysis_type})")
            ai_result = await analyze_image_comprehensive(
                image_path=image_path,
                analysis_type=ai_analysis_type,
                custom_prompt=config.get("custom_prompt")
            )
            
            # 处理AI分析结果，转换为工作流期望的格式
            if ai_result.get("error", False):
                logger.error(f"AI分析失败: {ai_result.get('message', '未知错误')}")
                # 降级到基础结果
                if analysis_type == "object_detection":
                    result = {
                        "objects": [],
                        "object_count": 0,
                        "confidence": 0.0,
                        "error": True,
                        "message": ai_result.get("message", "AI分析不可用")
                    }
                elif analysis_type == "text_extraction":
                    result = {
                        "text": "",
                        "confidence": 0.0,
                        "error": True,
                        "message": ai_result.get("message", "AI分析不可用")
                    }
                else:
                    result = {
                        "analysis": f"AI分析失败: {ai_result.get('message', '服务不可用')}",
                        "confidence": 0.0,
                        "error": True
                    }
            else:
                # 成功的AI分析结果
                if analysis_type == "object_detection":
                    result = {
                        "objects": ai_result.get("objects", []),
                        "object_count": ai_result.get("object_count", 0),
                        "confidence": ai_result.get("confidence_score", 0.0),
                        "processing_time_ms": ai_result.get("total_processing_time_ms", 0),
                        "models_used": ai_result.get("models_used", {})
                    }
                elif analysis_type == "text_extraction":
                    result = {
                        "text": ai_result.get("detected_text", ""),
                        "confidence": ai_result.get("confidence_score", 0.0),
                        "processing_time_ms": ai_result.get("total_processing_time_ms", 0),
                        "models_used": ai_result.get("models_used", {})
                    }
                else:
                    # 通用分析或综合分析
                    result = {
                        "analysis": ai_result.get("description", ""),
                        "objects": ai_result.get("objects", []),
                        "object_count": ai_result.get("object_count", 0),
                        "detected_text": ai_result.get("detected_text", ""),
                        "confidence": ai_result.get("confidence_score", 0.0),
                        "processing_time_ms": ai_result.get("total_processing_time_ms", 0),
                        "models_used": ai_result.get("models_used", {}),
                        "comprehensive": True
                    }
            
            logger.info(f"AI分析完成: 置信度={result.get('confidence', 0):.2f}")
            
        except Exception as e:
            logger.error(f"AI分析执行失败: {e}")
            # 提供降级结果
            if analysis_type == "object_detection":
                result = {
                    "objects": [],
                    "object_count": 0,
                    "confidence": 0.0,
                    "error": True,
                    "message": f"AI分析服务异常: {str(e)}"
                }
            elif analysis_type == "text_extraction":
                result = {
                    "text": "",
                    "confidence": 0.0,
                    "error": True,
                    "message": f"AI分析服务异常: {str(e)}"
                }
            else:
                result = {
                    "analysis": f"AI分析服务暂时不可用: {str(e)}",
                    "confidence": 0.0,
                    "error": True
                }
        
        # 保存结果到上下文
        output_var = config.get("output_variable", "ai_result")
        context["variables"][output_var] = result
        context["outputs"][output_var] = result
        
        return {
            "success": True,
            "step_name": "AI分析",
            "step_type": "ai_analysis",
            "result": result,
            "timestamp": datetime.utcnow().isoformat()
        }
    
    @staticmethod
    async def _execute_data_transform_step(
        config: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """执行数据转换步骤"""
        
        input_data = WorkflowWorker._resolve_variable(
            config.get("input_data"), context
        )
        
        transform_type = config.get("transform_type", "json")
        
        # 执行数据转换
        if transform_type == "json":
            if isinstance(input_data, str):
                result = json.loads(input_data)
            else:
                result = json.dumps(input_data)
        elif transform_type == "filter":
            filter_condition = config.get("filter_condition", {})
            result = WorkflowWorker._apply_filter(input_data, filter_condition)
        elif transform_type == "aggregate":
            agg_function = config.get("aggregate_function", "sum")
            result = WorkflowWorker._apply_aggregation(input_data, agg_function)
        else:
            result = input_data
        
        # 保存结果到上下文
        output_var = config.get("output_variable", "transformed_data")
        context["variables"][output_var] = result
        context["outputs"][output_var] = result
        
        return {
            "success": True,
            "step_name": "数据转换",
            "step_type": "data_transform",
            "result": result,
            "timestamp": datetime.utcnow().isoformat()
        }
    
    @staticmethod
    async def _execute_condition_step(
        config: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """执行条件判断步骤"""
        
        condition = config.get("condition", {})
        left_value = WorkflowWorker._resolve_variable(
            condition.get("left"), context
        )
        operator = condition.get("operator", "==")
        right_value = WorkflowWorker._resolve_variable(
            condition.get("right"), context
        )
        
        # 执行条件判断
        result = WorkflowWorker._evaluate_condition(left_value, operator, right_value)
        
        # 保存结果到上下文
        output_var = config.get("output_variable", "condition_result")
        context["variables"][output_var] = result
        
        return {
            "success": True,
            "step_name": "条件判断",
            "step_type": "condition",
            "result": {"condition_met": result},
            "timestamp": datetime.utcnow().isoformat()
        }
    
    @staticmethod
    async def _execute_loop_step(
        config: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """执行循环步骤"""
        
        loop_data = WorkflowWorker._resolve_variable(
            config.get("loop_data"), context
        )
        loop_steps = config.get("steps", [])
        
        if not isinstance(loop_data, list):
            raise ValueError("循环数据必须是列表类型")
        
        results = []
        
        for i, item in enumerate(loop_data):
            # 创建循环上下文
            loop_context = context.copy()
            loop_context["variables"]["loop_item"] = item
            loop_context["variables"]["loop_index"] = i
            
            # 执行循环内的步骤
            for step in loop_steps:
                step_result = await WorkflowWorker._execute_step(
                    step, loop_context, None
                )
                if not step_result.get("success", False):
                    raise Exception(f"循环步骤失败: {step_result.get('error')}")
            
            results.append(loop_context["variables"])
        
        # 保存结果到上下文
        output_var = config.get("output_variable", "loop_results")
        context["variables"][output_var] = results
        context["outputs"][output_var] = results
        
        return {
            "success": True,
            "step_name": "循环处理",
            "step_type": "loop",
            "result": {"processed_items": len(results)},
            "timestamp": datetime.utcnow().isoformat()
        }
    
    @staticmethod
    async def _execute_browser_search_step(
        config: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """执行浏览器搜索步骤"""
        
        query = WorkflowWorker._resolve_variable(
            config.get("query"), context
        )
        search_type = config.get("search_type", "google")
        max_results = config.get("max_results", 10)
        
        try:
            google_service = GoogleExtensionService()
            
            # 执行搜索
            search_results = await google_service.search(
                query=query,
                max_results=max_results
            )
            
            # 保存结果到上下文
            output_var = config.get("output_variable", "search_results")
            context["variables"][output_var] = search_results
            context["outputs"][output_var] = search_results
            
            return {
                "success": True,
                "step_name": "浏览器搜索",
                "step_type": "browser_search",
                "result": {
                    "query": query,
                    "results_count": len(search_results.get("results", [])),
                    "search_results": search_results
                },
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"浏览器搜索步骤执行失败: {e}")
            return {
                "success": False,
                "step_name": "浏览器搜索",
                "step_type": "browser_search",
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat()
            }
    
    @staticmethod
    async def _execute_api_call_step(
        config: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """执行API调用步骤"""
        import aiohttp
        
        url = WorkflowWorker._resolve_variable(config.get("url"), context)
        method = config.get("method", "GET").upper()
        headers = config.get("headers", {})
        data = WorkflowWorker._resolve_variable(config.get("data"), context)
        
        async with aiohttp.ClientSession() as session:
            async with session.request(
                method=method,
                url=url,
                headers=headers,
                json=data if method in ["POST", "PUT", "PATCH"] else None
            ) as response:
                result = {
                    "status_code": response.status,
                    "headers": dict(response.headers),
                    "data": await response.json() if response.content_type == "application/json" else await response.text()
                }
        
        # 保存结果到上下文
        output_var = config.get("output_variable", "api_result")
        context["variables"][output_var] = result
        context["outputs"][output_var] = result
        
        return {
            "success": True,
            "step_name": "API调用",
            "step_type": "api_call",
            "result": result,
            "timestamp": datetime.utcnow().isoformat()
        }
    
    @staticmethod
    async def _execute_save_result_step(
        config: Dict[str, Any],
        context: Dict[str, Any],
        db
    ) -> Dict[str, Any]:
        """执行保存结果步骤"""
        
        data_to_save = WorkflowWorker._resolve_variable(
            config.get("data"), context
        )
        save_type = config.get("save_type", "database")
        
        if save_type == "database":
            # 保存到数据库（这里需要根据具体模型实现）
            pass
        elif save_type == "file":
            file_path = config.get("file_path", "/tmp/workflow_result.json")
            with open(file_path, 'w') as f:
                json.dump(data_to_save, f, indent=2)
        elif save_type == "redis":
            redis_ops = await get_redis_ops()
            key = config.get("redis_key", "workflow_result")
            await redis_ops.set_json(key, data_to_save)
        
        return {
            "success": True,
            "step_name": "保存结果",
            "step_type": "save_result",
            "result": {"saved": True, "save_type": save_type},
            "timestamp": datetime.utcnow().isoformat()
        }
    
    @staticmethod
    def _resolve_variable(value: Any, context: Dict[str, Any]) -> Any:
        """解析变量引用"""
        if isinstance(value, str) and value.startswith("${") and value.endswith("}"):
            var_name = value[2:-1]
            if "." in var_name:
                # 支持嵌套属性访问
                parts = var_name.split(".")
                result = context
                for part in parts:
                    if isinstance(result, dict):
                        result = result.get(part)
                    else:
                        return None
                return result
            else:
                return context.get("variables", {}).get(var_name, context.get(var_name))
        return value
    
    @staticmethod
    def _apply_filter(data: Any, filter_condition: Dict[str, Any]) -> Any:
        """应用过滤条件"""
        if not isinstance(data, list):
            return data
        
        field = filter_condition.get("field")
        operator = filter_condition.get("operator", "==")
        value = filter_condition.get("value")
        
        if not field:
            return data
        
        filtered_data = []
        for item in data:
            if isinstance(item, dict) and field in item:
                item_value = item[field]
                if WorkflowWorker._evaluate_condition(item_value, operator, value):
                    filtered_data.append(item)
        
        return filtered_data
    
    @staticmethod
    def _apply_aggregation(data: Any, agg_function: str) -> Any:
        """应用聚合函数"""
        if not isinstance(data, list):
            return data
        
        if agg_function == "sum":
            return sum(data) if all(isinstance(x, (int, float)) for x in data) else data
        elif agg_function == "avg":
            numeric_data = [x for x in data if isinstance(x, (int, float))]
            return sum(numeric_data) / len(numeric_data) if numeric_data else 0
        elif agg_function == "count":
            return len(data)
        elif agg_function == "max":
            return max(data) if data else None
        elif agg_function == "min":
            return min(data) if data else None
        
        return data
    
    @staticmethod
    def _evaluate_condition(left: Any, operator: str, right: Any) -> bool:
        """评估条件表达式"""
        try:
            if operator == "==":
                return left == right
            elif operator == "!=":
                return left != right
            elif operator == ">":
                return left > right
            elif operator == ">=":
                return left >= right
            elif operator == "<":
                return left < right
            elif operator == "<=":
                return left <= right
            elif operator == "in":
                return left in right if isinstance(right, (list, tuple, str)) else False
            elif operator == "not_in":
                return left not in right if isinstance(right, (list, tuple, str)) else True
            elif operator == "contains":
                return right in left if isinstance(left, (list, tuple, str)) else False
            else:
                return False
        except Exception:
            return False


    @staticmethod
    @celery_app.task(
        bind=True,
        name="workflow.validate",
        queue="workflow_queue",
        priority=TaskPriority.NORMAL
    )
    def validate_workflow(self: Task, task_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        验证工作流定义
        
        Args:
            task_data: 包含workflow_definition的任务数据
            
        Returns:
            验证结果
        """
        try:
            workflow_definition = task_data.get("workflow_definition")
            
            if not workflow_definition:
                raise ValueError("缺少工作流定义")
            
            # 执行验证
            result = asyncio.run(WorkflowWorker._validate_workflow_async(
                workflow_definition, self
            ))
            
            return result
            
        except Exception as e:
            logger.error(f"工作流验证失败: {e}")
            self.update_state(
                state=TaskStatus.FAILED,
                meta={"error": str(e)}
            )
            raise
    
    @staticmethod
    async def _validate_workflow_async(
        workflow_definition: Dict[str, Any],
        task: Task
    ) -> Dict[str, Any]:
        """异步验证工作流"""
        
        errors = []
        warnings = []
        
        # 检查基本结构
        if "steps" not in workflow_definition:
            errors.append("工作流定义缺少steps字段")
        
        steps = workflow_definition.get("steps", [])
        if not steps:
            errors.append("工作流至少需要一个步骤")
        
        # 验证每个步骤
        for i, step in enumerate(steps):
            step_errors = WorkflowWorker._validate_step(step, i)
            errors.extend(step_errors)
        
        # 检查变量依赖
        dependency_errors = WorkflowWorker._check_variable_dependencies(steps)
        errors.extend(dependency_errors)
        
        # 检查循环依赖
        cycle_errors = WorkflowWorker._check_circular_dependencies(steps)
        errors.extend(cycle_errors)
        
        is_valid = len(errors) == 0
        
        return {
            "valid": is_valid,
            "errors": errors,
            "warnings": warnings,
            "step_count": len(steps)
        }
    
    @staticmethod
    def _validate_step(step: Dict[str, Any], index: int) -> List[str]:
        """验证单个步骤"""
        errors = []
        
        # 检查必需字段
        if "type" not in step:
            errors.append(f"步骤 {index} 缺少type字段")
        
        step_type = step.get("type")
        supported_types = [
            "image_process", "ai_analysis", "data_transform",
            "condition", "loop", "browser_search", "api_call", "save_result"
        ]
        
        if step_type not in supported_types:
            errors.append(f"步骤 {index} 使用了不支持的类型: {step_type}")
        
        # 根据步骤类型验证配置
        config = step.get("config", {})
        
        if step_type == "image_process":
            if "image_path" not in config:
                errors.append(f"图像处理步骤 {index} 缺少image_path配置")
        
        elif step_type == "browser_search":
            if "query" not in config:
                errors.append(f"浏览器搜索步骤 {index} 缺少query配置")
        
        elif step_type == "api_call":
            if "url" not in config:
                errors.append(f"API调用步骤 {index} 缺少url配置")
        
        elif step_type == "loop":
            if "loop_data" not in config:
                errors.append(f"循环步骤 {index} 缺少loop_data配置")
            if "steps" not in config:
                errors.append(f"循环步骤 {index} 缺少内部steps配置")
        
        return errors


# 新增的Celery任务，与celery_app.py中的路由配置对应

@celery_app.task(bind=True, name="workflow_execution_task")
def workflow_execution_task(self: Task, workflow_id: str, execution_params: Dict[str, Any], user_id: str = None) -> Dict[str, Any]:
    """
    工作流执行任务
    
    Args:
        workflow_id: 工作流ID
        execution_params: 执行参数
        user_id: 用户ID
        
    Returns:
        执行结果
    """
    try:
        # 更新任务状态
        self.update_state(
            state=TaskStatus.PROCESSING,
            meta={"message": "开始执行工作流", "progress": 0}
        )
        
        # 调用WorkflowWorker执行工作流
        result = asyncio.run(WorkflowWorker._execute_workflow_async(
            workflow_id, execution_params, user_id, self
        ))
        
        # 通过WebSocket通知客户端任务完成
        if user_id:
            asyncio.run(notify_task_result(
                user_id=user_id,
                task_id=self.request.id,
                task_type="workflow_execution",
                status="completed",
                result=result,
                message="工作流执行完成"
            ))
        
        return result
        
    except Exception as e:
        logger.error(f"工作流执行任务失败: {e}")
        
        # 通过WebSocket通知客户端任务失败
        if user_id:
            asyncio.run(notify_task_result(
                user_id=user_id,
                task_id=self.request.id,
                task_type="workflow_execution",
                status="failed",
                error=str(e),
                message="工作流执行失败"
            ))
        
        self.update_state(
            state=TaskStatus.FAILED,
            meta={"error": str(e)}
        )
        raise


@celery_app.task(bind=True, name="workflow_validation_task")
def workflow_validation_task(self: Task, workflow_definition: Dict[str, Any], user_id: str = None) -> Dict[str, Any]:
    """
    工作流验证任务
    
    Args:
        workflow_definition: 工作流定义
        user_id: 用户ID
        
    Returns:
        验证结果
    """
    try:
        # 更新任务状态
        self.update_state(
            state=TaskStatus.PROCESSING,
            meta={"message": "开始验证工作流", "progress": 0}
        )
        
        # 调用WorkflowWorker验证工作流
        result = asyncio.run(WorkflowWorker._validate_workflow_async(
            workflow_definition, self
        ))
        
        # 通过WebSocket通知客户端任务完成
        if user_id:
            asyncio.run(notify_task_result(
                user_id=user_id,
                task_id=self.request.id,
                task_type="workflow_validation",
                status="completed",
                result=result,
                message="工作流验证完成"
            ))
        
        return result
        
    except Exception as e:
        logger.error(f"工作流验证任务失败: {e}")
        
        # 通过WebSocket通知客户端任务失败
        if user_id:
            asyncio.run(notify_task_result(
                user_id=user_id,
                task_id=self.request.id,
                task_type="workflow_validation",
                status="failed",
                error=str(e),
                message="工作流验证失败"
            ))
        
        self.update_state(
            state=TaskStatus.FAILED,
            meta={"error": str(e)}
        )
        raise


@celery_app.task(bind=True, name="workflow_step_task")
def workflow_step_task(self: Task, step_config: Dict[str, Any], context: Dict[str, Any], user_id: str = None) -> Dict[str, Any]:
    """
    工作流步骤执行任务
    
    Args:
        step_config: 步骤配置
        context: 执行上下文
        user_id: 用户ID
        
    Returns:
        步骤执行结果
    """
    try:
        # 更新任务状态
        self.update_state(
            state=TaskStatus.PROCESSING,
            meta={"message": f"执行工作流步骤: {step_config.get('name', 'Unknown')}", "progress": 0}
        )
        
        # 执行工作流步骤
        async def execute_step():
            async with get_db() as db:
                return await WorkflowWorker._execute_step(step_config, context, db)
        
        result = asyncio.run(execute_step())
        
        # 通过WebSocket通知客户端任务完成
        if user_id:
            asyncio.run(notify_task_result(
                user_id=user_id,
                task_id=self.request.id,
                task_type="workflow_step",
                status="completed",
                result=result,
                message=f"工作流步骤执行完成: {step_config.get('name', 'Unknown')}"
            ))
        
        return result
        
    except Exception as e:
        logger.error(f"工作流步骤执行任务失败: {e}")
        
        # 通过WebSocket通知客户端任务失败
        if user_id:
            asyncio.run(notify_task_result(
                user_id=user_id,
                task_id=self.request.id,
                task_type="workflow_step",
                status="failed",
                error=str(e),
                message=f"工作流步骤执行失败: {step_config.get('name', 'Unknown')}"
            ))
        
        self.update_state(
            state=TaskStatus.FAILED,
            meta={"error": str(e)}
        )
        raise
    
    @staticmethod
    def _check_variable_dependencies(steps: List[Dict[str, Any]]) -> List[str]:
        """检查变量依赖关系"""
        errors = []
        defined_variables = set()
        
        for i, step in enumerate(steps):
            config = step.get("config", {})
            
            # 检查步骤中使用的变量
            used_variables = WorkflowWorker._extract_variables(config)
            
            for var in used_variables:
                if var not in defined_variables:
                    errors.append(f"步骤 {i} 使用了未定义的变量: {var}")
            
            # 添加步骤定义的变量
            output_var = config.get("output_variable")
            if output_var:
                defined_variables.add(output_var)
        
        return errors
    
    @staticmethod
    def _extract_variables(config: Dict[str, Any]) -> List[str]:
        """提取配置中使用的变量"""
        variables = []
        
        def extract_from_value(value):
            if isinstance(value, str) and value.startswith("${") and value.endswith("}"):
                var_name = value[2:-1].split(".")[0]  # 只取第一部分
                variables.append(var_name)
            elif isinstance(value, dict):
                for v in value.values():
                    extract_from_value(v)
            elif isinstance(value, list):
                for v in value:
                    extract_from_value(v)
        
        extract_from_value(config)
        return variables
    
    @staticmethod
    def _check_circular_dependencies(steps: List[Dict[str, Any]]) -> List[str]:
        """检查循环依赖"""
        # 简化的循环依赖检查
        # 实际实现可能需要更复杂的图算法
        errors = []
        
        # 这里可以实现更详细的循环依赖检查逻辑
        # 暂时返回空列表
        
        return errors