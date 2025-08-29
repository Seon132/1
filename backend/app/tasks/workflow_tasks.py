"""
工作流处理任务
"""

import asyncio
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
import json

from ..services.workflow_service import WorkflowService
from ..services.image_service import ImageService
from ..services.ai_service import AIService
from ..core.redis_client import redis_client, enqueue_task
from ..websocket.handlers import broadcast_workflow_update, broadcast_notification

logger = logging.getLogger(__name__)

class WorkflowProcessor:
    """工作流处理器"""
    
    def __init__(self):
        # 延迟初始化服务，避免数据库依赖问题
        self.workflow_service = None
        self.image_service = None
        self.ai_service = None
    
    async def _ensure_services(self):
        """确保服务已初始化"""
        if self.workflow_service is None:
            from ..database import get_db
            from ..services.workflow_service import WorkflowService
            from ..services.image_service import ImageService
            from ..services.ai_service import AIService
            
            # 获取数据库会话
            db = next(get_db())
            self.workflow_service = WorkflowService(db)
            self.image_service = ImageService(db)
            self.ai_service = AIService()
        
        # 注册工作流步骤处理器
        self.step_processors = {
            'image_upload': self._process_image_upload_step,
            'image_enhancement': self._process_image_enhancement_step,
            'image_analysis': self._process_image_analysis_step,
            'image_search': self._process_image_search_step,
            'batch_processing': self._process_batch_processing_step,
            'data_export': self._process_data_export_step,
            'notification': self._process_notification_step,
            'conditional': self._process_conditional_step,
            'loop': self._process_loop_step,
            'parallel': self._process_parallel_step
        }
    
    async def process_workflow(self, task_data: dict) -> dict:
        """处理工作流执行任务"""
        try:
            workflow_id = task_data.get('workflow_id')
            user_id = task_data.get('user_id')
            input_data = task_data.get('input_data', {})
            
            # 获取工作流定义
            workflow = await self.workflow_service.get_workflow(workflow_id)
            if not workflow:
                raise ValueError(f"工作流不存在: {workflow_id}")
            
            # 更新工作流状态为运行中
            await self.workflow_service.update_workflow_status(
                workflow_id, 'running', 0, None, None
            )
            
            # 广播工作流开始
            await broadcast_workflow_update(workflow_id, 'running', 0)
            
            # 执行工作流步骤
            context = {
                'workflow_id': workflow_id,
                'user_id': user_id,
                'input_data': input_data,
                'step_results': {},
                'variables': {}
            }
            
            result = await self._execute_workflow_steps(workflow.definition, context)
            
            # 更新工作流状态为完成
            await self.workflow_service.update_workflow_status(
                workflow_id, 'completed', 100, result, None
            )
            
            # 广播工作流完成
            await broadcast_workflow_update(workflow_id, 'completed', 100, result)
            
            # 发送完成通知
            await broadcast_notification({
                'type': 'workflow_completed',
                'workflow_id': workflow_id,
                'workflow_name': workflow.name,
                'result': result
            }, user_id)
            
            return {
                'status': 'completed',
                'workflow_id': workflow_id,
                'result': result
            }
            
        except Exception as e:
            logger.error(f"工作流执行失败 {workflow_id}: {e}")
            
            # 更新工作流状态为失败
            await self.workflow_service.update_workflow_status(
                workflow_id, 'failed', None, None, str(e)
            )
            
            # 广播工作流失败
            await broadcast_workflow_update(workflow_id, 'failed', error_message=str(e))
            
            raise
    
    async def _execute_workflow_steps(self, steps: List[dict], context: dict) -> dict:
        """执行工作流步骤"""
        total_steps = len(steps)
        results = {}
        
        for i, step in enumerate(steps):
            try:
                step_id = step.get('id')
                step_type = step.get('type')
                step_config = step.get('config', {})
                
                logger.info(f"执行工作流步骤: {step_id} ({step_type})")
                
                # 更新进度
                progress = int((i / total_steps) * 100)
                await self.workflow_service.update_workflow_status(
                    context['workflow_id'], 'running', progress, None, None
                )
                await broadcast_workflow_update(context['workflow_id'], 'running', progress)
                
                # 获取步骤处理器
                processor = self.step_processors.get(step_type)
                if not processor:
                    raise ValueError(f"未知的步骤类型: {step_type}")
                
                # 执行步骤
                step_result = await processor(step_config, context)
                results[step_id] = step_result
                context['step_results'][step_id] = step_result
                
                # 检查是否需要停止
                if step_result.get('stop_workflow'):
                    logger.info(f"工作流在步骤 {step_id} 处停止")
                    break
                
            except Exception as e:
                logger.error(f"工作流步骤执行失败 {step.get('id')}: {e}")
                
                # 检查是否允许失败
                if not step.get('allow_failure', False):
                    raise
                
                # 记录失败但继续执行
                results[step.get('id')] = {
                    'status': 'failed',
                    'error': str(e)
                }
        
        return results
    
    async def _process_image_upload_step(self, config: dict, context: dict) -> dict:
        """处理图像上传步骤"""
        try:
            files = config.get('files', [])
            processing_options = config.get('processing_options', {})
            
            # 创建图像上传任务
            task_data = {
                'type': 'image_upload',
                'files': files,
                'user_id': context['user_id'],
                'processing_options': processing_options
            }
            
            # 直接处理或加入队列
            if config.get('async', False):
                await enqueue_task('image_processing', task_data)
                return {'status': 'queued', 'message': '图像上传任务已加入队列'}
            else:
                from .image_tasks import ImageProcessor
                processor = ImageProcessor()
                result = await processor.process_upload(task_data)
                return result
                
        except Exception as e:
            logger.error(f"图像上传步骤失败: {e}")
            raise
    
    async def _process_image_enhancement_step(self, config: dict, context: dict) -> dict:
        """处理图像增强步骤"""
        try:
            image_ids = config.get('image_ids', [])
            enhancement_type = config.get('enhancement_type')
            parameters = config.get('parameters', {})
            
            results = []
            
            for image_id in image_ids:
                task_data = {
                    'type': 'image_enhancement',
                    'image_id': image_id,
                    'enhancement_type': enhancement_type,
                    'parameters': parameters,
                    'user_id': context['user_id']
                }
                
                if config.get('async', False):
                    await enqueue_task('image_processing', task_data)
                    results.append({'image_id': image_id, 'status': 'queued'})
                else:
                    from .image_tasks import ImageProcessor
                    processor = ImageProcessor()
                    result = await processor.process_enhancement(task_data)
                    results.append(result)
            
            return {'status': 'completed', 'results': results}
            
        except Exception as e:
            logger.error(f"图像增强步骤失败: {e}")
            raise
    
    async def _process_image_analysis_step(self, config: dict, context: dict) -> dict:
        """处理图像分析步骤"""
        try:
            image_ids = config.get('image_ids', [])
            analysis_types = config.get('analysis_types', ['description', 'features'])
            
            results = []
            
            for image_id in image_ids:
                image = await self.image_service.get_image(image_id)
                if not image:
                    continue
                
                analysis_result = {'image_id': image_id}
                
                if 'description' in analysis_types:
                    description = await self.ai_service.generate_image_description(image.file_path)
                    analysis_result['description'] = description
                
                if 'features' in analysis_types:
                    features = await self.ai_service.extract_image_features(image.file_path)
                    analysis_result['features'] = features
                
                if 'objects' in analysis_types:
                    objects = await self.ai_service.detect_objects(image.file_path)
                    analysis_result['objects'] = objects
                
                if 'tags' in analysis_types:
                    tags = await self.ai_service.generate_tags(image.file_path)
                    analysis_result['tags'] = tags
                
                results.append(analysis_result)
                
                # 更新图像信息
                update_data = {}
                if 'description' in analysis_result:
                    update_data['ai_description'] = analysis_result['description']
                if 'features' in analysis_result:
                    update_data['features'] = analysis_result['features']
                if 'tags' in analysis_result:
                    update_data['ai_tags'] = analysis_result['tags']
                
                if update_data:
                    await self.image_service.update_image(image_id, update_data)
            
            return {'status': 'completed', 'results': results}
            
        except Exception as e:
            logger.error(f"图像分析步骤失败: {e}")
            raise
    
    async def _process_image_search_step(self, config: dict, context: dict) -> dict:
        """处理图像搜索步骤"""
        try:
            search_type = config.get('search_type')
            query = config.get('query')
            image_path = config.get('image_path')
            options = config.get('options', {})
            
            task_data = {
                'type': 'image_search',
                'search_type': search_type,
                'query': query,
                'image_path': image_path,
                'user_id': context['user_id'],
                'options': options
            }
            
            from .image_tasks import ImageProcessor
            processor = ImageProcessor()
            result = await processor.process_search(task_data)
            
            return result
            
        except Exception as e:
            logger.error(f"图像搜索步骤失败: {e}")
            raise
    
    async def _process_batch_processing_step(self, config: dict, context: dict) -> dict:
        """处理批量处理步骤"""
        try:
            batch_type = config.get('batch_type')
            items = config.get('items', [])
            batch_config = config.get('batch_config', {})
            
            results = []
            
            if batch_type == 'parallel':
                # 并行处理
                tasks = []
                for item in items:
                    task = self._process_batch_item(item, batch_config, context)
                    tasks.append(task)
                
                results = await asyncio.gather(*tasks, return_exceptions=True)
                
            else:
                # 串行处理
                for item in items:
                    try:
                        result = await self._process_batch_item(item, batch_config, context)
                        results.append(result)
                    except Exception as e:
                        if not batch_config.get('continue_on_error', False):
                            raise
                        results.append({'status': 'failed', 'error': str(e)})
            
            return {'status': 'completed', 'results': results}
            
        except Exception as e:
            logger.error(f"批量处理步骤失败: {e}")
            raise
    
    async def _process_batch_item(self, item: dict, batch_config: dict, context: dict) -> dict:
        """处理批量项目"""
        # 根据批量类型处理不同的项目
        item_type = item.get('type')
        
        if item_type == 'image_enhancement':
            return await self._process_image_enhancement_step(item, context)
        elif item_type == 'image_analysis':
            return await self._process_image_analysis_step(item, context)
        else:
            raise ValueError(f"不支持的批量项目类型: {item_type}")
    
    async def _process_data_export_step(self, config: dict, context: dict) -> dict:
        """处理数据导出步骤"""
        try:
            export_type = config.get('export_type')
            data_source = config.get('data_source')
            export_format = config.get('export_format', 'json')
            
            # 根据数据源获取数据
            if data_source == 'step_results':
                data = context['step_results']
            elif data_source == 'workflow_input':
                data = context['input_data']
            else:
                # 从特定步骤获取结果
                data = context['step_results'].get(data_source, {})
            
            # 导出数据
            export_result = await self._export_data(data, export_format, config)
            
            return {'status': 'completed', 'export_result': export_result}
            
        except Exception as e:
            logger.error(f"数据导出步骤失败: {e}")
            raise
    
    async def _export_data(self, data: dict, format: str, config: dict) -> dict:
        """导出数据"""
        try:
            if format == 'json':
                # JSON导出
                export_data = json.dumps(data, ensure_ascii=False, indent=2)
                
            elif format == 'csv':
                # CSV导出（需要实现）
                export_data = self._convert_to_csv(data)
                
            else:
                raise ValueError(f"不支持的导出格式: {format}")
            
            # 保存到文件或返回数据
            if config.get('save_to_file'):
                file_path = await self._save_export_file(export_data, format, config)
                return {'file_path': file_path, 'format': format}
            else:
                return {'data': export_data, 'format': format}
                
        except Exception as e:
            logger.error(f"导出数据失败: {e}")
            raise
    
    async def _process_notification_step(self, config: dict, context: dict) -> dict:
        """处理通知步骤"""
        try:
            notification_type = config.get('notification_type')
            message = config.get('message')
            recipients = config.get('recipients', [context['user_id']])
            
            notification_data = {
                'type': notification_type,
                'message': message,
                'workflow_id': context['workflow_id'],
                'timestamp': datetime.utcnow().isoformat()
            }
            
            # 发送通知
            for recipient in recipients:
                await broadcast_notification(notification_data, recipient)
            
            return {'status': 'completed', 'recipients': recipients}
            
        except Exception as e:
            logger.error(f"通知步骤失败: {e}")
            raise
    
    async def _process_conditional_step(self, config: dict, context: dict) -> dict:
        """处理条件步骤"""
        try:
            condition = config.get('condition')
            true_steps = config.get('true_steps', [])
            false_steps = config.get('false_steps', [])
            
            # 评估条件
            condition_result = await self._evaluate_condition(condition, context)
            
            # 执行对应的步骤
            if condition_result:
                result = await self._execute_workflow_steps(true_steps, context)
                return {'status': 'completed', 'condition_result': True, 'steps_result': result}
            else:
                result = await self._execute_workflow_steps(false_steps, context)
                return {'status': 'completed', 'condition_result': False, 'steps_result': result}
                
        except Exception as e:
            logger.error(f"条件步骤失败: {e}")
            raise
    
    async def _process_loop_step(self, config: dict, context: dict) -> dict:
        """处理循环步骤"""
        try:
            loop_type = config.get('loop_type')  # for, while
            loop_config = config.get('loop_config', {})
            loop_steps = config.get('loop_steps', [])
            
            results = []
            
            if loop_type == 'for':
                # for循环
                items = loop_config.get('items', [])
                for item in items:
                    # 设置循环变量
                    context['variables']['loop_item'] = item
                    result = await self._execute_workflow_steps(loop_steps, context)
                    results.append(result)
                    
            elif loop_type == 'while':
                # while循环
                condition = loop_config.get('condition')
                max_iterations = loop_config.get('max_iterations', 100)
                
                iteration = 0
                while iteration < max_iterations:
                    if not await self._evaluate_condition(condition, context):
                        break
                    
                    context['variables']['loop_iteration'] = iteration
                    result = await self._execute_workflow_steps(loop_steps, context)
                    results.append(result)
                    iteration += 1
            
            return {'status': 'completed', 'loop_results': results}
            
        except Exception as e:
            logger.error(f"循环步骤失败: {e}")
            raise
    
    async def _process_parallel_step(self, config: dict, context: dict) -> dict:
        """处理并行步骤"""
        try:
            parallel_branches = config.get('parallel_branches', [])
            
            # 创建并行任务
            tasks = []
            for branch in parallel_branches:
                task = self._execute_workflow_steps(branch.get('steps', []), context.copy())
                tasks.append(task)
            
            # 等待所有任务完成
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            return {'status': 'completed', 'parallel_results': results}
            
        except Exception as e:
            logger.error(f"并行步骤失败: {e}")
            raise
    
    async def _evaluate_condition(self, condition: dict, context: dict) -> bool:
        """评估条件"""
        try:
            condition_type = condition.get('type')
            
            if condition_type == 'step_result':
                # 基于步骤结果的条件
                step_id = condition.get('step_id')
                field = condition.get('field')
                operator = condition.get('operator')
                value = condition.get('value')
                
                step_result = context['step_results'].get(step_id, {})
                actual_value = step_result.get(field)
                
                return self._compare_values(actual_value, operator, value)
                
            elif condition_type == 'variable':
                # 基于变量的条件
                variable_name = condition.get('variable_name')
                operator = condition.get('operator')
                value = condition.get('value')
                
                actual_value = context['variables'].get(variable_name)
                
                return self._compare_values(actual_value, operator, value)
            
            return False
            
        except Exception as e:
            logger.error(f"条件评估失败: {e}")
            return False
    
    def _compare_values(self, actual: Any, operator: str, expected: Any) -> bool:
        """比较值"""
        try:
            if operator == 'eq':
                return actual == expected
            elif operator == 'ne':
                return actual != expected
            elif operator == 'gt':
                return actual > expected
            elif operator == 'gte':
                return actual >= expected
            elif operator == 'lt':
                return actual < expected
            elif operator == 'lte':
                return actual <= expected
            elif operator == 'in':
                return actual in expected
            elif operator == 'not_in':
                return actual not in expected
            elif operator == 'contains':
                return expected in actual
            elif operator == 'not_contains':
                return expected not in actual
            else:
                return False
        except Exception:
            return False
    
    async def process_batch(self, task_data: dict) -> dict:
        """处理批量任务"""
        try:
            batch_id = task_data.get('batch_id')
            batch_type = task_data.get('batch_type')
            items = task_data.get('items', [])
            user_id = task_data.get('user_id')
            
            results = []
            total_items = len(items)
            
            for i, item in enumerate(items):
                try:
                    # 更新进度
                    progress = int((i / total_items) * 100)
                    
                    # 处理单个项目
                    if batch_type == 'image_processing':
                        result = await self._process_batch_image_item(item, user_id)
                    elif batch_type == 'workflow_execution':
                        result = await self._process_batch_workflow_item(item, user_id)
                    else:
                        raise ValueError(f"不支持的批量类型: {batch_type}")
                    
                    results.append(result)
                    
                    # 发送进度通知
                    await broadcast_notification({
                        'type': 'batch_progress',
                        'batch_id': batch_id,
                        'progress': progress,
                        'current_item': i + 1,
                        'total_items': total_items
                    }, user_id)
                    
                except Exception as e:
                    logger.error(f"批量项目处理失败: {e}")
                    results.append({
                        'status': 'failed',
                        'error': str(e),
                        'item': item
                    })
            
            # 发送完成通知
            await broadcast_notification({
                'type': 'batch_completed',
                'batch_id': batch_id,
                'total_items': total_items,
                'successful': len([r for r in results if r.get('status') == 'success']),
                'failed': len([r for r in results if r.get('status') == 'failed'])
            }, user_id)
            
            return {
                'status': 'completed',
                'batch_id': batch_id,
                'results': results,
                'total_items': total_items
            }
            
        except Exception as e:
            logger.error(f"批量任务失败: {e}")
            raise
    
    async def _process_batch_image_item(self, item: dict, user_id: str) -> dict:
        """处理批量图像项目"""
        # 实现批量图像处理逻辑
        pass
    
    async def _process_batch_workflow_item(self, item: dict, user_id: str) -> dict:
        """处理批量工作流项目"""
        # 实现批量工作流处理逻辑
        pass