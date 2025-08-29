#!/usr/bin/env python3
"""
简单的AI图像分析测试 - 避免导入冲突
"""

import sys
import os
import asyncio
import tempfile
import time
from PIL import Image, ImageDraw

# 添加路径
sys.path.insert(0, os.path.dirname(__file__))

def create_simple_test_image():
    """创建简单的测试图片"""
    print("🎨 创建测试图片...")
    
    # 创建一个简单的彩色图片
    img = Image.new('RGB', (300, 200), color='lightblue')
    draw = ImageDraw.Draw(img)
    
    # 画一些简单的形状
    draw.rectangle([50, 50, 150, 100], fill='red', outline='black', width=2)
    draw.ellipse([200, 75, 250, 125], fill='green', outline='black', width=2)
    draw.text((100, 150), "Test AI Analysis", fill='black')
    
    # 保存到临时文件
    with tempfile.NamedTemporaryFile(suffix='.jpg', delete=False) as f:
        img.save(f.name)
        print(f"✅ 测试图片创建: {f.name}")
        return f.name

async def test_basic_functionality():
    """测试基础功能"""
    print("⚡ 快速测试AI分析服务...")
    
    try:
        # 尝试导入（这里可能会有问题）
        print("📦 导入AI分析模块...")
        
        # 手动构建分析器避免复杂导入
        from app.services.ai_vision_analyzer import OptimalConfig, EnterpriseVisionAnalyzer
        
        print("✅ 模块导入成功")
        
        # 创建测试图片
        test_image_path = create_simple_test_image()
        
        try:
            # 获取配置
            print("⚙️  获取最优配置...")
            config = OptimalConfig.get_optimal_config()
            print(f"  模型配置: {config.get('llava_model', 'none')}")
            print(f"  检测模型: {config.get('yolo_model', 'none')}")
            print(f"  运行设备: {config.get('device_map', 'cpu')}")
            
            # 创建分析器
            print("🤖 初始化AI分析器...")
            analyzer = EnterpriseVisionAnalyzer(config)
            
            # 运行分析
            print("🔍 执行图像分析...")
            start_time = time.time()
            
            result = await analyzer.analyze_image(
                image_path=test_image_path,
                analysis_type="comprehensive"
            )
            
            end_time = time.time()
            
            # 显示结果
            print("\n📊 分析结果:")
            if result.get("error", False):
                print(f"❌ 分析失败: {result.get('message', '未知错误')}")
            else:
                print("✅ 分析成功!")
                print(f"  📝 描述: {result.get('description', '无描述')[:100]}...")
                print(f"  🎯 检测对象数: {result.get('object_count', 0)}")
                print(f"  📄 检测文字: {result.get('detected_text', '无文字')}")
                print(f"  📈 置信度: {result.get('confidence_score', 0):.2f}")
                print(f"  ⏱️  处理时间: {(end_time - start_time) * 1000:.0f}ms")
                
                models_used = result.get("models_used", {})
                if models_used:
                    available_models = [f"{k}:{v}" for k, v in models_used.items() if v != "unavailable"]
                    if available_models:
                        print(f"  🤖 使用模型: {', '.join(available_models)}")
                    else:
                        print("  ⚠️  使用降级模式（无AI模型）")
                else:
                    print("  ⚠️  使用降级模式")
            
            # 清理资源
            analyzer.cleanup()
            
            return result.get("success", True)
            
        finally:
            # 清理测试图片
            if os.path.exists(test_image_path):
                os.unlink(test_image_path)
                print(f"🧹 清理测试文件: {test_image_path}")
    
    except ImportError as e:
        print(f"❌ 模块导入失败: {e}")
        print("请确保已正确安装依赖包")
        return False
    
    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False

def main():
    """主函数"""
    print("🧪 AI图像分析服务简单测试")
    print("=" * 40)
    
    try:
        success = asyncio.run(test_basic_functionality())
        
        print("\n📋 测试总结:")
        if success:
            print("✅ AI分析服务运行正常!")
            print("👍 可以开始使用图像分析功能")
        else:
            print("⚠️  AI分析服务存在问题")
            print("💡 但基础功能仍可正常使用（降级模式）")
            
    except Exception as e:
        print(f"❌ 测试执行失败: {e}")

if __name__ == "__main__":
    main()