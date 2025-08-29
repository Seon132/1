#!/usr/bin/env python3
"""
AI图像分析服务测试脚本
用于验证AI分析功能是否正常工作
"""

import asyncio
import tempfile
import os
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import time

# 导入AI分析服务
from app.services.ai_vision_analyzer import (
    get_vision_analyzer, 
    analyze_image_comprehensive,
    OptimalConfig
)

def create_test_images():
    """创建测试用的图片"""
    test_images = {}
    
    # 1. 几何图形测试
    print("创建几何图形测试图片...")
    img1 = Image.new('RGB', (400, 300), color='white')
    draw = ImageDraw.Draw(img1)
    draw.rectangle([50, 50, 150, 150], fill='red', outline='black', width=3)
    draw.ellipse([200, 100, 300, 200], fill='blue', outline='black', width=3)
    draw.polygon([(320, 50), (370, 50), (345, 100)], fill='green', outline='black', width=3)
    
    geometry_path = tempfile.mktemp(suffix='_geometry.jpg')
    img1.save(geometry_path)
    test_images["几何图形"] = geometry_path
    
    # 2. 文字内容测试
    print("创建文字内容测试图片...")
    img2 = Image.new('RGB', (500, 200), color='white')
    draw = ImageDraw.Draw(img2)
    
    # 尝试使用系统字体
    try:
        font = ImageFont.truetype("arial.ttf", 24)
    except:
        font = ImageFont.load_default()
    
    draw.text((20, 50), "Hello World", fill='black', font=font)
    draw.text((20, 100), "你好世界", fill='blue', font=font)
    draw.text((20, 150), "123 ABC", fill='red', font=font)
    
    text_path = tempfile.mktemp(suffix='_text.jpg')
    img2.save(text_path)
    test_images["文字识别"] = text_path
    
    # 3. 复杂场景测试
    print("创建复杂场景测试图片...")
    img3 = Image.new('RGB', (600, 400), color='lightblue')
    draw = ImageDraw.Draw(img3)
    
    # 画一个简单的房子
    # 房子主体
    draw.rectangle([200, 200, 400, 350], fill='brown', outline='black', width=2)
    # 屋顶
    draw.polygon([(180, 200), (300, 100), (420, 200)], fill='red', outline='black', width=2)
    # 门
    draw.rectangle([270, 280, 330, 350], fill='darkbrown', outline='black', width=2)
    # 窗户
    draw.rectangle([220, 230, 260, 270], fill='lightblue', outline='black', width=2)
    draw.rectangle([340, 230, 380, 270], fill='lightblue', outline='black', width=2)
    
    # 太阳
    draw.ellipse([50, 50, 120, 120], fill='yellow', outline='orange', width=3)
    
    # 文字标签
    draw.text((250, 370), "My House", fill='black', font=font)
    
    complex_path = tempfile.mktemp(suffix='_complex.jpg')
    img3.save(complex_path)
    test_images["复杂场景"] = complex_path
    
    return test_images

async def test_analysis_types(image_path: str, image_name: str):
    """测试不同类型的分析"""
    print(f"\n🔍 测试图片: {image_name}")
    print("-" * 40)
    
    results = {}
    
    # 测试不同的分析类型
    analysis_types = [
        ("comprehensive", "综合分析"),
        ("detection", "对象检测"),
        ("description", "图像描述"),
        ("ocr", "文字识别")
    ]
    
    for analysis_type, type_name in analysis_types:
        print(f"  📊 {type_name}...")
        start_time = time.time()
        
        try:
            result = await analyze_image_comprehensive(
                image_path=image_path,
                analysis_type=analysis_type
            )
            
            process_time = (time.time() - start_time) * 1000
            results[analysis_type] = result
            
            # 显示结果摘要
            if result.get("error", False):
                print(f"    ❌ 失败: {result.get('message', '未知错误')}")
            else:
                print(f"    ✅ 成功 ({process_time:.0f}ms)")
                
                # 显示关键信息
                if "description" in result and result["description"]:
                    desc = result["description"][:100] + "..." if len(result["description"]) > 100 else result["description"]
                    print(f"    📝 描述: {desc}")
                
                if "objects" in result and result["objects"]:
                    obj_count = len(result["objects"])
                    obj_classes = [obj.get("class", "未知") for obj in result["objects"][:3]]
                    print(f"    🎯 对象: {obj_count}个 ({', '.join(obj_classes)})")
                
                if "detected_text" in result and result["detected_text"]:
                    text = result["detected_text"][:50] + "..." if len(result["detected_text"]) > 50 else result["detected_text"]
                    print(f"    📄 文字: {text}")
                
                confidence = result.get("confidence_score", result.get("confidence", 0))
                print(f"    📈 置信度: {confidence:.2f}")
                
                models_used = result.get("models_used", {})
                if models_used:
                    model_info = ", ".join([f"{k}:{v}" for k, v in models_used.items() if v != "unavailable"])
                    if model_info:
                        print(f"    🤖 模型: {model_info}")
                
        except Exception as e:
            print(f"    ❌ 异常: {str(e)}")
            results[analysis_type] = {"error": True, "message": str(e)}
    
    return results

