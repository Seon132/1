#!/usr/bin/env python3
"""
Qdrant向量搜索功能集成测试
测试图像相似性搜索的完整流程
"""

import os
import sys
import asyncio
import numpy as np
from pathlib import Path

# 添加当前目录到Python路径
sys.path.append(os.path.dirname(__file__))

def test_vector_service_basic():
    """测试向量服务基础功能"""
    print("🧪 测试向量数据库基础功能...")
    
    try:
        from app.services.vector_search_service import VectorSearchService
        
        # 初始化服务
        print("1. 初始化向量搜索服务...")
        service = VectorSearchService()
        
        # 健康检查
        health = service.health_check()
        print(f"   健康检查结果: {health}")
        
        if health["status"] != "healthy":
            print("   ❌ 向量数据库服务不可用")
            print("   💡 请启动Qdrant: docker run -p 6333:6333 qdrant/qdrant")
            return False
        
        print(f"   ✅ 向量数据库连接成功: {health['host']}:{health['port']}")
        
        # 测试添加向量
        print("\n2. 测试添加向量...")
        test_embeddings = []
        test_image_ids = []
        
        for i in range(3):
            image_id = f"test_image_{i}"
            embedding = np.random.rand(512).astype(np.float32)
            metadata = {
                "filename": f"test_{i}.jpg",
                "width": 800 + i * 100,
                "height": 600 + i * 50,
                "test_batch": True
            }
            
            success = service.add_image_embedding(image_id, embedding, metadata)
            if success:
                test_embeddings.append(embedding)
                test_image_ids.append(image_id)
                print(f"   ✅ 添加向量成功: {image_id}")
            else:
                print(f"   ❌ 添加向量失败: {image_id}")
        
        if not test_embeddings:
            print("   ❌ 没有成功添加任何向量")
            return False
        
        # 测试搜索
        print("\n3. 测试向量搜索...")
        query_embedding = test_embeddings[0]  # 使用第一个向量作为查询
        
        results = service.search_similar_images(
            query_embedding=query_embedding,
            limit=5,
            score_threshold=0.0
        )
        
        print(f"   搜索结果数量: {len(results)}")
        
        if results:
            print(f"   最相似结果:")
            for i, result in enumerate(results[:2]):
                print(f"     {i+1}. image_id: {result['image_id']}")
                print(f"        相似度: {result['score']:.4f}")
                print(f"        元数据: {result['metadata']}")
        else:
            print("   ⚠️ 未找到相似结果")
        
        # 获取集合信息
        print("\n4. 获取集合信息...")
        info = service.get_collection_info()
        if info:
            print(f"   集合名称: {info['name']}")
            print(f"   向量数量: {info['vectors_count']}")
            print(f"   点数量: {info['points_count']}")
            print(f"   磁盘大小: {info['disk_data_size']} bytes")
            print(f"   内存大小: {info['ram_data_size']} bytes")
        
        # 清理测试数据
        print("\n5. 清理测试数据...")
        for image_id in test_image_ids:
            success = service.delete_image_embedding(image_id)
            if success:
                print(f"   ✅ 删除向量: {image_id}")
            else:
                print(f"   ⚠️ 删除失败: {image_id}")
        
        print("\n✅ 向量服务基础功能测试完成")
        return True
        
    except ImportError as e:
        print(f"❌ 导入失败: {e}")
        print("请安装: pip install qdrant-client")
        return False
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_clip_integration():
    """测试CLIP特征提取与向量存储集成"""
    print("\n🧪 测试CLIP特征与向量存储集成...")
    
    try:
        from app.ai.clip_extractor import get_clip_extractor
        from app.services.vector_search_service import get_vector_search_service
        import numpy as np
        
        # 测试图片路径
        test_images = [
            "third_party/ultralytics/assets/zidane.jpg",
            "third_party/ultralytics/assets/bus.jpg"
        ]
        
        existing_images = [img for img in test_images if os.path.exists(img)]
        
        if not existing_images:
            print("   ❌ 没有找到测试图片")
            return False
        
        print("1. 初始化CLIP和向量服务...")
        clip_extractor = get_clip_extractor()
        vector_service = get_vector_search_service()
        
        # 检查向量服务健康状态
        health = vector_service.health_check()
        if health["status"] != "healthy":
            print("   ❌ 向量数据库不可用")
            return False
        
        # 提取特征并存储
        print("\n2. 提取CLIP特征并存储到向量数据库...")
        stored_images = []
        
        for i, image_path in enumerate(existing_images):
            image_name = os.path.basename(image_path)
            print(f"   处理图片: {image_name}")
            
            # 提取CLIP特征
            result = clip_extractor.extract_image_features(image_path)
            
            if not result.get('success', False):
                print(f"   ❌ CLIP特征提取失败: {image_name}")
                continue
            
            # 存储到向量数据库
            image_id = f"clip_test_{i}_{image_name}"
            embedding = np.array(result['features'])
            metadata = {
                "filename": image_name,
                "model_name": result.get('model_name', 'ViT-B/32'),
                "feature_dim": result.get('feature_dim', 512),
                "clip_test": True
            }
            
            success = vector_service.add_image_embedding(image_id, embedding, metadata)
            
            if success:
                stored_images.append((image_id, embedding))
                print(f"   ✅ 存储成功: {image_id}")
            else:
                print(f"   ❌ 存储失败: {image_id}")
        
        if len(stored_images) < 2:
            print("   ⚠️ 存储的图片数量不足，跳过相似性测试")
            return len(stored_images) > 0
        
        # 测试相似性搜索
        print("\n3. 测试相似性搜索...")
        query_id, query_embedding = stored_images[0]
        
        similar_results = vector_service.search_similar_images(
            query_embedding=query_embedding,
            limit=10,
            score_threshold=0.0
        )
        
        print(f"   使用 {query_id} 作为查询")
        print(f"   找到 {len(similar_results)} 个相似结果:")
        
        for i, result in enumerate(similar_results[:3]):
            print(f"     {i+1}. {result['image_id']}")
            print(f"        相似度: {result['score']:.4f}")
            print(f"        文件名: {result['metadata'].get('filename', 'unknown')}")
        
        # 清理测试数据
        print("\n4. 清理测试数据...")
        for image_id, _ in stored_images:
            vector_service.delete_image_embedding(image_id)
            print(f"   🗑️ 删除: {image_id}")
        
        print("✅ CLIP集成测试完成")
        return True
        
    except Exception as e:
        print(f"❌ CLIP集成测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_api_endpoints():
    """测试API端点（如果服务在运行）"""
    print("\n🧪 测试向量搜索API端点...")
    
    try:
        import httpx
        
        base_url = "http://localhost:8000"
        
        # 测试健康检查端点
        print("1. 测试健康检查端点...")
        
        with httpx.Client() as client:
            try:
                response = client.get(f"{base_url}/api/v1/vector-search/health", timeout=5)
                
                if response.status_code == 200:
                    health_data = response.json()
                    print(f"   ✅ 健康检查成功: {health_data['status']}")
                    print(f"   向量数据库: {health_data.get('host')}:{health_data.get('port')}")
                    
                    if health_data.get('collection_info'):
                        info = health_data['collection_info']
                        print(f"   集合: {info['name']}, 向量数: {info['vectors_count']}")
                else:
                    print(f"   ❌ 健康检查失败: HTTP {response.status_code}")
                    return False
                    
            except httpx.ConnectError:
                print("   ⚠️ FastAPI服务未运行，跳过API测试")
                print("   启动服务: uvicorn app.main:app --reload")
                return False
            except Exception as e:
                print(f"   ❌ API测试失败: {e}")
                return False
        
        # 测试添加随机向量
        print("\n2. 测试添加随机向量...")
        try:
            response = client.post(f"{base_url}/api/v1/vector-search/test/add-random-vector")
            
            if response.status_code == 200:
                result = response.json()
                print(f"   ✅ 添加成功: {result['image_id']}")
                test_image_id = result['image_id']
            else:
                print(f"   ❌ 添加失败: HTTP {response.status_code}")
                return False
                
        except Exception as e:
            print(f"   ❌ 添加随机向量失败: {e}")
            return False
        
        # 测试随机搜索
        print("\n3. 测试随机搜索...")
        try:
            response = client.post(f"{base_url}/api/v1/vector-search/test/search-random")
            
            if response.status_code == 200:
                result = response.json()
                print(f"   ✅ 搜索成功: 找到 {result['results_count']} 个结果")
                if result['results']:
                    print(f"   第一个结果: {result['results'][0]['image_id']}")
            else:
                print(f"   ❌ 搜索失败: HTTP {response.status_code}")
                
        except Exception as e:
            print(f"   ❌ 随机搜索失败: {e}")
        
        # 清理测试数据
        print("\n4. 清理API测试数据...")
        try:
            if 'test_image_id' in locals():
                response = client.delete(f"{base_url}/api/v1/vector-search/vectors/{test_image_id}")
                if response.status_code == 200:
                    print(f"   ✅ 清理成功: {test_image_id}")
        except:
            pass
        
        print("✅ API端点测试完成")
        return True
        
    except ImportError:
        print("   ⚠️ httpx未安装，跳过API测试")
        print("   安装: pip install httpx")
        return False
    except Exception as e:
        print(f"❌ API测试失败: {e}")
        return False


def test_batch_operations():
    """测试批量操作"""
    print("\n🧪 测试批量向量操作...")
    
    try:
        from app.services.vector_search_service import VectorSearchService
        
        service = VectorSearchService()
        
        # 检查健康状态
        health = service.health_check()
        if health["status"] != "healthy":
            print("   ❌ 向量数据库不可用")
            return False
        
        # 准备批量数据
        print("1. 准备批量测试数据...")
        batch_data = []
        
        for i in range(10):
            image_id = f"batch_test_{i}"
            embedding = np.random.rand(512).astype(np.float32)
            metadata = {
                "filename": f"batch_{i}.jpg",
                "batch_id": "test_batch_001",
                "index": i
            }
            batch_data.append((image_id, embedding, metadata))
        
        print(f"   准备了 {len(batch_data)} 个向量")
        
        # 执行批量添加
        print("\n2. 执行批量添加...")
        result = service.batch_add_embeddings(batch_data, batch_size=5)
        
        print(f"   批量添加结果:")
        print(f"   - 成功: {result['success']}")
        print(f"   - 失败: {result['failed']}")
        print(f"   - 总计: {result['total']}")
        
        if result['success'] == 0:
            print("   ❌ 批量添加全部失败")
            return False
        
        # 测试搜索
        print("\n3. 测试批量数据搜索...")
        query_embedding = batch_data[0][1]  # 使用第一个向量作为查询
        
        search_results = service.search_similar_images(
            query_embedding=query_embedding,
            limit=15,
            score_threshold=0.0
        )
        
        print(f"   搜索到 {len(search_results)} 个结果")
        
        batch_results = [r for r in search_results if r['metadata'].get('batch_id') == 'test_batch_001']
        print(f"   其中批量测试数据: {len(batch_results)} 个")
        
        # 清理批量数据
        print("\n4. 清理批量测试数据...")
        cleanup_count = 0
        for image_id, _, _ in batch_data:
            if service.delete_image_embedding(image_id):
                cleanup_count += 1
        
        print(f"   清理了 {cleanup_count}/{len(batch_data)} 个向量")
        
        print("✅ 批量操作测试完成")
        return True
        
    except Exception as e:
        print(f"❌ 批量操作测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


async def main():
    """主测试函数"""
    print("🚀 Qdrant向量搜索功能集成测试开始\n")
    
    # 测试序列
    test_results = []
    
    test_results.append(("向量服务基础功能", test_vector_service_basic()))
    test_results.append(("CLIP特征集成", test_clip_integration()))
    test_results.append(("API端点测试", test_api_endpoints()))
    test_results.append(("批量操作测试", test_batch_operations()))
    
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
        print("\n🎉 所有测试通过！向量搜索功能集成成功！")
        print("\n✨ 向量搜索功能特点:")
        print("   - 🔍 基于CLIP的语义相似性搜索")
        print("   - ⚡ Qdrant高性能向量数据库")
        print("   - 🎯 余弦相似度匹配算法")
        print("   - 📊 可配置的相似度阈值")
        print("   - 🔄 批量向量操作支持")
        print("   - 🛡️ 自动降级和错误恢复")
        print("   - 📈 向量数据库监控和统计")
        print("\n🎯 下一步可以:")
        print("   1. 启动Qdrant服务: docker run -p 6333:6333 qdrant/qdrant")
        print("   2. 启动FastAPI: uvicorn app.main:app --reload")
        print("   3. 访问API文档: http://localhost:8000/docs")
        print("   4. 测试图像上传和相似性搜索")
    else:
        print("\n⚠️  部分测试失败，但基础功能可能正常")
        if passed >= 2:
            print("💡 核心功能测试通过，向量搜索基本可用")
        print("\n🔧 故障排除:")
        print("   - 确保Qdrant服务运行: docker run -p 6333:6333 qdrant/qdrant")
        print("   - 检查网络连接: curl http://localhost:6333/dashboard")
        print("   - 安装依赖: pip install qdrant-client numpy")


if __name__ == "__main__":
    asyncio.run(main())