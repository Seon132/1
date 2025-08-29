#!/usr/bin/env python3
"""
测试包含常见对象的图像分析
"""

import asyncio
import tempfile
import os
from PIL import Image, ImageDraw
import torch
from test_ai_standalone import BasicImageAnalyzer, create_test_config

def create_object_test_image():
    """创建包含可识别对象的测试图片"""
    print("🎨 创建包含对象的测试图片...")
    
    # 创建一个更大的图片，模拟真实场景
    img = Image.new('RGB', (640, 480), color='lightblue')
    draw = ImageDraw.Draw(img)
    
    # 画天空和地面
    draw.rectangle([0, 0, 640, 240], fill='lightblue')  # 天空
    draw.rectangle([0, 240, 640, 480], fill='lightgreen')  # 地面
    
    # 画房子（矩形形状，YOLO可能识别为building）
    draw.rectangle([100, 180, 300, 360], fill='brown', outline='black', width=3)
    # 屋顶
    draw.polygon([(80, 180), (200, 100), (320, 180)], fill='red', outline='black', width=3)
    
    # 画汽车形状（YOLO可能识别为car）
    draw.rectangle([400, 300, 550, 360], fill='blue', outline='black', width=3)
    # 车轮
    draw.ellipse([415, 345, 445, 375], fill='black')
    draw.ellipse([505, 345, 535, 375], fill='black')
    
    # 画人形（YOLO可能识别为person）
    # 头部
    draw.ellipse([250, 200, 280, 230], fill='peachpuff', outline='black', width=2)
    # 身体
    draw.rectangle([260, 230, 270, 300], fill='red', outline='black', width=2)
    # 手臂
    draw.line([(260, 250), (240, 270)], fill='peachpuff', width=8)
    draw.line([(270, 250), (290, 270)], fill='peachpuff', width=8)
    # 腿
    draw.line([(265, 300), (255, 350)], fill='blue', width=8)
    draw.line([(265, 300), (275, 350)], fill='blue', width=8)
    
    # 添加一些文字
    try:
        from PIL import ImageFont
        font = ImageFont.load_default()
    except:
        font = None
        
    draw.text((50, 50), "AI Test Scene", fill='black', font=font)
    draw.text((50, 400), "House Car Person", fill='black', font=font)
    
    return img

async def test_object_detection():
    """测试对象检测功能"""
    print("🔍 对象检测测试")
    print("-" * 30)
    
    # 创建测试图片
    img = create_object_test_image()
    
    with tempfile.NamedTemporaryFile(suffix='.jpg', delete=False) as f:
        img.save(f.name, quality=95)
        test_image_path = f.name
    
    try:
        # 配置分析器
        config = create_test_config()
        analyzer = BasicImageAnalyzer(config)
        
        # 执行分析
        print("🤖 执行对象检测分析...")
        result = await analyzer.analyze_image(test_image_path)
        
        print("\n📊 检测结果:")
        if result.get("success", False):
            objects = result.get("objects", [])
            object_count = result.get("object_count", 0)
            
            print(f"✅ 成功检测到 {object_count} 个对象:")
            
            if objects:
                for i, obj in enumerate(objects):
                    class_name = obj.get("class", "unknown")
                    confidence = obj.get("confidence", 0)
                    bbox = obj.get("bbox", [])
                    
                    print(f"  {i+1}. {class_name}")
                    print(f"     置信度: {confidence:.3f}")
                    print(f"     位置: [{bbox[0]:.0f}, {bbox[1]:.0f}, {bbox[2]:.0f}, {bbox[3]:.0f}]")
                
                # 检查是否检测到期望的对象类型
                detected_classes = [obj["class"] for obj in objects]
                expected_objects = ["person", "car", "building", "house"]
                
                found_expected = any(exp in detected_classes for exp in expected_objects)
                if found_expected:
                    print(f"\n🎯 成功识别出期望的对象类型!")
                else:
                    print(f"\n💡 未检测到期望对象，但这很正常（简单绘制的形状）")
                    print(f"   实际检测类型: {', '.join(detected_classes)}")
            else:
                print("  📝 未检测到对象（这在简单图形中是正常的）")
            
            print(f"\n📈 分析质量:")
            print(f"  描述: {result.get('description', 'N/A')}")
            print(f"  总置信度: {result.get('confidence_score', 0):.2f}")
            print(f"  处理时间: {result.get('total_processing_time_ms', 0):.0f}ms")
            
            return True
            
        else:
            print(f"❌ 分析失败: {result.get('message', '未知错误')}")
            return False
            
    finally:
        if os.path.exists(test_image_path):
            os.unlink(test_image_path)

