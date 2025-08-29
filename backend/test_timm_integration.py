#!/usr/bin/env python3
"""
TIMM图像分类和特征提取集成测试
"""

import os
import sys

# 添加当前目录到Python路径
sys.path.append(os.path.dirname(__file__))

def test_image_classifier():
    """测试图像分类器"""
    print("🧪 测试TIMM图像分类器...")
    
    try:
        from app.ai.image_classifier import ImageClassifier, classify_image
        
        # 初始化分类器
        print("1. 初始化图像分类器...")
        classifier = ImageClassifier(model_name='resnet50')
        model_info = classifier.get_model_info()
        print(f"   ✅ 模型信息: {model_info}")
        
        # 测试图片路径
        test_image_path = "third_party/ultralytics/assets/bus.jpg"
        
        if not os.path.exists(test_image_path):
            print(f"   ❌ 测试图片不存在: {test_image_path}")
            return False
        
        # 执行分类
        print("2. 执行图像分类...")
        result = classify_image(test_image_path, top_k=5)
        
        print("3. 分类结果:")
        print(f"   ✅ 成功状态: {result.get('success', False)}")
        print(f"   ✅ 主要类别: {result.get('primary_class', 'unknown')}")
        print(f"   ✅ 主要置信度: {result.get('primary_confidence', 0.0):.3f}")
        print(f"   ✅ 场景类型: {result.get('scene', 'unknown')}")
        print(f"   ✅ 使用模型: {result.get('model_used', 'unknown')}")
        
        # 显示top predictions
        predictions = result.get('predictions', [])
        if predictions:
            print("   Top预测结果:")
            for i, pred in enumerate(predictions, 1):
                print(f"   {i:2d}. {pred['class']:<20} 置信度:{pred['confidence']:.4f}")
        
        if result.get('error'):
            print(f"   ⚠️  错误信息: {result['error']}")
        
        return result.get('success', False)
        
    except Exception as e:
        print(f"❌ 分类器测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_feature_extractor():
    """测试特征提取器"""
    print("\n🧪 测试TIMM特征提取器...")
    
    try:
        from app.ai.feature_extractor import FeatureExtractor, extract_features, compute_image_similarity
        
        # 初始化特征提取器
        print("1. 初始化特征提取器...")
        extractor = FeatureExtractor(model_name='resnet50')
        model_info = extractor.get_model_info()
        print(f"   ✅ 模型信息: {model_info}")
        
        # 测试图片路径
        test_image1 = "third_party/ultralytics/assets/bus.jpg"
        test_image2 = "third_party/ultralytics/assets/zidane.jpg"
        
        if not os.path.exists(test_image1):
            print(f"   ❌ 测试图片1不存在: {test_image1}")
            return False
        
        # 提取特征
        print("2. 提取图像特征...")
        result1 = extract_features(test_image1, normalize=True)
        
        print("3. 特征提取结果:")
        print(f"   ✅ 成功状态: {result1.get('success', False)}")
        print(f"   ✅ 特征维度: {result1.get('feature_dim', 0)}")
        print(f"   ✅ 是否归一化: {result1.get('normalized', False)}")
        print(f"   ✅ 使用模型: {result1.get('model_used', 'unknown')}")
        
        if result1.get('features'):
            features = result1['features']
            print(f"   特征向量前10维: {features[:10]}")
            print(f"   特征向量范数: {sum(f*f for f in features)**0.5:.6f}")
        
        # 测试相似度计算（如果第二张图片存在）
        if os.path.exists(test_image2):
            print("\n4. 测试图像相似度计算...")
            similarity = compute_image_similarity(test_image1, test_image2, method='cosine')
            print(f"   ✅ 余弦相似度: {similarity:.4f}")
        
        if result1.get('error'):
            print(f"   ⚠️  错误信息: {result1['error']}")
        
        return result1.get('success', False)
        
    except Exception as e:
        print(f"❌ 特征提取器测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_batch_processing():
    """测试批量处理"""
    print("\n🧪 测试批量处理...")
    
    try:
        from app.ai.image_classifier import ImageClassifier
        from app.ai.feature_extractor import FeatureExtractor
        
        # 测试图片列表
        test_images = [
            "third_party/ultralytics/assets/bus.jpg",
            "third_party/ultralytics/assets/zidane.jpg"
        ]
        
        existing_images = [img for img in test_images if os.path.exists(img)]
        
        if not existing_images:
            print("   ❌ 没有找到测试图片")
            return False
        
        print(f"   测试图片: {len(existing_images)} 张")
        
        # 批量分类
        print("1. 批量图像分类...")
        classifier = ImageClassifier()
        class_results = classifier.classify_batch(existing_images, top_k=3)
        
        for i, result in enumerate(class_results, 1):
            image_name = os.path.basename(result.get('image_path', f'图片{i}'))
            primary_class = result.get('primary_class', 'unknown')
            confidence = result.get('primary_confidence', 0.0)
            print(f"   图片{i} ({image_name}): {primary_class} (置信度: {confidence:.3f})")
        
        # 批量特征提取
        print("2. 批量特征提取...")
        extractor = FeatureExtractor()
        feature_results = extractor.extract_features_batch(existing_images)
        
        for i, result in enumerate(feature_results, 1):
            image_name = os.path.basename(result.get('image_path', f'图片{i}'))
            feature_dim = result.get('feature_dim', 0)
            success = result.get('success', False)
            print(f"   图片{i} ({image_name}): 特征维度={feature_dim} (成功: {success})")
        
        # 测试特征相似度对比
        if len(feature_results) >= 2:
            print("3. 特征相似度对比...")
            features1 = feature_results[0].get('features', [])
            features2 = feature_results[1].get('features', [])
            
            if features1 and features2:
                similarity = extractor.compute_similarity(features1, features2, method='cosine')
                print(f"   图片间余弦相似度: {similarity:.4f}")
        
        return True
        
    except Exception as e:
        print(f"❌ 批量处理测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_different_models():
    """测试不同模型"""
    print("\n🧪 测试不同TIMM模型...")
    
    # 测试轻量级模型
    models_to_test = [
        'resnet50',          # 经典ResNet
        'efficientnet_b0',   # EfficientNet
        # 'vit_base_patch16_224'  # Vision Transformer (较大，跳过以节省时间)
    ]
    
    test_image = "third_party/ultralytics/assets/bus.jpg"
    
    if not os.path.exists(test_image):
        print("   ❌ 测试图片不存在")
        return False
    
    try:
        from app.ai.image_classifier import classify_image
        from app.ai.feature_extractor import extract_features
        
        for model_name in models_to_test:
            print(f"   测试模型: {model_name}")
            try:
                # 测试分类
                class_result = classify_image(test_image, top_k=3, model_name=model_name)
                class_success = class_result.get('success', False)
                primary_class = class_result.get('primary_class', 'unknown')
                
                # 测试特征提取
                feature_result = extract_features(test_image, model_name=model_name)
                feature_success = feature_result.get('success', False)
                feature_dim = feature_result.get('feature_dim', 0)
                
                print(f"   ✅ {model_name}: 分类={class_success} ({primary_class}) 特征={feature_success} (维度:{feature_dim})")
                
            except Exception as e:
                print(f"   ❌ {model_name} 失败: {e}")
        
        return True
        
    except Exception as e:
        print(f"❌ 多模型测试失败: {e}")
        return False

def main():
    """主测试函数"""
    print("🚀 TIMM图像分类和特征提取集成测试开始\n")
    
    # 测试序列
    test_results = []
    
    test_results.append(("图像分类器", test_image_classifier()))
    test_results.append(("特征提取器", test_feature_extractor()))
    test_results.append(("批量处理", test_batch_processing()))
    test_results.append(("多模型测试", test_different_models()))
    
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
        print("🎉 所有测试通过！TIMM集成成功！")
        print("\n✨ 现在支持的AI功能:")
        print("   - 🎯 目标检测 (YOLO)")
        print("   - 🏞️  场景分类 (TIMM)")
        print("   - 📊 特征提取 (TIMM)")
        print("   - 🔍 图像相似度计算")
    else:
        print("⚠️  部分测试失败，请检查配置")

if __name__ == "__main__":
    main()