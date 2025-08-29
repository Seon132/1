from datetime import datetime, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from sqlalchemy import select
from pydantic import BaseModel
from loguru import logger

from ..database import get_db
from ..auth import auth_manager, get_current_user
from ..models import User

router = APIRouter(prefix="/auth", tags=["认证"])

# Pydantic模型
class UserLogin(BaseModel):
    username: str
    password: str

class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int

class UserProfile(BaseModel):
    id: int
    username: str
    email: str
    full_name: Optional[str]
    role: str
    is_active: bool
    created_at: datetime
    
    class Config:
        from_attributes = True

@router.post("/login", response_model=Token)  
def login(
    user_data: UserLogin,
    request: Request,
    db = Depends(get_db)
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
        
        logger.info(f"用户登录: {user.username}")
        
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "expires_in": auth_manager.settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            "user": UserProfile.model_validate(user)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"用户登录失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="登录失败"
        )

@router.post("/logout")
def logout():
    """用户登出"""
    return {"message": "登出成功"}

@router.get("/me", response_model=UserProfile)
def get_current_user_profile(
    current_user: User = Depends(get_current_user)
):
    """获取当前用户信息"""
    return UserProfile.model_validate(current_user)