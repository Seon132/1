from datetime import datetime, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from sqlalchemy import select
from pydantic import BaseModel, EmailStr, validator
from loguru import logger

from ..database import get_db
from ..auth import auth_manager, get_current_user, get_current_active_user, SecurityUtils
from ..models import User, UserRole

router = APIRouter(prefix="/auth", tags=["认证"])

# Pydantic模型
class UserRegister(BaseModel):
    username: str
    email: EmailStr
    password: str
    full_name: Optional[str] = None
    
    @validator('username')
    def validate_username(cls, v):
        if len(v) < 3 or len(v) > 50:
            raise ValueError('用户名长度必须在3-50个字符之间')
        if not v.isalnum() and '_' not in v:
            raise ValueError('用户名只能包含字母、数字和下划线')
        return v
        
    @validator('password')
    def validate_password(cls, v):
        validation = SecurityUtils.validate_password_strength(v)
        if not validation['is_valid']:
            raise ValueError(f"密码强度不足: {', '.join(validation['issues'])}")
        return v

class UserLogin(BaseModel):
    username: str
    password: str

class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int

class TokenRefresh(BaseModel):
    refresh_token: str

class PasswordReset(BaseModel):
    token: str
    new_password: str
    
    @validator('new_password')
    def validate_password(cls, v):
        validation = SecurityUtils.validate_password_strength(v)
        if not validation['is_valid']:
            raise ValueError(f"密码强度不足: {', '.join(validation['issues'])}")
        return v

class PasswordResetRequest(BaseModel):
    email: EmailStr

class UserProfile(BaseModel):
    id: int
    username: str
    email: str
    full_name: Optional[str]
    avatar_url: Optional[str]
    role: str
    is_active: bool
    is_verified: bool
    last_login: Optional[datetime]
    created_at: datetime
    
    class Config:
        from_attributes = True

class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    avatar_url: Optional[str] = None
    
class PasswordChange(BaseModel):
    current_password: str
    new_password: str
    
    @validator('new_password')
    def validate_password(cls, v):
        validation = SecurityUtils.validate_password_strength(v)
        if not validation['is_valid']:
            raise ValueError(f"密码强度不足: {', '.join(validation['issues'])}")
        return v

@router.post("/register", response_model=UserProfile, status_code=status.HTTP_201_CREATED)
def register(
    user_data: UserRegister,
    request: Request,
    db: Session = Depends(get_db)
):
    """用户注册"""
    try:
        # 检查用户名是否已存在
        stmt = select(User).where(User.username == user_data.username)
        result = db.execute(stmt)
        if result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="用户名已存在"
            )
            
        # 检查邮箱是否已存在
        stmt = select(User).where(User.email == user_data.email)
        result = db.execute(stmt)
        if result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="邮箱已被注册"
            )
            
        # 创建新用户
        hashed_password = auth_manager.get_password_hash(user_data.password)
        new_user = User(
            username=user_data.username,
            email=user_data.email,
            hashed_password=hashed_password,
            full_name=user_data.full_name,
            role=UserRole.USER.value
        )
        
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
        
        logger.info(f"新用户注册: {new_user.username} ({new_user.email})")
        
        return UserProfile.from_orm(new_user)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"用户注册失败: {e}")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="注册失败"
        )

