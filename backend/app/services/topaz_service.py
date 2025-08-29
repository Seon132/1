import asyncio
import logging
import subprocess
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime

from app.core.config import settings
from .topaz_gui_automation import TopazGUIAutomation

logger = logging.getLogger(__name__)

class TopazService:
    """Topaz Gigapixel AI服务"""
    
    def __init__(self):
        self.executable_path = settings.TOPAZ_EXECUTABLE_PATH
        self.models_path = settings.TOPAZ_MODELS_PATH
        self.timeout = settings.TOPAZ_TIMEOUT
        self.default_scale = settings.TOPAZ_DEFAULT_SCALE
        
        # 初始化GUI自动化控制器
        self.gui_automation = TopazGUIAutomation()
    
    async def enhance_image(self, 
                          input_path: str, 
                          output_path: str, 
                          scale: Optional[int] = None,
                          model: Optional[str] = None) -> Dict[str, Any]:
        """使用Topaz增强图像
        
        Args:
            input_path: 输入图像路径
            output_path: 输出图像路径
            scale: 放大倍数 (1-6)
            model: 使用的模型名称
            
        Returns:
            处理结果
        """
        try:
            if not settings.TOPAZ_ENABLED:
                raise Exception("Topaz Gigapixel AI未启用")
            
            if not self.executable_path or not Path(self.executable_path).exists():
                raise Exception(f"Topaz可执行文件不存在: {self.executable_path}")
            
            # 验证输入文件
            input_file = Path(input_path)
            if not input_file.exists():
                raise Exception(f"输入文件不存在: {input_path}")
            
            # 确保输出目录存在
            output_file = Path(output_path)
            output_file.parent.mkdir(parents=True, exist_ok=True)
            
            # 设置参数
            scale = scale or self.default_scale
            if scale < 1 or scale > 6:
                raise Exception(f"放大倍数必须在1-6之间，当前值: {scale}")
            
            # 使用GUI自动化进行真实的Topaz图像增强
            logger.info(f"使用GUI自动化增强图像: {input_file} -> {output_file}, scale={scale}, model={model}")
            
            # 调用GUI自动化
            result = await self.gui_automation.enhance_image(
                input_path=input_path,
                output_path=str(output_file),
                scale=scale,
                model=model
            )
            
            return result
            
        except Exception as e:
            logger.error(f"Topaz图像增强失败: {e}")
            return {
                "success": False,
                "error": str(e),
                "input_path": input_path,
                "output_path": output_path,
                "timestamp": datetime.now().isoformat()
            }
    
    async def batch_enhance(self, 
                          input_files: list, 
                          output_dir: str,
                          scale: Optional[int] = None,
                          model: Optional[str] = None) -> Dict[str, Any]:
        """批量增强图像
        
        Args:
            input_files: 输入文件列表
            output_dir: 输出目录
            scale: 放大倍数
            model: 使用的模型
            
        Returns:
            批量处理结果
        """
        try:
            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)
            
            results = []
            successful = 0
            failed = 0
            
            start_time = datetime.now()
            
            for input_file in input_files:
                input_path = Path(input_file)
                output_file = output_path / f"{input_path.stem}_enhanced{input_path.suffix}"
                
                result = await self.enhance_image(
                    str(input_path),
                    str(output_file),
                    scale,
                    model
                )
                
                results.append(result)
                
                if result["success"]:
                    successful += 1
                else:
                    failed += 1
            
            end_time = datetime.now()
            total_time = (end_time - start_time).total_seconds()
            
            return {
                "success": True,
                "total_files": len(input_files),
                "successful": successful,
                "failed": failed,
                "results": results,
                "total_time": total_time,
                "average_time": total_time / len(input_files) if input_files else 0,
                "timestamp": end_time.isoformat()
            }
            
        except Exception as e:
            logger.error(f"批量图像增强失败: {e}")
            return {
                "success": False,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }
    
    def get_available_models(self) -> list:
        """获取可用的模型列表
        
        Returns:
            模型列表
        """
        # 这里返回Topaz Gigapixel AI的常见模型
        # 实际模型可能需要根据安装版本调整
        return [
            "Standard",
            "Lines", 
            "Art & CG",
            "Low Resolution",
            "Very Compressed"
        ]
    
    def get_supported_formats(self) -> list:
        """获取支持的文件格式
        
        Returns:
            支持的格式列表
        """
        return [
            ".jpg", ".jpeg", ".png", ".tiff", ".tif", 
            ".bmp", ".webp", ".dng", ".cr2", ".nef"
        ]
    
    async def test_installation(self) -> Dict[str, Any]:
        """测试Topaz安装
        
        Returns:
            测试结果
        """
        try:
            if not self.executable_path:
                return {
                    "success": False,
                    "error": "Topaz可执行文件路径未配置"
                }
            
            exe_path = Path(self.executable_path)
            if not exe_path.exists():
                return {
                    "success": False,
                    "error": f"Topaz可执行文件不存在: {self.executable_path}"
                }
            
            # 使用GUI自动化测试安装
            gui_test_result = await self.gui_automation.test_automation()
            
            if gui_test_result['success']:
                return {
                    "success": True,
                    "executable_path": str(exe_path),
                    "models_path": self.models_path,
                    "version_info": "GUI自动化版本",
                    "available_models": self.get_available_models(),
                    "supported_formats": self.get_supported_formats(),
                    "default_scale": self.default_scale,
                    "timeout": self.timeout,
                    "gui_automation": True,
                    "timestamp": datetime.now().isoformat()
                }
            else:
                return {
                    "success": False,
                    "error": f"GUI自动化测试失败: {gui_test_result.get('error', '未知错误')}",
                    "executable_path": str(exe_path),
                    "timestamp": datetime.now().isoformat()
                }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }
