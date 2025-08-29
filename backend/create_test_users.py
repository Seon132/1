#!/usr/bin/env python3
"""
创建测试用户
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.core.config import settings
from app.auth import auth_manager
from app.models import User, UserRole, Base

# 创建数据库引擎 - 使用SQLite临时代替
engine = create_engine("sqlite:///./test.db")
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def create_test_users():
    """创建测试用户"""
    
    # 创建所有表
    Base.metadata.create_all(bind=engine)
    
    db = SessionLocal()
    try:
        # 检查用户是否已存在
        existing_admin = db.query(User).filter(User.username == "admin").first()
        existing_test = db.query(User).filter(User.username == "testuser").first()
        
        if not existing_admin:
            # 创建管理员用户
            admin_user = User(
                username="admin",
                email="admin@example.com", 
                hashed_password=auth_manager.get_password_hash("Admin2025!@#$"),
                full_name="Administrator",
                role=UserRole.ADMIN.value,
                is_active=True,
                is_verified=True
            )
            db.add(admin_user)
            print("创建管理员用户: admin / Admin2025!@#$")
        else:
            print("管理员用户已存在")
            
        if not existing_test:
            # 创建测试用户
            test_user = User(
                username="testuser",
                email="test@example.com",
                hashed_password=auth_manager.get_password_hash("User2025!@#$"),
                full_name="Test User", 
                role=UserRole.USER.value,
                is_active=True,
                is_verified=True
            )
            db.add(test_user)
            print("创建测试用户: testuser / User2025!@#$")
        else:
            print("测试用户已存在")
            
        db.commit()
        
        # 验证用户创建
        users = db.query(User).all()
        print(f"数据库中共有 {len(users)} 个用户:")
        for user in users:
            print(f"  - {user.username} ({user.email}) - 角色: {user.role} - 活跃: {user.is_active}")
            
    except Exception as e:
        print(f"创建用户时发生错误: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    create_test_users()