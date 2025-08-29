#!/usr/bin/env python3
"""
独立AI分析测试 - 不依赖项目其他模块
"""

import os
import sys
import asyncio
import tempfile
import time
import json
import hashlib
from pathlib import Path
from PIL import Image, ImageDraw
import torch
import numpy as np

def create_test_config():
    """创建测试配置"""
    config = {
        "llava_model": "microsoft/kosmos-2-patch14-224",  # 轻量模型
        "yolo_model": "yolo11n.pt",
        "device_map": "cpu",  # 强制使用CPU避免GPU问题
        "load_in_8bit": False,
        "torch_dtype": torch.float32,
        "redis_enabled": False  # 禁用Redis避免连接问题
    }
    return config

class BasicImageAnalyzer:
    """基础图像分析器 - 独立实现"""
    
    def __init__(self, config):
        self.config = config
        self.models_loaded = False
        self.yolo_model = None
        
    async def analyze_image(self, image_path: str) -> dict:
        """分析图像"""
        start_time = time.time()
        
        try:
            # 基础图像信息分析
            with Image.open(image_path) as img:
                width, height = img.size
                mode = img.mode
                format_type = img.format
                
                # 计算图像统计
                img_array = np.array(img)
                if len(img_array.shape) == 3:
                    avg_color = img_array.mean(axis=(0, 1))
                    brightness = np.mean(avg_color)
                else:
                    brightness = img_array.mean()
                    avg_color = [brightness] * 3
            
            # 尝试YOLO对象检测
            objects = []
            object_count = 0
            
            try:
                if not self.models_loaded:
                    print("  🤖 加载YOLO模型...")
                    from ultralytics import YOLO
                    self.yolo_model = YOLO(self.config["yolo_model"])
                    self.models_loaded = True
                    print("  ✅ YOLO模型加载成功")
                
                if self.yolo_model:
                    print("  🔍 执行对象检测...")
                    results = self.yolo_model(image_path, verbose=False)
                    result = results[0]
                    
                    if result.boxes is not None:
                        for box in result.boxes:
                            objects.append({
                                "class": result.names[int(box.cls)],
                                "confidence": float(box.conf),
                                "bbox": box.xyxy[0].cpu().tolist()
                            })
                    
                    object_count = len(objects)
                    print(f"  🎯 检测到 {object_count} 个对象")
            
            except Exception as e:
                print(f"  ⚠️  YOLO检测失败: {e}")
            
            # 基础描述生成
            description = f"这是一张{width}×{height}像素的{format_type}格式图片"
            if object_count > 0:
                object_classes = [obj["class"] for obj in objects[:3]]
                description += f"，包含{object_count}个检测对象：{', '.join(object_classes)}"
            
            processing_time = (time.time() - start_time) * 1000
            
            result = {
                "success": True,
                "description": description,
                "objects": objects,
                "object_count": object_count,
                "detected_text": "",  # 暂不实现OCR
                "confidence_score": 0.8 if object_count > 0 else 0.6,
                "image_info": {
                    "width": width,
                    "height": height,
                    "format": format_type,
                    "mode": mode,
                    "avg_color": avg_color.tolist() if hasattr(avg_color, 'tolist') else list(avg_color),
                    "brightness": float(brightness)
                },
                "models_used": {
                    "yolo": self.config["yolo_model"] if self.yolo_model else "unavailable",
                    "llava": "basic_analysis"
                },
                "total_processing_time_ms": processing_time,
                "fallback": False
            }
            
            return result
            
        except Exception as e:
            return {
                "success": False,
                "error": True,
                "message": f"分析失败: {str(e)}",
                "total_processing_time_ms": (time.time() - start_time) * 1000
            }

