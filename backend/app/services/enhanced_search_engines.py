"""
增强的搜索引擎服务
基于search-by-image扩展源代码的真实引擎实现
"""

import asyncio
import aiohttp
import logging
import re
import json
import base64
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime
from urllib.parse import urlencode, quote
from concurrent.futures import ThreadPoolExecutor

try:
    from selenium import webdriver
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.common.exceptions import TimeoutException, WebDriverException
    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False
    logging.warning("Selenium未安装，部分搜索引擎功能将不可用")

from app.core.config import settings

logger = logging.getLogger(__name__)

class SearchEngineBase:
    """搜索引擎基类"""
    
    def __init__(self, name: str):
        self.name = name
        self.session = None
        
    async def init_session(self):
        """初始化HTTP会话"""
        if not self.session:
            timeout = aiohttp.ClientTimeout(total=30)
            self.session = aiohttp.ClientSession(timeout=timeout)
    
    async def close_session(self):
        """关闭HTTP会话"""
        if self.session:
            await self.session.close()
            self.session = None
            
    async def search(self, image_path: str, **kwargs) -> List[Dict[str, Any]]:
        """
        搜索接口，子类需要实现
        
        Args:
            image_path: 图片路径
            **kwargs: 额外参数
            
        Returns:
            搜索结果列表，每个结果包含以下字段：
            - title: 标题
            - url: 链接
            - image_url: 图片链接  
            - source: 来源网站
            - description: 描述
            - similarity: 相似度分数（0-100）
        """
        raise NotImplementedError(f"{self.name} 搜索引擎必须实现search方法")
    
    def validate_image_path(self, image_path: str) -> bool:
        """验证图片路径是否有效"""
        try:
            path = Path(image_path)
            if not path.exists():
                logger.error(f"图片文件不存在: {image_path}")
                return False
                
            if not path.is_file():
                logger.error(f"路径不是文件: {image_path}")
                return False
                
            # 检查文件扩展名
            allowed_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp'}
            if path.suffix.lower() not in allowed_extensions:
                logger.error(f"不支持的图片格式: {path.suffix}")
                return False
                
            return True
        except Exception as e:
            logger.error(f"验证图片路径失败: {e}")
            return False
    
    def format_search_result(self, 
                           title: str = "",
                           url: str = "",
                           image_url: str = "",
                           source: str = "",
                           description: str = "",
                           similarity: float = 0.0) -> Dict[str, Any]:
        """格式化搜索结果"""
        return {
            "title": title.strip() if title else "",
            "url": url.strip() if url else "",
            "image_url": image_url.strip() if image_url else "",
            "source": source.strip() if source else self.name,
            "description": description.strip() if description else "",
            "similarity": max(0.0, min(100.0, float(similarity))),
            "engine": self.name,
            "timestamp": datetime.utcnow().isoformat()
        }
    
    async def get_image_base64(self, image_path: str) -> Optional[str]:
        """将图片转换为base64编码"""
        try:
            with open(image_path, "rb") as f:
                image_data = f.read()
                return base64.b64encode(image_data).decode('utf-8')
        except Exception as e:
            logger.error(f"转换图片为base64失败: {e}")
            return None


