import sqlite3
import secrets
import string
from passlib.context import CryptContext
from datetime import datetime

# 密码加密上下文
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def generate_secure_password(length=16):
    """生成安全的随机密码"""
    # 确保密码包含大小写字母、数字和特殊字符
    lowercase = string.ascii_lowercase
    uppercase = string.ascii_uppercase
    digits = string.digits
    special_chars = "!@#$%^&*()_+-=[]{}|;:,.<>?"
    
    # 至少包含每种字符类型一个
    password = [
        secrets.choice(lowercase),
        secrets.choice(uppercase), 
        secrets.choice(digits),
        secrets.choice(special_chars)
    ]
    
    # 填充剩余长度
    all_chars = lowercase + uppercase + digits + special_chars
    for _ in range(length - 4):
        password.append(secrets.choice(all_chars))
    
    # 打乱顺序
    secrets.SystemRandom().shuffle(password)
    return ''.join(password)

def change_admin_password():
    """更改管理员密码"""
    try:
        # 生成新的强密码
        new_password = generate_secure_password(20)  # 20位强密码
        
        # 生成密码哈希
        password_hash = pwd_context.hash(new_password)
        
        # 连接数据库
        conn = sqlite3.connect('app.db')
        cursor = conn.cursor()
        
        # 更新管理员密码
        cursor.execute("""
            UPDATE users 
            SET hashed_password = ?, updated_at = ?
            WHERE username = 'admin'
        """, (password_hash, datetime.utcnow().isoformat()))
        
        # 检查是否更新成功
        if cursor.rowcount > 0:
            conn.commit()
            print("✅ 管理员密码更新成功！")
            print(f"🔐 新密码: {new_password}")
            print("\n⚠️  重要提醒：")
            print("1. 请立即保存这个新密码到安全的地方")
            print("2. 这个密码不会再次显示")
            print("3. 密码包含大小写字母、数字和特殊字符")
            print("4. 密码长度为20位，符合高安全标准")
            
            # 验证密码更新
            cursor.execute("SELECT username, email FROM users WHERE username = 'admin'")
            admin_info = cursor.fetchone()
            if admin_info:
                print(f"\n📋 管理员账号信息：")
                print(f"   用户名: {admin_info[0]}")
                print(f"   邮箱: {admin_info[1]}")
                print(f"   密码: {new_password}")
        else:
            print("❌ 未找到管理员账户，密码更新失败")
            
        conn.close()
        
    except Exception as e:
        print(f"❌ 更改密码时出错: {e}")

if __name__ == '__main__':
    print("🔄 正在更改管理员密码...")
    change_admin_password()
