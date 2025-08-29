from datetime import datetime, timedelta
from typing import Optional, Dict, Any, Union
from fastapi import HTTPException, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from passlib.context import CryptContext
from jose import JWTError, jwt
from sqlalchemy.orm import Session
from sqlalchemy import select
from loguru import logger
import secrets
import hashlib
from .core.config import get_settings
from .database import get_db
from .models import User, UserSession, UserRole

# 密码加密上下文
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# HTTP Bearer认证
security = HTTPBearer(auto_error=False)

class AuthManager:
    """认证管理器"""
    
    def __init__(self):
        self.settings = get_settings()
        
    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """验证密码"""
        try:
            return pwd_context.verify(plain_password, hashed_password)
        except Exception as e:
            logger.error(f"密码验证错误: {e}")
            return False
            
    def get_password_hash(self, password: str) -> str:
        """获取密码哈希"""
        return pwd_context.hash(password)
        
    def create_access_token(self, data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
        """创建访问令牌"""
        to_encode = data.copy()
        
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(minutes=self.settings.ACCESS_TOKEN_EXPIRE_MINUTES)
            
        to_encode.update({"exp": expire, "type": "access"})
        
        try:
            encoded_jwt = jwt.encode(
                to_encode, 
                self.settings.SECRET_KEY, 
                algorithm=self.settings.ALGORITHM
            )
            return encoded_jwt
        except Exception as e:
            logger.error(f"创建访问令牌失败: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="令牌创建失败"
            )
            
    def create_refresh_token(self, data: Dict[str, Any]) -> str:
        """创建刷新令牌"""
        to_encode = data.copy()
        expire = datetime.utcnow() + timedelta(days=self.settings.REFRESH_TOKEN_EXPIRE_DAYS)
        to_encode.update({"exp": expire, "type": "refresh"})
        
        try:
            encoded_jwt = jwt.encode(
                to_encode,
                self.settings.SECRET_KEY,
                algorithm=self.settings.ALGORITHM
            )
            return encoded_jwt
        except Exception as e:
            logger.error(f"创建刷新令牌失败: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="刷新令牌创建失败"
            )
            
    def verify_token(self, token: str, token_type: str = "access") -> Dict[str, Any]:
        """验证令牌"""
        try:
            payload = jwt.decode(
                token,
                self.settings.SECRET_KEY,
                algorithms=[self.settings.ALGORITHM]
            )
            
            # 检查令牌类型
            if payload.get("type") != token_type:
                raise JWTError("令牌类型不匹配")
                
            return payload
            
        except JWTError as e:
            logger.warning(f"令牌验证失败: {e}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="无效的令牌",
                headers={"WWW-Authenticate": "Bearer"},
            )
            
    def authenticate_user(self, db: Session, username: str, password: str) -> Optional[User]:
        """用户认证"""
        try:
            # 查找用户（支持用户名或邮箱登录）
            stmt = select(User).where(
                (User.username == username) | (User.email == username)
            )
            result = db.execute(stmt)
            user = result.scalar_one_or_none()
            
            if not user:
                return None
                
            if not user.is_active:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="用户账户已被禁用"
                )
                
            if not self.verify_password(password, user.hashed_password):
                return None
                
            # 更新最后登录时间
            user.last_login = datetime.utcnow()
            db.commit()
            
            return user
            
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"用户认证错误: {e}")
            return None
            
    def get_current_user(self, db: Session, token: str) -> User:
        """获取当前用户"""
        # 验证令牌
        payload = self.verify_token(token)
        user_id_str = payload.get("sub")
        
        if user_id_str is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="无效的令牌",
                headers={"WWW-Authenticate": "Bearer"},
            )
            
        try:
            user_id = int(user_id_str)
        except (ValueError, TypeError):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="无效的令牌",
                headers={"WWW-Authenticate": "Bearer"},
            )
            
        # 查找用户
        stmt = select(User).where(User.id == user_id)
        result = db.execute(stmt)
        user = result.scalar_one_or_none()
        
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="用户不存在",
                headers={"WWW-Authenticate": "Bearer"},
            )
            
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="用户账户已被禁用"
            )
            
        return user
        
    def create_user_session(self, db: Session, user: User, ip_address: str, user_agent: str) -> UserSession:
        """创建用户会话"""
        try:
            # 生成会话ID
            session_id = secrets.token_urlsafe(32)
            
            # 创建会话记录
            session = UserSession(
                session_id=session_id,
                user_id=user.id,
                ip_address=ip_address,
                user_agent=user_agent,
                expires_at=datetime.utcnow() + timedelta(days=self.settings.SESSION_EXPIRE_DAYS)
            )
            
            db.add(session)
            db.commit()
            db.refresh(session)
            
            return session
            
        except Exception as e:
            logger.error(f"创建用户会话失败: {e}")
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="会话创建失败"
            )
            
    def invalidate_user_session(self, db: Session, session_id: str):
        """使会话失效"""
        try:
            stmt = select(UserSession).where(UserSession.session_id == session_id)
            result = db.execute(stmt)
            session = result.scalar_one_or_none()
            
            if session:
                session.is_active = False
                db.commit()
                
        except Exception as e:
            logger.error(f"使会话失效失败: {e}")
            
    def cleanup_expired_sessions(self, db: Session):
        """清理过期会话"""
        try:
            from sqlalchemy import delete
            
            # 删除过期会话
            stmt = delete(UserSession).where(UserSession.expires_at < datetime.utcnow())
            db.execute(stmt)
            db.commit()
            
            logger.info("过期会话清理完成")
            
        except Exception as e:
            logger.error(f"清理过期会话失败: {e}")
            
    def generate_password_reset_token(self, user_id: int) -> str:
        """生成密码重置令牌"""
        data = {
            "sub": user_id,
            "type": "password_reset",
            "exp": datetime.utcnow() + timedelta(hours=1)  # 1小时有效期
        }
        
        return jwt.encode(
            data,
            self.settings.SECRET_KEY,
            algorithm=self.settings.ALGORITHM
        )
        
    def verify_password_reset_token(self, token: str) -> Optional[int]:
        """验证密码重置令牌"""
        try:
            payload = jwt.decode(
                token,
                self.settings.SECRET_KEY,
                algorithms=[self.settings.ALGORITHM]
            )
            
            if payload.get("type") != "password_reset":
                return None
                
            return payload.get("sub")
            
        except JWTError:
            return None

