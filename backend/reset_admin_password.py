import asyncio
from passlib.context import CryptContext
from app.database import init_database, get_db
from app.models import User
from sqlalchemy import select

# 创建密码上下文
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

async def reset_admin_password():
    # 初始化数据库
    await init_database()
    
    # 获取数据库会话
    db_gen = get_db()
    db = await db_gen.__anext__()
    
    try:
        # 查找admin用户
        stmt = select(User).where(User.username == "admin")
        result = await db.execute(stmt)
        user = result.scalar_one_or_none()
        
        if user:
            print(f"找到用户: {user.username}")
            print(f"当前密码哈希: {user.hashed_password}")
            
            # 设置新密码
            new_password = "admin123"
            new_hash = pwd_context.hash(new_password)
            
            print(f"新密码: {new_password}")
            print(f"新密码哈希: {new_hash}")
            
            # 更新用户密码
            user.hashed_password = new_hash
            await db.commit()
            
            print("✅ admin密码已重置为: admin123")
            
            # 验证新密码
            is_valid = pwd_context.verify(new_password, new_hash)
            print(f"新密码验证结果: {is_valid}")
            
        else:
            print("❌ 未找到admin用户")
    except Exception as e:
        print(f"❌ 重置密码失败: {e}")
        await db.rollback()
    finally:
        await db.close()

if __name__ == "__main__":
    asyncio.run(reset_admin_password())