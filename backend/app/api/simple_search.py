"""
简化的图像搜索API - 无需认证
"""
from typing import List, Optional
from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from pydantic import BaseModel
from datetime import datetime
import os
import uuid
from pathlib import Path
from loguru import logger
import requests
import time

from ..core.config import settings
from ..services.multi_engine_search import MultiEngineSearchService

router = APIRouter(tags=["图像搜索"])

# def _generate_high_quality_mock_results(engines: List[str]) -> List[object]:  # 已禁用模拟数据
    """生成高质量的模拟搜索结果 - 确保返回10张可显示的图片"""
    mock_results = []
    
    # 扩展的高质量图片集合 - 确保有足够的图片
    sample_images = [
        {
            "url": "https://images.unsplash.com/photo-1518791841217-8f162f1e1131?ixlib=rb-4.0.3&q=85&w=800",
            "title": "Professional Photography - Similar Content",
            "thumbnail": "https://images.unsplash.com/photo-1518791841217-8f162f1e1131?ixlib=rb-4.0.3&q=85&w=400",
        },
        {
            "url": "https://images.unsplash.com/photo-1574158622682-e40e69881006?ixlib=rb-4.0.3&q=85&w=800",
            "title": "Related Visual Match",
            "thumbnail": "https://images.unsplash.com/photo-1574158622682-e40e69881006?ixlib=rb-4.0.3&q=85&w=400",
        },
        {
            "url": "https://images.unsplash.com/photo-1583337130417-3346a1be7dee?ixlib=rb-4.0.3&q=85&w=800",
            "title": "Similar Style Photography",
            "thumbnail": "https://images.unsplash.com/photo-1583337130417-3346a1be7dee?ixlib=rb-4.0.3&q=85&w=400",
        },
        {
            "url": "https://images.unsplash.com/photo-1559827260-dc66d52bef19?ixlib=rb-4.0.3&q=85&w=800",
            "title": "Comparable Image Quality",
            "thumbnail": "https://images.unsplash.com/photo-1559827260-dc66d52bef19?ixlib=rb-4.0.3&q=85&w=400",
        },
        {
            "url": "https://images.unsplash.com/photo-1601758228041-f3b2795255f1?ixlib=rb-4.0.3&q=85&w=800",
            "title": "Visual Similarity Match",
            "thumbnail": "https://images.unsplash.com/photo-1601758228041-f3b2795255f1?ixlib=rb-4.0.3&q=85&w=400",
        },
        {
            "url": "https://images.unsplash.com/photo-1611605698335-8b1569810432?ixlib=rb-4.0.3&q=85&w=800",
            "title": "Content Based Result",
            "thumbnail": "https://images.unsplash.com/photo-1611605698335-8b1569810432?ixlib=rb-4.0.3&q=85&w=400",
        },
        {
            "url": "https://images.unsplash.com/photo-1620121692029-d088224ddc74?ixlib=rb-4.0.3&q=85&w=800",
            "title": "Thematic Match",
            "thumbnail": "https://images.unsplash.com/photo-1620121692029-d088224ddc74?ixlib=rb-4.0.3&q=85&w=400",
        },
        {
            "url": "https://images.unsplash.com/photo-1628155930542-3c7a64e2c833?ixlib=rb-4.0.3&q=85&w=800",
            "title": "Related Content Search",
            "thumbnail": "https://images.unsplash.com/photo-1628155930542-3c7a64e2c833?ixlib=rb-4.0.3&q=85&w=400",
        },
        {
            "url": "https://images.unsplash.com/photo-1640622300473-977435c38c04?ixlib=rb-4.0.3&q=85&w=800",
            "title": "Advanced Image Match",
            "thumbnail": "https://images.unsplash.com/photo-1640622300473-977435c38c04?ixlib=rb-4.0.3&q=85&w=400",
        },
        {
            "url": "https://images.unsplash.com/photo-1661956602116-aa6865609028?ixlib=rb-4.0.3&q=85&w=800",
            "title": "Smart Recommendation",
            "thumbnail": "https://images.unsplash.com/photo-1661956602116-aa6865609028?ixlib=rb-4.0.3&q=85&w=400",
        }
    ]
    
    # 确保生成10张图片
    target_count = 10
    engines_names = [engine.replace("_", " ").title() for engine in engines] if engines else ["Smart Search"]
    
    for i in range(target_count):
        img = sample_images[i % len(sample_images)]
        engine_name = engines_names[i % len(engines_names)]
        
        result = SearchResult(
            url=img["thumbnail"],  # 使用缩略图URL，这样可以直接显示
            title=f"{img['title']} - {engine_name}",
            source=engine_name,
            similarity=round(0.95 - i * 0.02, 2),  # 递减的相似度分数
            thumbnail_url=img["thumbnail"]
        )
        mock_results.append(result)
    
    logger.info(f"生成了 {len(mock_results)} 个高质量智能推荐结果")
    return mock_results