async def run_comprehensive_test():
    """运行完整的测试"""
    print("🚀 AI图像分析服务完整测试")
    print("=" * 50)
    
    # 1. 检查配置
    print("📋 检查系统配置...")
    config = OptimalConfig.get_optimal_config()
    print(f"  LLaVA模型: {config.get('llava_model', 'none')}")
    print(f"  YOLO模型: {config.get('yolo_model', 'none')}")
    print(f"  设备: {config.get('device_map', 'cpu')}")
    print(f"  Redis缓存: {'启用' if config.get('redis_enabled', False) else '禁用'}")
    
    # 2. 创建测试图片
    print("\n🎨 创建测试图片...")
    test_images = create_test_images()
    print(f"✅ 创建了 {len(test_images)} 张测试图片")
    
    # 3. 运行分析测试
    all_results = {}
    
    for image_name, image_path in test_images.items():
        try:
            results = await test_analysis_types(image_path, image_name)
            all_results[image_name] = results
        except Exception as e:
            print(f"❌ 测试 {image_name} 时发生异常: {e}")
            all_results[image_name] = {"error": True, "message": str(e)}
    
    # 4. 生成测试报告
    print("\n📊 生成测试报告...")
    
    report = {
        "test_time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "system_config": config,
        "test_results": all_results,
        "summary": {}
    }
    
    # 统计成功率
    total_tests = 0
    successful_tests = 0
    
    for image_name, image_results in all_results.items():
        if not isinstance(image_results, dict) or image_results.get("error", False):
            continue
            
        for analysis_type, result in image_results.items():
            total_tests += 1
            if not result.get("error", False):
                successful_tests += 1
    
    success_rate = (successful_tests / total_tests * 100) if total_tests > 0 else 0
    report["summary"] = {
        "total_tests": total_tests,
        "successful_tests": successful_tests,
        "success_rate": success_rate
    }
    
    # 保存报告
    report_path = Path("ai_test_report.json")
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2, default=str)
    
    print(f"✅ 测试报告已保存: {report_path}")
    
    # 5. 清理测试图片
    print("\n🧹 清理测试文件...")
    for image_path in test_images.values():
        try:
            if os.path.exists(image_path):
                os.unlink(image_path)
        except:
            pass
    
    # 6. 显示总结
    print("\n📋 测试总结:")
    print(f"  总测试数: {total_tests}")
    print(f"  成功数: {successful_tests}")
    print(f"  成功率: {success_rate:.1f}%")
    
    if success_rate > 80:
        print("🎉 AI服务运行良好！")
    elif success_rate > 50:
        print("⚠️  AI服务部分功能正常，建议检查模型配置")
    else:
        print("❌ AI服务存在问题，建议重新安装或配置")
    
    return report

async def simple_test():
    """简单快速测试"""
    print("⚡ 快速测试AI分析服务...")
    
    # 创建简单测试图片
    img = Image.new('RGB', (200, 200), color='red')
    with tempfile.NamedTemporaryFile(suffix='.jpg', delete=False) as f:
        img.save(f.name)
        test_path = f.name
    
    try:
        result = await analyze_image_comprehensive(test_path, "comprehensive")
        
        if result.get("error", False):
            print(f"❌ 测试失败: {result.get('message', '未知错误')}")
        else:
            print("✅ 测试成功！")
            print(f"  处理时间: {result.get('total_processing_time_ms', 0):.0f}ms")
            print(f"  模型信息: {result.get('models_used', {})}")
            if result.get("fallback", False):
                print("  ⚠️  使用降级模式")
            
    finally:
        if os.path.exists(test_path):
            os.unlink(test_path)

def main():
    """主函数"""
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "--simple":
        # 简单测试
        asyncio.run(simple_test())
    else:
        # 完整测试
        asyncio.run(run_comprehensive_test())

if __name__ == "__main__":
    main()