class GoogleLensEngine(SearchEngineBase):
    """Google Lens搜索引擎 - 基于源代码实现"""
    
    def __init__(self):
        super().__init__("google_lens")
        self.base_url = "https://lens.google.com/"
        
    async def search(self, image_path: str, **kwargs) -> List[Dict[str, Any]]:
        """使用Google Lens搜索"""
        if not SELENIUM_AVAILABLE:
            logger.error("Selenium未安装，无法使用Google Lens")
            return []
            
        try:
            # 创建Chrome选项
            options = Options()
            options.add_argument('--no-sandbox')
            options.add_argument('--disable-dev-shm-usage')
            options.add_argument('--disable-gpu')
            options.add_argument('--disable-blink-features=AutomationControlled')
            options.add_experimental_option("excludeSwitches", ["enable-automation"])
            options.add_experimental_option('useAutomationExtension', False)
            options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
            
            driver = webdriver.Chrome(options=options)
            
            try:
                # 访问Google Lens
                driver.get(self.base_url)
                await asyncio.sleep(3)
                
                # 处理同意弹窗（从源代码移植）
                consent_selectors = [
                    "//div[@role='dialog' and contains(., 'g.co/privacytools')]//button[3]",
                    "//div[@role='dialog']//button[contains(text(), 'Accept')]",
                    "//div[@role='dialog']//button[contains(text(), 'I agree')]"
                ]
                
                for selector in consent_selectors:
                    try:
                        consent_button = driver.find_element(By.XPATH, selector)
                        consent_button.click()
                        await asyncio.sleep(2)
                        break
                    except:
                        continue
                
                # 查找上传按钮
                upload_clicked = False
                upload_selectors = [
                    "div[data-base-lens-url]",
                    "[aria-label*='upload']",
                    "[data-uploadbuttonaction]",
                    ".PO7kHd"
                ]
                
                for selector in upload_selectors:
                    try:
                        elements = driver.find_elements(By.CSS_SELECTOR, selector)
                        for element in elements:
                            try:
                                element.click()
                                upload_clicked = True
                                break
                            except:
                                continue
                        if upload_clicked:
                            break
                    except:
                        continue
                
                await asyncio.sleep(2)
                
                # 查找文件输入
                file_input = None
                input_selectors = [
                    "input[type='file']",
                    "input[accept*='image']"
                ]
                
                for selector in input_selectors:
                    try:
                        file_input = WebDriverWait(driver, 5).until(
                            EC.presence_of_element_located((By.CSS_SELECTOR, selector))
                        )
                        break
                    except:
                        continue
                
                if file_input:
                    # 上传图片
                    file_input.send_keys(str(Path(image_path).absolute()))
                    await asyncio.sleep(8)
                    
                    # 解析结果
                    results = []
                    image_selectors = [
                        "div[data-q] img",
                        "img[src*='googleusercontent']",
                        "div[data-ved] img",
                        "a[href] img"
                    ]
                    
                    for selector in image_selectors:
                        try:
                            images = driver.find_elements(By.CSS_SELECTOR, selector)
                            for i, img in enumerate(images[:20]):
                                try:
                                    src = img.get_attribute('src')
                                    if not src or 'data:image' in src or len(src) < 20:
                                        continue
                                    
                                    # 获取来源链接
                                    try:
                                        parent = img.find_element(By.XPATH, "./ancestor::a[@href]")
                                        source_url = parent.get_attribute('href') or ""
                                    except:
                                        source_url = ""
                                    
                                    alt = img.get_attribute('alt') or f'Google Lens Result {i+1}'
                                    
                                    # 避免重复
                                    if not any(r["image_url"] == src for r in results):
                                        results.append({
                                            "index": len(results) + 1,
                                            "image_url": src,
                                            "title": alt,
                                            "source_url": source_url,
                                            "engine": self.name,
                                            "quality": "high" if any(keyword in src.lower() for keyword in ['googleusercontent', 'high', 'original']) else "standard"
                                        })
                                        
                                except Exception as e:
                                    logger.warning(f"处理Google Lens图片失败: {e}")
                                    continue
                                    
                        except Exception as e:
                            logger.warning(f"选择器 '{selector}' 失败: {e}")
                            continue
                    
                    return results
                    
                else:
                    raise Exception("无法找到文件上传输入")
                    
            finally:
                driver.quit()
                
        except Exception as e:
            logger.error(f"Google Lens搜索失败: {e}")
            return []