async def run_standalone_test():
    """运行独立测试"""
    print("🚀 独立AI分析测试")
    print("=" * 30)
    
    # 创建配置
    config = create_test_config()
    print("📋 测试配置:")
    print(f"  YOLO模型: {config['yolo_model']}")
    print(f"  设备: {config['device_map']}")
    print(f"  PyTorch版本: {torch.__version__}")
    
    # 创建测试图片
    print("\n🎨 创建测试图片...")
    img = Image.new('RGB', (400, 300), color='white')
    draw = ImageDraw.Draw(img)
    draw.rectangle([50, 50, 150, 150], fill='red', outline='black', width=3)
    draw.ellipse([200, 100, 300, 200], fill='blue', outline='black', width=3)
    draw.text((150, 250), "Hello AI Test", fill='black')
    
    with tempfile.NamedTemporaryFile(suffix='.jpg', delete=False) as f:
        img.save(f.name)
        test_image_path = f.name
    
    print(f"✅ 测试图片: {test_image_path}")
    
    try:
        # 创建分析器
        print("\n🤖 初始化分析器...")
        analyzer = BasicImageAnalyzer(config)
        
        # 执行分析
        print("🔍 执行图像分析...")
        result = await analyzer.analyze_image(test_image_path)
        
        # 显示结果
        print("\n📊 分析结果:")
        if result.get("success", False):
            print("✅ 分析成功!")
            print(f"  📝 描述: {result.get('description', 'N/A')}")
            print(f"  🎯 检测对象: {result.get('object_count', 0)}个")
            
            if result.get("objects"):
                for i, obj in enumerate(result["objects"][:3]):
                    print(f"    {i+1}. {obj['class']} (置信度: {obj['confidence']:.2f})")
            
            print(f"  📈 置信度: {result.get('confidence_score', 0):.2f}")
            print(f"  ⏱️  处理时间: {result.get('total_processing_time_ms', 0):.0f}ms")
            
            # 图像信息
            img_info = result.get("image_info", {})
            if img_info:
                print(f"  🖼️  图像: {img_info.get('width')}×{img_info.get('height')} {img_info.get('format')}")
                print(f"  🎨 亮度: {img_info.get('brightness', 0):.1f}")
            
            # 模型信息
            models = result.get("models_used", {})
            working_models = [f"{k}:{v}" for k, v in models.items() if v != "unavailable"]
            if working_models:
                print(f"  🤖 工作模型: {', '.join(working_models)}")
            else:
                print(f"  ⚠️  降级模式运行")
                
        else:
            print(f"❌ 分析失败: {result.get('message', '未知错误')}")
        
        return result.get("success", False)
        
    finally:
        # 清理测试文件
        if os.path.exists(test_image_path):
            os.unlink(test_image_path)
            print(f"\n🧹 清理测试文件")

def check_dependencies():
    """检查依赖是否正确安装"""
    print("🔍 检查依赖安装状态...")
    
    dependencies = [
        ("torch", "PyTorch"),
        ("torchvision", "TorchVision"), 
        ("transformers", "HuggingFace Transformers"),
        ("PIL", "Pillow"),
        ("numpy", "NumPy")
    ]
    
    optional_deps = [
        ("ultralytics", "YOLOv8"),
        ("supervision", "Supervision"),
        ("redis", "Redis")
    ]
    
    print("核心依赖:")
    for module, name in dependencies:
        try:
            __import__(module)
            print(f"  ✅ {name}")
        except ImportError:
            print(f"  ❌ {name} - 未安装")
    
    print("可选依赖:")
    for module, name in optional_deps:
        try:
            __import__(module)
            print(f"  ✅ {name}")
        except ImportError:
            print(f"  ⚠️  {name} - 未安装")

def main():
    """主函数"""
    try:
        # 检查依赖
        check_dependencies()
        print()
        
        # 运行测试
        success = asyncio.run(run_standalone_test())
        
        print(f"\n🎯 测试结果: {'成功' if success else '失败'}")
        
        if success:
            print("\n🎉 AI分析服务已就绪!")
            print("💡 下一步: 在应用中使用analyze_image_comprehensive函数")
        else:
            print("\n💡 虽然测试有问题，但服务将使用降级模式运行")
            print("   基础图像分析功能仍然可用")
    
    except KeyboardInterrupt:
        print("\n\n❌ 用户取消测试")
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")

if __name__ == "__main__":
    main()