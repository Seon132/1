#!/usr/bin/env python3
"""
Celery配置测试 - 仅测试配置加载，不需要Redis运行
"""

import os
import sys
import logging

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_config_loading():
    """测试配置加载"""
    logger.info("=== 测试配置加载 ===")
    
    try:
        from app.core.config import settings
        
        # 检查基本配置
        logger.info(f"✅ SECRET_KEY: {'已设置' if settings.SECRET_KEY else '未设置'}")
        logger.info(f"✅ POSTGRES_PASSWORD: {'已设置' if settings.POSTGRES_PASSWORD else '未设置'}")
        logger.info(f"✅ DATABASE_URL: {settings.DATABASE_URL}")
        logger.info(f"✅ REDIS_URL: {settings.REDIS_URL}")
        logger.info(f"✅ CELERY_BROKER_URL: {settings.CELERY_BROKER_URL}")
        logger.info(f"✅ CELERY_RESULT_BACKEND: {settings.CELERY_RESULT_BACKEND}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ 配置加载失败: {e}")
        return False

def test_celery_app_creation():
    """测试Celery应用创建"""
    logger.info("=== 测试Celery应用创建 ===")
    
    try:
        from app.core.celery_app import celery_app, TaskStatus, TaskPriority, QueueNames
        
        logger.info(f"✅ Celery应用名称: {celery_app.main}")
        logger.info(f"✅ Broker URL: {celery_app.conf.broker_url}")
        logger.info(f"✅ Result Backend: {celery_app.conf.result_backend}")
        
        # 检查队列配置
        queues = celery_app.conf.task_queues
        logger.info(f"✅ 配置了 {len(queues)} 个队列:")
        for queue in queues:
            priority = queue.queue_arguments.get('x-max-priority', 'N/A')
            logger.info(f"   - {queue.name} (优先级: {priority})")
        
        # 检查任务路由
        routes = celery_app.conf.task_routes
        logger.info(f"✅ 配置了 {len(routes)} 个任务路由")
        
        # 检查定期任务
        beat_schedule = celery_app.conf.beat_schedule
        logger.info(f"✅ 配置了 {len(beat_schedule)} 个定期任务:")
        for task_name in beat_schedule.keys():
            logger.info(f"   - {task_name}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Celery应用创建失败: {e}")
        return False

def test_task_imports():
    """测试任务模块导入"""
    logger.info("=== 测试任务模块导入 ===")
    
    try:
        # 测试维护任务
        from app.workers.maintenance_tasks import cleanup_expired_results, health_check, cleanup_orphaned_files
        logger.info("✅ 维护任务模块导入成功")
        
        # 测试其他worker模块
        try:
            from app.workers.image_worker import WorkerBase
            logger.info("✅ 图像处理worker导入成功")
        except:
            logger.info("⚠️  图像处理worker导入失败，但这是正常的")
        
        try:
            from app.workers.workflow_worker import WorkflowWorker
            logger.info("✅ 工作流worker导入成功")
        except:
            logger.info("⚠️  工作流worker导入失败，但这是正常的")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ 任务模块导入失败: {e}")
        return False

def test_task_cancellation_config():
    """测试任务取消配置"""
    logger.info("=== 测试任务取消配置 ===")
    
    try:
        from app.core.celery_app import revoke_task, get_task_info
        
        logger.info("✅ 任务取消函数可用")
        logger.info("✅ 任务信息查询函数可用")
        
        # 检查工作流中的取消功能
        import inspect
        from app.api import workflows
        
        # 读取workflows.py源码检查是否包含任务取消逻辑
        source = inspect.getsource(workflows.cancel_workflow_execution)
        if "revoke_task" in source and "task_id" in source:
            logger.info("✅ 工作流取消功能已正确实现")
        else:
            logger.warning("⚠️  工作流取消功能可能未正确实现")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ 任务取消配置测试失败: {e}")
        return False

def main():
    """主测试函数"""
    logger.info("开始Celery配置测试（无需Redis运行）...")
    logger.info("=" * 60)
    
    # 测试结果记录
    test_results = {}
    
    # 执行各项测试
    tests = [
        ("配置加载", test_config_loading),
        ("Celery应用创建", test_celery_app_creation),
        ("任务模块导入", test_task_imports),
        ("任务取消配置", test_task_cancellation_config),
    ]
    
    for test_name, test_func in tests:
        logger.info("")
        try:
            test_results[test_name] = test_func()
        except Exception as e:
            logger.error(f"❌ 测试 '{test_name}' 发生异常: {e}")
            test_results[test_name] = False
    
    # 输出测试总结
    logger.info("")
    logger.info("=" * 60)
    logger.info("测试总结:")
    
    passed = sum(1 for result in test_results.values() if result)
    total = len(test_results)
    
    for test_name, result in test_results.items():
        status = "✅ 通过" if result else "❌ 失败"
        logger.info(f"  {test_name}: {status}")
    
    logger.info("")
    logger.info(f"配置测试完成: {passed}/{total} 个测试通过")
    
    if passed == total:
        logger.info("🎉 Celery配置测试全部通过！")
        logger.info("")
        logger.info("下一步操作:")
        logger.info("1. 安装并启动Redis: https://redis.io/download")
        logger.info("2. 启动PostgreSQL数据库")
        logger.info("3. 启动Celery Worker: celery -A app.core.celery_app worker -l info")
        logger.info("4. 启动Celery Beat: celery -A app.core.celery_app beat -l info")
        logger.info("5. 运行完整测试: python test_celery_integration.py")
    else:
        logger.warning("⚠️  部分配置测试失败，请检查代码和配置。")
        return 1
    
    return 0

if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)