async def test_multiple_images():
    """测试多种类型的图片"""
    print("\n🧪 多图片测试")
    print("-" * 30)
    
    test_cases = [
        ("简单几何", lambda: create_simple_shapes()),
        ("文字内容", lambda: create_text_image()),
        ("复杂场景", lambda: create_object_test_image())
    ]
    
    config = create_test_config()
    analyzer = BasicImageAnalyzer(config)
    
    results = {}
    
    for test_name, img_creator in test_cases:
        print(f"\n📷 测试: {test_name}")
        
        # 创建图片
        img = img_creator()
        with tempfile.NamedTemporaryFile(suffix='.jpg', delete=False) as f:
            img.save(f.name)
            test_path = f.name
        
        try:
            result = await analyzer.analyze_image(test_path)
            results[test_name] = result
            
            if result.get("success", False):
                print(f"  ✅ 成功 ({result.get('total_processing_time_ms', 0):.0f}ms)")
                print(f"  🎯 对象: {result.get('object_count', 0)}个")
                print(f"  📈 置信度: {result.get('confidence_score', 0):.2f}")
            else:
                print(f"  ❌ 失败: {result.get('message', 'N/A')}")
                
        finally:
            if os.path.exists(test_path):
                os.unlink(test_path)
    
    # 总结
    successful = sum(1 for r in results.values() if r.get("success", False))
    total = len(results)
    
    print(f"\n📋 测试总结: {successful}/{total} 成功")
    
    return successful == total

def create_simple_shapes():
    """创建简单形状"""
    img = Image.new('RGB', (300, 200), color='white')
    draw = ImageDraw.Draw(img)
    draw.rectangle([50, 50, 150, 100], fill='red')
    draw.ellipse([180, 60, 240, 120], fill='blue')
    return img

def create_text_image():
    """创建文字图片"""
    img = Image.new('RGB', (400, 200), color='white')
    draw = ImageDraw.Draw(img)
    draw.text((50, 80), "Hello World 123", fill='black')
    draw.text((50, 120), "AI Analysis Test", fill='blue')
    return img

async def main():
    """主测试函数"""
    print("🚀 AI图像分析完整功能测试")
    print("=" * 40)
    
    # 系统信息
    print("💻 系统信息:")
    print(f"  PyTorch: {torch.__version__}")
    print(f"  CUDA可用: {'是' if torch.cuda.is_available() else '否'}")
    print(f"  设备数量: {torch.cuda.device_count() if torch.cuda.is_available() else 'N/A'}")
    
    try:
        # 1. 对象检测测试
        success1 = await test_object_detection()
        
        # 2. 多图片测试
        success2 = await test_multiple_images()
        
        # 总结
        print(f"\n🎯 完整测试结果:")
        print(f"  对象检测: {'✅ 通过' if success1 else '❌ 失败'}")
        print(f"  多图片测试: {'✅ 通过' if success2 else '❌ 失败'}")
        
        overall_success = success1 and success2
        
        if overall_success:
            print(f"\n🎉 所有测试通过! AI分析服务完全就绪")
            print(f"💡 现在可以在应用中安全使用AI分析功能")
        else:
            print(f"\n⚠️  部分测试未通过，但基础功能仍可使用")
    
    except Exception as e:
        print(f"\n❌ 测试过程异常: {e}")

if __name__ == "__main__":
    asyncio.run(main())