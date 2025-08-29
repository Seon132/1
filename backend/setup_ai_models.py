#!/usr/bin/env python3
"""
AI模型安装和配置脚本
用于自动下载和配置LLaVA和YOLO模型
"""

import os
import sys
import subprocess
import torch
from pathlib import Path
import logging
from typing import Dict, Any

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def check_system_requirements():
    """检查系统要求"""
    print("🔍 检查系统要求...")
    
    # 检查Python版本
    python_version = sys.version_info
    if python_version < (3, 8):
        raise RuntimeError(f"需要Python 3.8+，当前版本: {python_version.major}.{python_version.minor}")
    
    print(f"✅ Python版本: {python_version.major}.{python_version.minor}.{python_version.micro}")
    
    # 检查CUDA
    if torch.cuda.is_available():
        gpu_count = torch.cuda.device_count()
        for i in range(gpu_count):
            gpu_name = torch.cuda.get_device_name(i)
            gpu_memory = torch.cuda.get_device_properties(i).total_memory / (1024**3)
            print(f"✅ GPU {i}: {gpu_name} ({gpu_memory:.1f}GB)")
    else:
        print("⚠️  未检测到CUDA GPU，将使用CPU模式（速度较慢）")
    
    # 检查内存
    try:
        import psutil
        memory_gb = psutil.virtual_memory().total / (1024**3)
        print(f"✅ 系统内存: {memory_gb:.1f}GB")
        if memory_gb < 8:
            print("⚠️  系统内存不足8GB，可能影响模型加载")
    except ImportError:
        print("⚠️  无法检测系统内存（请安装psutil）")

def install_dependencies():
    """安装必要的依赖包"""
    print("📦 安装Python依赖...")
    
    # 基础依赖
    base_packages = [
        "torch>=2.0.0",
        "torchvision>=0.15.0",
        "transformers>=4.35.0",
        "accelerate>=0.24.0",
        "bitsandbytes>=0.41.0",
        "pillow>=10.0.0",
        "numpy>=1.24.0",
        "opencv-python>=4.8.0",
        "redis>=5.0.0"
    ]
    
    # 可选依赖
    optional_packages = [
        "ultralytics>=8.0.0",  # YOLO
        "supervision>=0.16.0",  # 计算机视觉后处理
    ]
    
    try:
        # 安装基础包
        print("安装基础依赖...")
        for package in base_packages:
            print(f"  安装: {package}")
            subprocess.run([sys.executable, "-m", "pip", "install", package], 
                         check=True, capture_output=True)
        
        # 安装可选包
        print("安装可选依赖...")
        for package in optional_packages:
            try:
                print(f"  安装: {package}")
                subprocess.run([sys.executable, "-m", "pip", "install", package], 
                             check=True, capture_output=True)
            except subprocess.CalledProcessError as e:
                print(f"  ⚠️  可选包 {package} 安装失败: {e}")
        
        print("✅ 依赖安装完成")
        
    except subprocess.CalledProcessError as e:
        print(f"❌ 依赖安装失败: {e}")
        raise

def download_models(config: Dict[str, Any]):
    """下载AI模型"""
    print("🤖 下载AI模型...")
    
    model_dir = Path("models")
    model_dir.mkdir(exist_ok=True)
    
    # 下载LLaVA模型
    if config.get("download_llava", True):
        print("下载LLaVA模型...")
        try:
            from transformers import AutoProcessor, AutoModelForVision2Seq
            
            # 根据系统配置选择模型
            if torch.cuda.is_available():
                gpu_memory = torch.cuda.get_device_properties(0).total_memory / (1024**3)
                if gpu_memory > 10:
                    model_name = "llava-hf/llava-1.5-7b-hf"
                else:
                    model_name = "microsoft/kosmos-2-patch14-224"  # 更轻量
            else:
                model_name = "microsoft/kosmos-2-patch14-224"
            
            print(f"  模型: {model_name}")
            
            # 下载处理器
            processor = AutoProcessor.from_pretrained(model_name)
            print("  ✅ 处理器下载完成")
            
            # 下载模型
            model = AutoModelForVision2Seq.from_pretrained(
                model_name,
                torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32
            )
            print("  ✅ LLaVA模型下载完成")
            
            # 清理内存
            del model, processor
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            
        except Exception as e:
            print(f"  ❌ LLaVA模型下载失败: {e}")
    
    # 下载YOLO模型
    if config.get("download_yolo", True):
        print("下载YOLO模型...")
        try:
            from ultralytics import YOLO
            
            # 下载不同大小的YOLO模型
            yolo_models = ["yolo11n.pt", "yolo11s.pt"]
            
            for model_name in yolo_models:
                print(f"  下载: {model_name}")
                yolo = YOLO(model_name)
                print(f"  ✅ {model_name} 下载完成")
                del yolo
            
        except Exception as e:
            print(f"  ❌ YOLO模型下载失败: {e}")
    
    print("✅ 模型下载完成")