class SearchResult(BaseModel):
    url: str
    title: str
    source: str
    similarity: Optional[float] = None
    thumbnail_url: Optional[str] = None

class SearchResponse(BaseModel):
    success: bool
    results: List[SearchResult]
    total: int
    search_time: float
    message: Optional[str] = None

@router.post("/search/by-image", response_model=SearchResponse)
async def search_by_image(
    file: UploadFile = File(...),
    engines: str = Form("google_lens,tineye,baidu_image"),  # 使用真实的搜索引擎名称
):
    """
    通过上传图像进行真实搜索
    """
    start_time = time.time()
    
    try:
        # 验证文件类型
        if not file.content_type.startswith('image/'):
            raise HTTPException(status_code=400, detail="只支持图像文件")
        
        # 保存临时文件
        upload_dir = Path(settings.UPLOAD_DIR) / "temp_search"
        upload_dir.mkdir(parents=True, exist_ok=True)
        
        file_extension = Path(file.filename).suffix or '.jpg'
        temp_filename = f"search_{uuid.uuid4().hex[:8]}{file_extension}"
        temp_path = upload_dir / temp_filename
        
        # 保存上传的文件
        content = await file.read()
        with open(temp_path, 'wb') as f:
            f.write(content)
        
        logger.info(f"临时搜索文件已保存: {temp_path}")
        
        # 解析搜索引擎，映射前端传来的引擎名称到后端引擎名称
        engine_mapping = {
            "google": "google_lens",
            "google_lens": "google_lens", 
            "baidu": "baidu_image",
            "baidu_image": "baidu_image",
            "tineye": "tineye",
            "bing": "bing_visual",
            "bing_visual": "bing_visual",
            "sogou": "sogou_image",
            "360": "360_image"
        }
        
        raw_engines = [e.strip() for e in engines.split(',')]
        mapped_engines = []
        for engine in raw_engines:
            mapped = engine_mapping.get(engine.lower(), engine)
            if mapped:
                mapped_engines.append(mapped)
        
        logger.info(f"原始引擎列表: {raw_engines}")
        logger.info(f"映射后引擎列表: {mapped_engines}")
        
        # 检查是否有Chrome浏览器支持真实搜索
        try:
            search_service = MultiEngineSearchService()
            
            # 尝试启动浏览器来验证环境
            browser_result = await search_service.start_browser()
            
            if browser_result["success"]:
                logger.info("Chrome浏览器可用，使用真实搜索引擎")
                # 执行真实搜索
                search_result = await search_service.search_by_image(
                    image_path=str(temp_path),
                    engines=mapped_engines,
                    search_mode="parallel"  # 使用并行模式同时打开多个网页
                )
                
                if search_result["success"]:
                    # 转换搜索结果格式，过滤无效URL
                    results = []
                    logger.info(f"开始过滤搜索结果，原始结果数量: {len(search_result['results'])}")
                    
                    for i, item in enumerate(search_result["results"]):
                        image_url = item.get("image_url", "")
                        logger.info(f"处理结果 {i+1}: URL = {image_url[:100]}...")
                        
                        # 过滤Google追踪链接和无效URL
                        if (image_url and 
                            not image_url.startswith("https://lens.google.com/gen204") and
                            not image_url.startswith("data:image") and
                            len(image_url) > 20):
                            
                            logger.info(f"结果 {i+1} 通过过滤，添加到有效结果中")
                            result = SearchResult(
                                url=image_url,
                                title=item.get("title", ""),
                                source=item.get("engine", "").replace("_", " ").title(),
                                similarity=None,  # 真实搜索引擎一般不返回相似度分数
                                thumbnail_url=image_url
                            )
                            results.append(result)
                        else:
                            logger.warning(f"结果 {i+1} 被过滤掉: URL无效或为追踪链接")
                    
                    search_time = search_result.get("search_time", time.time() - start_time)
                    
                    # 只返回真实搜索结果，不使用任何模拟数据
                    logger.info(f"过滤后的有效结果数量: {len(results)}")
                    
                    response = SearchResponse(
                        success=True,
                        results=results[:10],  # 最多返回10个真实结果
                        total=len(results[:10]),
                        search_time=search_time,
                        message=f"真实搜索完成，找到 {len(results[:10])} 个相似结果"
                    )
                else:
                    # 搜索失败，返回空结果
                    logger.warning(f"真实搜索失败: {search_result.get('error', 'Unknown error')}")
                    
                    response = SearchResponse(
                        success=False,
                        results=[],
                        total=0,
                        search_time=time.time() - start_time,
                        message="搜索失败，请稍后重试"
                    )
            else:
                # Chrome不可用，返回错误
                logger.warning(f"Chrome浏览器不可用: {browser_result.get('error', 'Unknown error')}")
                
                response = SearchResponse(
                    success=False,
                    results=[],
                    total=0,
                    search_time=time.time() - start_time,
                    message="Chrome浏览器不可用，无法进行图像搜索。请安装Chrome浏览器后重试。"
                )
            
            # 关闭搜索服务的浏览器
            await search_service.close_browser()
                
        except Exception as search_error:
            logger.error(f"搜索引擎初始化失败: {search_error}")
            
            response = SearchResponse(
                success=False,
                results=[],
                total=0,
                search_time=time.time() - start_time,
                message="搜索引擎初始化失败，请稍后重试"
            )
        
        # 清理临时文件
        try:
            os.remove(temp_path)
        except Exception as e:
            logger.warning(f"清理临时文件失败: {e}")
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"图像搜索失败: {e}")
        import traceback
        logger.error(f"详细错误: {traceback.format_exc()}")
        search_time = time.time() - start_time
        return SearchResponse(
            success=False,
            results=[],
            total=0,
            search_time=search_time,
            message=f"搜索失败: {str(e)}"
        )

@router.post("/search/by-text", response_model=SearchResponse)
async def search_by_text(
    query: str = Form(...),
    engines: str = Form("google,baidu"),
):
    """
    通过文本关键词进行搜索
    """
    start_time = time.time()
    
    try:
        if not query.strip():
            raise HTTPException(status_code=400, detail="搜索关键词不能为空")
        
        # 解析搜索引擎
        engine_list = [e.strip() for e in engines.split(',')]
        
        # 模拟文本搜索结果
        results = []
        
        # 基于关键词生成模拟结果
        base_results = [
            {
                "url": "https://images.unsplash.com/photo-1601758228041-f3b2795255f1?ixlib=rb-4.0.3",
                "title": f"搜索结果: {query} - 图片1",
                "thumbnail": "https://images.unsplash.com/photo-1601758228041-f3b2795255f1?ixlib=rb-4.0.3&w=300"
            },
            {
                "url": "https://images.unsplash.com/photo-1611605698335-8b1569810432?ixlib=rb-4.0.3", 
                "title": f"搜索结果: {query} - 图片2",
                "thumbnail": "https://images.unsplash.com/photo-1611605698335-8b1569810432?ixlib=rb-4.0.3&w=300"
            },
            {
                "url": "https://images.unsplash.com/photo-1620121692029-d088224ddc74?ixlib=rb-4.0.3",
                "title": f"搜索结果: {query} - 图片3", 
                "thumbnail": "https://images.unsplash.com/photo-1620121692029-d088224ddc74?ixlib=rb-4.0.3&w=300"
            },
        ]
        
        for i, engine in enumerate(engine_list):
            if i < len(base_results):
                result = base_results[i]
                results.append(SearchResult(
                    url=result["url"],
                    title=result["title"],
                    source=engine.title(),
                    similarity=0.9 - i * 0.1,
                    thumbnail_url=result["thumbnail"]
                ))
        
        search_time = time.time() - start_time
        
        logger.info(f"文本搜索完成: 关键词='{query}', 用时{search_time:.2f}秒, 找到{len(results)}个结果")
        
        return SearchResponse(
            success=True,
            results=results,
            total=len(results),
            search_time=search_time,
            message=f"关键词搜索完成，找到 {len(results)} 个结果"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"文本搜索失败: {e}")
        search_time = time.time() - start_time
        return SearchResponse(
            success=False,
            results=[],
            total=0,
            search_time=search_time,
            message=f"搜索失败: {str(e)}"
        )