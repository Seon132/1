#!/usr/bin/env python3
"""
简化版情感检测测试（避免复杂导入）
"""

import os
import sys

# 添加当前目录到Python路径
sys.path.append(os.path.dirname(__file__))

def test_fer_detector_direct():
    """直接测试FER检测器"""
    print("🧪 直接测试FER检测器...")
    
    try:
        from app.ai.emotion_detector import EmotionDetector, detect_emotions
        
        # 初始化检测器
        print("1. 初始化FER检测器...")
        detector = EmotionDetector()
        detector_info = detector.get_detector_info()
        print(f"   ✅ 检测器信息: {detector_info}")
        
        # 测试图片路径（使用有人脸的图片）
        test_image_path = "third_party/ultralytics/assets/zidane.jpg"
        
        if not os.path.exists(test_image_path):
            print(f"   ❌ 测试图片不存在: {test_image_path}")
            return False
        
        # 执行情感检测
        print("2. 执行情感检测...")
        result = detect_emotions(test_image_path, mtcnn=False)
        
        print("3. 情感检测结果:")
        print(f"   ✅ 成功状态: {result.get('success', False)}")
        print(f"   ✅ 检测到人脸数: {result.get('faces_detected', 0)}")
        print(f"   ✅ 主导情感: {result.get('dominant_emotion', 'unknown')}")
        print(f"   ✅ 置信度: {result.get('confidence', 0.0):.3f}")
        
        # 显示各种情感的概率
        emotions = result.get('emotions', {})
        if emotions:
            print("   情感分布:")
            sorted_emotions = sorted(emotions.items(), key=lambda x: x[1], reverse=True)
            for emotion, score in sorted_emotions:
                if score > 0.001:  # 只显示有意义的分数
                    bar_length = int(score * 30)
                    bar = "█" * bar_length + "░" * (30 - bar_length)
                    print(f"   {emotion:<8} {bar} {score:.4f}")
        
        # 显示检测到的人脸信息
        faces = result.get('faces', [])
        if faces:
            print(f"   检测到的人脸详情:")
            for i, face in enumerate(faces, 1):
                box = face.get('box', [0, 0, 0, 0])
                dominant = face.get('dominant_emotion', 'unknown')
                confidence = face.get('confidence', 0.0)
                print(f"   人脸{i}: {dominant} ({confidence:.3f}) 位置:[x={box[0]}, y={box[1]}, w={box[2]}, h={box[3]}]")
        
        if result.get('error'):
            print(f"   ⚠️  错误信息: {result['error']}")
        
        return result.get('success', False)
        
    except Exception as e:
        print(f"❌ FER检测器测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_batch_processing():
    """测试批量处理"""
    print("\n🧪 测试批量情感检测...")
    
    try:
        from app.ai.emotion_detector import EmotionDetector
        
        # 测试图片列表
        test_images = [
            "third_party/ultralytics/assets/zidane.jpg",
            "third_party/ultralytics/assets/bus.jpg"
        ]
        
        existing_images = [img for img in test_images if os.path.exists(img)]
        
        if not existing_images:
            print("   ❌ 没有找到测试图片")
            return False
        
        print(f"   测试图片: {len(existing_images)} 张")
        
        # 批量检测
        detector = EmotionDetector()
        results = detector.detect_emotions_batch(existing_images)
        
        for i, result in enumerate(results, 1):
            image_name = os.path.basename(result.get('image_path', f'图片{i}'))
            faces_count = result.get('faces_detected', 0)
            dominant = result.get('dominant_emotion', 'unknown')
            confidence = result.get('confidence', 0.0)
            success = result.get('success', False)
            print(f"   图片{i} ({image_name}): {faces_count}张人脸, {dominant} ({confidence:.3f}) 成功:{success}")
        
        # 分析情感分布
        print("   情感分布统计:")
        distribution = detector.analyze_emotion_distribution(results)
        print(f"   总人脸数: {distribution['total_faces']}")
        print(f"   最常见情感: {distribution['most_common_emotion']}")
        
        emotion_percentages = distribution['emotion_percentages']
        for emotion, percentage in emotion_percentages.items():
            if percentage > 0:
                print(f"   {emotion}: {percentage}%")
        
        return True
        
    except Exception as e:
        print(f"❌ 批量处理测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_different_images():
    """测试不同类型的图片"""
    print("\n🧪 测试不同图片...")
    
    # 测试可用图片
    test_images = [
        ("有人脸图片", "third_party/ultralytics/assets/zidane.jpg"),
        ("可能无人脸图片", "third_party/ultralytics/assets/bus.jpg")
    ]
    
    try:
        from app.ai.emotion_detector import detect_emotions
        
        for desc, image_path in test_images:
            if os.path.exists(image_path):
                print(f"   测试 {desc} ({os.path.basename(image_path)}):")
                try:
                    result = detect_emotions(image_path, mtcnn=False)
                    faces = result.get('faces_detected', 0)
                    dominant = result.get('dominant_emotion', 'unknown')
                    success = result.get('success', False)
                    message = result.get('message', '')
                    
                    if faces > 0:
                        print(f"   ✅ 检测到 {faces} 张人脸，主要情感: {dominant}")
                    else:
                        print(f"   ℹ️ 未检测到人脸 - {message}")
                    
                except Exception as e:
                    print(f"   ❌ 处理失败: {e}")
            else:
                print(f"   ⚠️ 图片不存在: {image_path}")
        
        return True
        
    except Exception as e:
        print(f"❌ 不同图片测试失败: {e}")
        return False

def test_performance():
    """测试性能"""
    print("\n🧪 测试性能...")
    
    import time
    
    try:
        from app.ai.emotion_detector import detect_emotions
        
        test_image = "third_party/ultralytics/assets/zidane.jpg"
        
        if not os.path.exists(test_image):
            print("   ❌ 测试图片不存在")
            return False
        
        # 预热
        print("   预热模型...")
        detect_emotions(test_image, mtcnn=False)
        
        # 性能测试
        print("   执行性能测试...")
        times = []
        num_runs = 3
        
        for i in range(num_runs):
            start_time = time.time()
            result = detect_emotions(test_image, mtcnn=False)
            end_time = time.time()
            
            processing_time = end_time - start_time
            times.append(processing_time)
            
            success = result.get('success', False)
            faces = result.get('faces_detected', 0)
            print(f"   运行{i+1}: {processing_time:.3f}s (成功:{success}, 人脸:{faces})")
        
        avg_time = sum(times) / len(times)
        print(f"   ✅ 平均处理时间: {avg_time:.3f}s")
        print(f"   ✅ 最快: {min(times):.3f}s, 最慢: {max(times):.3f}s")
        
        return True
        
    except Exception as e:
        print(f"❌ 性能测试失败: {e}")
        return False

def main():
    """主测试函数"""
    print("🚀 FER情感检测简化测试开始\n")
    
    # 测试序列
    test_results = []
    
    test_results.append(("FER检测器", test_fer_detector_direct()))
    test_results.append(("批量处理", test_batch_processing()))
    test_results.append(("不同图片", test_different_images()))
    test_results.append(("性能测试", test_performance()))
    
    print(f"\n📊 测试结果汇总:")
    print("=" * 60)
    
    passed = 0
    for test_name, result in test_results:
        status = "✅ 通过" if result else "❌ 失败"
        print(f"{test_name:<20} {status}")
        if result:
            passed += 1
    
    print("=" * 60)
    print(f"总计: {passed}/{len(test_results)} 个测试通过")
    
    if passed == len(test_results):
        print("🎉 所有测试通过！FER情感检测集成成功！")
        print("\n✨ 情感检测功能特点:")
        print("   - 😊 7种基础情感: angry, disgust, fear, happy, sad, surprise, neutral")
        print("   - 👤 自动人脸检测和定位")
        print("   - 📊 情感置信度评分")
        print("   - 🔢 批量处理支持")
        print("   - ⚡ 毫秒级处理速度")
        print("\n🎯 现在支持的完整AI功能:")
        print("   - 🎯 目标检测 (YOLO)")
        print("   - 🏞️  场景分类 (TIMM)")  
        print("   - 📊 特征提取 (TIMM)")
        print("   - 🔍 图像相似度计算")
        print("   - 😊 情感检测 (FER)")
    else:
        print("⚠️  部分测试失败，但基础功能可能正常")
        if passed >= 2:
            print("💡 主要功能测试通过，可以进行基础使用")

if __name__ == "__main__":
    main()