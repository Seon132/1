import sqlite3
from passlib.context import CryptContext
from datetime import datetime
import uuid

# 密码加密上下文
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def create_test_users():
    try:
        conn = sqlite3.connect('app.db')
        cursor = conn.cursor()
        
        # 生成密码哈希
        admin_password_hash = pwd_context.hash('admin123')
        test_password_hash = pwd_context.hash('test123')
        
        # 生成UUID
        admin_id = str(uuid.uuid4())
        test_id = str(uuid.uuid4())
        
        current_time = datetime.utcnow().isoformat()
        
        # 创建管理员用户
        cursor.execute("""
            INSERT OR REPLACE INTO users (
                username, email, hashed_password, full_name, 
                role, is_active, is_verified, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            'admin', 'admin@example.com', admin_password_hash, 
            'System Administrator', 'admin', True, True, current_time, current_time
        ))
        
        # 创建测试用户
        cursor.execute("""
            INSERT OR REPLACE INTO users (
                username, email, hashed_password, full_name, 
                role, is_active, is_verified, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            'testuser', 'test@example.com', test_password_hash, 
            'Test User', 'user', True, True, current_time, current_time
        ))
        
        conn.commit()
        conn.close()
        
        print('用户创建成功！')
        print('管理员账号: admin / admin123')
        print('测试账号: testuser / test123')
        
    except Exception as e:
        print(f'创建用户时出错: {e}')

if __name__ == '__main__':
    create_test_users()