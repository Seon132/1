from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, status
from typing import Optional
import os
import uuid
from pathlib import Path
from loguru import logger

from ..auth import get_current_active_user
from ..models import User

router = APIRouter(prefix="/test", tags=["测试"])

@router.post("/upload")
async def test_upload(
    file: UploadFile = File(...),
    title: Optional[str] = None,
    current_user: User = Depends(get_current_active_user)
):
    """简化的测试上传接口"""
    try:
        logger.info(f"开始处理上传: {file.filename}")
        
        # 检查文件类型
        allowed_extensions = ['jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp']
        if '.' not in file.filename or file.filename.rsplit('.', 1)[1].lower() not in allowed_extensions:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"不支持的文件类型"
            )
        
        # 读取文件内容
        content = await file.read()
        logger.info(f"文件大小: {len(content)} bytes")
        
        # 生成文件名
        file_extension = file.filename.rsplit('.', 1)[1].lower()
        unique_filename = f"{uuid.uuid4()}.{file_extension}"
        
        # 创建上传目录
        upload_dir = Path("./uploads") / str(current_user.id)
        upload_dir.mkdir(parents=True, exist_ok=True)
        
        # 保存文件
        file_path = upload_dir / unique_filename
        with open(file_path, 'wb') as f:
            f.write(content)
        
        logger.info(f"文件已保存: {file_path}")
        
        return {
            "success": True,
            "filename": unique_filename,
            "original_filename": file.filename,
            "file_path": str(file_path),
            "file_size": len(content),
            "user": current_user.username,
            "title": title or file.filename
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"测试上传失败: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"上传失败: {str(e)}"
        )
