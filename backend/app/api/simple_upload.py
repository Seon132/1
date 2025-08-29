"""
简化文件上传API - 无需认证
"""

from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from fastapi.responses import JSONResponse
from typing import Optional
from loguru import logger
import os
import uuid
from pathlib import Path
import shutil

router = APIRouter()

# 上传目录
UPLOAD_DIR = Path("./uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

@router.post("/upload")
def upload_file(
    file: UploadFile = File(..., description="上传文件"),
    description: Optional[str] = Form(None, description="文件描述"),
):
    """
    上传文件 - 无需认证
    
    - **file**: 要上传的文件
    - **description**: 文件描述（可选）
    """
    try:
        # 验证文件类型
        allowed_types = ["image/jpeg", "image/jpg", "image/png", "image/webp", "image/bmp"]
        if file.content_type not in allowed_types:
            raise HTTPException(
                status_code=400,
                detail=f"不支持的文件类型: {file.content_type}"
            )
        
        # 生成唯一文件名
        file_id = str(uuid.uuid4())
        file_extension = Path(file.filename).suffix.lower()
        new_filename = f"{file_id}{file_extension}"
        file_path = UPLOAD_DIR / new_filename
        
        # 保存文件
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        logger.info(f"文件上传成功: {new_filename}")
        
        return {
            "message": "文件上传成功",
            "file_id": file_id,
            "filename": new_filename,
            "original_filename": file.filename,
            "file_path": str(file_path),
            "file_size": file_path.stat().st_size,
            "content_type": file.content_type,
            "description": description,
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"文件上传失败: {e}")
        raise HTTPException(
            status_code=500,
            detail="文件上传失败"
        )

@router.get("/files")
def list_files():
    """列出所有已上传的文件"""
    try:
        files = []
        for file_path in UPLOAD_DIR.glob("*"):
            if file_path.is_file():
                files.append({
                    "filename": file_path.name,
                    "file_size": file_path.stat().st_size,
                    "upload_time": file_path.stat().st_mtime,
                })
        
        return {
            "files": files,
            "total": len(files)
        }
        
    except Exception as e:
        logger.error(f"获取文件列表失败: {e}")
        raise HTTPException(
            status_code=500,
            detail="获取文件列表失败"
        )