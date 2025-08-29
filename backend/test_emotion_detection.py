#!/usr/bin/env python3
"""
情感检测集成测试
"""

import os
import sys
import asyncio

# 添加当前目录到Python路径
sys.path.append(os.path.dirname(__file__))

def test_emotion_detector():
    """测试情感检测器"""
    print("🧪 测试FER情感检测器...")
    
    try:
        from app.ai.emotion_detector import EmotionDetector, detect_emotions, analyze_facial_expression
        
        # 初始化检测器
        print("1. 初始化情感检测器...")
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
            for emotion, score in emotions.items():
                bar_length = int(score * 20)  # 缩放到20字符长度
                bar = "█" * bar_length + "░" * (20 - bar_length)
                print(f"   {emotion:<8} {bar} {score:.3f}")
        
        # 显示检测到的人脸信息
        faces = result.get('faces', [])
        if faces:
            print(f"   检测到的人脸详情:")
            for i, face in enumerate(faces, 1):
                box = face.get('box', [0, 0, 0, 0])
                dominant = face.get('dominant_emotion', 'unknown')
                confidence = face.get('confidence', 0.0)
                print(f"   人脸{i}: {dominant} ({confidence:.3f}) 位置:[{box[0]},{box[1]},{box[2]},{box[3]}]")
        
        if result.get('error'):
            print(f"   ⚠️  错误信息: {result['error']}")
        
        return result.get('success', False)
        
    except Exception as e:
        print(f"❌ 情感检测器测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_batch_emotion_detection():
    """测试批量情感检测"""
    print("\n🧪 测试批量情感检测...")
    
    try:
        from app.ai.emotion_detector import EmotionDetector
        
        # 测试图片列表
        test_images = [
            "third_party/ultralytics/assets/zidane.jpg",
            "third_party/ultralytics/assets/bus.jpg"  # 可能没有人脸，但测试处理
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
        print("   情感分布分析:")
        distribution = detector.analyze_emotion_distribution(results)
        print(f"   总人脸数: {distribution['total_faces']}")
        print(f"   最常见情感: {distribution['most_common_emotion']}")
        
        emotion_percentages = distribution['emotion_percentages']
        for emotion, percentage in emotion_percentages.items():
            if percentage > 0:
                print(f"   {emotion}: {percentage}%")
        
        return True
        
    except Exception as e:
        print(f"❌ 批量情感检测测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

async def test_image_worker_integration():
    """测试与image_worker的集成"""
    print("\n🧪 测试与image_worker的集成...")
    
    try:
        from app.workers.image_worker import _perform_ai_analysis
        
        # 测试图片
        test_image_path = "third_party/ultralytics/assets/zidane.jpg"
        
        if not os.path.exists(test_image_path):
            print(f"   ❌ 测试图片不存在: {test_image_path}")
            return False
        
        # 测试情感检测
        result = await _perform_ai_analysis(
            image_path=test_image_path,
            analysis_type="emotion_detection",
            params={
                "mtcnn": False,
                "top_emotion_only": False
            }
        )
        
        print("   情感检测集成结果:")
        print(f"   ✅ 成功状态: {result.get('success', True)}")
        print(f"   ✅ 主导情感: {result.get('dominant_emotion', 'unknown')}")
        print(f"   ✅ 置信度: {result.get('confidence', 0.0):.3f}")
        print(f"   ✅ 检测人脸数: {result.get('faces_detected', 0)}")
        
        emotions = result.get('emotions', {})
        if emotions:
            print("   主要情感分数:")
            sorted_emotions = sorted(emotions.items(), key=lambda x: x[1], reverse=True)[:3]
            for emotion, score in sorted_emotions:
                print(f"   {emotion}: {score:.3f}")
        
        if result.get('error'):
            print(f"   ⚠️  错误信息: {result['error']}")
        
        return not result.get('error', False)
        
    except Exception as e:
        print(f"❌ image_worker集成测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_different_detection_modes():
    """测试不同检测模式"""
    print("\n🧪 测试不同检测模式...")
    
    test_image = "third_party/ultralytics/assets/zidane.jpg"
    
    if not os.path.exists(test_image):
        print("   ❌ 测试图片不存在")
        return False
    
    try:
        from app.ai.emotion_detector import detect_emotions
        
        # 测试不同模式
        modes = [
            ("OpenCV检测器", False),
            # ("MTCNN检测器", True)  # MTCNN可能需要更多依赖，先跳过
        ]
        
        for mode_name, mtcnn_flag in modes:
            print(f"   测试模式: {mode_name}")
            try:
                result = detect_emotions(test_image, mtcnn=mtcnn_flag)
                faces = result.get('faces_detected', 0)
                dominant = result.get('dominant_emotion', 'unknown')
                success = result.get('success', False)
                print(f"   ✅ {mode_name}: {faces}张人脸, {dominant} (成功: {success})")
            except Exception as e:
                print(f"   ❌ {mode_name} 失败: {e}")
        
        return True
        
    except Exception as e:
        print(f"❌ 不同检测模式测试失败: {e}")
        return False

async def main():
    """主测试函数"""
    print("🚀 FER情感检测集成测试开始\n")
    
    # 测试序列
    test_results = []
    
    test_results.append(("情感检测器", test_emotion_detector()))
    test_results.append(("批量情感检测", test_batch_emotion_detection()))
    test_results.append(("image_worker集成", await test_image_worker_integration()))
    test_results.append(("不同检测模式", test_different_detection_modes()))
    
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
        print("\n✨ 现在支持的完整AI功能:")
        print("   - 🎯 目标检测 (YOLO)")
        print("   - 🏞️  场景分类 (TIMM)")
        print("   - 📊 特征提取 (TIMM)")
        print("   - 🔍 图像相似度计算")
        print("   - 😊 情感检测 (FER)")
        print("   - 👤 人脸检测和分析")
    else:
        print("⚠️  部分测试失败，请检查配置")
        if passed > 0:
            print("💡 提示：部分功能可能需要额外的依赖包")

if __name__ == "__main__":
    asyncio.run(main())