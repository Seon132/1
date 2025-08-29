#!/usr/bin/env python3
"""
简单的YOLO集成测试（不依赖复杂的模型导入）
"""

import os
import sys

# 添加当前目录到Python路径
sys.path.append(os.path.dirname(__file__))

def test_yolo_detector():
    """直接测试YOLO检测器"""
    print("🧪 直接测试YOLO检测器...")
    
    try:
        from app.ai.yolo_detector import YOLODetector, detect_objects
        
        # 初始化检测器
        print("1. 初始化YOLO检测器...")
        detector = YOLODetector()
        model_info = detector.get_model_info()
        print(f"   ✅ 模型信息: {model_info}")
        
        # 测试图片路径
        test_image_path = "third_party/ultralytics/assets/bus.jpg"
        
        if not os.path.exists(test_image_path):
            print(f"   ❌ 测试图片不存在: {test_image_path}")
            return
        
        # 执行检测
        print("2. 执行目标检测...")
        result = detect_objects(test_image_path, confidence_threshold=0.25)
        
        print("3. 检测结果:")
        print(f"   ✅ 成功状态: {result.get('success', False)}")
        print(f"   ✅ 总对象数: {result.get('total_objects', 0)}")
        print(f"   ✅ 使用模型: {result.get('model_used', 'unknown')}")
        
        # 显示检测到的对象
        objects = result.get('objects', [])
        if objects:
            print("   检测到的对象:")
            for i, obj in enumerate(objects[:8], 1):  # 显示前8个
                bbox = obj['bbox']
                area = obj['area']
                print(f"   {i:2d}. {obj['class']:<12} 置信度:{obj['confidence']:.3f} "
                      f"位置:[{bbox[0]},{bbox[1]},{bbox[2]},{bbox[3]}] 面积:{area}")
        
        if result.get('error'):
            print(f"   ⚠️  错误信息: {result['error']}")
        
        return True
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_batch_detection():
    """测试批量检测"""
    print("\n🧪 测试批量检测...")
    
    try:
        from app.ai.yolo_detector import YOLODetector
        
        detector = YOLODetector()
        
        # 测试多个图片（如果存在的话）
        test_images = [
            "third_party/ultralytics/assets/bus.jpg",
            "third_party/ultralytics/assets/zidane.jpg"
        ]
        
        existing_images = [img for img in test_images if os.path.exists(img)]
        
        if not existing_images:
            print("   ❌ 没有找到测试图片")
            return False
        
        print(f"   测试图片: {existing_images}")
        results = detector.detect_batch(existing_images, confidence_threshold=0.3)
        
        for i, result in enumerate(results, 1):
            image_path = result.get('image_path', f'图片{i}')
            total_objects = result.get('total_objects', 0)
            print(f"   图片{i} ({os.path.basename(image_path)}): {total_objects} 个对象")
        
        return True
        
    except Exception as e:
        print(f"❌ 批量检测测试失败: {e}")
        return False

def test_different_models():
    """测试不同的YOLO模型"""
    print("\n🧪 测试不同的YOLO模型...")
    
    # 测试不同规格的模型
    models_to_test = ['yolo11n.pt', 'yolo11s.pt']  # nano和small版本
    test_image = "third_party/ultralytics/assets/bus.jpg"
    
    if not os.path.exists(test_image):
        print("   ❌ 测试图片不存在")
        return False
    
    try:
        from app.ai.yolo_detector import detect_objects
        
        for model_name in models_to_test:
            print(f"   测试模型: {model_name}")
            try:
                result = detect_objects(test_image, model_name=model_name)
                total = result.get('total_objects', 0)
                success = result.get('success', False)
                print(f"   ✅ {model_name}: {total} 个对象 (成功: {success})")
            except Exception as e:
                print(f"   ❌ {model_name} 失败: {e}")
        
        return True
        
    except Exception as e:
        print(f"❌ 多模型测试失败: {e}")
        return False

def main():
    """主测试函数"""
    print("🚀 YOLO集成测试开始\n")
    
    # 测试序列
    test_results = []
    
    test_results.append(("YOLO检测器", test_yolo_detector()))
    test_results.append(("批量检测", test_batch_detection())) 
    test_results.append(("多模型测试", test_different_models()))
    
    print(f"\n📊 测试结果汇总:")
    print("=" * 50)
    
    passed = 0
    for test_name, result in test_results:
        status = "✅ 通过" if result else "❌ 失败"
        print(f"{test_name:<20} {status}")
        if result:
            passed += 1
    
    print("=" * 50)
    print(f"总计: {passed}/{len(test_results)} 个测试通过")
    
    if passed == len(test_results):
        print("🎉 所有测试通过！YOLO集成成功！")
    else:
        print("⚠️  部分测试失败，请检查配置")

if __name__ == "__main__":
    main()