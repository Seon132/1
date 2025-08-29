#!/usr/bin/env python3
"""
强制使用大模型配置脚本
如果您希望使用原计划的LLaVA-1.5-7B而不是轻量级Kosmos-2
"""

import asyncio
from app.services.ai_vision_analyzer import EnterpriseVisionAnalyzer

def create_large_model_config():
    """强制使用大模型的配置"""
    return {
        "llava_model": "llava-hf/llava-1.5-7b-hf",  # 您原计划的模型
        "yolo_model": "yolo11n.pt",
        "device_map": "cpu",  # CPU模式，虽然会很慢
        "load_in_8bit": False,
        "torch_dtype": "float32",
        "redis_enabled": False
    }

async def test_large_model():
    """测试大模型配置"""
    print("🔧 强制使用大模型配置测试")
    print("⚠️  警告: 大模型在CPU模式下会非常慢(可能几分钟)")
    
    config = create_large_model_config()
    print(f"📦 模型: {config['llava_model']}")
    
    try:
        analyzer = EnterpriseVisionAnalyzer(config)
        print("✅ 大模型配置创建成功")
        print("💡 如需实际使用，请修改 ai_vision_analyzer.py 中的默认配置")
        
    except Exception as e:
        print(f"❌ 大模型配置失败: {e}")
        print("💡 建议继续使用轻量级配置")

if __name__ == "__main__":
    asyncio.run(test_large_model())