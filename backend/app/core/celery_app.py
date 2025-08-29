"""
Celery应用配置
"""

from celery import Celery
from kombu import Queue
import os
from .config import settings

# 创建Celery应用实例
celery_app = Celery(
    "ai_image_processor",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        'app.tasks',
        'app.workers.image_worker',
        'app.workers.search_worker',
        'app.workers.system_worker',
        'app.workers.workflow_worker',
        'app.workers.notification_worker',
        'app.workers.maintenance_tasks'
    ]
)

# Celery配置
celery_app.conf.update(
    # 任务序列化
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    
    # 任务路由
    task_routes={
        # 原有任务
        'app.tasks.process_image': {'queue': 'image_processing'},
        'app.tasks.extract_image_features': {'queue': 'feature_extraction'},
        'app.tasks.search_similar_images': {'queue': 'image_search'},
        'app.tasks.analyze_image_with_ai': {'queue': 'ai_analysis'},
        'app.tasks.batch_process_images': {'queue': 'batch_processing'},
        
        # 图像处理Worker任务
        'app.workers.image_worker.process_image': {'queue': 'image_processing'},
        'app.workers.image_worker.extract_features': {'queue': 'feature_extraction'},
        'app.workers.image_worker.generate_thumbnail': {'queue': 'image_processing'},
        'app.workers.image_worker.batch_process_images': {'queue': 'batch_processing'},
        'app.workers.image_worker.cleanup_temp_files': {'queue': 'maintenance'},
        
        # 新增图像处理任务
        'image_process_task': {'queue': 'image_processing'},
        'image_analysis_task': {'queue': 'ai_analysis'},
        'image_batch_task': {'queue': 'batch_processing'},
        
        # 搜索Worker任务
        'app.workers.search_worker.search_similar_images': {'queue': 'image_search'},
        'app.workers.search_worker.search_by_text': {'queue': 'text_search'},
        'app.workers.search_worker.build_search_index': {'queue': 'index_building'},
        'app.workers.search_worker.advanced_search': {'queue': 'advanced_search'},
        'app.workers.search_worker.cleanup_search_history': {'queue': 'maintenance'},
        
        # 新增搜索任务
        'search_similarity_task': {'queue': 'image_search'},
        'search_text_task': {'queue': 'text_search'},
        'search_index_task': {'queue': 'index_building'},
        
        # 系统Worker任务
        'app.workers.system_worker.system_health_check': {'queue': 'system_monitoring'},
        'app.workers.system_worker.cleanup_orphaned_files': {'queue': 'maintenance'},
        'app.workers.system_worker.backup_database': {'queue': 'system_maintenance'},
        'app.workers.system_worker.monitor_performance': {'queue': 'system_monitoring'},
        'app.workers.system_worker.generate_system_report': {'queue': 'system_maintenance'},
        
        # 新增系统任务
        'system_health_task': {'queue': 'system_monitoring'},
        'system_cleanup_task': {'queue': 'maintenance'},
        'system_backup_task': {'queue': 'system_maintenance'},
        'system_monitor_task': {'queue': 'system_monitoring'},
        
        # 工作流任务
        'workflow_execution_task': {'queue': 'workflow_queue'},
        'workflow_validation_task': {'queue': 'workflow_queue'},
        'workflow_step_task': {'queue': 'workflow_queue'},
        
        # 通知任务
        'notification_send_task': {'queue': 'notification_queue'},
        'notification_broadcast_task': {'queue': 'notification_queue'},
        'notification_cleanup_task': {'queue': 'maintenance'},
        'notification_offline_task': {'queue': 'notification_queue'},
    },
    
    # 队列配置
    task_default_queue='default',
    task_queues=(
        # 默认队列
        Queue('default', routing_key='default'),
        
        # 图像处理相关队列
        Queue('image_processing', routing_key='image_processing', 
              queue_arguments={'x-max-priority': 8}),
        Queue('feature_extraction', routing_key='feature_extraction',
              queue_arguments={'x-max-priority': 7}),
        Queue('batch_processing', routing_key='batch_processing',
              queue_arguments={'x-max-priority': 4}),
        
        # 搜索相关队列
        Queue('image_search', routing_key='image_search',
              queue_arguments={'x-max-priority': 6}),
        Queue('text_search', routing_key='text_search',
              queue_arguments={'x-max-priority': 6}),
        Queue('advanced_search', routing_key='advanced_search',
              queue_arguments={'x-max-priority': 5}),
        Queue('index_building', routing_key='index_building',
              queue_arguments={'x-max-priority': 3}),
        
        # AI分析队列
        Queue('ai_analysis', routing_key='ai_analysis',
              queue_arguments={'x-max-priority': 7}),
        
        # 工作流队列
        Queue('workflow_queue', routing_key='workflow_queue',
              queue_arguments={'x-max-priority': 6}),
        
        # 通知队列
        Queue('notification_queue', routing_key='notification_queue',
              queue_arguments={'x-max-priority': 5}),
        
        # 系统监控队列
        Queue('system_monitoring', routing_key='system_monitoring',
              queue_arguments={'x-max-priority': 2}),
        Queue('system_maintenance', routing_key='system_maintenance',
              queue_arguments={'x-max-priority': 1}),
        
        # 维护清理队列
        Queue('maintenance', routing_key='maintenance',
              queue_arguments={'x-max-priority': 1}),
    ),
    
    # 任务执行配置
    task_soft_time_limit=300,  # 5分钟软限制
    task_time_limit=600,       # 10分钟硬限制
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    
    # 结果配置
    result_expires=3600,  # 结果保存1小时
    result_persistent=True,
    
    # 监控配置
    worker_send_task_events=True,
    task_send_sent_event=True,
    
    # 错误处理
    task_reject_on_worker_lost=True,
    task_ignore_result=False,
    
    # 定时任务配置
    beat_schedule={
        # 原有定时任务
        'cleanup-expired-tasks': {
            'task': 'app.tasks.cleanup_expired_tasks',
            'schedule': 3600.0,  # 每小时执行一次
        },
        'system-health-check': {
            'task': 'app.tasks.system_health_check',
            'schedule': 300.0,   # 每5分钟执行一次
        },
        
        # 新增Worker定时任务
        'worker-system-health-check': {
            'task': 'app.workers.system_worker.system_health_check',
            'schedule': 300.0,  # 每5分钟执行一次
            'options': {'queue': 'system_monitoring'}
        },
        'cleanup-orphaned-files': {
            'task': 'app.workers.system_worker.cleanup_orphaned_files',
            'schedule': {
                'hour': 2,
                'minute': 0
            },  # 每天凌晨2点
            'options': {'queue': 'maintenance'}
        },
        'backup-database': {
            'task': 'app.workers.system_worker.backup_database',
            'schedule': {
                'hour': 3,
                'minute': 0
            },  # 每天凌晨3点
            'options': {'queue': 'system_maintenance'}
        },
        'monitor-performance': {
            'task': 'app.workers.system_worker.monitor_performance',
            'schedule': 600.0,  # 每10分钟执行一次
            'options': {'queue': 'system_monitoring'}
        },
        'cleanup-search-history': {
            'task': 'app.workers.search_worker.cleanup_search_history',
            'schedule': {
                'hour': 1,
                'minute': 0
            },  # 每天凌晨1点
            'options': {'queue': 'maintenance'}
        },
        'cleanup-temp-files': {
            'task': 'app.workers.image_worker.cleanup_temp_files',
            'schedule': 3600.0,  # 每小时执行一次
            'options': {'queue': 'maintenance'}
        },
        'rebuild-search-index': {
            'task': 'app.workers.search_worker.build_search_index',
            'schedule': {
                'hour': 4,
                'minute': 0
            },  # 每天凌晨4点
            'args': (False,),  # 增量模式
            'options': {'queue': 'index_building'}
        },
        'generate-system-report': {
            'task': 'app.workers.system_worker.generate_system_report',
            'schedule': {
                'hour': 5,
                'minute': 0,
                'day_of_week': 1  # 每周一
            },
            'options': {'queue': 'system_maintenance'}
        },
    },
)

