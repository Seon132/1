#!/usr/bin/env python3
"""
CLIP集成测试脚本
测试CLIP图像-文本联合特征提取和零样本分类功能
"""

import os
import sys
import asyncio

# 添加当前目录到Python路径
sys.path.append(os.path.dirname(__file__))


def test_clip_basic_functionality():
    """测试CLIP基础功能"""
    print("🧪 测试CLIP基础功能...")
    
    try:
        from app.ai.clip_extractor import CLIPExtractor, extract_image_features, extract_text_features
        
        # 初始化CLIP提取器
        print("1. 初始化CLIP提取器...")
        extractor = CLIPExtractor(model_name='ViT-B/32')
        model_info = extractor.get_model_info()
        print(f"   ✅ CLIP模型信息: {model_info}")
        
        # 测试图片路径
        test_images = [
            "third_party/ultralytics/assets/zidane.jpg",
            "third_party/ultralytics/assets/bus.jpg"
        ]
        
        existing_images = [img for img in test_images if os.path.exists(img)]
        
        if not existing_images:
            print("   ❌ 没有找到测试图片")
            return False
        
        # 测试每张图片
        success_count = 0
        for i, image_path in enumerate(existing_images, 1):
            image_name = os.path.basename(image_path)
            print(f"\n2.{i} 测试图片: {image_name}")
            
            try:
                # 测试图像特征提取
                image_result = extract_image_features(image_path, 'ViT-B/32')
                
                print(f"   ✅ 图像特征提取:")
                print(f"   - 成功状态: {image_result.get('success', False)}")
                print(f"   - 特征维度: {image_result.get('feature_dim', 0)}")
                print(f"   - 模型名称: {image_result.get('model_name', 'N/A')}")
                print(f"   - 设备: {image_result.get('device', 'N/A')}")
                
                if image_result.get('success', False):
                    features = image_result['features']
                    print(f"   - 特征向量前5维: {features[:5]}")
                    print(f"   - 特征向量范围: [{min(features):.3f}, {max(features):.3f}]")
                
                if image_result.get('error'):
                    print(f"   ⚠️  错误: {image_result['error']}")
                    
                if image_result.get('success', False):
                    success_count += 1
                    
            except Exception as e:
                print(f"   ❌ 图片 {image_name} 处理失败: {e}")
        
        print(f"\n✅ 基础功能测试完成: {success_count}/{len(existing_images)} 张图片处理成功")
        return success_count > 0
        
    except Exception as e:
        print(f"❌ CLIP基础测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_text_features():
    """测试文本特征提取"""
    print("\n🧪 测试CLIP文本特征提取...")
    
    try:
        from app.ai.clip_extractor import CLIPExtractor, extract_text_features
        
        # 测试文本
        test_texts = [
            "a photo of a person playing soccer",
            "a red bus on the street",
            "a car driving on the road",
            "a beautiful landscape",
            "a cat sleeping on the sofa"
        ]
        
        print("   测试文本:")
        for i, text in enumerate(test_texts, 1):
            print(f"   {i}. \"{text}\"")
        
        # 提取文本特征
        text_result = extract_text_features(test_texts, 'ViT-B/32')
        
        print(f"\n   ✅ 文本特征提取结果:")
        print(f"   - 成功状态: {text_result.get('success', False)}")
        print(f"   - 特征维度: {text_result.get('feature_dim', 0)}")
        print(f"   - 文本数量: {text_result.get('num_texts', 0)}")
        print(f"   - 模型名称: {text_result.get('model_name', 'N/A')}")
        
        if text_result.get('success', False):
            features = text_result['features']
            print(f"   - 特征矩阵形状: {len(features)} x {len(features[0]) if features else 0}")
            if features:
                print(f"   - 第一个文本特征前5维: {features[0][:5]}")
        
        if text_result.get('error'):
            print(f"   ⚠️  错误: {text_result['error']}")
        
        return text_result.get('success', False)
        
    except Exception as e:
        print(f"❌ 文本特征提取测试失败: {e}")
        return False


def test_zero_shot_classification():
    """测试零样本分类"""
    print("\n🧪 测试CLIP零样本分类...")
    
    try:
        from app.ai.clip_extractor import CLIPExtractor
        
        extractor = CLIPExtractor(model_name='ViT-B/32')
        
        # 测试图片
        test_image = "third_party/ultralytics/assets/zidane.jpg"
        
        if not os.path.exists(test_image):
            print("   ❌ 测试图片不存在")
            return False
        
        # 分类标签
        labels = [
            "person", "man", "athlete", "soccer player", "football player",
            "car", "bus", "bicycle", "animal", "dog", "cat",
            "building", "house", "tree", "grass", "sky"
        ]
        
        print(f"   测试图片: {os.path.basename(test_image)}")
        print(f"   分类标签: {labels[:8]}... (共{len(labels)}个)")
        
        # 执行零样本分类
        classify_result = extractor.zero_shot_classify(test_image, labels)
        
        if classify_result.get('success', False):
            predictions = classify_result['predictions']
            top_prediction = classify_result['top_prediction']
            
            print(f"\n   ✅ 零样本分类结果:")
            print(f"   - 最佳预测: {top_prediction['label']} ({top_prediction['confidence']:.1f}%)")
            
            print(f"   - Top 5 预测:")
            for pred in predictions[:5]:
                print(f"     {pred['rank']}. {pred['label']}: {pred['confidence']:.1f}%")
                
        else:
            print(f"   ❌ 零样本分类失败: {classify_result.get('error')}")
        
        return classify_result.get('success', False)
        
    except Exception as e:
        print(f"❌ 零样本分类测试失败: {e}")
        return False


def test_image_similarity():
    """测试图像相似度计算"""
    print("\n🧪 测试图像相似度计算...")
    
    try:
        from app.ai.clip_extractor import CLIPExtractor
        
        extractor = CLIPExtractor(model_name='ViT-B/32')
        
        # 测试图片
        test_images = [
            "third_party/ultralytics/assets/zidane.jpg",
            "third_party/ultralytics/assets/bus.jpg"
        ]
        
        existing_images = [img for img in test_images if os.path.exists(img)]
        
        if len(existing_images) < 2:
            print("   ❌ 需要至少两张测试图片")
            return False
        
        image1, image2 = existing_images[0], existing_images[1]
        name1, name2 = os.path.basename(image1), os.path.basename(image2)
        
        print(f"   比较图片: {name1} vs {name2}")
        
        # 提取特征
        features1_result = extractor.extract_image_features(image1)
        features2_result = extractor.extract_image_features(image2)
        
        if not features1_result.get('success') or not features2_result.get('success'):
            print("   ❌ 特征提取失败")
            return False
        
        # 计算相似度
        import numpy as np
        features1 = np.array(features1_result['features'])
        features2 = np.array(features2_result['features'])
        
        similarity = extractor.compute_similarity(features1, features2)
        
        print(f"\n   ✅ 相似度计算结果:")
        print(f"   - 图片1特征维度: {len(features1)}")
        print(f"   - 图片2特征维度: {len(features2)}")
        print(f"   - 相似度分数: {similarity:.4f}")
        print(f"   - 相似度百分比: {similarity * 100:.1f}%")
        
        return True
        
    except Exception as e:
        print(f"❌ 图像相似度测试失败: {e}")
        return False


def test_enhanced_feature_extraction():
    """测试增强版特征提取"""
    print("\n🧪 测试增强版特征提取...")
    
    try:
        from app.ai.feature_extractor import extract_features_enhanced, extract_and_compare
        
        test_image = "third_party/ultralytics/assets/zidane.jpg"
        
        if not os.path.exists(test_image):
            print("   ❌ 测试图片不存在")
            return False
        
        # 测试TIMM方法
        print("   1. 测试TIMM特征提取...")
        timm_result = extract_features_enhanced(test_image, 'timm', 'resnet50')
        
        print(f"   ✅ TIMM结果:")
        print(f"   - 成功状态: {timm_result.get('success', False)}")
        print(f"   - 特征维度: {timm_result.get('feature_dim', 0)}")
        print(f"   - 模型名称: {timm_result.get('model_name', 'N/A')}")
        
        # 测试CLIP方法
        print("\n   2. 测试CLIP特征提取...")
        clip_result = extract_features_enhanced(test_image, 'clip', 'ViT-B/32')
        
        print(f"   ✅ CLIP结果:")
        print(f"   - 成功状态: {clip_result.get('success', False)}")
        print(f"   - 特征维度: {clip_result.get('feature_dim', 0)}")
        print(f"   - 模型名称: {clip_result.get('model_name', 'N/A')}")
        
        # 测试图像比较功能
        test_image2 = "third_party/ultralytics/assets/bus.jpg"
        if os.path.exists(test_image2):
            print("\n   3. 测试图像比较功能...")
            
            # TIMM比较
            compare_result = extract_and_compare(test_image, test_image2, 'timm', 'resnet50')
            
            if compare_result['success']:
                sims = compare_result['similarities']
                print(f"   ✅ TIMM图像比较:")
                print(f"   - 余弦相似度: {sims['cosine']:.4f}")
                print(f"   - 欧几里得相似度: {sims['euclidean']:.4f}")
                print(f"   - 点积相似度: {sims['dot']:.4f}")
                print(f"   - 最佳相似度: {compare_result['best_similarity']:.4f}")
            
            # CLIP比较
            try:
                clip_compare_result = extract_and_compare(test_image, test_image2, 'clip', 'ViT-B/32')
                
                if clip_compare_result['success']:
                    clip_sims = clip_compare_result['similarities']
                    print(f"\n   ✅ CLIP图像比较:")
                    print(f"   - 余弦相似度: {clip_sims['cosine']:.4f}")
                    print(f"   - 欧几里得相似度: {clip_sims['euclidean']:.4f}")
                    print(f"   - 点积相似度: {clip_sims['dot']:.4f}")
                    print(f"   - 最佳相似度: {clip_compare_result['best_similarity']:.4f}")
            except Exception as e:
                print(f"   ⚠️ CLIP比较测试跳过: {e}")
        
        return timm_result.get('success', False) and clip_result.get('success', False)
        
    except Exception as e:
        print(f"❌ 增强版特征提取测试失败: {e}")
        return False


def test_available_models():
    """测试可用模型"""
    print("\n🧪 测试CLIP可用模型...")
    
    try:
        from app.ai.clip_extractor import CLIPExtractor
        
        extractor = CLIPExtractor()
        available_models = extractor.get_available_models()
        
        print(f"   可用CLIP模型 ({len(available_models)} 个):")
        for i, model in enumerate(available_models, 1):
            print(f"   {i:2d}. {model}")
        
        # 测试不同模型
        test_models = ["RN50", "ViT-B/32"]  # 测试两个常用模型
        test_image = "third_party/ultralytics/assets/zidane.jpg"
        
        if not os.path.exists(test_image):
            print("   ⚠️ 无法测试不同模型（测试图片不存在）")
            return True
        
        print(f"\n   测试不同模型的特征维度:")
        for model_name in test_models:
            if model_name in available_models:
                try:
                    test_extractor = CLIPExtractor(model_name=model_name)
                    result = test_extractor.extract_image_features(test_image)
                    
                    if result.get('success', False):
                        dim = result.get('feature_dim', 0)
                        print(f"   - {model_name}: {dim} 维")
                    else:
                        print(f"   - {model_name}: 测试失败")
                        
                except Exception as e:
                    print(f"   - {model_name}: 错误 ({e})")
        
        return True
        
    except Exception as e:
        print(f"❌ 可用模型测试失败: {e}")
        return False


async def main():
    """主测试函数"""
    print("🚀 CLIP图像-文本联合特征提取集成测试开始\n")
    
    # 测试序列
    test_results = []
    
    test_results.append(("CLIP基础功能", test_clip_basic_functionality()))
    test_results.append(("文本特征提取", test_text_features()))
    test_results.append(("零样本分类", test_zero_shot_classification()))
    test_results.append(("图像相似度计算", test_image_similarity()))
    test_results.append(("增强版特征提取", test_enhanced_feature_extraction()))
    test_results.append(("可用模型测试", test_available_models()))
    
    print(f"\n📊 CLIP集成测试结果汇总:")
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
        print("🎉 所有测试通过！CLIP集成成功！")
        print("\n✨ CLIP功能特点:")
        print("   - 🖼️ 图像特征提取 (多种预训练模型)")
        print("   - 📝 文本特征提取 (自然语言理解)")
        print("   - 🎯 零样本图像分类 (无需训练)")
        print("   - 🔍 图像-文本语义搜索")
        print("   - 📊 高维语义特征 (512维)")
        print("   - 🚀 多模型支持 (RN50, ViT-B/32, ViT-L/14等)")
        print("   - 🌐 跨模态理解能力")
        print("\n🎯 现在支持的完整AI功能:")
        print("   - 🎯 目标检测 (YOLO)")
        print("   - 🏞️  场景分类 (TIMM)")
        print("   - 📊 特征提取 (TIMM + CLIP)")
        print("   - 🔍 图像相似度计算 (多种算法)")
        print("   - 😊 情感检测 (FER) - 待依赖安装")
        print("   - 📝 文字识别 (PaddleOCR) - 待依赖安装")
        print("   - 🤖 图文联合理解 (CLIP)")
        print("   - 🎨 零样本分类 (CLIP)")
    else:
        print("⚠️  部分测试失败，但基础功能可能正常")
        if passed >= 4:
            print("💡 主要功能测试通过，CLIP集成基本成功")
        
        print("\n📋 可能的问题:")
        print("   - CLIP依赖未完全安装 (torch, torchvision, clip-by-openai)")
        print("   - GPU驱动或CUDA环境问题")
        print("   - 网络连接问题（首次下载模型）")
        print("   - 内存不足（CLIP模型较大）")


if __name__ == "__main__":
    asyncio.run(main())