@router.post("/login", response_model=Token)
def login(
    user_data: UserLogin,
    request: Request,
    db: Session = Depends(get_db)
):
    """用户登录"""
    try:
        # 认证用户
        user = auth_manager.authenticate_user(db, user_data.username, user_data.password)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="用户名或密码错误",
                headers={"WWW-Authenticate": "Bearer"},
            )
            
        # 创建令牌
        access_token_expires = timedelta(minutes=auth_manager.settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = auth_manager.create_access_token(
            data={"sub": str(user.id), "username": user.username, "role": user.role},
            expires_delta=access_token_expires
        )
        
        refresh_token = auth_manager.create_refresh_token(
            data={"sub": str(user.id), "username": user.username}
        )
        
        # 创建用户会话
        client_ip = request.client.host if request.client else "unknown"
        user_agent = request.headers.get("user-agent", "unknown")
        auth_manager.create_user_session(db, user, client_ip, user_agent)
        
        logger.info(f"用户登录: {user.username} from {client_ip}")
        
        return Token(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=auth_manager.settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"用户登录失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="登录失败"
        )

@router.post("/login/form", response_model=Token)
def login_form(
    form_data: OAuth2PasswordRequestForm = Depends(),
    request: Request = None,
    db: Session = Depends(get_db)
):
    """表单登录（OAuth2兼容）"""
    user_data = UserLogin(username=form_data.username, password=form_data.password)
    return login(user_data, request, db)

@router.post("/refresh", response_model=Token)
async def refresh_token(
    token_data: TokenRefresh,
    db: AsyncSession = Depends(get_db)
):
    """刷新令牌"""
    try:
        # 验证刷新令牌
        payload = auth_manager.verify_token(token_data.refresh_token, "refresh")
        user_id = payload.get("sub")
        
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="无效的刷新令牌"
            )
            
        # 获取用户信息
        stmt = select(User).where(User.id == user_id)
        result = await db.execute(stmt)
        user = result.scalar_one_or_none()
        
        if not user or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="用户不存在或已被禁用"
            )
            
        # 创建新的访问令牌
        access_token_expires = timedelta(minutes=auth_manager.settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = auth_manager.create_access_token(
            data={"sub": str(user.id), "username": user.username, "role": user.role},
            expires_delta=access_token_expires
        )
        
        # 创建新的刷新令牌
        new_refresh_token = auth_manager.create_refresh_token(
            data={"sub": str(user.id), "username": user.username}
        )
        
        return Token(
            access_token=access_token,
            refresh_token=new_refresh_token,
            expires_in=auth_manager.settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"令牌刷新失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="令牌刷新失败"
        )

@router.post("/logout")
async def logout(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """用户登出"""
    try:
        # 这里可以实现令牌黑名单或会话失效逻辑
        # 暂时只记录日志
        logger.info(f"用户登出: {current_user.username}")
        
        return {"message": "登出成功"}
        
    except Exception as e:
        logger.error(f"用户登出失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="登出失败"
        )

@router.get("/me", response_model=UserProfile)
async def get_current_user_profile(
    current_user: User = Depends(get_current_active_user)
):
    """获取当前用户信息"""
    return UserProfile.from_orm(current_user)

@router.put("/me", response_model=UserProfile)
async def update_current_user_profile(
    user_update: UserUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """更新当前用户信息"""
    try:
        # 更新用户信息
        if user_update.full_name is not None:
            current_user.full_name = user_update.full_name
        if user_update.avatar_url is not None:
            current_user.avatar_url = user_update.avatar_url
            
        await db.commit()
        await db.refresh(current_user)
        
        logger.info(f"用户信息更新: {current_user.username}")
        
        return UserProfile.from_orm(current_user)
        
    except Exception as e:
        logger.error(f"用户信息更新失败: {e}")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="更新失败"
        )

@router.post("/change-password")
async def change_password(
    password_data: PasswordChange,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """修改密码"""
    try:
        # 验证当前密码
        if not auth_manager.verify_password(password_data.current_password, current_user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="当前密码错误"
            )
            
        # 更新密码
        current_user.hashed_password = auth_manager.get_password_hash(password_data.new_password)
        await db.commit()
        
        logger.info(f"用户密码修改: {current_user.username}")
        
        return {"message": "密码修改成功"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"密码修改失败: {e}")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="密码修改失败"
        )

@router.post("/request-password-reset")
async def request_password_reset(
    reset_request: PasswordResetRequest,
    db: AsyncSession = Depends(get_db)
):
    """请求密码重置"""
    try:
        # 查找用户
        stmt = select(User).where(User.email == reset_request.email)
        result = await db.execute(stmt)
        user = result.scalar_one_or_none()
        
        if not user:
            # 为了安全，即使用户不存在也返回成功
            return {"message": "如果邮箱存在，重置链接已发送"}
            
        # 生成重置令牌
        reset_token = auth_manager.generate_password_reset_token(user.id)
        
        # 这里应该发送邮件，暂时只记录日志
        logger.info(f"密码重置请求: {user.email}, token: {reset_token}")
        
        # TODO: 发送重置邮件
        # await send_password_reset_email(user.email, reset_token)
        
        return {"message": "如果邮箱存在，重置链接已发送"}
        
    except Exception as e:
        logger.error(f"密码重置请求失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="请求失败"
        )

@router.post("/reset-password")
async def reset_password(
    reset_data: PasswordReset,
    db: AsyncSession = Depends(get_db)
):
    """重置密码"""
    try:
        # 验证重置令牌
        user_id = auth_manager.verify_password_reset_token(reset_data.token)
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="无效或过期的重置令牌"
            )
            
        # 获取用户
        stmt = select(User).where(User.id == user_id)
        result = await db.execute(stmt)
        user = result.scalar_one_or_none()
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="用户不存在"
            )
            
        # 更新密码
        user.hashed_password = auth_manager.get_password_hash(reset_data.new_password)
        await db.commit()
        
        logger.info(f"密码重置成功: {user.username}")
        
        return {"message": "密码重置成功"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"密码重置失败: {e}")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="密码重置失败"
        )

@router.get("/verify-token")
async def verify_token(
    current_user: User = Depends(get_current_user)
):
    """验证令牌有效性"""
    return {
        "valid": True,
        "user_id": current_user.id,
        "username": current_user.username,
        "role": current_user.role
    }