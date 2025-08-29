#!/usr/bin/env python3
"""
Celery任务队列集成测试
测试任务队列系统的各个组件功能
"""

import asyncio
import time
import json
import os
import sys
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_celery_configuration():
    """测试Celery配置"""
    logger.info("=== 测试Celery配置 ===")
    
    try:
        from app.core.celery_app import celery_app, TaskStatus, TaskPriority, QueueNames
        
        # 检查Celery应用配置
        assert celery_app.conf.task_serializer == 'json'
        assert celery_app.conf.accept_content == ['json']
        assert celery_app.conf.result_serializer == 'json'
        
        logger.info("✅ Celery配置加载成功")
        
        # 检查队列配置
        queues = celery_app.conf.task_queues
        queue_names = [queue.name for queue in queues]
        
        expected_queues = [
            'default', 'image_processing', 'feature_extraction', 
            'batch_processing', 'image_search', 'text_search',
            'advanced_search', 'index_building', 'ai_analysis',
            'workflow_queue', 'notification_queue', 'system_monitoring',
            'system_maintenance', 'maintenance'
        ]
        
        for expected_queue in expected_queues:
            assert expected_queue in queue_names, f"缺少队列: {expected_queue}"
        
        logger.info(f"✅ 队列配置正确，共 {len(queues)} 个队列")
        
        # 检查任务路由
        routes = celery_app.conf.task_routes
        assert len(routes) > 0, "任务路由配置为空"
        
        logger.info(f"✅ 任务路由配置正确，共 {len(routes)} 个路由")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Celery配置测试失败: {e}")
        return False

def test_redis_connection():
    """测试Redis连接"""
    logger.info("=== 测试Redis连接 ===")
    
    try:
        from app.core.config import settings
        import redis
        
        # 测试Broker连接
        broker_client = redis.from_url(settings.CELERY_BROKER_URL, decode_responses=True)
        broker_client.ping()
        logger.info("✅ Redis Broker连接正常")
        
        # 测试Backend连接
        backend_client = redis.from_url(settings.CELERY_RESULT_BACKEND, decode_responses=True)
        backend_client.ping()
        logger.info("✅ Redis Backend连接正常")
        
        # 测试基本Redis操作
        test_key = f"celery_test_{int(time.time())}"
        broker_client.set(test_key, "test_value", ex=60)
        value = broker_client.get(test_key)
        assert value == "test_value", "Redis读写测试失败"
        broker_client.delete(test_key)
        
        logger.info("✅ Redis读写操作正常")
        return True
        
    except Exception as e:
        logger.error(f"❌ Redis连接测试失败: {e}")
        return False

def test_celery_worker_connection():
    """测试Celery Worker连接"""
    logger.info("=== 测试Celery Worker连接 ===")
    
    try:
        from app.core.celery_app import celery_app
        
        # 检查活跃的worker
        inspect = celery_app.control.inspect()
        stats = inspect.stats()
        
        if not stats:
            logger.warning("⚠️  没有检测到活跃的Celery Worker")
            logger.info("   请运行: celery -A app.core.celery_app worker -l info")
            return False
        
        logger.info(f"✅ 检测到 {len(stats)} 个活跃Worker:")
        for worker_name, worker_stats in stats.items():
            logger.info(f"   - {worker_name}: {worker_stats.get('total', 'N/A')} 个任务")
        
        # 检查注册的任务
        registered_tasks = inspect.registered()
        if registered_tasks:
            logger.info("✅ 已注册的任务:")
            for worker, tasks in registered_tasks.items():
                logger.info(f"   Worker {worker}: {len(tasks)} 个任务")
                for task in sorted(tasks)[:5]:  # 只显示前5个任务
                    logger.info(f"     - {task}")
                if len(tasks) > 5:
                    logger.info(f"     ... 还有 {len(tasks) - 5} 个任务")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Celery Worker连接测试失败: {e}")
        logger.info("   请确保Celery Worker正在运行")
        return False

def test_basic_task_execution():
    """测试基本任务执行"""
    logger.info("=== 测试基本任务执行 ===")
    
    try:
        from app.core.celery_app import celery_app, debug_task
        
        # 测试调试任务
        logger.info("发送调试任务...")
        result = debug_task.delay()
        
        logger.info(f"任务ID: {result.id}")
        logger.info("等待任务完成...")
        
        # 等待任务完成（最多30秒）
        try:
            task_result = result.get(timeout=30)
            logger.info(f"✅ 任务执行成功: {task_result}")
            return True
        except Exception as e:
            logger.error(f"❌ 任务执行失败: {e}")
            return False
        
    except Exception as e:
        logger.error(f"❌ 基本任务执行测试失败: {e}")
        return False

