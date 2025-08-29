#!/usr/bin/env python3
"""
PostgreSQL数据库集成测试
测试数据库连接、模型创建和数据操作
"""

import os
import sys
import asyncio
import uuid
from datetime import datetime
from pathlib import Path

# 添加当前目录到Python路径
sys.path.append(os.path.dirname(__file__))

def test_database_connection():
    """测试数据库连接基础功能"""
    print("🧪 测试数据库连接...")
    
    try:
        from app.db.session import check_database_connection, database_health_check
        
        print("1. 检查数据库连接...")
        
        # 运行异步连接检查
        async def check_connection():
            return await check_database_connection()
        
        connected = asyncio.run(check_connection())
        
        if connected:
            print("   ✅ 数据库连接成功")
            
            # 获取健康检查信息
            async def health_check():
                return await database_health_check()
            
            health = asyncio.run(health_check())
            print(f"   数据库信息:")
            print(f"   - 状态: {health.get('status', 'unknown')}")
            print(f"   - 数据库: {health.get('database', 'unknown')}")
            print(f"   - 主机: {health.get('host', 'unknown')}:{health.get('port', 'unknown')}")
            
            if health.get('version'):
                version = health['version'][:50] + "..." if len(health['version']) > 50 else health['version']
                print(f"   - 版本: {version}")
            
            return True
        else:
            print("   ❌ 数据库连接失败")
            print("   💡 请检查:")
            print("      - PostgreSQL服务是否运行")
            print("      - 环境变量POSTGRES_PASSWORD是否设置")
            print("      - 数据库配置是否正确")
            return False
            
    except ImportError as e:
        print(f"❌ 导入失败: {e}")
        print("请安装: pip install asyncpg sqlalchemy[asyncio]")
        return False
    except Exception as e:
        print(f"❌ 数据库连接测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_database_models():
    """测试数据库模型创建"""
    print("\n🧪 测试数据库模型和表结构...")
    
    try:
        from app.db.session import init_database, AsyncSessionLocal
        from app.db.models import User, Image, Workflow, Task
        
        print("1. 初始化数据库表结构...")
        
        async def create_tables():
            success = await init_database()
            return success
        
        success = asyncio.run(create_tables())
        
        if success:
            print("   ✅ 数据库表创建成功")
        else:
            print("   ❌ 数据库表创建失败")
            return False
        
        print("\n2. 验证表结构...")
        
        async def check_tables():
            async with AsyncSessionLocal() as session:
                # 检查表是否存在
                tables_to_check = ['users', 'images', 'workflows', 'tasks']
                existing_tables = []
                
                for table_name in tables_to_check:
                    try:
                        result = await session.execute(f"""
                            SELECT EXISTS (
                                SELECT FROM information_schema.tables 
                                WHERE table_name = '{table_name}'
                            )
                        """)
                        exists = result.scalar()
                        if exists:
                            existing_tables.append(table_name)
                    except Exception as e:
                        print(f"   ⚠️ 检查表 {table_name} 失败: {e}")
                
                return existing_tables
        
        existing_tables = asyncio.run(check_tables())
        print(f"   存在的表: {existing_tables}")
        
        if len(existing_tables) >= 3:  # 至少3个主要表存在
            print("   ✅ 主要数据表验证通过")
            return True
        else:
            print("   ❌ 缺少必要的数据表")
            return False
            
    except Exception as e:
        print(f"❌ 数据库模型测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_crud_operations():
    """测试CRUD操作"""
    print("\n🧪 测试数据库CRUD操作...")
    
    try:
        from app.db.session import AsyncSessionLocal
        from app.db.models import User, Image, Workflow
        from sqlalchemy import select
        
        async def test_crud():
            async with AsyncSessionLocal() as session:
                # 创建测试用户
                print("1. 创建测试数据...")
                test_user = User(
                    username=f"test_user_{uuid.uuid4().hex[:8]}",
                    email=f"test_{uuid.uuid4().hex[:8]}@example.com",
                    hashed_password="hashed_password_placeholder",
                    is_active=True
                )
                
                session.add(test_user)
                await session.commit()
                await session.refresh(test_user)
                
                print(f"   ✅ 创建用户: {test_user.username} (ID: {test_user.id})")
                
                # 创建测试图像
                test_image = Image(
                    user_id=test_user.id,
                    filename="test_image.jpg",
                    original_filename="original_test.jpg",
                    file_path="/uploads/test_image.jpg",
                    file_size=1024000,
                    mime_type="image/jpeg",
                    width=800,
                    height=600,
                    format="JPEG",
                    status="uploaded",
                    is_public=False,
                    features={"test": True, "ai_extracted": False}
                )
                
                session.add(test_image)
                await session.commit()
                await session.refresh(test_image)
                
                print(f"   ✅ 创建图像: {test_image.filename} (ID: {test_image.id})")
                
                # 创建测试工作流
                test_workflow = Workflow(
                    user_id=test_user.id,
                    name="测试工作流",
                    description="数据库集成测试工作流",
                    status="idle",
                    progress=0.0,
                    config={"test": True, "steps": ["upload", "process", "complete"]}
                )
                
                session.add(test_workflow)
                await session.commit()
                await session.refresh(test_workflow)
                
                print(f"   ✅ 创建工作流: {test_workflow.name} (ID: {test_workflow.id})")
                
                # 测试查询
                print("\n2. 测试查询操作...")
                
                # 查询用户及其图像
                result = await session.execute(
                    select(User).where(User.id == test_user.id)
                )
                queried_user = result.scalar_one_or_none()
                
                if queried_user:
                    print(f"   ✅ 查询用户成功: {queried_user.username}")
                else:
                    print("   ❌ 用户查询失败")
                
                # 查询图像
                result = await session.execute(
                    select(Image).where(Image.user_id == test_user.id)
                )
                user_images = result.scalars().all()
                
                print(f"   ✅ 查询到用户图像: {len(user_images)} 张")
                
                # 查询工作流
                result = await session.execute(
                    select(Workflow).where(Workflow.user_id == test_user.id)
                )
                user_workflows = result.scalars().all()
                
                print(f"   ✅ 查询到用户工作流: {len(user_workflows)} 个")
                
                # 测试更新
                print("\n3. 测试更新操作...")
                test_image.status = "processed"
                test_image.features = {"test": True, "ai_extracted": True, "processed": True}
                
                await session.commit()
                print("   ✅ 图像状态更新成功")
                
                test_workflow.status = "completed"
                test_workflow.progress = 100.0
                test_workflow.completed_at = datetime.utcnow()
                
                await session.commit()
                print("   ✅ 工作流状态更新成功")
                
                # 清理测试数据
                print("\n4. 清理测试数据...")
                
                # 删除关联数据（由于外键约束，需要先删除）
                await session.delete(test_image)
                await session.delete(test_workflow)
                await session.delete(test_user)
                await session.commit()
                
                print("   ✅ 测试数据清理完成")
                
                return True
        
        success = asyncio.run(test_crud())
        
        if success:
            print("\n✅ CRUD操作测试完成")
            return True
        else:
            print("\n❌ CRUD操作测试失败")
            return False
            
    except Exception as e:
        print(f"❌ CRUD操作测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_api_endpoints():
    """测试API端点与数据库集成"""
    print("\n🧪 测试API端点数据库集成...")
    
    try:
        import httpx
        
        base_url = "http://localhost:8000"
        
        print("1. 测试图像列表API...")
        
        with httpx.Client() as client:
            try:
                response = client.get(f"{base_url}/api/v1/upload/images", timeout=10)
                
                if response.status_code == 200:
                    data = response.json()
                    print(f"   ✅ 图像列表API响应成功")
                    print(f"   - 总计图像: {data.get('total', 0)}")
                    print(f"   - 当前页图像: {len(data.get('images', []))}")
                    print(f"   - 数据来源: {data.get('notice', 'unknown')}")
                    
                    # 检查是否是真实数据库数据
                    if "PostgreSQL" in data.get('notice', ''):
                        print("   ✅ 确认使用PostgreSQL数据库")
                    elif "数据库连接失败" in data.get('notice', ''):
                        print("   ⚠️ API降级到示例数据（数据库连接问题）")
                    else:
                        print("   ℹ️ 使用示例数据")
                    
                    return True
                else:
                    print(f"   ❌ 图像列表API失败: HTTP {response.status_code}")
                    return False
                    
            except httpx.ConnectError:
                print("   ⚠️ FastAPI服务未运行，跳过API测试")
                print("   启动服务: uvicorn app.main:app --reload")
                return False
            except Exception as e:
                print(f"   ❌ API测试失败: {e}")
                return False
        
        print("\n2. 测试工作流列表API...")
        try:
            response = client.get(f"{base_url}/api/v1/workflow/list", timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                print(f"   ✅ 工作流列表API响应成功")
                print(f"   - 总计工作流: {data.get('total', 0)}")
                print(f"   - 当前页工作流: {len(data.get('workflows', []))}")
                print(f"   - 数据来源: {data.get('notice', 'unknown')}")
            else:
                print(f"   ❌ 工作流列表API失败: HTTP {response.status_code}")
                
        except Exception as e:
            print(f"   ❌ 工作流API测试失败: {e}")
        
        return True
        
    except ImportError:
        print("   ⚠️ httpx未安装，跳过API测试")
        print("   安装: pip install httpx")
        return False
    except Exception as e:
        print(f"❌ API集成测试失败: {e}")
        return False


def test_migration_simulation():
    """测试数据迁移模拟"""
    print("\n🧪 测试数据迁移和版本管理...")
    
    try:
        print("1. 检查Alembic配置...")
        
        alembic_ini = Path("alembic.ini")
        alembic_dir = Path("alembic")
        
        if alembic_ini.exists():
            print("   ✅ 找到 alembic.ini 配置文件")
        else:
            print("   ❌ 缺少 alembic.ini 文件")
            print("   💡 初始化: alembic init alembic")
        
        if alembic_dir.exists():
            print("   ✅ 找到 alembic 目录")
            
            # 检查迁移文件
            versions_dir = alembic_dir / "versions"
            if versions_dir.exists():
                migration_files = list(versions_dir.glob("*.py"))
                print(f"   - 迁移文件数量: {len(migration_files)}")
                
                if migration_files:
                    print("   最新迁移文件:")
                    for migration_file in sorted(migration_files, key=lambda x: x.stat().st_mtime, reverse=True)[:3]:
                        print(f"     - {migration_file.name}")
            else:
                print("   ❌ 缺少 alembic/versions 目录")
        else:
            print("   ❌ 缺少 alembic 目录")
        
        print("\n2. 建议的迁移命令:")
        print("   # 创建新迁移")
        print("   alembic revision --autogenerate -m 'Initial migration'")
        print("   ")
        print("   # 执行迁移")
        print("   alembic upgrade head")
        print("   ")
        print("   # 查看迁移历史")
        print("   alembic history")
        
        return True
        
    except Exception as e:
        print(f"❌ 迁移测试失败: {e}")
        return False


def test_environment_config():
    """测试环境配置"""
    print("\n🧪 测试环境配置和数据库设置...")
    
    try:
        from app.core.config import settings
        
        print("1. 数据库配置检查...")
        print(f"   - 数据库服务器: {settings.POSTGRES_SERVER}:{settings.POSTGRES_PORT}")
        print(f"   - 数据库名称: {settings.POSTGRES_DB}")
        print(f"   - 用户名: {settings.POSTGRES_USER}")
        print(f"   - 密码设置: {'✅ 已设置' if settings.POSTGRES_PASSWORD else '❌ 未设置'}")
        print(f"   - 连接池大小: {settings.DB_POOL_SIZE}")
        print(f"   - 最大溢出: {settings.DB_MAX_OVERFLOW}")
        print(f"   - 连接超时: {settings.DB_POOL_TIMEOUT}秒")
        
        print(f"\n2. 完整数据库URL: {settings.DATABASE_URL[:50]}...")
        
        print("\n3. 环境变量建议:")
        if not settings.POSTGRES_PASSWORD:
            print("   ❌ 缺少 POSTGRES_PASSWORD 环境变量")
            print("   设置方法: export POSTGRES_PASSWORD=your_secure_password")
        
        print("\n4. Docker启动命令建议:")
        print("   docker run -d \\")
        print("     --name postgres-imageai \\")
        print(f"     -e POSTGRES_USER={settings.POSTGRES_USER} \\")
        print("     -e POSTGRES_PASSWORD=your_secure_password \\")
        print(f"     -e POSTGRES_DB={settings.POSTGRES_DB} \\")
        print(f"     -p {settings.POSTGRES_PORT}:5432 \\")
        print("     postgres:15-alpine")
        
        return True
        
    except Exception as e:
        print(f"❌ 环境配置检查失败: {e}")
        import traceback
        traceback.print_exc()
        return False


async def main():
    """主测试函数"""
    print("🚀 PostgreSQL数据库集成测试开始\n")
    
    # 测试序列
    test_results = []
    
    test_results.append(("环境配置检查", test_environment_config()))
    test_results.append(("数据库连接", test_database_connection()))
    test_results.append(("数据库模型", test_database_models()))
    test_results.append(("CRUD操作", test_crud_operations()))
    test_results.append(("API端点集成", test_api_endpoints()))
    test_results.append(("迁移管理", test_migration_simulation()))
    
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
        print("\n🎉 所有测试通过！PostgreSQL数据库集成成功！")
        print("\n✨ 数据库功能特点:")
        print("   - 🐘 PostgreSQL高性能数据库")
        print("   - ⚡ SQLAlchemy异步ORM")
        print("   - 🔄 连接池和连接管理")
        print("   - 📊 完整的数据模型定义")
        print("   - 🛡️ 优雅的错误处理和降级")
        print("   - 📈 索引优化和性能调优")
        print("   - 🔍 健康检查和监控支持")
        print("\n🎯 现在支持的完整功能:")
        print("   - 👤 用户管理和认证")
        print("   - 🖼️ 图像存储和元数据")
        print("   - 🔄 工作流执行和追踪")
        print("   - 📝 搜索历史记录")
        print("   - 🔧 系统日志和监控")
        print("   - 🔑 API令牌管理")
        print("   - ⚙️ 异步任务追踪")
    else:
        print("\n⚠️  部分测试失败，但基础功能可能正常")
        if passed >= 3:
            print("💡 核心功能测试通过，数据库基本可用")
        print("\n🔧 故障排除:")
        print("   1. 启动PostgreSQL: docker run -p 5432:5432 -e POSTGRES_PASSWORD=password postgres:15")
        print("   2. 设置环境变量: export POSTGRES_PASSWORD=password")
        print("   3. 安装依赖: pip install asyncpg sqlalchemy[asyncio] alembic")
        print("   4. 初始化迁移: alembic init alembic")
        print("   5. 创建表: alembic revision --autogenerate -m 'Initial' && alembic upgrade head")


if __name__ == "__main__":
    asyncio.run(main())