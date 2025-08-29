#!/usr/bin/env python3
"""
重置用户密码为复杂密码
"""
import sqlite3
from passlib.context import CryptContext
from datetime import datetime
import uuid

# 密码加密上下文
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def reset_users_with_complex_passwords():
    """重置用户密码为复杂密码"""
    
    # 复杂密码
    admin_password = "Admin2025!@#$"  # 管理员密码
    user_password = "User2025!@#$"   # 普通用户密码
    
    try:
        conn = sqlite3.connect('app.db')
        cursor = conn.cursor()
        
        # 生成密码哈希
        admin_password_hash = pwd_context.hash(admin_password)
        user_password_hash = pwd_context.hash(user_password)
        
        current_time = datetime.now().isoformat()
        
        # 删除现有用户（如果存在）
        cursor.execute("DELETE FROM users WHERE username IN ('admin', 'testuser')")
        
        # 创建管理员用户
        cursor.execute("""
            INSERT INTO users (
                username, email, hashed_password, full_name, 
                role, is_active, is_verified, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            'admin', 'admin@aiagent.com', admin_password_hash, 
            'System Administrator', 'admin', True, True, current_time, current_time
        ))
        
        # 创建测试用户
        cursor.execute("""
            INSERT INTO users (
                username, email, hashed_password, full_name, 
                role, is_active, is_verified, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            'testuser', 'testuser@aiagent.com', user_password_hash, 
            'Test User', 'user', True, True, current_time, current_time
        ))
        
        conn.commit()
        conn.close()
        
        print('✅ 用户密码重置成功！')
        print('=' * 50)
        print('🔐 新的登录凭据：')
        print(f'管理员账号: admin')
        print(f'管理员密码: {admin_password}')
        print()
        print(f'普通用户账号: testuser')
        print(f'普通用户密码: {user_password}')
        print('=' * 50)
        print('⚠️  请妥善保存这些密码，它们包含特殊字符以提高安全性')
        
        return {
            'admin': {'username': 'admin', 'password': admin_password},
            'user': {'username': 'testuser', 'password': user_password}
        }
        
    except Exception as e:
        print(f'❌ 重置密码时出错: {e}')
        return None

if __name__ == '__main__':
    reset_users_with_complex_passwords()