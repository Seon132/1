"""
Topaz GUI自动化测试脚本
用于验证GUI自动化是否正常工作
"""

import asyncio
import os
import sys
from pathlib import Path

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))

from app.services.topaz_gui_automation import TopazGUIAutomation
from app.core.config import settings
from loguru import logger

# 配置日志
logger.remove()
logger.add(sys.stderr, level="INFO")
logger.add("topaz_gui_test.log", rotation="500 KB", level="DEBUG")


async def test_topaz_automation():
    """测试Topaz GUI自动化"""
    try:
        logger.info("开始测试Topaz GUI自动化")
        
        # 初始化自动化控制器
        automation = TopazGUIAutomation()
        
        # 测试Topaz安装
        test_result = await automation.test_automation()
        logger.info(f"测试结果: {test_result}")
        
        if not test_result['success']:
            logger.error(f"测试失败: {test_result.get('error', '未知错误')}")
            return
        
        # 如果需要进一步测试，可以尝试增强一张测试图片
        if len(sys.argv) > 1 and sys.argv[1] == "--enhance":
            # 创建测试图像路径
            test_input = Path("test_input.jpg")
            test_output = Path("test_output.jpg")
            
            # 如果测试图像不存在，使用一个默认图像
            if not test_input.exists():
                # 获取uploads目录中的第一张jpg图片
                uploads_dir = Path(settings.UPLOAD_DIR)
                if uploads_dir.exists():
                    for file in uploads_dir.glob("**/*.jpg"):
                        test_input = file
                        break
            
            if test_input.exists():
                logger.info(f"测试增强图像: {test_input}")
                result = await automation.enhance_image(
                    str(test_input),
                    str(test_output),
                    scale=2,
                    model="Standard"
                )
                logger.info(f"增强结果: {result}")
            else:
                logger.warning("未找到测试图像，跳过增强测试")
        
        logger.info("测试完成")
        
    except Exception as e:
        logger.exception(f"测试过程中发生错误: {e}")


if __name__ == "__main__":
    asyncio.run(test_topaz_automation())
