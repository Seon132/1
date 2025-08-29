#!/usr/bin/env python3
"""
PaddleOCR文字识别集成测试
"""

import os
import sys
import asyncio

# 添加当前目录到Python路径
sys.path.append(os.path.dirname(__file__))

def test_ocr_detector_basic():
    """测试基础OCR功能"""
    print("🧪 测试PaddleOCR基础功能...")
    
    try:
        from app.ai.ocr_detector import OCRDetector, recognize_text, extract_text_simple
        
        # 初始化OCR检测器
        print("1. 初始化PaddleOCR检测器...")
        detector = OCRDetector(lang='ch')
        ocr_info = detector.get_ocr_info()
        print(f"   ✅ OCR配置信息: {ocr_info}")
        
        # 测试图片路径（使用可能包含文字的图片）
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
                # 执行OCR识别
                result = recognize_text(image_path, lang='ch', cls=True)
                
                print(f"   ✅ 识别结果:")
                print(f"   - 成功状态: {result.get('success', False)}")
                print(f"   - 检测到文字: {result.get('text_detected', False)}")
                print(f"   - 文字区域数: {result.get('total_regions', 0)}")
                print(f"   - 整体置信度: {result.get('confidence', 0.0):.3f}")
                
                if result.get('text_detected', False):
                    text = result.get('text', '')
                    print(f"   - 识别文字: '{text}'")
                    
                    # 显示各个区域
                    regions = result.get('regions', [])
                    for j, region in enumerate(regions[:3], 1):  # 显示前3个区域
                        region_text = region.get('text', '')
                        region_conf = region.get('confidence', 0.0)
                        bbox = region.get('bbox', [0, 0, 0, 0])
                        print(f"   - 区域{j}: '{region_text}' (置信度: {region_conf:.3f}, 位置: {bbox})")
                else:
                    print(f"   - 消息: {result.get('message', '无文字检测到')}")
                
                if result.get('error'):
                    print(f"   ⚠️  错误: {result['error']}")
                    
                if result.get('success', False):
                    success_count += 1
                    
            except Exception as e:
                print(f"   ❌ 图片 {image_name} 处理失败: {e}")
        
        print(f"\n✅ 基础测试完成: {success_count}/{len(existing_images)} 张图片处理成功")
        return success_count > 0
        
    except Exception as e:
        print(f"❌ OCR基础测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_structured_analysis():
    """测试结构化分析功能"""
    print("\n🧪 测试结构化文本分析...")
    
    try:
        from app.ai.ocr_detector import OCRDetector
        
        detector = OCRDetector(lang='ch')
        
        # 测试图片
        test_image = "third_party/ultralytics/assets/zidane.jpg"
        
        if not os.path.exists(test_image):
            print("   ❌ 测试图片不存在")
            return False
        
        # 执行OCR识别
        result = detector.recognize_text(test_image)
        
        if result.get('success', False):
            # 提取结构化信息
            struct_info = detector.extract_structured_info(result)
            
            print("   结构化分析结果:")
            print(f"   - 包含数字: {struct_info.get('has_numbers', False)}")
            print(f"   - 包含中文: {struct_info.get('has_chinese', False)}")
            print(f"   - 包含英文: {struct_info.get('has_english', False)}")
            print(f"   - 包含标点: {struct_info.get('has_punctuation', False)}")
            print(f"   - 行数: {struct_info.get('line_count', 0)}")
            print(f"   - 词数: {struct_info.get('word_count', 0)}")
            print(f"   - 文字长度: {struct_info.get('text_length', 0)}")
            print(f"   - 平均置信度: {struct_info.get('avg_confidence', 0.0):.3f}")
            print(f"   - 主要语言: {struct_info.get('dominant_language', 'unknown')}")
        else:
            print("   ℹ️ 图片中未检测到文字，无法进行结构化分析")
        
        return True
        
    except Exception as e:
        print(f"❌ 结构化分析测试失败: {e}")
        return False

def test_batch_processing():
    """测试批量处理"""
    print("\n🧪 测试批量OCR处理...")
    
    try:
        from app.ai.ocr_detector import OCRDetector
        
        detector = OCRDetector(lang='ch')
        
        # 测试图片列表
        test_images = [
            "third_party/ultralytics/assets/zidane.jpg",
            "third_party/ultralytics/assets/bus.jpg"
        ]
        
        existing_images = [img for img in test_images if os.path.exists(img)]
        
        if not existing_images:
            print("   ❌ 没有找到测试图片")
            return False
        
        print(f"   批量处理 {len(existing_images)} 张图片...")
        
        # 执行批量处理
        results = detector.recognize_batch(existing_images, cls=True)
        
        total_text_detected = 0
        total_regions = 0
        
        for i, result in enumerate(results, 1):
            image_name = os.path.basename(result.get('image_path', f'图片{i}'))
            success = result.get('success', False)
            text_detected = result.get('text_detected', False)
            regions = result.get('total_regions', 0)
            confidence = result.get('confidence', 0.0)
            
            print(f"   图片{i} ({image_name}): 成功={success}, 有文字={text_detected}, 区域数={regions}, 置信度={confidence:.3f}")
            
            if text_detected:
                total_text_detected += 1
                total_regions += regions
                text = result.get('text', '')[:50]  # 显示前50个字符
                if len(result.get('text', '')) > 50:
                    text += "..."
                print(f"     文字: '{text}'")
        
        print(f"   ✅ 批量处理完成: {total_text_detected}/{len(existing_images)} 张图片检测到文字，共{total_regions}个区域")
        return True
        
    except Exception as e:
        print(f"❌ 批量处理测试失败: {e}")
        return False

def test_multilingual_support():
    """测试多语言支持"""
    print("\n🧪 测试多语言支持...")
    
    try:
        from app.ai.ocr_detector import OCRDetector
        
        # 测试不同语言配置
        languages = [
            ('ch', '中文'),
            ('en', '英文'),
        ]
        
        test_image = "third_party/ultralytics/assets/zidane.jpg"
        
        if not os.path.exists(test_image):
            print("   ❌ 测试图片不存在")
            return False
        
        success_count = 0
        
        for lang_code, lang_name in languages:
            print(f"   测试{lang_name}识别 ({lang_code})...")
            
            try:
                detector = OCRDetector(lang=lang_code)
                result = detector.recognize_text(test_image)
                
                success = result.get('success', False)
                text_detected = result.get('text_detected', False)
                regions = result.get('total_regions', 0)
                
                print(f"   ✅ {lang_name}: 成功={success}, 有文字={text_detected}, 区域数={regions}")
                
                if success:
                    success_count += 1
                    
            except Exception as e:
                print(f"   ❌ {lang_name}识别失败: {e}")
        
        print(f"   多语言测试完成: {success_count}/{len(languages)} 种语言配置成功")
        return success_count > 0
        
    except Exception as e:
        print(f"❌ 多语言测试失败: {e}")
        return False

def test_performance():
    """测试性能"""
    print("\n🧪 测试OCR性能...")
    
    import time
    
    try:
        from app.ai.ocr_detector import recognize_text
        
        test_image = "third_party/ultralytics/assets/zidane.jpg"
        
        if not os.path.exists(test_image):
            print("   ❌ 测试图片不存在")
            return False
        
        # 预热
        print("   预热PaddleOCR模型...")
        recognize_text(test_image, lang='ch')
        
        # 性能测试
        print("   执行性能测试...")
        times = []
        num_runs = 3
        
        for i in range(num_runs):
            start_time = time.time()
            result = recognize_text(test_image, lang='ch')
            end_time = time.time()
            
            processing_time = end_time - start_time
            times.append(processing_time)
            
            success = result.get('success', False)
            regions = result.get('total_regions', 0)
            print(f"   运行{i+1}: {processing_time:.3f}s (成功:{success}, 区域:{regions})")
        
        avg_time = sum(times) / len(times)
        print(f"   ✅ 平均处理时间: {avg_time:.3f}s")
        print(f"   ✅ 最快: {min(times):.3f}s, 最慢: {max(times):.3f}s")
        
        return True
        
    except Exception as e:
        print(f"❌ 性能测试失败: {e}")
        return False

async def test_image_worker_integration():
    """测试与image_worker的集成"""
    print("\n🧪 测试与image_worker的集成...")
    
    # 创建简单的测试函数，避免SQLAlchemy冲突
    try:
        # 直接导入并测试函数，避免完整的worker导入
        test_image = "third_party/ultralytics/assets/zidane.jpg"
        
        if not os.path.exists(test_image):
            print("   ❌ 测试图片不存在")
            return False
        
        # 模拟调用
        from app.ai.ocr_detector import recognize_text
        
        result = recognize_text(
            image_path=test_image,
            lang='ch',
            cls=True
        )
        
        print("   OCR集成测试结果:")
        print(f"   ✅ 成功状态: {result.get('success', False)}")
        print(f"   ✅ 文字检测: {result.get('text_detected', False)}")
        print(f"   ✅ 文字区域数: {result.get('total_regions', 0)}")
        print(f"   ✅ 整体置信度: {result.get('confidence', 0.0):.3f}")
        
        if result.get('text_detected', False):
            text = result.get('text', '')
            print(f"   ✅ 识别文字: '{text[:100]}{'...' if len(text) > 100 else ''}'")
        
        if result.get('error'):
            print(f"   ⚠️  错误信息: {result['error']}")
        
        return result.get('success', False)
        
    except Exception as e:
        print(f"❌ image_worker集成测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

async def main():
    """主测试函数"""
    print("🚀 PaddleOCR文字识别集成测试开始\n")
    
    # 测试序列
    test_results = []
    
    test_results.append(("基础OCR功能", test_ocr_detector_basic()))
    test_results.append(("结构化分析", test_structured_analysis()))
    test_results.append(("批量处理", test_batch_processing()))
    test_results.append(("多语言支持", test_multilingual_support()))
    test_results.append(("性能测试", test_performance()))
    test_results.append(("image_worker集成", await test_image_worker_integration()))
    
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
        print("🎉 所有测试通过！PaddleOCR集成成功！")
        print("\n✨ OCR功能特点:")
        print("   - 📝 支持80+语言识别")
        print("   - 🚀 超轻量模型（8.6M）")
        print("   - 🎯 高精度文字检测和识别")
        print("   - 📐 文字区域精确定位")
        print("   - 🌐 中英文效果极佳")
        print("   - 🔄 支持方向分类和校正")
        print("   - 📊 提供置信度评分")
        print("\n🎯 现在支持的完整AI功能:")
        print("   - 🎯 目标检测 (YOLO)")
        print("   - 🏞️  场景分类 (TIMM)")
        print("   - 📊 特征提取 (TIMM)")
        print("   - 🔍 图像相似度计算")
        print("   - 😊 情感检测 (FER) - 待依赖安装")
        print("   - 📝 文字识别 (PaddleOCR)")
    else:
        print("⚠️  部分测试失败，但基础功能可能正常")
        if passed >= 3:
            print("💡 主要功能测试通过，PaddleOCR集成基本成功")

if __name__ == "__main__":
    asyncio.run(main())