# 全局认证管理器实例
auth_manager = AuthManager()

# 依赖注入函数
def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: Session = Depends(get_db)
) -> User:
    """FastAPI依赖：获取当前用户"""
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="需要认证",
            headers={"WWW-Authenticate": "Bearer"},
        )
        
    return auth_manager.get_current_user(db, credentials.credentials)

def get_current_active_user(current_user: User = Depends(get_current_user)) -> User:
    """FastAPI依赖：获取当前活跃用户"""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="用户账户已被禁用"
        )
    return current_user

def get_current_admin_user(current_user: User = Depends(get_current_active_user)) -> User:
    """FastAPI依赖：获取当前管理员用户"""
    if current_user.role != UserRole.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="需要管理员权限"
        )
    return current_user

# 可选认证（不强制要求登录）
def get_current_user_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: Session = Depends(get_db)
) -> Optional[User]:
    """FastAPI依赖：获取当前用户（可选）"""
    if not credentials:
        return None
        
    try:
        return auth_manager.get_current_user(db, credentials.credentials)
    except HTTPException:
        return None

# 权限检查装饰器
def require_permissions(*required_roles: UserRole):
    """权限检查装饰器"""
    def decorator(func):
        async def wrapper(*args, **kwargs):
            # 从kwargs中获取current_user
            current_user = kwargs.get('current_user')
            if not current_user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="需要认证"
                )
                
            user_role = UserRole(current_user.role)
            if user_role not in required_roles and UserRole.ADMIN not in required_roles:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="权限不足"
                )
                
            return await func(*args, **kwargs)
        return wrapper
    return decorator

# 速率限制相关
class RateLimiter:
    """简单的速率限制器"""
    
    def __init__(self):
        self.requests = {}  # {ip: [(timestamp, count), ...]}
        self.window_size = 60  # 时间窗口（秒）
        self.max_requests = 100  # 最大请求数
        
    def is_allowed(self, identifier: str) -> bool:
        """检查是否允许请求"""
        now = datetime.utcnow().timestamp()
        
        # 清理过期记录
        if identifier in self.requests:
            self.requests[identifier] = [
                (ts, count) for ts, count in self.requests[identifier]
                if now - ts < self.window_size
            ]
        else:
            self.requests[identifier] = []
            
        # 计算当前窗口内的请求数
        current_requests = sum(count for _, count in self.requests[identifier])
        
        if current_requests >= self.max_requests:
            return False
            
        # 记录当前请求
        self.requests[identifier].append((now, 1))
        return True
        
    def get_remaining_requests(self, identifier: str) -> int:
        """获取剩余请求数"""
        now = datetime.utcnow().timestamp()
        
        if identifier not in self.requests:
            return self.max_requests
            
        # 清理过期记录
        self.requests[identifier] = [
            (ts, count) for ts, count in self.requests[identifier]
            if now - ts < self.window_size
        ]
        
        current_requests = sum(count for _, count in self.requests[identifier])
        return max(0, self.max_requests - current_requests)

# 全局速率限制器
rate_limiter = RateLimiter()

# 安全工具函数
class SecurityUtils:
    """安全工具类"""
    
    @staticmethod
    def generate_secure_token(length: int = 32) -> str:
        """生成安全令牌"""
        return secrets.token_urlsafe(length)
        
    @staticmethod
    def hash_string(text: str) -> str:
        """字符串哈希"""
        return hashlib.sha256(text.encode()).hexdigest()
        
    @staticmethod
    def validate_password_strength(password: str) -> Dict[str, Any]:
        """验证密码强度"""
        result = {
            "is_valid": True,
            "score": 0,
            "issues": []
        }
        
        # 长度检查
        if len(password) < 8:
            result["issues"].append("密码长度至少8位")
            result["is_valid"] = False
        else:
            result["score"] += 1
            
        # 包含大写字母
        if not any(c.isupper() for c in password):
            result["issues"].append("密码应包含大写字母")
        else:
            result["score"] += 1
            
        # 包含小写字母
        if not any(c.islower() for c in password):
            result["issues"].append("密码应包含小写字母")
        else:
            result["score"] += 1
            
        # 包含数字
        if not any(c.isdigit() for c in password):
            result["issues"].append("密码应包含数字")
        else:
            result["score"] += 1
            
        # 包含特殊字符
        special_chars = "!@#$%^&*()_+-=[]{}|;:,.<>?"
        if not any(c in special_chars for c in password):
            result["issues"].append("密码应包含特殊字符")
        else:
            result["score"] += 1
            
        # 最终验证
        if result["score"] < 3:
            result["is_valid"] = False
            
        return result
        
    @staticmethod
    def sanitize_input(text: str) -> str:
        """输入清理"""
        # 移除潜在的危险字符
        dangerous_chars = ['<', '>', '"', "'", '&', ';']
        for char in dangerous_chars:
            text = text.replace(char, '')
        return text.strip()