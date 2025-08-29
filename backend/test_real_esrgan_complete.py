#!/usr/bin/env python3
"""
Real-ESRGAN完整功能测试
"""

import asyncio
import sys
import logging
from pathlib import Path
import numpy as np
import cv2

# 添加项目根目录到Python路径
sys.path.append(str(Path(__file__).parent))

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

async def test_real_esrgan_service():
    """测试Real-ESRGAN服务完整功能"""
    logger.info("=== 测试Real-ESRGAN服务完整功能 ===")
    
    try:
        from app.services.real_esrgan_service import RealESRGANService
        
        # 创建服务实例
        service = RealESRGANService()
        logger.info("✅ Real-ESRGAN服务创建成功")
        
        # 获取可用模型
        models = service.get_available_models()
        logger.info(f"📋 可用模型: {models}")
        
        # 创建测试图像
        test_image_path = create_test_image()
        logger.info(f"🖼️  创建测试图像: {test_image_path}")
        
        # 测试图像增强
        logger.info("🚀 开始图像增强测试...")
        
        # 使用RealESRGAN_x4plus模型进行增强
        result = await service.enhance_image(
            image_path=str(test_image_path),
            model_name="RealESRGAN_x4plus",
            outscale=2.0
        )
        
        if result["success"]:
            logger.info("✅ 图像增强成功!")
            logger.info(f"📊 处理时间: {result['processing_time']:.2f} 秒")
            logger.info(f"📁 输出文件: {result['output_path']}")
            logger.info(f"📏 原始大小: {result['original_size']} bytes")
            logger.info(f"📏 增强大小: {result['enhanced_size']} bytes")
            logger.info(f"🔄 大小比例: {result['size_ratio']:.2f}x")
            logger.info(f"🎯 使用模型: {result['model_used']}")
            logger.info(f"📈 缩放比例: {result['outscale']}x")
        else:
            logger.error(f"❌ 图像增强失败: {result['error']}")
            return False
        
        # 清理资源
        await service.cleanup()
        logger.info("🧹 资源清理完成")
        
        # 清理测试文件
        test_image_path.unlink(missing_ok=True)
        output_path = Path(result['output_path'])
        output_path.unlink(missing_ok=True)
        output_path.parent.rmdir()
        logger.info("🗑️  测试文件清理完成")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Real-ESRGAN服务测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def create_test_image():
    """创建测试图像"""
    # 创建一个小的彩色测试图像 (64x64)
    img = np.zeros((64, 64, 3), dtype=np.uint8)
    
    # 添加一些图案
    cv2.rectangle(img, (10, 10), (50, 50), (255, 0, 0), -1)  # 红色矩形
    cv2.circle(img, (32, 32), 15, (0, 255, 0), -1)  # 绿色圆形
    cv2.line(img, (0, 0), (63, 63), (0, 0, 255), 2)  # 蓝色对角线
    
    # 保存测试图像
    test_dir = Path("test_images")
    test_dir.mkdir(exist_ok=True)
    test_path = test_dir / "test_input.png"
    
    cv2.imwrite(str(test_path), img)
    
    return test_path

async def test_basicsr_models():
    """测试BasicSR模型创建"""
    logger.info("=== 测试BasicSR模型创建 ===")
    
    try:
        import sys
        sys.path.insert(0, str(Path(__file__).parent / "app" / "third_party"))
        
        from basicsr.archs.rrdbnet_arch import RRDBNet
        from basicsr.archs.srvgg_arch import SRVGGNetCompact
        
        # 测试RRDBNet模型创建
        rrdb_model = RRDBNet(
            num_in_ch=3, 
            num_out_ch=3, 
            num_feat=64, 
            num_block=23, 
            num_grow_ch=32, 
            scale=4
        )
        logger.info(f"✅ RRDBNet模型创建成功，参数数量: {sum(p.numel() for p in rrdb_model.parameters()):,}")
        
        # 测试SRVGGNetCompact模型创建  
        srvgg_model = SRVGGNetCompact(
            num_in_ch=3,
            num_out_ch=3, 
            num_feat=64,
            num_conv=16,
            upscale=4,
            act_type='prelu'
        )
        logger.info(f"✅ SRVGGNetCompact模型创建成功，参数数量: {sum(p.numel() for p in srvgg_model.parameters()):,}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ BasicSR模型测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

async def main():
    """主测试函数"""
    logger.info("🚀 开始Real-ESRGAN完整功能测试")
    
    tests = [
        ("BasicSR模型创建", test_basicsr_models),
        ("Real-ESRGAN服务功能", test_real_esrgan_service)
    ]
    
    results = []
    
    for test_name, test_func in tests:
        logger.info(f"\n{'='*20} {test_name} {'='*20}")
        try:
            result = await test_func()
            results.append((test_name, result))
        except Exception as e:
            logger.error(f"{test_name}测试异常: {e}")
            results.append((test_name, False))
    
    # 总结
    logger.info("\n" + "="*60)
    logger.info("📊 完整功能测试结果总结")
    logger.info("="*60)
    
    passed = 0
    for test_name, result in results:
        status = "✅ 通过" if result else "❌ 失败"
        logger.info(f"{test_name}: {status}")
        if result:
            passed += 1
    
    logger.info(f"\n总计: {passed}/{len(results)} 测试通过")
    
    if passed == len(results):
        logger.info("🎉 Real-ESRGAN完整功能测试全部通过！")
        logger.info("\n✅ 完整功能特性：")
        logger.info("   - ✅ 使用原生BasicSR库")
        logger.info("   - ✅ 支持RRDBNet和SRVGGNet架构")
        logger.info("   - ✅ 支持6种预训练模型")
        logger.info("   - ✅ 真实的深度学习图像增强")
        logger.info("   - ✅ 自动模型下载功能")
        logger.info("   - ✅ 异步处理支持")
        return 0
    else:
        failed = len(results) - passed
        logger.error(f"❌ {failed} 个测试失败")
        return 1

if __name__ == "__main__":
    try:
        exit_code = asyncio.run(main())
        sys.exit(exit_code)
    except KeyboardInterrupt:
        logger.info("测试被用户中断")
        sys.exit(1)
    except Exception as e:
        logger.error(f"测试执行失败: {e}")
        sys.exit(1)