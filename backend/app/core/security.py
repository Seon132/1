"""
安全认证和授权模块
"""

from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import HTTPException, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from loguru import logger

from app.core.config import settings

# 密码加密上下文
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# JWT Bearer认证
security = HTTPBearer()


class SecurityManager:
    """安全管理器"""
    
    def __init__(self):
        self.secret_key = settings.SECRET_KEY
        self.algorithm = settings.ALGORITHM
        self.access_token_expire_minutes = settings.ACCESS_TOKEN_EXPIRE_MINUTES
    
    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """
        验证密码
        
        Args:
            plain_password: 明文密码
            hashed_password: 哈希密码
            
        Returns:
            验证结果
        """
        return pwd_context.verify(plain_password, hashed_password)
    
    def get_password_hash(self, password: str) -> str:
        """
        获取密码哈希
        
        Args:
            password: 明文密码
            
        Returns:
            哈希密码
        """
        return pwd_context.hash(password)
    
    def create_access_token(
        self,
        data: Dict[str, Any],
        expires_delta: Optional[timedelta] = None
    ) -> str:
        """
        创建访问令牌
        
        Args:
            data: 要编码的数据
            expires_delta: 过期时间增量
            
        Returns:
            JWT令牌
        """
        to_encode = data.copy()
        
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(minutes=self.access_token_expire_minutes)
        
        to_encode.update({"exp": expire})
        encoded_jwt = jwt.encode(to_encode, self.secret_key, algorithm=self.algorithm)
        
        return encoded_jwt
    
    def verify_token(self, token: str) -> Dict[str, Any]:
        """
        验证令牌
        
        Args:
            token: JWT令牌
            
        Returns:
            解码后的数据
            
        Raises:
            HTTPException: 令牌无效时
        """
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
            return payload
        except JWTError as e:
            logger.warning(f"JWT验证失败: {e}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="无效的认证凭据",
                headers={"WWW-Authenticate": "Bearer"},
            )
    
    def create_api_key(self, user_id: str, name: str) -> str:
        """
        创建API密钥
        
        Args:
            user_id: 用户ID
            name: API密钥名称
            
        Returns:
            API密钥
        """
        data = {
            "user_id": user_id,
            "name": name,
            "type": "api_key",
            "created_at": datetime.utcnow().isoformat(),
        }
        
        # API密钥不设置过期时间
        token = jwt.encode(data, self.secret_key, algorithm=self.algorithm)
        return token
    
    def verify_api_key(self, api_key: str) -> Dict[str, Any]:
        """
        验证API密钥
        
        Args:
            api_key: API密钥
            
        Returns:
            解码后的数据
            
        Raises:
            HTTPException: API密钥无效时
        """
        try:
            payload = jwt.decode(api_key, self.secret_key, algorithms=[self.algorithm])
            
            # 检查是否为API密钥类型
            if payload.get("type") != "api_key":
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="无效的API密钥",
                )
            
            return payload
        except JWTError as e:
            logger.warning(f"API密钥验证失败: {e}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="无效的API密钥",
            )


# 全局安全管理器实例
security_manager = SecurityManager()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> Dict[str, Any]:
    """
    获取当前用户（从JWT令牌）
    
    Args:
        credentials: HTTP认证凭据
        
    Returns:
        用户信息
    """
    token = credentials.credentials
    payload = security_manager.verify_token(token)
    
    # 检查令牌类型
    token_type = payload.get("type", "access_token")
    
    if token_type == "api_key":
        # API密钥认证
        return {
            "user_id": payload.get("user_id"),
            "auth_type": "api_key",
            "api_key_name": payload.get("name"),
        }
    else:
        # 访问令牌认证
        user_id = payload.get("sub")
        if user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="无效的认证凭据",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        return {
            "user_id": user_id,
            "auth_type": "access_token",
        }


async def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)
) -> Optional[Dict[str, Any]]:
    """
    获取可选的当前用户（允许匿名访问）
    
    Args:
        credentials: HTTP认证凭据
        
    Returns:
        用户信息或None
    """
    if not credentials:
        return None
    
    try:
        return await get_current_user(credentials)
    except HTTPException:
        return None


def require_permissions(*permissions: str):
    """
    权限装饰器
    
    Args:
        permissions: 所需权限列表
        
    Returns:
        依赖函数
    """
    async def permission_checker(
        current_user: Dict[str, Any] = Depends(get_current_user)
    ) -> Dict[str, Any]:
        # 这里可以实现更复杂的权限检查逻辑
        # 目前简单返回用户信息
        return current_user
    
    return permission_checker


def generate_session_id() -> str:
    """
    生成会话ID
    
    Returns:
        会话ID
    """
    import uuid
    return str(uuid.uuid4())


def validate_password_strength(password: str) -> bool:
    """
    验证密码强度
    
    Args:
        password: 密码
        
    Returns:
        是否符合强度要求
    """
    if len(password) < 8:
        return False
    
    has_upper = any(c.isupper() for c in password)
    has_lower = any(c.islower() for c in password)
    has_digit = any(c.isdigit() for c in password)
    has_special = any(c in "!@#$%^&*()_+-=[]{}|;:,.<>?" for c in password)
    
    return sum([has_upper, has_lower, has_digit, has_special]) >= 3


def sanitize_input(text: str) -> str:
    """
    清理输入文本
    
    Args:
        text: 输入文本
        
    Returns:
        清理后的文本
    """
    import html
    import re
    
    # HTML转义
    text = html.escape(text)
    
    # 移除潜在的脚本标签
    text = re.sub(r'<script.*?</script>', '', text, flags=re.IGNORECASE | re.DOTALL)
    
    # 移除其他危险标签
    dangerous_tags = ['iframe', 'object', 'embed', 'form', 'input']
    for tag in dangerous_tags:
        text = re.sub(f'<{tag}.*?</{tag}>', '', text, flags=re.IGNORECASE | re.DOTALL)
        text = re.sub(f'<{tag}.*?>', '', text, flags=re.IGNORECASE)
    
    return text.strip()