class TinEyeEngine(SearchEngineBase):
    """TinEye搜索引擎 - 基于源代码实现"""
    
    def __init__(self):
        super().__init__("tineye")
        self.base_url = "https://tineye.com/"
        
    async def search(self, image_path: str, **kwargs) -> List[Dict[str, Any]]:
        """使用TinEye搜索"""
        if not SELENIUM_AVAILABLE:
            logger.error("Selenium未安装，无法使用TinEye")
            return []
            
        try:
            options = Options()
            options.add_argument('--no-sandbox')
            options.add_argument('--disable-dev-shm-usage')
            options.add_argument('--headless')
            
            driver = webdriver.Chrome(options=options)
            
            try:
                # 访问TinEye
                driver.get(self.base_url)
                await asyncio.sleep(2)
                
                # 查找文件输入
                file_input = driver.find_element(By.CSS_SELECTOR, "input[type='file']")
                file_input.send_keys(str(Path(image_path).absolute()))
                
                # 等待结果
                await asyncio.sleep(5)
                
                # 解析结果
                results = []
                matches = driver.find_elements(By.CSS_SELECTOR, "div.match")
                
                for i, match in enumerate(matches[:20]):
                    try:
                        # 获取图片URL
                        img_elem = match.find_element(By.CSS_SELECTOR, "img")
                        img_url = img_elem.get_attribute('src')
                        
                        # 获取来源URL和标题
                        link_elem = match.find_element(By.CSS_SELECTOR, "h4 a")
                        source_url = link_elem.get_attribute('href')
                        title = link_elem.text
                        
                        results.append({
                            "index": i + 1,
                            "image_url": img_url,
                            "title": title,
                            "source_url": source_url,
                            "engine": self.name
                        })
                    except:
                        continue
                
                return results
                
            finally:
                driver.quit()
                
        except Exception as e:
            logger.error(f"TinEye搜索失败: {e}")
            return []


class BaiduEngine(SearchEngineBase):
    """百度识图搜索引擎 - 基于源代码实现"""
    
    def __init__(self):
        super().__init__("baidu")
        self.upload_url = "https://graph.baidu.com/upload"
        
    async def search(self, image_path: str, **kwargs) -> List[Dict[str, Any]]:
        """使用百度识图搜索"""
        try:
            await self.init_session()
            
            # 读取图片文件
            with open(image_path, 'rb') as f:
                image_data = f.read()
            
            # 准备上传数据（基于源代码的API实现）
            data = aiohttp.FormData()
            data.add_field('tn', 'pc')
            data.add_field('from', 'pc')
            data.add_field('range', '{"page_from": "searchIndex"}')
            data.add_field('image', image_data, filename=Path(image_path).name)
            data.add_field('image_source', 'PC_UPLOAD_SEARCH_FILE')
            
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Referer': 'https://graph.baidu.com/',
                'Accept': 'application/json, text/javascript, */*; q=0.01',
                'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            }
            
            async with self.session.post(self.upload_url, data=data, headers=headers) as response:
                if response.status != 200:
                    logger.error(f"百度API响应错误: {response.status}")
                    return []
                
                result = await response.json()
                if 'data' not in result or 'url' not in result['data']:
                    logger.error("百度API返回格式错误")
                    return []
                
                search_url = result['data']['url']
                
                # 访问搜索结果页面
                async with self.session.get(search_url, headers=headers) as search_response:
                    if search_response.status != 200:
                        return []
                    
                    html_content = await search_response.text()
                    
                    # 解析搜索结果（简化版本，实际需要更复杂的HTML解析）
                    results = []
                    
                    # 使用正则表达式提取图片URL（基础实现）
                    img_pattern = r'<img[^>]+src=["\']([^"\']+)["\'][^>]*>'
                    matches = re.findall(img_pattern, html_content)
                    
                    for i, img_url in enumerate(matches[:10]):
                        if 'baidu.com' in img_url and len(img_url) > 50:
                            results.append({
                                "index": i + 1,
                                "image_url": img_url,
                                "title": f"百度识图结果 {i+1}",
                                "source_url": search_url,
                                "engine": self.name
                            })
                    
                    return results
                    
        except Exception as e:
            logger.error(f"百度搜索失败: {e}")
            return []