# 任务状态常量
class TaskStatus:
    PENDING = 'PENDING'
    STARTED = 'STARTED'
    SUCCESS = 'SUCCESS'
    FAILURE = 'FAILURE'
    RETRY = 'RETRY'
    REVOKED = 'REVOKED'

# 任务优先级常量
class TaskPriority:
    LOW = 1
    NORMAL = 5
    HIGH = 9
    URGENT = 10

# 队列名称常量
class QueueNames:
    DEFAULT = 'default'
    
    # 图像处理相关队列
    IMAGE_PROCESSING = 'image_processing'
    FEATURE_EXTRACTION = 'feature_extraction'
    BATCH_PROCESSING = 'batch_processing'
    
    # 搜索相关队列
    IMAGE_SEARCH = 'image_search'
    TEXT_SEARCH = 'text_search'
    ADVANCED_SEARCH = 'advanced_search'
    INDEX_BUILDING = 'index_building'
    
    # AI分析队列
    AI_ANALYSIS = 'ai_analysis'
    
    # 系统监控队列
    SYSTEM_MONITORING = 'system_monitoring'
    SYSTEM_MAINTENANCE = 'system_maintenance'
    
    # 维护清理队列
    MAINTENANCE = 'maintenance'

def get_task_info(task_id: str) -> dict:
    """获取任务信息"""
    try:
        result = celery_app.AsyncResult(task_id)
        return {
            'task_id': task_id,
            'status': result.status,
            'result': result.result if result.successful() else None,
            'error': str(result.result) if result.failed() else None,
            'traceback': result.traceback if result.failed() else None,
        }
    except Exception as e:
        return {
            'task_id': task_id,
            'status': 'ERROR',
            'error': str(e)
        }

def revoke_task(task_id: str, terminate: bool = False) -> bool:
    """撤销任务"""
    try:
        celery_app.control.revoke(task_id, terminate=terminate)
        return True
    except Exception as e:
        return False

def get_active_tasks() -> list:
    """获取活跃任务列表"""
    try:
        inspect = celery_app.control.inspect()
        active_tasks = inspect.active()
        if active_tasks:
            all_tasks = []
            for worker, tasks in active_tasks.items():
                for task in tasks:
                    task['worker'] = worker
                    all_tasks.append(task)
            return all_tasks
        return []
    except Exception as e:
        return []

def get_queue_length(queue_name: str = 'default') -> int:
    """获取队列长度"""
    try:
        inspect = celery_app.control.inspect()
        reserved = inspect.reserved()
        if reserved:
            for worker, tasks in reserved.items():
                # 这里简化处理，实际可能需要更复杂的逻辑
                return len(tasks)
        return 0
    except Exception as e:
        return 0

def purge_queue(queue_name: str = 'default') -> int:
    """清空队列"""
    try:
        return celery_app.control.purge()
    except Exception as e:
        return 0

@celery_app.task(bind=True)
def debug_task(self):
    """调试任务"""
    import os
    print(f'Request: {self.request!r}')
    return {
        "message": "Debug task completed", 
        "worker_id": os.getpid(),
        "task_id": self.request.id
    }

# 导出主要对象
__all__ = [
    'celery_app',
    'TaskStatus',
    'TaskPriority', 
    'QueueNames',
    'get_task_info',
    'revoke_task',
    'get_active_tasks',
    'get_queue_length',
    'purge_queue',
    'debug_task'
]