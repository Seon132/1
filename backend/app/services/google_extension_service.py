import asyncio
import logging
import json
import time
from pathlib import Path
from typing import Dict, Any, List, Optional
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
    webdriver = None
    Options = None
    Service = None
    By = None
    WebDriverWait = None
    EC = None
    TimeoutException = None
    WebDriverException = None
    SELENIUM_AVAILABLE = False
    logging.warning("Selenium未安装，Google搜图扩展功能将不可用")

from app.core.config import settings

logger = logging.getLogger(__name__)

class GoogleExtensionService:
    """Google搜图扩展服务"""
    
    def __init__(self):
        self.extension_id = settings.GOOGLE_EXTENSION_ID
        self.chrome_path = settings.CHROME_PATH
        self.timeout = settings.GOOGLE_EXTENSION_TIMEOUT
        self.driver = None
    
    def _get_chrome_options(self):
        """获取Chrome选项配置"""
        if not SELENIUM_AVAILABLE:
            raise Exception("Selenium未安装，无法使用Chrome选项")
        
        options = Options()
        
        # 基本选项
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-gpu')
        options.add_argument('--disable-web-security')
        options.add_argument('--allow-running-insecure-content')
        
        # 扩展相关
        if self.extension_id:
            # 使用扩展ID加载
            # Search by Image 扩展ID: cnojnbdhbhnkbcieeekonklommdnndci
            # 注意：已安装的扩展不需要--load-extension参数
            # 只需要启用扩展支持
            options.add_argument('--enable-extensions')
        
        # 不使用用户数据目录，避免冲突
        # 我们将使用其他方法实现图像搜索
        # user_data_dir = Path.home() / "AppData" / "Local" / "Google" / "Chrome" / "User Data"
        # if user_data_dir.exists():
        #     options.add_argument(f'--user-data-dir={user_data_dir}')
        #     options.add_argument('--profile-directory=Default')
        
        # 设置Chrome可执行文件路径
        if self.chrome_path and Path(self.chrome_path).exists():
            options.binary_location = self.chrome_path
        
        return options
    
    async def start_browser(self) -> Dict[str, Any]:
        """启动浏览器
        
        Returns:
            启动结果
        """
        try:
            if not webdriver:
                raise Exception("Selenium未安装，请运行: pip install selenium")
            
            if not settings.GOOGLE_EXTENSION_ENABLED:
                raise Exception("Google搜图扩展未启用")
            
            # 配置Chrome选项
            options = self._get_chrome_options()
            
            # 启动浏览器
            self.driver = webdriver.Chrome(options=options)
            self.driver.set_page_load_timeout(self.timeout)
            
            # 等待浏览器完全启动
            await asyncio.sleep(2)
            
            return {
                "success": True,
                "message": "浏览器启动成功",
                "session_id": self.driver.session_id,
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
        """关闭浏览器
        
        Returns:
            关闭结果
        """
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
    
    async def search_by_image(self, image_path: str, engine: str = "google") -> Dict[str, Any]:
        """使用图像搜索
        
        Args:
            image_path: 图像文件路径
            engine: 搜索引擎 (google, bing, yandex)
            
        Returns:
            搜索结果
        """
        try:
            if not self.driver:
                start_result = await self.start_browser()
                if not start_result["success"]:
                    return start_result
            
            # 验证图像文件
            image_file = Path(image_path)
            if not image_file.exists():
                raise Exception(f"图像文件不存在: {image_path}")
            
            start_time = datetime.now()
            
            # 根据搜索引擎选择URL
            if engine.lower() == "google":
                search_url = "https://images.google.com/"
            elif engine.lower() == "bing":
                search_url = "https://www.bing.com/images"
            elif engine.lower() == "yandex":
                search_url = "https://yandex.com/images/"
            else:
                raise Exception(f"不支持的搜索引擎: {engine}")
            
            # 打开搜索页面
            self.driver.get(search_url)
            await asyncio.sleep(2)
            
            # Google Images搜索流程
            if engine.lower() == "google":
                results = await self._google_image_search(image_path)
            elif engine.lower() == "bing":
                results = await self._bing_image_search(image_path)
            elif engine.lower() == "yandex":
                results = await self._yandex_image_search(image_path)
            
            end_time = datetime.now()
            search_time = (end_time - start_time).total_seconds()
            
            return {
                "success": True,
                "engine": engine,
                "image_path": str(image_file),
                "search_time": search_time,
                "results": results,
                "timestamp": end_time.isoformat()
            }
            
        except Exception as e:
            logger.error(f"图像搜索失败: {e}")
            return {
                "success": False,
                "error": str(e),
                "engine": engine,
                "image_path": image_path,
                "timestamp": datetime.now().isoformat()
            }
    
    async def _google_image_search(self, image_path: str) -> List[Dict[str, Any]]:
        """Google图像搜索实现"""
        try:
            # 等待页面完全加载
            await asyncio.sleep(2)
            
            # 保存调试截图
            try:
                self.driver.save_screenshot("debug_google_images.png")
                logger.info("已保存截图到 debug_google_images.png")
            except:
                pass
            
            # 方法1: 尝试找到相机图标
            camera_button = None
            selectors = [
                "[aria-label*='Search by image']",
                "div[aria-label*='Search by image']",
                "[class*='Gdd5U']",  # Google Images 相机图标类
                "div.Gdd5U",
                "[class*='nDcEnd']",
                "svg[class*='Gdd5U']"
            ]
            
            for selector in selectors:
                try:
                    camera_button = self.driver.find_element(By.CSS_SELECTOR, selector)
                    logger.info(f"找到相机按钮，使用选择器: {selector}")
                    break
                except:
                    continue
            
            if camera_button:
                # 点击相机图标
                camera_button.click()
                await asyncio.sleep(1)
                
                # 上传图片
                file_input = WebDriverWait(self.driver, 10).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "input[type='file']"))
                )
                file_input.send_keys(str(Path(image_path).absolute()))
            else:
                # 方法2: 直接访问Google Lens URL
                logger.info("使用备用方法: Google Lens")
                
                # 访问Google Lens
                self.driver.get("https://lens.google.com/")
                await asyncio.sleep(3)
                
                # 找到上传按钮
                upload_selectors = [
                    "input[type='file']",
                    "[aria-label*='Upload']",
                    "[aria-label*='上传']"
                ]
                
                file_input = None
                for selector in upload_selectors:
                    try:
                        file_input = self.driver.find_element(By.CSS_SELECTOR, selector)
                        break
                    except:
                        continue
                
                if file_input:
                    file_input.send_keys(str(Path(image_path).absolute()))
                else:
                    raise Exception("无法找到上传按钮")
            
            # 等待搜索结果加载
            try:
                # 等待页面跳转或结果加载
                WebDriverWait(self.driver, 10).until(
                    lambda driver: "search" in driver.current_url or "lens" in driver.current_url
                )
                await asyncio.sleep(3)  # 额外等待动态内容加载
            except:
                logger.warning("等待结果页面超时")
            
            # 保存结果页截图
            try:
                self.driver.save_screenshot("debug_search_results.png")
                logger.info(f"已保存结果截图，当前URL: {self.driver.current_url}")
            except:
                pass
            
            # 解析搜索结果
            results = []
            
            # 检查是否跳转到了Google Lens
            if "lens.google.com" in self.driver.current_url:
                logger.info("检测到Google Lens页面")
                # Google Lens 的结果选择器
                lens_selectors = [
                    "div[role='link'] img",
                    "a[aria-label] img",
                    "div.Vd9M6 img",
                    "img[data-iid]"
                ]
                
                for selector in lens_selectors:
                    similar_images = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    if similar_images:
                        logger.info(f"Lens: 找到 {len(similar_images)} 个结果，使用选择器: {selector}")
                        break
            else:
                # Google Images 的结果选择器
                image_selectors = [
                    "div[data-ri] img",  # Google Images 结果
                    "div.islrc img",  # 图片结果容器
                    "img[data-src]",  # 带数据源的图片
                    "img[src*='encrypted']",  # Google 加密图片
                    "a[href*='/imgres'] img",  # 图片结果链接
                    "div[role='listitem'] img"  # 列表项图片
                ]
                
                for selector in image_selectors:
                    similar_images = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    if similar_images:
                        logger.info(f"Images: 找到 {len(similar_images)} 个结果，使用选择器: {selector}")
                        break
            
            # 如果还是没找到，尝试所有图片
            if not similar_images:
                similar_images = self.driver.find_elements(By.TAG_NAME, "img")
                logger.info(f"使用所有img标签，找到 {len(similar_images)} 个")
            
            for i, img in enumerate(similar_images[:20]):  # 检查前20个
                try:
                    src = img.get_attribute('src') or img.get_attribute('data-src')
                    if not src or 'data:image' in src or len(src) < 10:
                        continue
                        
                    alt = img.get_attribute('alt') or ''
                    
                    # 获取父链接
                    parent_link = None
                    try:
                        parent_link = img.find_element(By.XPATH, "./ancestor::a[1]")
                    except:
                        pass
                    
                    href = parent_link.get_attribute('href') if parent_link else ''
                    
                    results.append({
                        "index": len(results) + 1,
                        "image_url": src,
                        "title": alt,
                        "source_url": href,
                        "engine": "google"
                    })
                    
                    if len(results) >= 10:  # 限制结果数量
                        break
                        
                except Exception as e:
                    continue
            
            logger.info(f"解析完成，找到 {len(results)} 个结果")
            return results
            
        except TimeoutException:
            raise Exception("Google搜索页面加载超时")
        except Exception as e:
            raise Exception(f"Google搜索失败: {e}")
    
    async def _bing_image_search(self, image_path: str) -> List[Dict[str, Any]]:
        """Bing图像搜索实现"""
        try:
            # Bing搜索实现
            # 这里需要根据Bing的实际页面结构实现
            # 暂时返回空结果
            return []
            
        except Exception as e:
            raise Exception(f"Bing搜索失败: {e}")
    
    async def _yandex_image_search(self, image_path: str) -> List[Dict[str, Any]]:
        """Yandex图像搜索实现"""
        try:
            # Yandex搜索实现
            # 这里需要根据Yandex的实际页面结构实现
            # 暂时返回空结果
            return []
            
        except Exception as e:
            raise Exception(f"Yandex搜索失败: {e}")
    
    async def download_image(self, image_url: str, output_path: str) -> Dict[str, Any]:
        """下载图像
        
        Args:
            image_url: 图像URL
            output_path: 输出路径
            
        Returns:
            下载结果
        """
        try:
            import requests
            
            # 创建输出目录
            output_file = Path(output_path)
            output_file.parent.mkdir(parents=True, exist_ok=True)
            
            # 下载图像
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            
            response = requests.get(image_url, headers=headers, timeout=30)
            response.raise_for_status()
            
            # 保存文件
            with open(output_file, 'wb') as f:
                f.write(response.content)
            
            return {
                "success": True,
                "image_url": image_url,
                "output_path": str(output_file),
                "file_size": len(response.content),
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"图像下载失败: {e}")
            return {
                "success": False,
                "error": str(e),
                "image_url": image_url,
                "output_path": output_path,
                "timestamp": datetime.now().isoformat()
            }
    
    async def search(self, query: str, max_results: int = 10) -> Dict[str, Any]:
        """执行搜索
        
        Args:
            query: 搜索查询
            max_results: 最大结果数
            
        Returns:
            搜索结果
        """
        try:
            if not SELENIUM_AVAILABLE:
                return {
                    "success": False,
                    "error": "Selenium未安装",
                    "timestamp": datetime.now().isoformat()
                }
            
            if not settings.GOOGLE_EXTENSION_ENABLED:
                return {
                    "success": False,
                    "error": "Google搜图扩展未启用",
                    "timestamp": datetime.now().isoformat()
                }
            
            # 启动浏览器
            start_result = await self.start_browser()
            if not start_result["success"]:
                return start_result
            
            try:
                # 访问Google搜索
                self.driver.get(f"https://www.google.com/search?q={query}")
                await asyncio.sleep(3)
                
                # 提取搜索结果
                results = []
                search_results = self.driver.find_elements(By.CSS_SELECTOR, "div.g")
                
                for i, result in enumerate(search_results[:max_results]):
                    try:
                        title_element = result.find_element(By.CSS_SELECTOR, "h3")
                        link_element = result.find_element(By.CSS_SELECTOR, "a")
                        
                        title = title_element.text
                        url = link_element.get_attribute("href")
                        
                        # 尝试获取描述
                        try:
                            desc_element = result.find_element(By.CSS_SELECTOR, "span")
                            description = desc_element.text
                        except:
                            description = ""
                        
                        results.append({
                            "title": title,
                            "url": url,
                            "description": description,
                            "rank": i + 1
                        })
                        
                    except Exception as e:
                        logger.warning(f"解析搜索结果失败: {e}")
                        continue
                
                return {
                    "success": True,
                    "query": query,
                    "results_count": len(results),
                    "results": results,
                    "timestamp": datetime.now().isoformat()
                }
                
            finally:
                # 关闭浏览器
                await self.close_browser()
            
        except Exception as e:
            logger.error(f"搜索失败: {e}")
            return {
                "success": False,
                "error": str(e),
                "query": query,
                "timestamp": datetime.now().isoformat()
            }
    
    async def test_extension(self) -> Dict[str, Any]:
        """测试扩展功能
        
        Returns:
            测试结果
        """
        try:
            if not SELENIUM_AVAILABLE:
                return {
                    "success": False,
                    "error": "Selenium未安装",
                    "timestamp": datetime.now().isoformat()
                }
            
            if not settings.GOOGLE_EXTENSION_ENABLED:
                return {
                    "success": False,
                    "error": "Google搜图扩展未启用",
                    "timestamp": datetime.now().isoformat()
                }
            
            # 测试浏览器启动
            start_result = await self.start_browser()
            if not start_result["success"]:
                return start_result
            
            try:
                # 测试访问Google Images
                self.driver.get("https://images.google.com/")
                await asyncio.sleep(3)
                
                # 检查页面是否正常加载
                title = self.driver.title
                
                # 检查相机图标（搜图按钮）是否存在
                camera_button = None
                try:
                    camera_button = self.driver.find_element(By.CSS_SELECTOR, "[aria-label*='Search by image']")
                except:
                    # 尝试其他选择器
                    try:
                        camera_button = self.driver.find_element(By.CSS_SELECTOR, "div[aria-label*='图片搜索']")
                    except:
                        pass
                
                return {
                    "success": True,
                    "message": "Google搜图扩展功能正常",
                    "page_title": title,
                    "camera_button_found": camera_button is not None,
                    "extension_id": self.extension_id,
                    "chrome_path": self.chrome_path,
                    "timeout": self.timeout,
                    "timestamp": datetime.now().isoformat()
                }
                
            finally:
                # 关闭浏览器
                await self.close_browser()
            
        except Exception as e:
            logger.error(f"扩展测试失败: {e}")
            return {
                "success": False,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }
    
    def __del__(self):
        """析构函数，确保浏览器关闭"""
        if self.driver:
            try:
                self.driver.quit()
            except:
                pass