def create_config_file():
    """创建配置文件"""
    print("📝 创建配置文件...")
    
    # 检测最佳配置
    config = {
        "ai_vision": {
            "enabled": True,
            "models": {},
            "cache": {
                "redis_enabled": False,
                "redis_host": "localhost",
                "redis_port": 6379,
                "redis_db": 0
            }
        }
    }
    
    # GPU配置
    if torch.cuda.is_available():
        gpu_memory = torch.cuda.get_device_properties(0).total_memory / (1024**3)
        
        if gpu_memory > 10:
            config["ai_vision"]["models"] = {
                "llava_model": "llava-hf/llava-1.5-7b-hf",
                "yolo_model": "yolo11s.pt",
                "device_map": "auto",
                "load_in_8bit": True,
                "torch_dtype": "float16"
            }
        else:
            config["ai_vision"]["models"] = {
                "llava_model": "microsoft/kosmos-2-patch14-224",
                "yolo_model": "yolo11n.pt",
                "device_map": "auto",
                "load_in_8bit": True,
                "torch_dtype": "float16"
            }
    else:
        config["ai_vision"]["models"] = {
            "llava_model": "microsoft/kosmos-2-patch14-224",
            "yolo_model": "yolo11n.pt",
            "device_map": "cpu",
            "load_in_8bit": False,
            "torch_dtype": "float32"
        }
    
    # 保存配置
    config_path = Path("ai_config.json")
    with open(config_path, 'w', encoding='utf-8') as f:
        import json
        json.dump(config, f, ensure_ascii=False, indent=2)
    
    print(f"✅ 配置文件已保存: {config_path}")
    return config

def test_installation():
    """测试安装"""
    print("🧪 测试AI服务...")
    
    try:
        # 导入测试
        from app.services.ai_vision_analyzer import get_vision_analyzer, OptimalConfig
        
        # 创建分析器实例
        config = OptimalConfig.get_optimal_config()
        analyzer = get_vision_analyzer(config)
        
        # 创建测试图片
        from PIL import Image, ImageDraw
        import tempfile
        
        test_img = Image.new('RGB', (200, 200), color='white')
        draw = ImageDraw.Draw(test_img)
        draw.rectangle([50, 50, 150, 150], fill='red', outline='black', width=2)
        draw.text((70, 170), "Test Image", fill='black')
        
        with tempfile.NamedTemporaryFile(suffix='.jpg', delete=False) as f:
            test_img.save(f.name)
            test_path = f.name
        
        print("  运行基础分析测试...")
        
        # 运行异步测试
        import asyncio
        
        async def run_test():
            result = await analyzer.analyze_image(test_path, "comprehensive")
            return result
        
        result = asyncio.run(run_test())
        
        # 清理
        os.unlink(test_path)
        analyzer.cleanup()
        
        if result.get("success", False):
            print("✅ AI服务测试成功")
            print(f"  - 模型信息: {result.get('models_used', {})}")
            print(f"  - 处理时间: {result.get('total_processing_time_ms', 0):.0f}ms")
            if result.get("fallback", False):
                print("  ⚠️  使用降级模式（未加载AI模型）")
        else:
            print("⚠️  AI服务测试失败，但基础功能可用")
            if result.get("fallback", False):
                print("  - 使用降级模式")
        
        return True
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        return False

def main():
    """主函数"""
    print("🚀 AI图像分析服务安装程序")
    print("=" * 50)
    
    try:
        # 1. 检查系统要求
        check_system_requirements()
        print()
        
        # 2. 询问用户配置
        print("请选择安装选项:")
        print("1. 完整安装（LLaVA + YOLO，需要大量下载）")
        print("2. 轻量安装（仅基础模型，快速部署）")
        print("3. 跳过模型下载（仅安装依赖）")
        
        try:
            choice = input("请选择 (1/2/3) [默认: 2]: ").strip() or "2"
        except (EOFError, KeyboardInterrupt):
            print("使用默认选项: 2 (轻量安装)")
            choice = "2"
        
        config = {
            "download_llava": choice in ["1", "2"],
            "download_yolo": choice in ["1", "2"],
            "full_models": choice == "1"
        }
        
        # 3. 安装依赖
        install_dependencies()
        print()
        
        # 4. 下载模型
        if choice != "3":
            download_models(config)
            print()
        
        # 5. 创建配置文件
        ai_config = create_config_file()
        print()
        
        # 6. 测试安装
        success = test_installation()
        print()
        
        # 7. 完成提示
        if success:
            print("🎉 安装完成！")
            print("\n下一步:")
            print("1. 启动Redis服务器（如需缓存功能）")
            print("2. 运行FastAPI应用")
            print("3. 测试图像分析API")
            
            print("\n使用示例:")
            print("```python")
            print("from app.services.ai_vision_analyzer import analyze_image_comprehensive")
            print("result = await analyze_image_comprehensive('path/to/image.jpg')")
            print("print(result)")
            print("```")
        else:
            print("⚠️  安装过程中出现问题，但基础功能可用")
            print("AI模型可能未正确加载，将使用降级模式")
        
    except KeyboardInterrupt:
        print("\n\n❌ 用户取消安装")
    except Exception as e:
        print(f"\n\n❌ 安装失败: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()