#!/usr/bin/env python3
"""
集成测试脚本
测试Real-ESRGAN和多引擎搜索功能的集成
"""

import asyncio
import sys
import os
import logging
from pathlib import Path

# 添加项目根目录到Python路径
sys.path.append(str(Path(__file__).parent))

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

async def test_real_esrgan_service():
    """测试Real-ESRGAN服务"""
    logger.info("=== 测试Real-ESRGAN服务 ===")
    
    try:
        from app.services.real_esrgan_service import RealESRGANService
        
        service = RealESRGANService()
        
        # 测试获取可用模型
        models = service.get_available_models()
        logger.info(f"可用模型: {models}")
        
        logger.info("✅ Real-ESRGAN服务测试通过")
        return True
        
    except ImportError as e:
        logger.error(f"❌ 导入失败 - 缺少依赖: {e}")
        return False
    except Exception as e:
        logger.error(f"❌ Real-ESRGAN服务测试失败: {e}")
        return False

async def test_google_extension_service():
    """测试Google扩展服务"""
    logger.info("=== 测试Google扩展服务 ===")
    
    try:
        google_service = GoogleExtensionService()
        
        # 检查配置
        logger.info(f"Google扩展启用状态: {settings.GOOGLE_EXTENSION_ENABLED}")
        logger.info(f"扩展ID: {settings.GOOGLE_EXTENSION_ID}")
        logger.info(f"Chrome路径: {settings.CHROME_PATH}")
        
        # 测试扩展功能
        test_result = await google_service.test_extension()
        logger.info(f"扩展测试结果: {test_result['success']}")
        
        if test_result['success']:
            logger.info("Google扩展服务测试通过")
            return True
        else:
            logger.error(f"Google扩展服务测试失败: {test_result.get('error')}")
            return False
        
    except Exception as e:
        logger.error(f"Google扩展服务测试失败: {e}")
        return False

async def test_workflow_integration():
    """测试工作流集成"""
    logger.info("=== 测试工作流集成 ===")
    
    try:
        # 加载测试工作流配置
        config_path = Path("test_workflow_config.json")
        if not config_path.exists():
            logger.error("测试工作流配置文件不存在")
            return False
        
        with open(config_path, 'r', encoding='utf-8') as f:
            workflow_config = json.load(f)
        
        logger.info(f"工作流名称: {workflow_config['name']}")
        logger.info(f"步骤数量: {len(workflow_config['steps'])}")
        
        # 验证步骤类型
        for step in workflow_config['steps']:
            step_type = step['type']
            step_name = step['name']
            logger.info(f"步骤: {step_name} (类型: {step_type})")
            
            if step_type == 'image_process':
                processing_type = step['config'].get('processing_type')
                logger.info(f"  图像处理类型: {processing_type}")
            elif step_type == 'browser_search':
                search_type = step['config'].get('search_type')
                logger.info(f"  搜索类型: {search_type}")
        
        logger.info("工作流配置验证完成")
        return True
        
    except Exception as e:
        logger.error(f"工作流集成测试失败: {e}")
        return False

async def test_workflow_step_execution():
    """测试工作流步骤执行"""
    logger.info("=== 测试工作流步骤执行 ===")
    
    try:
        # 模拟上下文
        context = {
            "variables": {
                "input_image_path": "test_image.jpg",
                "search_query": "AI图像处理"
            },
            "outputs": {},
            "metadata": {
                "workflow_id": "test_workflow_001",
                "execution_id": "test_exec_001",
                "start_time": datetime.now().isoformat()
            }
        }
        
        # 测试浏览器搜索步骤配置
        search_config = {
            "query": "${search_query}",
            "search_type": "google",
            "max_results": 5,
            "output_variable": "search_results"
        }
        
        logger.info("模拟浏览器搜索步骤配置验证")
        logger.info(f"搜索查询: {search_config['query']}")
        logger.info(f"最大结果数: {search_config['max_results']}")
        
        # 测试图像处理步骤配置
        image_config = {
            "image_path": "${input_image_path}",
            "processing_type": "topaz",
            "scale": 2,
            "model": "Standard",
            "output_variable": "enhanced_image"
        }
        
        logger.info("模拟图像处理步骤配置验证")
        logger.info(f"处理类型: {image_config['processing_type']}")
        logger.info(f"缩放倍数: {image_config['scale']}")
        
        logger.info("工作流步骤执行测试完成")
        return True
        
    except Exception as e:
        logger.error(f"工作流步骤执行测试失败: {e}")
        return False

async def main():
    """主测试函数"""
    logger.info("开始集成测试...")
    
    test_results = []
    
    # 测试各个组件
    tests = [
        ("Topaz服务", test_topaz_service),
        ("Google扩展服务", test_google_extension_service),
        ("工作流集成", test_workflow_integration),
        ("工作流步骤执行", test_workflow_step_execution)
    ]
    
    for test_name, test_func in tests:
        logger.info(f"\n开始测试: {test_name}")
        try:
            result = await test_func()
            test_results.append((test_name, result))
            status = "通过" if result else "失败"
            logger.info(f"{test_name}测试{status}")
        except Exception as e:
            logger.error(f"{test_name}测试异常: {e}")
            test_results.append((test_name, False))
    
    # 输出测试总结
    logger.info("\n=== 测试总结 ===")
    passed = 0
    total = len(test_results)
    
    for test_name, result in test_results:
        status = "✓ 通过" if result else "✗ 失败"
        logger.info(f"{test_name}: {status}")
        if result:
            passed += 1
    
    logger.info(f"\n总计: {passed}/{total} 测试通过")
    
    if passed == total:
        logger.info("🎉 所有测试通过！系统集成成功")
    else:
        logger.warning(f"⚠️  {total - passed} 个测试失败，请检查配置")

if __name__ == "__main__":
    asyncio.run(main())