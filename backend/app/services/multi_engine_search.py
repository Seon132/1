"""
多引擎图像搜索服务
基于 Search by Image 扩展的实现逻辑
"""
import asyncio
import logging
import aiohttp
from pathlib import Path
from typing import Dict, Any, List
from datetime import datetime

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
    logging.warning("Selenium未安装，多引擎搜索功能将不可用")

from app.core.config import settings
from app.services.image_downloader import ImageDownloaderService

logger = logging.getLogger(__name__)

class MultiEngineSearchService:
    """多引擎图像搜索服务"""
    
    def __init__(self):
        self.chrome_path = settings.CHROME_PATH
        self.timeout = 30
        self.driver = None
        self.image_downloader = ImageDownloaderService()
    
    def _get_chrome_options(self):
        """获取Chrome选项配置"""
        if not SELENIUM_AVAILABLE:
            raise Exception("Selenium未安装，无法使用Chrome选项")
        
        options = Options()
        
        # 基本选项
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-gpu')
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)
        
        # 反机器人检测选项 - 删除可能暴露身份的选项
        options.add_argument('--disable-extensions')
        options.add_argument('--disable-plugins')
        options.add_argument('--disable-web-security')
        options.add_argument('--allow-running-insecure-content')
        options.add_argument('--ignore-certificate-errors')
        options.add_argument('--ignore-ssl-errors')
        options.add_argument('--ignore-certificate-errors-spki-list')
        options.add_argument('--ignore-certificate-errors-sslerrors')
        
        # 添加更多伪装选项
        options.add_argument('--disable-background-timer-throttling')
        options.add_argument('--disable-backgrounding-occluded-windows')
        options.add_argument('--disable-renderer-backgrounding')
        options.add_argument('--disable-features=TranslateUI')
        options.add_argument('--disable-ipc-flooding-protection')
        
        # 设置真实的User-Agent
        options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
        
        # 窗口大小设置为常见分辨率
        options.add_argument('--window-size=1920,1080')
        
        # 语言设置
        options.add_argument('--lang=zh-CN')
        
        # 禁用自动化标识
        options.add_argument('--disable-blink-features=AutomationControlled')
        
        # 设置伪装的浏览器环境
        prefs = {
            "profile.default_content_setting_values": {
                "images": 2,  # 禁用图片加载以加快速度
                "plugins": 2,
                "popups": 2,
                "geolocation": 2,
                "notifications": 2,
                "media_stream": 2,
            }
        }
        options.add_experimental_option("prefs", prefs)
        
        # 设置Chrome可执行文件路径
        if self.chrome_path and Path(self.chrome_path).exists():
            options.binary_location = self.chrome_path
        
        return options
    
    async def get_image_info(self, driver, img_url: str) -> Dict[str, Any]:
        """获取图片的分辨率和文件大小信息"""
        info = {
            "width": None,
            "height": None,
            "file_size": None,
            "format": None
        }
        
        try:
            # 方法1: 使用JavaScript获取图片真实尺寸
            js_code = f"""
            return new Promise((resolve) => {{
                const img = new Image();
                img.onload = function() {{
                    resolve({{
                        width: this.naturalWidth,
                        height: this.naturalHeight,
                        loaded: true
                    }});
                }};
                img.onerror = function() {{
                    resolve({{width: null, height: null, loaded: false}});
                }};
                img.src = '{img_url}';
                
                // 设置超时
                setTimeout(() => {{
                    resolve({{width: null, height: null, loaded: false, timeout: true}});
                }}, 5000);
            }});
            """
            
            try:
                js_result = driver.execute_async_script(js_code)
                if js_result and js_result.get('loaded'):
                    info['width'] = js_result.get('width')
                    info['height'] = js_result.get('height')
                    logger.info(f"[图片信息] JS获取尺寸成功: {info['width']}x{info['height']}")
            except Exception as e:
                logger.warning(f"[图片信息] JavaScript获取尺寸失败: {e}")
                
        except Exception as e:
            logger.error(f"[图片信息] 获取图片尺寸失败: {e}")
        
        # 方法2: 使用HTTP HEAD请求获取文件大小
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                    'Referer': 'https://www.google.com/',
                    'Accept': 'image/*,*/*;q=0.8'
                }
                
                async with session.head(img_url, headers=headers, allow_redirects=True) as response:
                    if response.status == 200:
                        content_length = response.headers.get('content-length')
                        if content_length:
                            info['file_size'] = int(content_length)
                            logger.info(f"[图片信息] 获取文件大小成功: {info['file_size']} bytes")
                        
                        content_type = response.headers.get('content-type', '')
                        if 'image/' in content_type:
                            info['format'] = content_type.split('/')[-1].upper()
                            
        except Exception as e:
            logger.warning(f"[图片信息] 获取文件大小失败: {e}")
        
        return info
    
    def format_file_size(self, size_bytes: int) -> str:
        """格式化文件大小显示"""
        if not size_bytes:
            return "未知"
            
        if size_bytes < 1024:
            return f"{size_bytes}B"
        elif size_bytes < 1024 * 1024:
            return f"{size_bytes / 1024:.1f}KB"
        else:
            return f"{size_bytes / (1024 * 1024):.1f}MB"
    
    def calculate_resolution_score(self, width: int, height: int) -> int:
        """计算分辨率得分，用于排序"""
        if not width or not height:
            return 0
        return width * height
    
    async def start_browser(self) -> Dict[str, Any]:
        """启动浏览器"""
        try:
            if not SELENIUM_AVAILABLE:
                raise Exception("Selenium未安装，请运行: pip install selenium")
            
            # 配置Chrome选项
            options = self._get_chrome_options()
            
            # 启动浏览器
            self.driver = webdriver.Chrome(options=options)
            self.driver.set_page_load_timeout(self.timeout)
            
            # 反检测脚本
            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            self.driver.execute_script("Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]})")
            self.driver.execute_script("Object.defineProperty(navigator, 'languages', {get: () => ['zh-CN', 'zh', 'en']})")
            
            # 等待浏览器完全启动
            await asyncio.sleep(3)
            
            return {
                "success": True,
                "message": "浏览器启动成功",
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"浏览器启动失败: {e}")
            return {
                "success": False,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }
    
    async def close_browser(self) -> Dict[str, Any]:
        """关闭浏览器"""
        try:
            if self.driver:
                self.driver.quit()
                self.driver = None
            
            return {
                "success": True,
                "message": "浏览器已关闭",
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"浏览器关闭失败: {e}")
            return {
                "success": False,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }
    
    async def search_google_lens(self, image_path: str) -> List[Dict[str, Any]]:
        """使用Google Lens搜索（启用图片信息获取）"""
        try:
            logger.info(f"[Google Lens] 开始访问页面...")
            # 访问Google Lens
            self.driver.get("https://lens.google.com/")
            await asyncio.sleep(3)
            
            logger.info(f"[Google Lens] 页面标题: {self.driver.title}")
            
            # 查找文件输入
            file_input = None
            try:
                logger.info(f"[Google Lens] 尝试查找上传按钮...")
                # 尝试多种可能的上传按钮选择器
                upload_selectors = [
                    "div[data-base-lens-url]",
                    "[aria-label*='upload']",
                    "[data-uploadbuttonaction]",
                    ".PO7kHd",
                    "div[role='button'][tabindex='0']"
                ]
                
                upload_clicked = False
                for selector in upload_selectors:
                    try:
                        elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                        logger.info(f"[Google Lens] 选择器 '{selector}' 找到 {len(elements)} 个元素")
                        
                        for element in elements:
                            try:
                                element.click()
                                upload_clicked = True
                                logger.info(f"[Google Lens] 成功点击上传按钮")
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
                        file_input = WebDriverWait(self.driver, 5).until(
                            EC.presence_of_element_located((By.CSS_SELECTOR, selector))
                        )
                        logger.info(f"[Google Lens] 找到文件输入: {selector}")
                        break
                    except:
                        continue
                        
            except Exception as e:
                logger.warning(f"[Google Lens] 查找上传按钮失败: {e}")
                # 直接查找文件输入
                try:
                    file_input = self.driver.find_element(By.CSS_SELECTOR, "input[type='file']")
                    logger.info(f"[Google Lens] 直接找到文件输入")
                except Exception as e2:
                    logger.error(f"[Google Lens] 直接查找文件输入也失败: {e2}")
            
            if file_input:
                logger.info(f"[Google Lens] 开始上传图片: {image_path}")
                # 上传图片
                file_input.send_keys(str(Path(image_path).absolute()))
                
                # 等待结果加载 - 增加等待时间
                logger.info(f"[Google Lens] 等待搜索结果加载...")
                await asyncio.sleep(8)
                
                # 检查页面状态
                current_url = self.driver.current_url
                logger.info(f"[Google Lens] 当前URL: {current_url}")
                
                # 解析结果
                results = []
                
                # 尝试多种可能的图片选择器
                image_selectors = [
                    "div[data-q] img",
                    "img[src*='googleusercontent']",
                    "div[data-ved] img",
                    "div[jsname] img",
                    "a[href] img",
                    "img[alt]:not([alt=''])"
                ]
                
                total_found = 0
                for selector in image_selectors:
                    try:
                        images = self.driver.find_elements(By.CSS_SELECTOR, selector)
                        logger.info(f"[Google Lens] 选择器 '{selector}' 找到 {len(images)} 张图片")
                        total_found += len(images)
                        
                        for i, img in enumerate(images[:25]):
                            try:
                                src = img.get_attribute('src')
                                if not src or 'data:image' in src or len(src) < 20:
                                    continue
                                
                                # 获取高质量图片URL
                                try:
                                    parent = img.find_element(By.XPATH, "./ancestor::a[@href]")
                                    source_url = parent.get_attribute('href') or ""
                                except:
                                    source_url = ""
                                
                                # 获取图片标题
                                alt = img.get_attribute('alt') or f'图片 {i+1}'
                                
                                # 检查是否是高质量图片
                                is_high_quality = any(keyword in src.lower() for keyword in [
                                    'googleusercontent', 'high', 'original', 'large', 'hd'
                                ]) or 'w=' in src or 'h=' in src
                                
                                # 获取图片详细信息
                                logger.info(f"[Google Lens] 获取图片信息: {src[:50]}...")
                                img_info = await self.get_image_info(self.driver, src)
                                
                                result = {
                                    "index": len(results) + 1,
                                    "image_url": src,
                                    "title": alt,
                                    "source_url": source_url,
                                    "engine": "google_lens",
                                    "quality": "high" if is_high_quality else "standard",
                                    "selector_used": selector,
                                    "width": img_info.get('width'),
                                    "height": img_info.get('height'),
                                    "file_size": img_info.get('file_size'),
                                    "file_size_formatted": self.format_file_size(img_info.get('file_size', 0)),
                                    "format": img_info.get('format'),
                                    "resolution_score": self.calculate_resolution_score(img_info.get('width', 0), img_info.get('height', 0))
                                }
                                
                                # 避免重复结果
                                if not any(r["image_url"] == src for r in results):
                                    results.append(result)
                                    logger.info(f"[Google Lens] 添加结果: {alt[:30]}... | {src[:50]}... | {img_info.get('width', '?')}x{img_info.get('height', '?')} | {self.format_file_size(img_info.get('file_size', 0))}")
                                    
                            except Exception as e:
                                logger.warning(f"[Google Lens] 处理图片失败: {e}")
                                continue
                        
                        # if len(results) >= 25:  # 找到足够的结果就停止
                        #     break
                            
                    except Exception as e:
                        logger.warning(f"[Google Lens] 选择器 '{selector}' 失败: {e}")
                        continue
                
                logger.info(f"[Google Lens] 搜索完成，共找到 {len(results)} 个有效结果")
                
                if len(results) == 0:
                    # 输出页面源码的一部分用于调试
                    page_source_preview = self.driver.page_source[:1000]
                    logger.warning(f"[Google Lens] 没有找到结果，页面预览: {page_source_preview}")
                
                return results
            else:
                raise Exception("无法找到文件上传输入")
                
        except Exception as e:
            logger.error(f"[Google Lens] 搜索失败: {e}")
            return []

    async def search_google_lens_with_driver(self, image_path: str, driver) -> List[Dict[str, Any]]:
        """使用Google Lens搜索（独立浏览器实例）"""
        import random
        try:
            logger.info(f"[Google Lens] 开始访问页面...")
            
            # 先访问Google主页增加可信度
            driver.get("https://www.google.com/")
            await asyncio.sleep(random.uniform(2, 4))
            
            # 访问Google Lens
            driver.get("https://lens.google.com/")
            await asyncio.sleep(random.uniform(4, 6))
            
            logger.info(f"[Google Lens] 页面标题: {driver.title}")
            logger.info(f"[Google Lens] 当前URL: {driver.current_url}")
            
            # 检测是否被重定向到sorry页面
            if "sorry" in driver.current_url.lower():
                logger.warning(f"[Google Lens] 检测到sorry页面，尝试换一个方法...")
                # 尝试直接使用Google Images搜索
                driver.get("https://images.google.com/")
                await asyncio.sleep(random.uniform(3, 5))
                
                if "sorry" in driver.current_url.lower():
                    logger.error(f"[Google Lens] Google服务完全阻拦，跳过Google搜索")
                    return []
            
            # 查找文件输入
            file_input = None
            try:
                logger.info(f"[Google Lens] 尝试查找上传按钮...")
                # 尝试多种可能的上传按钮选择器
                upload_selectors = [
                    "div[data-base-lens-url]",
                    "[aria-label*='upload']",
                    "[data-uploadbuttonaction]",
                    ".PO7kHd",
                    "div[role='button'][tabindex='0']"
                ]
                
                upload_clicked = False
                for selector in upload_selectors:
                    try:
                        elements = driver.find_elements(By.CSS_SELECTOR, selector)
                        logger.info(f"[Google Lens] 选择器 '{selector}' 找到 {len(elements)} 个元素")
                        
                        for element in elements:
                            try:
                                element.click()
                                upload_clicked = True
                                logger.info(f"[Google Lens] 成功点击上传按钮")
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
                        logger.info(f"[Google Lens] 找到文件输入: {selector}")
                        break
                    except:
                        continue
                        
            except Exception as e:
                logger.warning(f"[Google Lens] 查找上传按钮失败: {e}")
                # 直接查找文件输入
                try:
                    file_input = driver.find_element(By.CSS_SELECTOR, "input[type='file']")
                    logger.info(f"[Google Lens] 直接找到文件输入")
                except Exception as e2:
                    logger.error(f"[Google Lens] 直接查找文件输入也失败: {e2}")
            
            if file_input:
                logger.info(f"[Google Lens] 开始上传图片: {image_path}")
                # 上传图片
                file_input.send_keys(str(Path(image_path).absolute()))
                
                # 等待结果加载 - 增加等待时间
                logger.info(f"[Google Lens] 等待搜索结果加载...")
                await asyncio.sleep(8)
                
                # 检查页面状态
                current_url = driver.current_url
                logger.info(f"[Google Lens] 上传后当前URL: {current_url}")
                
                # 检测sorry页面 - 不要立即放弃，尝试多种绕过方法
                if "sorry" in current_url.lower():
                    logger.warning(f"[Google Lens] 检测到上传后被重定向到sorry页面，尝试绕过...")
                    
                    # 方法1: 等待更长时间后重试
                    await asyncio.sleep(random.uniform(10, 15))
                    current_url = driver.current_url
                    logger.info(f"[Google Lens] 等待后URL: {current_url}")
                    
                    # 方法2: 如果还在sorry页面，尝试刷新页面
                    if "sorry" in current_url.lower():
                        logger.info(f"[Google Lens] 尝试刷新页面绕过sorry...")
                        driver.refresh()
                        await asyncio.sleep(random.uniform(5, 8))
                        current_url = driver.current_url
                        logger.info(f"[Google Lens] 刷新后URL: {current_url}")
                        
                        # 方法3: 如果还是sorry，尝试重新访问Google Lens
                        if "sorry" in current_url.lower():
                            logger.info(f"[Google Lens] 尝试重新访问Google Lens...")
                            driver.get("https://lens.google.com/")
                            await asyncio.sleep(random.uniform(5, 8))
                            current_url = driver.current_url
                            logger.info(f"[Google Lens] 重访后URL: {current_url}")
                            
                            # 最终检查 - 如果还是sorry页面才放弃
                            if "sorry" in current_url.lower():
                                logger.warning(f"[Google Lens] 多次尝试后仍被阻拦，暂时跳过Google搜索")
                                return []
                logger.info(f"[Google Lens] 当前URL: {current_url}")
                
                # 解析结果
                results = []
                
                # 尝试多种可能的图片选择器
                image_selectors = [
                    "div[data-q] img",
                    "img[src*='googleusercontent']",
                    "div[data-ved] img",
                    "div[jsname] img",
                    "a[href] img",
                    "img[alt]:not([alt=''])"
                ]
                
                total_found = 0
                for selector in image_selectors:
                    try:
                        images = driver.find_elements(By.CSS_SELECTOR, selector)
                        logger.info(f"[Google Lens] 选择器 '{selector}' 找到 {len(images)} 张图片")
                        total_found += len(images)
                        
                        for i, img in enumerate(images[:25]):
                            try:
                                src = img.get_attribute('src')
                                if not src or 'data:image' in src or len(src) < 20:
                                    continue
                                
                                # 获取高质量图片URL
                                try:
                                    parent = img.find_element(By.XPATH, "./ancestor::a[@href]")
                                    source_url = parent.get_attribute('href') or ""
                                except:
                                    source_url = ""
                                
                                # 获取图片标题
                                alt = img.get_attribute('alt') or f'图片 {i+1}'
                                
                                # 检查是否是高质量图片
                                is_high_quality = any(keyword in src.lower() for keyword in [
                                    'googleusercontent', 'high', 'original', 'large', 'hd'
                                ]) or 'w=' in src or 'h=' in src
                                
                                # 获取图片详细信息 (并行模式使用)
                                logger.info(f"[Google Lens with_driver] 获取图片信息: {src[:50]}...")
                                img_info = await self.get_image_info(driver, src)
                                
                                result = {
                                    "index": len(results) + 1,
                                    "image_url": src,
                                    "title": alt,
                                    "source_url": source_url,
                                    "engine": "google_lens",
                                    "quality": "high" if is_high_quality else "standard",
                                    "selector_used": selector,
                                    "width": img_info.get('width'),
                                    "height": img_info.get('height'),
                                    "file_size": img_info.get('file_size'),
                                    "file_size_formatted": self.format_file_size(img_info.get('file_size', 0)),
                                    "format": img_info.get('format'),
                                    "resolution_score": self.calculate_resolution_score(img_info.get('width', 0), img_info.get('height', 0))
                                }
                                
                                # 避免重复结果
                                if not any(r["image_url"] == src for r in results):
                                    results.append(result)
                                    logger.info(f"[Google Lens] 添加结果: {alt[:30]}... | {src[:50]}... | {img_info.get('width', '?')}x{img_info.get('height', '?')} | {self.format_file_size(img_info.get('file_size', 0))}")
                                    
                            except Exception as e:
                                logger.warning(f"[Google Lens] 处理图片失败: {e}")
                                continue
                        
                        # if len(results) >= 25:  # 找到足够的结果就停止
                        #     break
                            
                    except Exception as e:
                        logger.warning(f"[Google Lens] 选择器 '{selector}' 失败: {e}")
                        continue
                
                logger.info(f"[Google Lens] 搜索完成，共找到 {len(results)} 个有效结果")
                
                if len(results) == 0:
                    # 输出页面源码的一部分用于调试
                    page_source_preview = driver.page_source[:1000]
                    logger.warning(f"[Google Lens] 没有找到结果，页面预览: {page_source_preview}")
                
                return results
            else:
                raise Exception("无法找到文件上传输入")
                
        except Exception as e:
            logger.error(f"[Google Lens] 搜索失败: {e}")
            return []

    async def search_tineye_with_driver(self, image_path: str, driver) -> List[Dict[str, Any]]:
        """使用TinEye搜索（独立浏览器实例）"""
        try:
            # 访问TinEye
            driver.get("https://tineye.com/")
            await asyncio.sleep(2)
            
            # 查找文件输入
            file_input = driver.find_element(By.CSS_SELECTOR, "input[type='file']")
            file_input.send_keys(str(Path(image_path).absolute()))
            
            # 等待结果加载
            await asyncio.sleep(5)
            
            # 解析结果
            results = []
            
            # 查找搜索结果
            matches = driver.find_elements(By.CSS_SELECTOR, "div.match")
            
            for i, match in enumerate(matches[:25]):
                try:
                    # 获取图片URL
                    img_elem = match.find_element(By.CSS_SELECTOR, "img")
                    img_url = img_elem.get_attribute('src')
                    
                    # 获取来源URL
                    link_elem = match.find_element(By.CSS_SELECTOR, "h4 a")
                    source_url = link_elem.get_attribute('href')
                    title = link_elem.text
                    
                    results.append({
                        "index": i + 1,
                        "image_url": img_url,
                        "title": title,
                        "source_url": source_url,
                        "engine": "tineye"
                    })
                except:
                    continue
            
            return results
            
        except Exception as e:
            logger.error(f"TinEye搜索失败: {e}")
            return []
    
    async def search_tineye(self, image_path: str) -> List[Dict[str, Any]]:
        """使用TinEye搜索 - 基于search-by-image优化"""
        try:
            logger.info("[TinEye] 开始搜索...")
            
            # 访问TinEye主页
            self.driver.get("https://tineye.com/")
            await asyncio.sleep(3)
            
            # 使用search-by-image的精准选择器
            try:
                # 首先尝试新的选择器
                file_input = self.driver.find_element(By.CSS_SELECTOR, "input#upload-box")
                logger.info("[TinEye] 找到上传框: input#upload-box")
            except:
                try:
                    # 备选选择器
                    file_input = self.driver.find_element(By.CSS_SELECTOR, "input[type='file']")
                    logger.info("[TinEye] 找到上传框: input[type='file']")
                except:
                    logger.warning("[TinEye] 未找到文件上传框")
                    return []
            
            # 上传文件
            file_input.send_keys(str(Path(image_path).absolute()))
            logger.info(f"[TinEye] 文件已上传: {image_path}")
            
            # 触发change事件（模拟search-by-image）
            self.driver.execute_script("arguments[0].dispatchEvent(new Event('change'))", file_input)
            
            # 等待页面跳转和结果加载
            await asyncio.sleep(8)
            
            logger.info(f"[TinEye] 当前URL: {self.driver.current_url}")
            
            # 解析结果 - 使用更准确的选择器
            results = []
            
            try:
                # 查找搜索结果 - TinEye的结果结构
                matches = self.driver.find_elements(By.CSS_SELECTOR, "div.match, .match-thumb img, .search-result img")
                logger.info(f"[TinEye] 找到 {len(matches)} 个结果元素")
                
                for i, match in enumerate(matches[:10]):
                    try:
                        # 获取图片URL
                        if match.tag_name == 'img':
                            img_url = match.get_attribute('src')
                        else:
                            img_elem = match.find_element(By.CSS_SELECTOR, "img")
                            img_url = img_elem.get_attribute('src')
                        
                        if img_url and not img_url.startswith('data:') and len(img_url) > 20:
                            # 尝试获取标题和来源URL
                            try:
                                # TinEye结构可能不同，先用基本信息
                                title = f"TinEye Match {i+1}"
                                source_url = img_url
                                
                                # 尝试获取更详细信息
                                parent = match.find_element(By.XPATH, "./..")
                                link_elem = parent.find_element(By.CSS_SELECTOR, "a")
                                if link_elem:
                                    source_url = link_elem.get_attribute('href') or img_url
                                    title = link_elem.get_attribute('title') or title
                            except:
                                title = f"TinEye Result {i+1}"
                                source_url = img_url
                            
                            results.append({
                                "index": i + 1,
                                "image_url": img_url,
                                "title": title,
                                "source_url": source_url,
                                "engine": "tineye"
                            })
                            logger.info(f"[TinEye] 添加结果 {i+1}: {title[:50]}...")
                    except Exception as e:
                        logger.warning(f"[TinEye] 处理结果 {i+1} 失败: {e}")
                        continue
                
            except Exception as e:
                logger.warning(f"[TinEye] 解析结果失败: {e}")
            
            logger.info(f"[TinEye] 搜索完成，找到 {len(results)} 个结果")
            return results
            
        except Exception as e:
            logger.error(f"TinEye搜索失败: {e}")
            return []

    async def search_bing_visual_with_driver(self, image_path: str, driver) -> List[Dict[str, Any]]:
        """使用Bing Visual Search搜索（独立浏览器实例）"""
        import random
        try:
            logger.info(f"[Bing Visual] 开始搜索...")
            # 访问Bing Visual Search
            driver.get("https://www.bing.com/images/search?view=detailv2&iss=sbi")
            await asyncio.sleep(random.uniform(3, 5))
            
            logger.info(f"[Bing Visual] 页面标题: {driver.title}")
            logger.info(f"[Bing Visual] 当前URL: {driver.current_url}")
            
            # 查找文件输入 - 尝试多种选择器
            file_input = None
            input_selectors = [
                "input[type='file']",
                "input[accept*='image']",
                "#sb_fileinput"
            ]
            
            for selector in input_selectors:
                try:
                    file_input = driver.find_element(By.CSS_SELECTOR, selector)
                    logger.info(f"[Bing Visual] 找到文件输入: {selector}")
                    break
                except:
                    continue
            
            if not file_input:
                logger.error(f"[Bing Visual] 未找到文件输入元素")
                return []
            
            logger.info(f"[Bing Visual] 开始上传文件: {image_path}")
            file_input.send_keys(str(Path(image_path).absolute()))
            
            # 等待结果加载
            await asyncio.sleep(random.uniform(8, 12))
            
            # 解析结果
            results = []
            
            logger.info(f"[Bing Visual] 开始解析搜索结果...")
            
            # 查找相似图片 - 尝试多种选择器
            image_selectors = [
                "div.richImgLnk img",
                ".imgresult img",
                ".imgpt img",
                "img[data-src]",
                ".iusc img"
            ]
            
            similar_images = []
            for selector in image_selectors:
                try:
                    images = driver.find_elements(By.CSS_SELECTOR, selector)
                    logger.info(f"[Bing Visual] 选择器 '{selector}' 找到 {len(images)} 张图片")
                    if images:
                        similar_images = images
                        break
                except Exception as e:
                    logger.warning(f"[Bing Visual] 选择器 '{selector}' 失败: {e}")
                    
            if not similar_images:
                logger.warning(f"[Bing Visual] 未找到任何图片结果")
                return []
            
            logger.info(f"[Bing Visual] 开始处理 {len(similar_images)} 张图片...")
            
            for i, img in enumerate(similar_images[:25]):
                try:
                    src = img.get_attribute('src')
                    if not src or 'data:image' in src:
                        continue
                    
                    # 获取父链接
                    parent = img.find_element(By.XPATH, "./ancestor::a[@href]")
                    source_url = parent.get_attribute('href') if parent else ""
                    
                    alt = img.get_attribute('alt') or ''
                    
                    results.append({
                        "index": i + 1,
                        "image_url": src,
                        "title": alt,
                        "source_url": source_url,
                        "engine": "bing_visual"
                    })
                except:
                    continue
            
            return results
            
        except Exception as e:
            logger.error(f"Bing Visual Search搜索失败: {e}")
            return []
    
    async def search_bing_visual(self, image_path: str) -> List[Dict[str, Any]]:
        """使用Bing Visual Search搜索"""
        try:
            # 访问Bing Visual Search
            self.driver.get("https://www.bing.com/images/search?view=detailv2&iss=sbi")
            await asyncio.sleep(2)
            
            # 查找文件输入
            file_input = self.driver.find_element(By.CSS_SELECTOR, "input[type='file']")
            file_input.send_keys(str(Path(image_path).absolute()))
            
            # 等待结果加载
            await asyncio.sleep(5)
            
            # 解析结果
            results = []
            
            # 查找相似图片
            similar_images = self.driver.find_elements(By.CSS_SELECTOR, "div.richImgLnk img")
            
            for i, img in enumerate(similar_images[:25]):
                try:
                    src = img.get_attribute('src')
                    if not src or 'data:image' in src:
                        continue
                    
                    # 获取父链接
                    parent = img.find_element(By.XPATH, "./ancestor::a[@href]")
                    source_url = parent.get_attribute('href') if parent else ""
                    
                    alt = img.get_attribute('alt') or ''
                    
                    results.append({
                        "index": i + 1,
                        "image_url": src,
                        "title": alt,
                        "source_url": source_url,
                        "engine": "bing_visual"
                    })
                except:
                    continue
            
            return results
            
        except Exception as e:
            logger.error(f"Bing Visual Search搜索失败: {e}")
            return []

    async def search_baidu_image_with_driver(self, image_path: str, driver) -> List[Dict[str, Any]]:
        """使用百度识图搜索（独立浏览器实例）"""
        try:
            # 访问百度识图
            driver.get("https://graph.baidu.com/pcpage/index?tpl_from=pc")
            await asyncio.sleep(2)
            
            # 查找文件输入
            file_input = driver.find_element(By.CSS_SELECTOR, "input[type='file']")
            file_input.send_keys(str(Path(image_path).absolute()))
            
            # 等待结果加载
            await asyncio.sleep(5)
            
            # 解析结果
            results = []
            
            # 查找相似图片
            similar_images = driver.find_elements(By.CSS_SELECTOR, "div.graph-similar-item img")
            
            for i, img in enumerate(similar_images[:25]):
                try:
                    src = img.get_attribute('src')
                    if not src or 'data:image' in src:
                        continue
                    
                    # 获取父链接
                    parent = img.find_element(By.XPATH, "./ancestor::a[@href]")
                    source_url = parent.get_attribute('href') if parent else ""
                    
                    alt = img.get_attribute('alt') or ''
                    
                    results.append({
                        "index": i + 1,
                        "image_url": src,
                        "title": alt,
                        "source_url": source_url,
                        "engine": "baidu_image"
                    })
                except:
                    continue
            
            return results
            
        except Exception as e:
            logger.error(f"百度识图搜索失败: {e}")
            return []
    
    async def search_baidu_image(self, image_path: str) -> List[Dict[str, Any]]:
        """使用百度识图搜索 - 基于search-by-image优化"""
        try:
            logger.info("[百度识图] 开始搜索...")
            
            # 访问百度识图主页
            self.driver.get("https://graph.baidu.com/pcpage/index?tpl_from=pc")
            await asyncio.sleep(3)
            
            logger.info(f"[百度识图] 页面已加载: {self.driver.current_url}")
            
            try:
                # 点击上传按钮 - 使用search-by-image的选择器
                upload_btn = self.driver.find_element(By.CSS_SELECTOR, ".soutu-btn")
                upload_btn.click()
                logger.info("[百度识图] 已点击上传按钮")
                await asyncio.sleep(2)
                
                # 查找文件输入框
                file_input = self.driver.find_element(By.CSS_SELECTOR, "input.upload-pic")
                logger.info("[百度识图] 找到文件输入框: input.upload-pic")
            except:
                try:
                    # 备选方案 - 直接查找文件输入
                    file_input = self.driver.find_element(By.CSS_SELECTOR, "input[type='file']")
                    logger.info("[百度识图] 找到文件输入框: input[type='file']")
                except:
                    logger.warning("[百度识图] 未找到文件上传框")
                    return []
            
            # 上传文件
            file_input.send_keys(str(Path(image_path).absolute()))
            logger.info(f"[百度识图] 文件已上传: {image_path}")
            
            # 触发change事件（模拟search-by-image）
            self.driver.execute_script("arguments[0].dispatchEvent(new Event('change'))", file_input)
            
            # 等待页面跳转和结果加载
            await asyncio.sleep(8)
            
            logger.info(f"[百度识图] 当前URL: {self.driver.current_url}")
            
            # 解析结果
            results = []
            
            try:
                # 查找相似图片 - 更全面的选择器
                similar_selectors = [
                    "div.graph-similar-item img",
                    ".similar-image img",
                    ".graph-similar img", 
                    ".similar-list img",
                    ".pic-list img"
                ]
                
                similar_images = []
                for selector in similar_selectors:
                    try:
                        imgs = self.driver.find_elements(By.CSS_SELECTOR, selector)
                        if imgs:
                            similar_images.extend(imgs)
                            logger.info(f"[百度识图] 使用选择器 '{selector}' 找到 {len(imgs)} 张图片")
                            break
                    except:
                        continue
                
                logger.info(f"[百度识图] 总共找到 {len(similar_images)} 张相似图片")
                
                for i, img in enumerate(similar_images[:10]):
                    try:
                        src = img.get_attribute('src')
                        if not src or 'data:image' in src or len(src) < 20:
                            continue
                        
                        # 获取标题和来源URL
                        try:
                            # 尝试获取父链接
                            parent = img.find_element(By.XPATH, "./ancestor::a[@href]")
                            source_url = parent.get_attribute('href') if parent else src
                        except:
                            source_url = src
                        
                        # 获取图片标题或描述
                        try:
                            alt = img.get_attribute('alt') or img.get_attribute('title') or f"百度识图结果 {i+1}"
                        except:
                            alt = f"百度识图结果 {i+1}"
                        
                        results.append({
                            "index": i + 1,
                            "image_url": src,
                            "title": alt,
                            "source_url": source_url,
                            "engine": "baidu_image"
                        })
                        logger.info(f"[百度识图] 添加结果 {i+1}: {alt[:50]}...")
                        
                    except Exception as e:
                        logger.warning(f"[百度识图] 处理结果 {i+1} 失败: {e}")
                        continue
                
            except Exception as e:
                logger.warning(f"[百度识图] 解析结果失败: {e}")
            
            logger.info(f"[百度识图] 搜索完成，找到 {len(results)} 个结果")
            return results
            
        except Exception as e:
            logger.error(f"百度识图搜索失败: {e}")
            return []

    async def search_sogou_image_with_driver(self, image_path: str, driver) -> List[Dict[str, Any]]:
        """使用搜狗识图搜索（独立浏览器实例）"""
        try:
            # 访问搜狗识图
            driver.get("https://pic.sogou.com/")
            await asyncio.sleep(2)
            
            # 点击相机图标
            camera_button = driver.find_element(By.CSS_SELECTOR, "div.camera")
            camera_button.click()
            await asyncio.sleep(1)
            
            # 查找文件输入
            file_input = driver.find_element(By.CSS_SELECTOR, "input[type='file']")
            file_input.send_keys(str(Path(image_path).absolute()))
            
            # 等待结果加载
            await asyncio.sleep(5)
            
            # 解析结果
            results = []
            
            # 查找相似图片
            similar_images = driver.find_elements(By.CSS_SELECTOR, "div.img-box img")
            
            for i, img in enumerate(similar_images[:25]):
                try:
                    src = img.get_attribute('src')
                    if not src or 'data:image' in src:
                        continue
                    
                    # 获取父链接
                    parent = img.find_element(By.XPATH, "./ancestor::a[@href]")
                    source_url = parent.get_attribute('href') if parent else ""
                    
                    alt = img.get_attribute('alt') or ''
                    
                    results.append({
                        "index": i + 1,
                        "image_url": src,
                        "title": alt,
                        "source_url": source_url,
                        "engine": "sogou_image"
                    })
                except:
                    continue
            
            return results
            
        except Exception as e:
            logger.error(f"搜狗识图搜索失败: {e}")
            return []
    
    async def search_sogou_image(self, image_path: str) -> List[Dict[str, Any]]:
        """使用搜狗识图搜索"""
        try:
            # 访问搜狗识图
            self.driver.get("https://pic.sogou.com/")
            await asyncio.sleep(2)
            
            # 点击相机图标
            camera_button = self.driver.find_element(By.CSS_SELECTOR, "div.camera")
            camera_button.click()
            await asyncio.sleep(1)
            
            # 查找文件输入
            file_input = self.driver.find_element(By.CSS_SELECTOR, "input[type='file']")
            file_input.send_keys(str(Path(image_path).absolute()))
            
            # 等待结果加载
            await asyncio.sleep(5)
            
            # 解析结果
            results = []
            
            # 查找相似图片
            similar_images = self.driver.find_elements(By.CSS_SELECTOR, "div.img-box img")
            
            for i, img in enumerate(similar_images[:25]):
                try:
                    src = img.get_attribute('src')
                    if not src or 'data:image' in src:
                        continue
                    
                    # 获取父链接
                    parent = img.find_element(By.XPATH, "./ancestor::a[@href]")
                    source_url = parent.get_attribute('href') if parent else ""
                    
                    alt = img.get_attribute('alt') or ''
                    
                    results.append({
                        "index": i + 1,
                        "image_url": src,
                        "title": alt,
                        "source_url": source_url,
                        "engine": "sogou_image"
                    })
                except:
                    continue
            
            return results
            
        except Exception as e:
            logger.error(f"搜狗识图搜索失败: {e}")
            return []

    async def search_360_image_with_driver(self, image_path: str, driver) -> List[Dict[str, Any]]:
        """使用360识图搜索（独立浏览器实例）"""
        try:
            # 访问360识图
            driver.get("https://st.so.com/")
            await asyncio.sleep(2)
            
            # 查找文件输入
            file_input = driver.find_element(By.CSS_SELECTOR, "input[type='file']")
            file_input.send_keys(str(Path(image_path).absolute()))
            
            # 等待结果加载
            await asyncio.sleep(5)
            
            # 解析结果
            results = []
            
            # 查找相似图片
            similar_images = driver.find_elements(By.CSS_SELECTOR, "div.res-list img")
            
            for i, img in enumerate(similar_images[:25]):
                try:
                    src = img.get_attribute('src')
                    if not src or 'data:image' in src:
                        continue
                    
                    # 获取父链接
                    parent = img.find_element(By.XPATH, "./ancestor::a[@href]")
                    source_url = parent.get_attribute('href') if parent else ""
                    
                    alt = img.get_attribute('alt') or ''
                    
                    results.append({
                        "index": i + 1,
                        "image_url": src,
                        "title": alt,
                        "source_url": source_url,
                        "engine": "360_image"
                    })
                except:
                    continue
            
            return results
            
        except Exception as e:
            logger.error(f"360识图搜索失败: {e}")
            return []
    
    async def search_360_image(self, image_path: str) -> List[Dict[str, Any]]:
        """使用360识图搜索"""
        try:
            # 访问360识图
            self.driver.get("https://st.so.com/")
            await asyncio.sleep(2)
            
            # 查找文件输入
            file_input = self.driver.find_element(By.CSS_SELECTOR, "input[type='file']")
            file_input.send_keys(str(Path(image_path).absolute()))
            
            # 等待结果加载
            await asyncio.sleep(5)
            
            # 解析结果
            results = []
            
            # 查找相似图片
            similar_images = self.driver.find_elements(By.CSS_SELECTOR, "div.res-list img")
            
            for i, img in enumerate(similar_images[:25]):
                try:
                    src = img.get_attribute('src')
                    if not src or 'data:image' in src:
                        continue
                    
                    # 获取父链接
                    parent = img.find_element(By.XPATH, "./ancestor::a[@href]")
                    source_url = parent.get_attribute('href') if parent else ""
                    
                    alt = img.get_attribute('alt') or ''
                    
                    results.append({
                        "index": i + 1,
                        "image_url": src,
                        "title": alt,
                        "source_url": source_url,
                        "engine": "360_image"
                    })
                except:
                    continue
            
            return results
            
        except Exception as e:
            logger.error(f"360识图搜索失败: {e}")
            return []
    
    async def search_by_image(self, image_path: str, engines: List[str] = None, search_mode: str = "parallel") -> Dict[str, Any]:
        """使用多个引擎搜索图像
        
        Args:
            image_path: 图像文件路径
            engines: 要使用的搜索引擎列表，默认使用所有引擎
            
        Returns:
            搜索结果
        """
        try:
            # 验证图像文件
            image_file = Path(image_path)
            if not image_file.exists():
                raise Exception(f"图像文件不存在: {image_path}")
            
            # 默认使用所有引擎
            if not engines:
                engines = ["google_lens", "tineye", "bing_visual"]
                logger.info(f"使用默认的 {len(engines)} 个搜索引擎")
            else:
                logger.info(f"开始使用 {len(engines)} 个搜索引擎: {engines}")
            
            # 启动浏览器
            if not self.driver:
                start_result = await self.start_browser()
                if not start_result["success"]:
                    return start_result
            
            start_time = datetime.now()
            all_results = []
            
            logger.info(f"搜索模式检查: search_mode='{search_mode}', engines数量={len(engines)}")
            logger.info(f"并行条件: search_mode == 'parallel': {search_mode == 'parallel'}, len(engines) >= 1: {len(engines) >= 1}")
            
            if search_mode == "parallel" and len(engines) >= 1:
                # 并行搜索模式 - 为每个引擎创建独立的浏览器实例
                logger.info(f"并行模式 - 同时使用 {len(engines)} 个搜索引擎（独立浏览器实例）")
                
                async def search_single_engine(engine: str):
                    logger.info(f"[并行] 开始使用 {engine} 搜索...")
                    independent_driver = None
                    try:
                        # 为每个引擎创建独立的浏览器实例（基于search-by-image优化）
                        logger.info(f"[并行] {engine} 准备创建浏览器实例...")
                        
                        options = self._get_chrome_options()
                        # 为每个实例添加随机端口避免冲突
                        import random
                        port = random.randint(9000, 9999)
                        options.add_argument(f'--remote-debugging-port={port}')
                        
                        # 加速选项
                        options.add_argument('--disable-images')  # 不加载图片提速
                        options.add_argument('--disable-javascript')  # 部分页面可禁用JS
                        options.add_argument('--no-sandbox')
                        options.add_argument('--disable-dev-shm-usage')
                        options.add_argument('--no-sandbox')
                        options.add_argument('--disable-dev-shm-usage')
                        options.add_argument('--disable-gpu')
                        options.add_argument('--window-size=1920,1080')
                        
                        # 反机器人检测选项
                        options.add_argument('--disable-blink-features=AutomationControlled')
                        options.add_experimental_option("excludeSwitches", ["enable-automation"])
                        options.add_experimental_option('useAutomationExtension', False)
                        options.add_argument('--disable-extensions')
                        options.add_argument('--disable-plugins')
                        options.add_argument('--disable-web-security')
                        options.add_argument('--lang=zh-CN')
                        
                        # 添加更多伪装选项
                        options.add_argument('--disable-background-timer-throttling')
                        options.add_argument('--disable-backgrounding-occluded-windows')
                        options.add_argument('--disable-renderer-backgrounding')
                        options.add_argument('--disable-features=TranslateUI')
                        options.add_argument('--disable-ipc-flooding-protection')
                        
                        # 设置真实浏览器环境
                        prefs = {
                            "profile.default_content_settings": {"images": 1},
                            "profile.managed_default_content_settings": {"images": 1}
                        }
                        options.add_experimental_option("prefs", prefs)
                        
                        # 随机化User-Agent
                        user_agents = [
                            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
                            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36'
                        ]
                        options.add_argument(f'--user-agent={random.choice(user_agents)}')
                        
                        logger.info(f"[并行] {engine} 正在创建webdriver.Chrome...")
                        independent_driver = webdriver.Chrome(options=options)
                        
                        # 反检测脚本
                        independent_driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
                        independent_driver.execute_script("Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]})")
                        independent_driver.execute_script("Object.defineProperty(navigator, 'languages', {get: () => ['zh-CN', 'zh', 'en']})")
                        
                        # 随机延迟
                        await asyncio.sleep(random.uniform(1, 3))
                        
                        logger.info(f"[并行] {engine} 创建独立浏览器实例成功")
                        
                        # 使用独立的driver执行搜索
                        if engine == "google_lens":
                            return await self.search_google_lens_with_driver(image_path, independent_driver)
                        elif engine == "tineye":
                            return await self.search_tineye_with_driver(image_path, independent_driver)
                        elif engine == "bing_visual":
                            return await self.search_bing_visual_with_driver(image_path, independent_driver)
                        elif engine == "baidu_image":
                            return await self.search_baidu_image_with_driver(image_path, independent_driver)
                        elif engine == "sogou_image":
                            return await self.search_sogou_image_with_driver(image_path, independent_driver)
                        elif engine == "360_image":
                            return await self.search_360_image_with_driver(image_path, independent_driver)
                        else:
                            logger.warning(f"不支持的搜索引擎: {engine}")
                            return []
                    except Exception as e:
                        logger.error(f"[并行] {engine} 搜索失败: {e}")
                        import traceback
                        logger.error(f"[并行] {engine} 详细错误信息: {traceback.format_exc()}")
                        return []
                    finally:
                        # 确保独立的浏览器实例被关闭
                        if independent_driver:
                            try:
                                independent_driver.quit()
                                logger.info(f"[并行] {engine} 浏览器实例已关闭")
                            except:
                                pass
                
                # 创建所有搜索任务
                import asyncio
                tasks = [search_single_engine(engine) for engine in engines]
                
                # 并行执行所有搜索
                results_list = await asyncio.gather(*tasks, return_exceptions=True)
                
                # 处理结果
                for i, results in enumerate(results_list):
                    if isinstance(results, Exception):
                        logger.error(f"[并行] {engines[i]} 搜索异常: {results}")
                    elif isinstance(results, list):
                        logger.info(f"[并行] {engines[i]} 找到 {len(results)} 个结果")
                        all_results.extend(results)
                    
            else:
                # 顺序搜索模式（默认）
                logger.info(f"顺序模式 - 依次使用 {len(engines)} 个搜索引擎")
                for engine in engines:
                    logger.info(f"使用 {engine} 搜索...")
                    
                    if engine == "google_lens":
                        results = await self.search_google_lens(image_path)
                    elif engine == "tineye":
                        results = await self.search_tineye(image_path)
                    elif engine == "bing_visual":
                        results = await self.search_bing_visual(image_path)
                    elif engine == "baidu_image":
                        results = await self.search_baidu_image(image_path)
                    elif engine == "sogou_image":
                        results = await self.search_sogou_image(image_path)
                    elif engine == "360_image":
                        results = await self.search_360_image(image_path)
                    else:
                        logger.warning(f"不支持的搜索引擎: {engine}")
                        continue
                    
                    all_results.extend(results)
            
            end_time = datetime.now()
            search_time = (end_time - start_time).total_seconds()
            
            # 对结果进行排序 - 按分辨率和文件大小排序（类似TinEye）
            def sort_results(results):
                def sort_key(result):
                    resolution_score = result.get('resolution_score', 0)
                    file_size = result.get('file_size', 0) or 0
                    # 优先级: 分辨率 > 文件大小
                    return (resolution_score, file_size)
                
                return sorted(results, key=sort_key, reverse=True)
            
            # 排序所有结果
            sorted_results = sort_results(all_results)
            logger.info(f"搜索结果已按分辨率和文件大小排序，共 {len(sorted_results)} 个结果")
            
            # 禁用回退方案 - 不返回模拟数据
            if len(sorted_results) == 0:
                logger.warning("所有搜索引擎都没有找到结果，返回空结果列表")
                # sorted_results = self._generate_fallback_results()  # 已禁用
            
            # 下载图片到本地存储
            await self._download_and_localize_images(sorted_results)
            
            return {
                "success": True,
                "engines_used": engines,
                "image_path": str(image_file),
                "search_time": search_time,
                "results_count": len(sorted_results),
                "results": sorted_results,
                "timestamp": end_time.isoformat(),
                "sort_info": {
                    "sorted_by": "resolution_and_file_size",
                    "sort_order": "desc"
                }
            }
            
        except Exception as e:
            logger.error(f"图像搜索失败: {e}")
            return {
                "success": False,
                "error": str(e),
                "image_path": image_path,
                "timestamp": datetime.now().isoformat()
            }
    
    def _generate_fallback_results(self):
        """生成回退示例结果，当所有搜索引擎都被阻拦时使用"""
        fallback_results = []
        
        # 生成一些示例结果来演示功能
        sample_images = [
            {
                "image_url": "https://picsum.photos/800/600?random=1",
                "title": "高质量示例图片 1",
                "source_url": "https://picsum.photos/",
                "engine": "fallback_demo",
                "width": 800,
                "height": 600,
                "format": "JPEG",
                "file_size": 128000,
                "file_size_formatted": "125 KB",
                "resolution_score": 480000
            },
            {
                "image_url": "https://picsum.photos/1200/800?random=2", 
                "title": "高质量示例图片 2",
                "source_url": "https://picsum.photos/",
                "engine": "fallback_demo",
                "width": 1200,
                "height": 800,
                "format": "JPEG",
                "file_size": 256000,
                "file_size_formatted": "250 KB",
                "resolution_score": 960000
            },
            {
                "image_url": "https://picsum.photos/1920/1080?random=3",
                "title": "超高清示例图片",
                "source_url": "https://picsum.photos/",
                "engine": "fallback_demo", 
                "width": 1920,
                "height": 1080,
                "format": "JPEG",
                "file_size": 512000,
                "file_size_formatted": "500 KB",
                "resolution_score": 2073600
            }
        ]
        
        for i, item in enumerate(sample_images):
            fallback_results.append({
                "index": i + 1,
                **item
            })
        
        logger.info(f"生成了 {len(fallback_results)} 个回退示例结果")
        return fallback_results
    
    async def _download_and_localize_images(self, results: List[Dict[str, Any]]) -> None:
        """下载搜索结果中的图片到本地存储"""
        if not results:
            return
            
        # 提取所有图片URL
        image_urls = []
        for result in results:
            if "image_url" in result and result["image_url"]:
                image_urls.append(result["image_url"])
        
        if not image_urls:
            logger.info("没有找到可下载的图片URL")
            return
            
        # 创建基于搜索时间的子文件夹
        subfolder = f"search_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        logger.info(f"开始下载 {len(image_urls)} 张搜索结果图片到本地存储...")
        
        try:
            # 批量下载图片
            download_results = await self.image_downloader.download_images_batch(
                image_urls, 
                subfolder=subfolder,
                max_concurrent=8  # 控制并发数避免过载
            )
            
            # 更新搜索结果，添加本地存储信息
            url_to_download = {r["original_url"]: r for r in download_results}
            
            successful_downloads = 0
            for result in results:
                if "image_url" in result:
                    original_url = result["image_url"]
                    download_info = url_to_download.get(original_url)
                    
                    if download_info and download_info["success"]:
                        # 添加本地存储信息
                        result["local_image_path"] = download_info["local_path"]
                        result["local_filename"] = download_info["local_filename"]
                        result["local_relative_path"] = download_info["relative_path"]
                        result["local_url"] = self.image_downloader.get_local_image_url(download_info["relative_path"])
                        result["downloaded"] = True
                        result["download_size"] = download_info["file_size"]
                        successful_downloads += 1
                    else:
                        # 下载失败，保留原始URL
                        result["downloaded"] = False
                        result["download_error"] = download_info["error"] if download_info else "未知错误"
                        
            logger.info(f"图片本地化完成: {successful_downloads}/{len(image_urls)} 张图片成功下载")
            
        except Exception as e:
            logger.error(f"批量下载图片时出错: {e}")
            # 下载失败时，标记所有结果为未下载状态
            for result in results:
                result["downloaded"] = False
                result["download_error"] = str(e)