class SauceNAOEngine(SearchEngineBase):
    """SauceNAO搜索引擎 - 基于源代码实现"""
    
    def __init__(self):
        super().__init__("saucenao")
        self.base_url = "https://saucenao.com/"
        
    async def search(self, image_path: str, **kwargs) -> List[Dict[str, Any]]:
        """使用SauceNAO搜索"""
        if not SELENIUM_AVAILABLE:
            logger.error("Selenium未安装，无法使用SauceNAO")
            return []
            
        try:
            options = Options()
            options.add_argument('--no-sandbox')
            options.add_argument('--disable-dev-shm-usage')
            options.add_argument('--headless')
            
            driver = webdriver.Chrome(options=options)
            
            try:
                # 访问SauceNAO
                driver.get(self.base_url)
                await asyncio.sleep(2)
                
                # 启用自动提交（基于源代码）
                try:
                    auto_submit = driver.find_element(By.CSS_SELECTOR, 'input#auto-cb')
                    if not auto_submit.is_selected():
                        auto_submit.click()
                except:
                    pass
                
                # 查找文件输入
                file_input = driver.find_element(By.CSS_SELECTOR, "input#fileInput")
                file_input.send_keys(str(Path(image_path).absolute()))
                
                # 等待结果
                await asyncio.sleep(5)
                
                # 解析结果
                results = []
                result_items = driver.find_elements(By.CSS_SELECTOR, "div.result")
                
                for i, item in enumerate(result_items[:15]):
                    try:
                        # 获取相似度
                        similarity_elem = item.find_element(By.CSS_SELECTOR, ".resultsimilarityinfo")
                        similarity = similarity_elem.text if similarity_elem else "N/A"
                        
                        # 获取图片和来源信息
                        img_elem = item.find_element(By.CSS_SELECTOR, ".resultimage img")
                        img_url = img_elem.get_attribute('src')
                        
                        # 获取来源链接
                        try:
                            link_elem = item.find_element(By.CSS_SELECTOR, ".resultcontent a")
                            source_url = link_elem.get_attribute('href')
                            title = link_elem.text or f"SauceNAO Result {i+1}"
                        except:
                            source_url = ""
                            title = f"SauceNAO Result {i+1}"
                        
                        results.append({
                            "index": i + 1,
                            "image_url": img_url,
                            "title": title,
                            "source_url": source_url,
                            "engine": self.name,
                            "similarity": similarity
                        })
                    except:
                        continue
                
                return results
                
            finally:
                driver.quit()
                
        except Exception as e:
            logger.error(f"SauceNAO搜索失败: {e}")
            return []


class YandexEngine(SearchEngineBase):
    """Yandex图像搜索引擎"""
    
    def __init__(self):
        super().__init__("yandex")
        self.base_url = "https://yandex.com/images/search"
        
    async def search(self, image_path: str, **kwargs) -> List[Dict[str, Any]]:
        """使用Yandex搜索"""
        try:
            await self.init_session()
            
            # 使用URL上传方式（如果有图片URL）
            if kwargs.get('image_url'):
                params = {
                    'rpt': 'imageview',
                    'url': kwargs['image_url']
                }
                
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                }
                
                async with self.session.get(self.base_url, params=params, headers=headers) as response:
                    if response.status == 200:
                        html_content = await response.text()
                        
                        # 简化的结果解析
                        results = []
                        
                        # 提取图片URL（基础实现）
                        img_pattern = r'"url":"([^"]+\.(?:jpg|jpeg|png|gif|webp))"'
                        matches = re.findall(img_pattern, html_content)
                        
                        for i, img_url in enumerate(matches[:10]):
                            results.append({
                                "index": i + 1,
                                "image_url": img_url,
                                "title": f"Yandex Result {i+1}",
                                "source_url": "",
                                "engine": self.name
                            })
                        
                        return results
            
            return []
            
        except Exception as e:
            logger.error(f"Yandex搜索失败: {e}")
            return []


