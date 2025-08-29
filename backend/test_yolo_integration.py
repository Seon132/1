#!/usr/bin/env python3
"""
测试YOLO集成功能
"""

import os
import asyncio
import sys

# 添加当前目录到Python路径
sys.path.append(os.path.dirname(__file__))

from app.workers.image_worker import _perform_ai_analysis

async def test_yolo_integration():
    """测试YOLO集成功能"""
    print("🧪 测试YOLO目标检测集成...")
    
    # 使用ultralytics自带的测试图片
    test_image_path = "third_party/ultralytics/assets/bus.jpg"
    
    if not os.path.exists(test_image_path):
        print(f"❌ 测试图片不存在: {test_image_path}")
        return
    
    try:
        # 测试目标检测
        result = await _perform_ai_analysis(
            image_path=test_image_path,
            analysis_type="object_detection",
            params={
                "confidence_threshold": 0.25,
                "model_name": "yolo11n.pt"
            }
        )
        
        print("✅ 目标检测结果:")
        print(f"   总对象数: {result.get('total_objects', 0)}")
        print(f"   成功状态: {result.get('success', False)}")
        print(f"   使用模型: {result.get('model_used', 'unknown')}")
        
        # 显示检测到的对象
        objects = result.get('objects', [])
        for i, obj in enumerate(objects[:5], 1):  # 显示前5个
            print(f"   对象{i}: {obj['class']} (置信度: {obj['confidence']:.3f})")
        
        if result.get('error'):
            print(f"   错误信息: {result['error']}")
            
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()

async def test_scene_classification():
    """测试场景分类（仍为模拟）"""
    print("\n🧪 测试场景分类（模拟实现）...")
    
    test_image_path = "third_party/ultralytics/assets/bus.jpg"
    
    if not os.path.exists(test_image_path):
        print(f"❌ 测试图片不存在: {test_image_path}")
        return
    
    try:
        result = await _perform_ai_analysis(
            image_path=test_image_path,
            analysis_type="scene_classification",
            params={}
        )
        
        print("✅ 场景分类结果:")
        print(f"   场景类型: {result.get('scene', 'unknown')}")
        print(f"   置信度: {result.get('confidence', 0)}")
        
        categories = result.get('categories', {})
        for category, confidence in categories.items():
            print(f"   - {category}: {confidence}")
            
    except Exception as e:
        print(f"❌ 测试失败: {e}")

async def main():
    """主测试函数"""
    print("🚀 开始YOLO集成测试\n")
    
    await test_yolo_integration()
    await test_scene_classification()
    
    print("\n✅ 测试完成!")

if __name__ == "__main__":
    asyncio.run(main())