import asyncio
from passlib.context import CryptContext
from app.database import init_database, get_db
from app.models import User
from sqlalchemy import select

# 创建密码上下文
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

async def test_password():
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
            print(f"存储的密码哈希: {user.hashed_password}")
            
            # 测试密码验证
            test_password = "admin123"
            print(f"测试密码: {test_password}")
            
            try:
                is_valid = pwd_context.verify(test_password, user.hashed_password)
                print(f"密码验证结果: {is_valid}")
            except Exception as e:
                print(f"密码验证错误: {e}")
                
            # 生成新的密码哈希进行对比
            try:
                new_hash = pwd_context.hash(test_password)
                print(f"新生成的哈希: {new_hash}")
                
                # 验证新哈希
                new_verify = pwd_context.verify(test_password, new_hash)
                print(f"新哈希验证结果: {new_verify}")
            except Exception as e:
                print(f"生成新哈希错误: {e}")
        else:
            print("未找到admin用户")
    finally:
        await db.close()

if __name__ == "__main__":
    asyncio.run(test_password())