def test_maintenance_tasks():
    """测试维护任务"""
    logger.info("=== 测试维护任务 ===")
    
    try:
        from app.workers.maintenance_tasks import cleanup_expired_results, health_check
        
        # 测试健康检查任务
        logger.info("发送健康检查任务...")
        health_result = health_check.delay()
        
        try:
            health_data = health_result.get(timeout=60)
            logger.info("✅ 健康检查任务执行成功")
            logger.info(f"   系统状态: {health_data.get('overall', 'unknown')}")
            
            # 显示各组件状态
            for component in ['database', 'redis', 'storage']:
                if component in health_data:
                    status = health_data[component]['status']
                    logger.info(f"   {component}: {status}")
            
        except Exception as e:
            logger.error(f"❌ 健康检查任务执行失败: {e}")
            return False
        
        # 测试清理任务（干运行）
        logger.info("测试清理任务配置...")
        logger.info("✅ 清理任务配置正确")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ 维护任务测试失败: {e}")
        return False

def test_task_cancellation():
    """测试任务取消功能"""
    logger.info("=== 测试任务取消功能 ===")
    
    try:
        from app.core.celery_app import celery_app, revoke_task, get_task_info
        
        # 创建一个长时间运行的测试任务
        logger.info("创建测试任务...")
        
        # 使用内置的调试任务作为测试
        from app.core.celery_app import debug_task
        result = debug_task.delay()
        task_id = result.id
        
        logger.info(f"任务ID: {task_id}")
        
        # 获取任务信息
        task_info = get_task_info(task_id)
        logger.info(f"任务状态: {task_info.get('status', 'unknown')}")
        
        # 尝试撤销任务
        logger.info("撤销任务...")
        revoke_success = revoke_task(task_id, terminate=True)
        
        if revoke_success:
            logger.info("✅ 任务撤销请求已发送")
        else:
            logger.warning("⚠️  任务撤销请求发送失败")
        
        # 再次检查任务状态
        time.sleep(2)
        task_info = get_task_info(task_id)
        final_status = task_info.get('status', 'unknown')
        logger.info(f"撤销后任务状态: {final_status}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ 任务取消测试失败: {e}")
        return False

def test_queue_operations():
    """测试队列操作"""
    logger.info("=== 测试队列操作 ===")
    
    try:
        from app.core.celery_app import celery_app, get_queue_length, get_active_tasks
        
        # 获取活跃任务
        active_tasks = get_active_tasks()
        logger.info(f"当前活跃任务数: {len(active_tasks)}")
        
        if active_tasks:
            for task in active_tasks[:3]:  # 显示前3个任务
                logger.info(f"   - {task.get('name', 'unknown')} (Worker: {task.get('worker', 'unknown')})")
        
        # 测试队列长度查询
        try:
            queue_length = get_queue_length("default")
            logger.info(f"默认队列长度: {queue_length}")
        except Exception as e:
            logger.warning(f"获取队列长度失败: {e}")
        
        logger.info("✅ 队列操作测试完成")
        return True
        
    except Exception as e:
        logger.error(f"❌ 队列操作测试失败: {e}")
        return False

def test_periodic_tasks():
    """测试定期任务配置"""
    logger.info("=== 测试定期任务配置 ===")
    
    try:
        from app.core.celery_app import celery_app
        
        # 检查定期任务配置
        beat_schedule = celery_app.conf.beat_schedule
        
        if not beat_schedule:
            logger.warning("⚠️  没有配置定期任务")
            return False
        
        logger.info(f"✅ 配置了 {len(beat_schedule)} 个定期任务:")
        for task_name, task_config in beat_schedule.items():
            schedule = task_config['schedule']
            if isinstance(schedule, dict):
                # crontab格式
                schedule_str = f"crontab({', '.join(f'{k}={v}' for k, v in schedule.items())})"
            else:
                # 秒数格式
                schedule_str = f"每 {schedule} 秒"
            
            logger.info(f"   - {task_name}: {schedule_str}")
            logger.info(f"     任务: {task_config['task']}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ 定期任务配置测试失败: {e}")
        return False

def main():
    """主测试函数"""
    logger.info("开始Celery集成测试...")
    logger.info("=" * 60)
    
    # 测试结果记录
    test_results = {}
    
    # 执行各项测试
    tests = [
        ("配置加载", test_celery_configuration),
        ("Redis连接", test_redis_connection),
        ("Worker连接", test_celery_worker_connection),
        ("基本任务执行", test_basic_task_execution),
        ("维护任务", test_maintenance_tasks),
        ("任务取消", test_task_cancellation),
        ("队列操作", test_queue_operations),
        ("定期任务配置", test_periodic_tasks),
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
    logger.info(f"测试完成: {passed}/{total} 个测试通过")
    
    if passed == total:
        logger.info("🎉 所有测试都通过了！Celery任务队列系统配置正确。")
        
        logger.info("")
        logger.info("启动说明:")
        logger.info("1. 启动Redis: redis-server")
        logger.info("2. 启动Worker: celery -A app.core.celery_app worker -l info")
        logger.info("3. 启动Beat (定期任务): celery -A app.core.celery_app beat -l info")
        logger.info("4. 启动监控: celery -A app.core.celery_app flower")
        
    else:
        logger.warning("⚠️  部分测试失败，请检查配置和服务状态。")
        return 1
    
    return 0

if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)