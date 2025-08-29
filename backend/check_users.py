#!/usr/bin/env python3
"""检查数据库中的用户信息"""

import asyncio
import sys
import os

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db, init_database
from app.models import User
from app.auth import SecurityUtils

async def check_users():
    """检查数据库中的用户信息"""
    try:
        # 初始化数据库
        await init_database()
        
        # 获取数据库会话
        async for session in get_db():
            # 查询所有用户
            result = await session.execute(select(User))
            users = result.scalars().all()
            
            print(f"数据库中共有 {len(users)} 个用户:")
            print("-" * 80)
            
            for user in users:
                print(f"ID: {user.id}")
                print(f"用户名: {user.username}")
                print(f"邮箱: {user.email}")
                print(f"全名: {user.full_name}")
                print(f"角色: {user.role}")
                print(f"是否激活: {user.is_active}")
                print(f"是否验证: {user.is_verified}")
                print(f"创建时间: {user.created_at}")
                print(f"最后登录: {user.last_login}")
                print(f"密码哈希: {user.hashed_password[:50]}...")
                print("-" * 80)
            
            # 如果没有用户，创建默认管理员用户
            if len(users) == 0:
                print("没有找到用户，创建默认管理员用户...")
                
                # 创建管理员用户
                admin_user = User(
                    username="admin",
                    email="admin@example.com",
                    hashed_password=SecurityUtils.hash_password("admin123"),
                    full_name="系统管理员",
                    role="admin",
                    is_active=True,
                    is_verified=True
                )
                
                session.add(admin_user)
                await session.commit()
                await session.refresh(admin_user)
                
                print(f"已创建管理员用户: {admin_user.username}")
                print(f"密码: admin123")
                print(f"用户ID: {admin_user.id}")
            
            break  # 退出async for循环
            
    except Exception as e:
        print(f"检查用户时出错: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(check_users())