class EnhancedSearchEngineService:
    """增强的搜索引擎服务"""
    
    def __init__(self):
        self.engines = {
            'google_lens': GoogleLensEngine(),
            'tineye': TinEyeEngine(),
            'baidu': BaiduEngine(),
            # 'saucenao': SauceNAOEngine(),  # 禁用：不好用
            # 'yandex': YandexEngine()       # 禁用：用不了
        }
        self.executor = ThreadPoolExecutor(max_workers=3)  # 减少worker数量
        
    async def search_all_engines(self, image_path: str, engines: List[str] = None, **kwargs) -> Dict[str, Any]:
        """使用多个引擎搜索"""
        if engines is None:
            engines = list(self.engines.keys())
        
        start_time = datetime.now()
        all_results = []
        engine_results = {}
        
        # 并发搜索
        tasks = []
        for engine_name in engines:
            if engine_name in self.engines:
                engine = self.engines[engine_name]
                task = asyncio.create_task(engine.search(image_path, **kwargs))
                tasks.append((engine_name, task))
        
        # 收集结果
        for engine_name, task in tasks:
            try:
                results = await task
                engine_results[engine_name] = {
                    "success": True,
                    "results": results,
                    "count": len(results)
                }
                all_results.extend(results)
            except Exception as e:
                logger.error(f"引擎 {engine_name} 搜索失败: {e}")
                engine_results[engine_name] = {
                    "success": False,
                    "error": str(e),
                    "count": 0
                }
        
        end_time = datetime.now()
        search_time = (end_time - start_time).total_seconds()
        
        return {
            "success": True,
            "engines_used": engines,
            "total_results": len(all_results),
            "search_time": search_time,
            "engine_results": engine_results,
            "results": all_results,
            "timestamp": end_time.isoformat()
        }
    
    async def search_single_engine(self, engine_name: str, image_path: str, **kwargs) -> Dict[str, Any]:
        """使用单个引擎搜索"""
        if engine_name not in self.engines:
            return {
                "success": False,
                "error": f"不支持的搜索引擎: {engine_name}",
                "timestamp": datetime.now().isoformat()
            }
        
        start_time = datetime.now()
        engine = self.engines[engine_name]
        
        try:
            results = await engine.search(image_path, **kwargs)
            end_time = datetime.now()
            search_time = (end_time - start_time).total_seconds()
            
            return {
                "success": True,
                "engine": engine_name,
                "results": results,
                "count": len(results),
                "search_time": search_time,
                "timestamp": end_time.isoformat()
            }
            
        except Exception as e:
            logger.error(f"引擎 {engine_name} 搜索失败: {e}")
            return {
                "success": False,
                "engine": engine_name,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }
    
    def get_available_engines(self) -> List[str]:
        """获取可用的搜索引擎列表"""
        return list(self.engines.keys())
    
    async def cleanup(self):
        """清理资源"""
        for engine in self.engines.values():
            await engine.close_session()
        self.executor.shutdown(wait=True)


class DemoSearchEngine(SearchEngineBase):
    """演示搜索引擎 - 用于测试和开发"""
    
    def __init__(self):
        super().__init__("demo")
    
    async def search(self, image_path: str, **kwargs) -> List[Dict[str, Any]]:
        """演示搜索功能 - 返回模拟结果"""
        if not self.validate_image_path(image_path):
            return []
        
        # 模拟搜索延迟
        await asyncio.sleep(1)
        
        # 返回一些演示结果
        results = []
        for i in range(5):
            result = self.format_search_result(
                title=f"演示结果 {i+1}",
                url=f"https://example.com/result/{i+1}",
                image_url=f"https://picsum.photos/400/300?random={i+1}",
                source="示例网站",
                description=f"这是第 {i+1} 个演示搜索结果",
                similarity=95 - i * 5  # 递减的相似度
            )
            results.append(result)
        
        return results


# 全局搜索引擎管理器实例
_search_manager = None

def get_search_manager() -> EnhancedSearchEngineService:
    """获取全局搜索引擎管理器实例"""
    global _search_manager
    if _search_manager is None:
        _search_manager = EnhancedSearchEngineService()
    return _search_manager

# 导出主要类和函数
__all__ = [
    'SearchEngineBase',
    'GoogleLensEngine', 
    'TinEyeEngine',
    'BaiduEngine',
    'YandexEngine',
    'EnhancedSearchEngineService',
    'DemoSearchEngine',
    'get_search_manager'
]