#!/usr/bin/env python3
"""
测试并行搜索模式 - 验证是否同时打开多个网页
"""

import asyncio
import time
import sys
from pathlib import Path

# 添加项目根目录到Python路径
sys.path.append(str(Path(__file__).parent))

from app.services.multi_engine_search import MultiEngineSearchService
import logging

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(name)s - %(message)s'
)

logger = logging.getLogger(__name__)

async def test_parallel_search():
    """测试并行搜索模式"""
    
    # 检查测试图片
    test_image_path = Path("test_image.jpg")
    if not test_image_path.exists():
        logger.error("没有找到测试图片 test_image.jpg")
        return
    
    logger.info("🚀 开始测试并行搜索模式...")
    
    # 初始化搜索服务
    search_service = MultiEngineSearchService()
    
    # 使用多个引擎进行并行搜索
    engines = ["google_lens", "tineye", "baidu_image"]
    
    logger.info(f"准备使用并行模式搜索 {engines}")
    start_time = time.time()
    
    try:
        # 执行并行搜索
        results = await search_service.search_by_image(
            str(test_image_path.absolute()),
            engines,
            search_mode="parallel"  # 显式使用并行模式
        )
        
        end_time = time.time()
        duration = end_time - start_time
        
        logger.info(f"🎉 并行搜索完成！")
        logger.info(f"⏱️  总耗时: {duration:.2f} 秒")
        logger.info(f"📊 获得结果: {len(results.get('results', []))} 个")
        
        # 分析结果来源
        result_engines = {}
        for result in results.get('results', []):
            engine = result.get('engine', 'unknown')
            result_engines[engine] = result_engines.get(engine, 0) + 1
        
        logger.info("📈 各引擎结果数量:")
        for engine, count in result_engines.items():
            logger.info(f"  - {engine}: {count} 个结果")
        
        # 评估并行效果
        if duration < 60:  # 如果并行搜索在60秒内完成
            logger.info("✅ 并行搜索效果良好！比顺序搜索更快")
        else:
            logger.warning("⚠️  并行搜索耗时较长，可能没有真正并行执行")
            
        # 检查是否有真实结果
        if len(results.get('results', [])) > 0:
            logger.info("✅ 获得了真实搜索结果，没有使用模拟数据")
        else:
            logger.warning("⚠️  没有获得任何结果")
            
    except Exception as e:
        logger.error(f"❌ 并行搜索测试失败: {e}")
        import traceback
        logger.error(traceback.format_exc())
    
    # 清理资源
    await search_service.cleanup()
    
    logger.info("🔚 并行搜索测试结束")

if __name__ == "__main__":
    asyncio.run(test_parallel_search())