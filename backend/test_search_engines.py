#!/usr/bin/env python3
"""
测试修复后的多引擎搜索功能
"""

import asyncio
import os
import sys
import time
from pathlib import Path
import logging

# 添加项目根目录到Python路径
sys.path.append(str(Path(__file__).parent))

from app.services.multi_engine_search import MultiEngineSearchService

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(name)s:%(funcName)s:%(lineno)d - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)

async def test_search_engines():
    """测试所有搜索引擎"""
    
    # 创建测试图片（如果不存在）
    test_image_path = Path("test_image.jpg")
    if not test_image_path.exists():
        logger.warning("没有找到测试图片，请手动创建一个 test_image.jpg 文件")
        return
    
    logger.info("🚀 开始测试修复后的多引擎搜索功能...")
    
    # Chrome检测
    chrome_path = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    chrome_available = os.path.exists(chrome_path)
    logger.info(f"Chrome可用性: {'✅ 可用' if chrome_available else '❌ 不可用'}")
    
    if not chrome_available:
        logger.error("Chrome不可用，无法进行搜索测试")
        return
    
    # 初始化搜索服务
    search_service = MultiEngineSearchService()
    
    # 测试各个引擎
    engines_to_test = ["google_lens", "tineye", "baidu_image"]
    
    for engine in engines_to_test:
        logger.info(f"\n{'='*60}")
        logger.info(f"🔍 测试搜索引擎: {engine}")
        logger.info(f"{'='*60}")
        
        start_time = time.time()
        
        try:
            # 执行搜索
            results = await search_service.search_by_image(
                str(test_image_path.absolute()),
                [engine],
                search_mode="sequential"
            )
            
            end_time = time.time()
            duration = end_time - start_time
            
            logger.info(f"⏱️  搜索耗时: {duration:.2f} 秒")
            logger.info(f"📊 搜索结果数量: {len(results)}")
            
            # 显示前3个结果的详细信息
            if isinstance(results, list) and len(results) > 0:
                for i, result in enumerate(results[:3], 1):
                    if isinstance(result, dict):
                        title = str(result.get('title', '无标题'))[:50]
                        image_url = str(result.get('image_url', 'N/A'))[:80]
                        source_url = str(result.get('source_url', 'N/A'))[:80]
                        logger.info(f"  {i}. {title}...")
                        logger.info(f"     图片URL: {image_url}...")
                        logger.info(f"     来源URL: {source_url}...")
                    else:
                        logger.info(f"  {i}. 结果格式异常: {type(result)}")
            else:
                logger.info("  没有有效的搜索结果可显示")
                
            # 评估结果质量
            if len(results) > 0:
                logger.info(f"✅ {engine} 搜索成功！")
            else:
                logger.warning(f"⚠️  {engine} 搜索返回0个结果，可能需要进一步优化")
                
        except Exception as e:
            end_time = time.time()
            duration = end_time - start_time
            logger.error(f"❌ {engine} 搜索失败 (耗时: {duration:.2f}s): {e}")
        
        # 短暂休息，避免频繁请求
        await asyncio.sleep(2)
    
    # 测试并行搜索
    logger.info(f"\n{'='*60}")
    logger.info(f"🔍 测试并行搜索模式 (所有引擎)")
    logger.info(f"{'='*60}")
    
    start_time = time.time()
    
    try:
        results = await search_service.search_by_image(
            str(test_image_path.absolute()),
            engines_to_test,
            search_mode="parallel"
        )
        
        end_time = time.time()
        duration = end_time - start_time
        
        logger.info(f"⏱️  并行搜索总耗时: {duration:.2f} 秒")
        logger.info(f"📊 总搜索结果数量: {len(results)}")
        
        # 按引擎分组显示结果
        engine_counts = {}
        for result in results:
            engine = result.get('engine', 'unknown')
            engine_counts[engine] = engine_counts.get(engine, 0) + 1
        
        for engine, count in engine_counts.items():
            logger.info(f"  {engine}: {count} 个结果")
            
        if len(results) >= 5:
            logger.info("✅ 并行搜索成功！获得了足够的结果")
        else:
            logger.warning(f"⚠️  并行搜索结果较少 ({len(results)}个)，可能需要优化")
            
    except Exception as e:
        end_time = time.time()
        duration = end_time - start_time
        logger.error(f"❌ 并行搜索失败 (耗时: {duration:.2f}s): {e}")
    
    # 清理资源
    await search_service.cleanup()
    
    logger.info(f"\n{'='*60}")
    logger.info("🎉 搜索引擎测试完成!")
    logger.info(f"{'='*60}")

if __name__ == "__main__":
    # 检查测试环境
    if not Path("test_image.jpg").exists():
        print("❌ 测试需要一个名为 'test_image.jpg' 的测试图片文件")
        print("   请在当前目录放置一个测试图片文件后重新运行")
        sys.exit(1)
    
    # 运行测试
    asyncio.run(test_search_engines())