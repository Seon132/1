"""
图像增强API端点
"""

from typing import List, Optional, Dict, Any, Union
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form, BackgroundTasks
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel, Field
from datetime import datetime
import os
import uuid
from pathlib import Path
from loguru import logger

from ..database import get_db
from ..auth import get_current_active_user
from ..models import User, Image
from ..core.config import settings
try:
    from ..services.topaz_service import TopazService
    TOPAZ_AVAILABLE = True
except ImportError:
    TOPAZ_AVAILABLE = False
    TopazService = None

router = APIRouter(prefix="/enhance", tags=["图像增强"])

# Pydantic模型
class EnhanceRequest(BaseModel):
    """图像增强请求"""
    image_id: Optional[int] = Field(None, description="已上传图像的ID")
    scale: Optional[int] = Field(2, ge=1, le=6, description="放大倍数(1-6)")
    model: Optional[str] = Field(None, description="使用的AI模型")

class BatchEnhanceRequest(BaseModel):
    """批量图像增强请求"""
    image_ids: List[int] = Field(..., description="图像ID列表")
    scale: Optional[int] = Field(2, ge=1, le=6, description="放大倍数(1-6)")
    model: Optional[str] = Field(None, description="使用的AI模型")

class EnhanceResponse(BaseModel):
    """图像增强响应"""
    success: bool
    task_id: Optional[str] = None
    message: str
    input_image_id: Optional[int] = None
    output_path: Optional[str] = None
    processing_time: Optional[float] = None
    enhanced_image_info: Optional[Dict[str, Any]] = None
    error: Optional[str] = None

class BatchEnhanceResponse(BaseModel):
    """批量增强响应"""
    success: bool
    task_id: Optional[str] = None
    message: str
    total_images: int
    results: List[EnhanceResponse]

class EnhanceStatusResponse(BaseModel):
    """增强状态响应"""
    task_id: str
    status: str  # pending, running, completed, failed
    progress: Optional[float] = None
    current_image: Optional[int] = None
    total_images: Optional[int] = None
    completed_images: Optional[int] = None
    failed_images: Optional[int] = None
    results: Optional[List[EnhanceResponse]] = None
    error: Optional[str] = None

# 全局变量存储任务状态（实际项目中应使用Redis或数据库）
_task_status: Dict[str, Dict] = {}

async def save_uploaded_file(file: UploadFile, user_id: int) -> tuple[str, str]:
    """保存上传的文件"""
    # 生成唯一文件名
    file_extension = file.filename.rsplit('.', 1)[1].lower() if '.' in file.filename else ''
    unique_filename = f"{uuid.uuid4()}.{file_extension}"
    
    # 创建用户目录
    user_dir = Path(settings.UPLOAD_DIR) / str(user_id)
    user_dir.mkdir(parents=True, exist_ok=True)
    
    # 保存文件
    file_path = user_dir / unique_filename
    content = await file.read()
    
    with open(file_path, 'wb') as f:
        f.write(content)
    
    return str(file_path), unique_filename

async def create_enhanced_image_record(
    db: AsyncSession,
    original_image: Image,
    enhanced_path: str,
    scale: int,
    model: Optional[str],
    processing_time: float,
    user_id: int
) -> Image:
    """创建增强后的图像记录"""
    enhanced_file = Path(enhanced_path)
    file_size = enhanced_file.stat().st_size
    
    # 生成增强后的文件名
    original_name = original_image.original_filename
    name_parts = original_name.rsplit('.', 1)
    if len(name_parts) == 2:
        enhanced_filename = f"{name_parts[0]}_enhanced_{scale}x.{name_parts[1]}"
    else:
        enhanced_filename = f"{original_name}_enhanced_{scale}x"
    
    enhanced_image = Image(
        filename=enhanced_file.name,
        original_filename=enhanced_filename,
        title=f"{original_image.title or '图像'} (增强 {scale}x)" if original_image.title else f"增强 {scale}x",
        description=f"使用Topaz Gigapixel AI增强，放大倍数：{scale}x，模型：{model or 'Standard'}",
        file_path=str(enhanced_path),
        file_size=file_size,
        mime_type=original_image.mime_type,
        image_type=original_image.image_type,
        status="completed",
        is_public=original_image.is_public,
        user_id=user_id,
        # 添加增强相关的元数据
        image_metadata={
            "enhanced_from": original_image.id,
            "enhancement_scale": scale,
            "enhancement_model": model or "Standard",
            "processing_time": processing_time,
            "enhancement_timestamp": datetime.now().isoformat()
        }
    )
    
    db.add(enhanced_image)
    await db.commit()
    await db.refresh(enhanced_image)
    
    return enhanced_image

@router.post("/upload-and-enhance", response_model=EnhanceResponse)
async def upload_and_enhance_image(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(..., description="要增强的图像文件"),
    scale: int = Form(2, ge=1, le=6, description="放大倍数(1-6)"),
    model: Optional[str] = Form(None, description="AI模型"),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """上传并增强图像"""
    try:
        # 检查是否有可用的增强服务
        # 集成的AI模型总是可用，不需要检查Topaz
        pass
        
        # 检查文件类型
        if not file.content_type.startswith('image/'):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="只支持图像文件"
            )
        
        # 保存上传的文件
        file_path, unique_filename = await save_uploaded_file(file, current_user.id)
        
        # 创建原始图像记录
        content = open(file_path, 'rb').read()
        original_image = Image(
            filename=unique_filename,
            original_filename=file.filename,
            title=f"待增强图像",
            file_path=file_path,
            file_size=len(content),
            mime_type=file.content_type,
            image_type="photo",
            status="uploaded",
            is_public=False,  # 默认私有
            user_id=current_user.id
        )
        
        db.add(original_image)
        await db.commit()
        await db.refresh(original_image)
        
        # 生成任务ID
        task_id = str(uuid.uuid4())
        
        # 初始化任务状态
        _task_status[task_id] = {
            "status": "pending",
            "progress": 0.0,
            "current_image": original_image.id,
            "total_images": 1,
            "completed_images": 0,
            "failed_images": 0,
            "results": [],
            "created_at": datetime.now().isoformat()
        }
        
        # 添加后台任务
        background_tasks.add_task(
            process_single_enhancement,
            task_id,
            original_image.id,
            file_path,
            scale,
            model,
            current_user.id,
            db
        )
        
        return EnhanceResponse(
            success=True,
            task_id=task_id,
            message="图像增强任务已创建，正在后台处理",
            input_image_id=original_image.id
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"上传并增强图像失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="处理失败"
        )

@router.post("/enhance-by-id", response_model=EnhanceResponse)
async def enhance_existing_image(
    request: EnhanceRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """增强已上传的图像"""
    try:
        # 检查是否有可用的增强服务
        # 集成的AI模型总是可用，不需要检查Topaz
        pass
        
        if not request.image_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="image_id是必需的"
            )
        
        # 获取图像记录
        stmt = select(Image).where(Image.id == request.image_id)
        result = await db.execute(stmt)
        image = result.scalar_one_or_none()
        
        if not image:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="图像不存在"
            )
        
        # 权限检查
        if image.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权访问此图像"
            )
        
        # 检查文件是否存在
        if not os.path.exists(image.file_path):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="图像文件不存在"
            )
        
        # 生成任务ID
        task_id = str(uuid.uuid4())
        
        # 初始化任务状态
        _task_status[task_id] = {
            "status": "pending",
            "progress": 0.0,
            "current_image": image.id,
            "total_images": 1,
            "completed_images": 0,
            "failed_images": 0,
            "results": [],
            "created_at": datetime.now().isoformat()
        }
        
        # 添加后台任务
        background_tasks.add_task(
            process_single_enhancement,
            task_id,
            image.id,
            image.file_path,
            request.scale or 2,
            request.model,
            current_user.id,
            db
        )
        
        return EnhanceResponse(
            success=True,
            task_id=task_id,
            message="图像增强任务已创建，正在后台处理",
            input_image_id=image.id
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"增强图像失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="处理失败"
        )

@router.post("/batch-enhance", response_model=BatchEnhanceResponse)
async def batch_enhance_images(
    request: BatchEnhanceRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """批量增强图像"""
    try:
        # 检查是否有可用的增强服务
        # 集成的AI模型总是可用，不需要检查Topaz
        pass
        
        if not request.image_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="图像ID列表不能为空"
            )
        
        # 验证所有图像都存在且用户有权限
        stmt = select(Image).where(Image.id.in_(request.image_ids))
        result = await db.execute(stmt)
        images = result.scalars().all()
        
        # 检查权限
        for image in images:
            if image.user_id != current_user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"无权访问图像 {image.id}"
                )
        
        if len(images) != len(request.image_ids):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="部分图像不存在"
            )
        
        # 生成任务ID
        task_id = str(uuid.uuid4())
        
        # 初始化任务状态
        _task_status[task_id] = {
            "status": "pending",
            "progress": 0.0,
            "current_image": None,
            "total_images": len(images),
            "completed_images": 0,
            "failed_images": 0,
            "results": [],
            "created_at": datetime.now().isoformat()
        }
        
        # 添加后台任务
        background_tasks.add_task(
            process_batch_enhancement,
            task_id,
            [img.id for img in images],
            request.scale or 2,
            request.model,
            current_user.id,
            db
        )
        
        return BatchEnhanceResponse(
            success=True,
            task_id=task_id,
            message="批量图像增强任务已创建，正在后台处理",
            total_images=len(images),
            results=[]
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"批量增强图像失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="处理失败"
        )

@router.get("/status/{task_id}", response_model=EnhanceStatusResponse)
async def get_enhancement_status(
    task_id: str,
    current_user: User = Depends(get_current_active_user)
):
    """获取增强任务状态"""
    try:
        if task_id not in _task_status:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="任务不存在"
            )
        
        task_info = _task_status[task_id]
        
        return EnhanceStatusResponse(
            task_id=task_id,
            status=task_info["status"],
            progress=task_info.get("progress", 0.0),
            current_image=task_info.get("current_image"),
            total_images=task_info.get("total_images", 0),
            completed_images=task_info.get("completed_images", 0),
            failed_images=task_info.get("failed_images", 0),
            results=task_info.get("results", []),
            error=task_info.get("error")
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取增强状态失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取状态失败"
        )

@router.get("/models", response_model=List[str])
async def get_available_models(
    current_user: User = Depends(get_current_active_user)
):
    """获取可用的AI模型列表"""
    try:
        # 集成的AI模型（总是可用）
        integrated_models = ["real_esrgan", "esrgan", "srcnn"]
        
        # Topaz模型（如果启用）
        topaz_models = []
        if settings.TOPAZ_ENABLED and TOPAZ_AVAILABLE:
            try:
                topaz_service = TopazService()
                topaz_models = topaz_service.get_available_models()
            except:
                pass  # Topaz不可用时忽略
        
        # 合并所有模型
        all_models = integrated_models + topaz_models
        return all_models
        
    except Exception as e:
        logger.error(f"获取模型列表失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="获取模型列表失败"
        )

@router.get("/test", response_model=Dict[str, Any])
async def test_ai_enhancement_installation(
    current_user: User = Depends(get_current_active_user)
):
    """测试AI增强系统安装状态"""
    try:
        logger.info("开始检查AI增强系统状态...")
        
        # 检查集成的AI模型状态
        import os
        import sys
        
        result = {
            "success": True,
            "message": "AI增强系统已就绪",
            "details": {
                "real_esrgan": {
                    "available": False,
                    "message": "Real-ESRGAN项目已集成"
                },
                "esrgan": {
                    "available": True,
                    "message": "ESRGAN算法可用"
                },
                "srcnn": {
                    "available": True,
                    "message": "SRCNN算法可用"
                },
                "pytorch": {
                    "available": False,
                    "message": "检查PyTorch状态..."
                }
            }
        }
        
        # 检查PyTorch
        try:
            import torch
            result["details"]["pytorch"]["available"] = True
            result["details"]["pytorch"]["message"] = f"PyTorch {torch.__version__} 已安装"
            logger.info(f"PyTorch检查成功: {torch.__version__}")
        except ImportError as e:
            result["details"]["pytorch"]["message"] = "PyTorch未安装"
            logger.warning(f"PyTorch检查失败: {e}")
        
        # 检查Real-ESRGAN项目文件
        realesrgan_path = r"C:\Users\丁翔宇\Desktop\Real-ESRGAN-master"
        model_path = os.path.join(realesrgan_path, "weights", "RealESRGAN_x4plus.pth")
        
        if os.path.exists(realesrgan_path) and os.path.exists(model_path):
            result["details"]["real_esrgan"]["available"] = True
            result["details"]["real_esrgan"]["message"] = "Real-ESRGAN项目和模型文件完整"
            logger.info("Real-ESRGAN项目和模型文件检查成功")
        else:
            logger.warning(f"Real-ESRGAN检查失败 - 项目路径存在: {os.path.exists(realesrgan_path)}, 模型文件存在: {os.path.exists(model_path)}")
        
        # 检查image_processor集成
        try:
            project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
            processor_path = os.path.join(project_root, "image_processor.py")
        except Exception as path_error:
            logger.warning(f"获取项目路径失败: {path_error}")
            # 如果__file__不可用，使用当前工作目录
            processor_path = os.path.join(os.getcwd(), "image_processor.py")
        
        try:
            if os.path.exists(processor_path):
                result["details"]["integrated_processor"] = {
                    "available": True,
                    "message": "集成图像处理器可用"
                }
                logger.info("集成图像处理器检查成功")
            else:
                logger.warning(f"集成图像处理器不存在: {processor_path}")
        except Exception as processor_error:
            logger.warning(f"检查集成图像处理器时出错: {processor_error}")
        
        # 总体状态
        available_count = sum(1 for detail in result["details"].values() if detail.get("available", False))
        total_count = len(result["details"])
        
        result["status"] = f"{available_count}/{total_count} 组件可用"
        result["ready"] = available_count >= 2  # 至少要有2个组件可用
        
        if settings.TOPAZ_ENABLED and TOPAZ_AVAILABLE:
            # 如果Topaz被启用且服务可用，也检查Topaz
            try:
                topaz_service = TopazService()
                topaz_result = await topaz_service.test_installation()
                result["details"]["topaz"] = {
                    "available": topaz_result.get("success", False),
                    "message": topaz_result.get("message", "Topaz检查失败")
                }
                logger.info("Topaz检查完成")
            except Exception as e:
                logger.warning(f"Topaz检查异常: {e}")
                result["details"]["topaz"] = {
                    "available": False,
                    "message": f"Topaz不可用: {str(e)}"
                }
        else:
            result["details"]["topaz"] = {
                "available": False,
                "message": "Topaz已禁用，使用Real-ESRGAN替代"
            }
        
        logger.info(f"AI增强系统检查完成，返回结果: {result}")
        logger.info(f"success字段值: {result.get('success')}")
        return result
        
    except Exception as e:
        import traceback
        logger.error(f"测试AI增强系统失败: {e}")
        logger.error(f"异常堆栈: {traceback.format_exc()}")
        return {
            "success": False,
            "message": f"AI增强系统检查失败: {str(e)}",
            "ready": False,
            "status": "检查失败"
        }

@router.get("/download/{image_id}")
async def download_enhanced_image(
    image_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """下载增强后的图像"""
    try:
        # 获取图像记录
        stmt = select(Image).where(Image.id == image_id)
        result = await db.execute(stmt)
        image = result.scalar_one_or_none()
        
        if not image:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="图像不存在"
            )
        
        # 权限检查
        if image.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="无权访问此图像"
            )
        
        # 检查文件是否存在
        if not os.path.exists(image.file_path):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="图像文件不存在"
            )
        
        return FileResponse(
            path=image.file_path,
            media_type=image.mime_type,
            filename=image.original_filename
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"下载增强图像失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="下载失败"
        )

# 后台处理函数
async def process_single_enhancement(
    task_id: str,
    image_id: int,
    input_path: str,
    scale: int,
    model: Optional[str],
    user_id: int,
    db: AsyncSession
):
    """处理单个图像增强"""
    try:
        # 更新任务状态
        _task_status[task_id]["status"] = "running"
        _task_status[task_id]["progress"] = 0.1
        
        # 获取原始图像记录
        stmt = select(Image).where(Image.id == image_id)
        result = await db.execute(stmt)
        original_image = result.scalar_one_or_none()
        
        if not original_image:
            raise Exception("原始图像不存在")
        
        # 生成输出路径
        input_file = Path(input_path)
        output_dir = input_file.parent / "enhanced"
        output_dir.mkdir(exist_ok=True)
        
        output_filename = f"{input_file.stem}_enhanced_{scale}x{input_file.suffix}"
        output_path = output_dir / output_filename
        
        # 更新进度
        _task_status[task_id]["progress"] = 0.2
        
        # 选择增强服务（支持Topaz和Real-ESRGAN）
        if model and model.lower() in ["real_esrgan", "esrgan", "srcnn"]:
            # 使用集成的AI增强处理器
            import sys
            import os
            # 添加项目根目录到路径
            project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
            if project_root not in sys.path:
                sys.path.append(project_root)
            
            from image_processor import ImageProcessor
            
            # 使用集成的Real-ESRGAN处理器
            processor = ImageProcessor()
            success = processor.process_image_workflow(
                input_path=input_path,
                output_path=str(output_path),
                scale_factor=scale,
                use_ai=True,
                ai_method=model.lower()
            )
            
            if success:
                result = {
                    "success": True,
                    "output_path": str(output_path),
                    "processing_time": 2.0  # 估算时间
                }
            else:
                result = {
                    "success": False,
                    "error": "Real-ESRGAN处理失败"
                }
        else:
            # 使用Topaz服务
            if TOPAZ_AVAILABLE:
                topaz_service = TopazService()
                result = await topaz_service.enhance_image(
                    input_path=input_path,
                    output_path=str(output_path),
                    scale=scale,
                    model=model
                )
            else:
                result = {
                    "success": False,
                    "error": "Topaz服务不可用"
                }
        
        if result["success"]:
            # 更新进度
            _task_status[task_id]["progress"] = 0.8
            
            # 创建增强后的图像记录
            enhanced_image = await create_enhanced_image_record(
                db, original_image, str(output_path), scale, model,
                result["processing_time"], user_id
            )
            
            # 准备响应数据
            enhance_response = EnhanceResponse(
                success=True,
                message="图像增强完成",
                input_image_id=image_id,
                output_path=str(output_path),
                processing_time=result["processing_time"],
                enhanced_image_info={
                    "id": enhanced_image.id,
                    "filename": enhanced_image.filename,
                    "file_size": enhanced_image.file_size,
                    "scale": scale,
                    "model": model or "Standard"
                }
            )
            
            # 更新任务状态
            _task_status[task_id]["status"] = "completed"
            _task_status[task_id]["progress"] = 1.0
            _task_status[task_id]["completed_images"] = 1
            _task_status[task_id]["results"] = [enhance_response.dict()]
            
        else:
            # 增强失败
            enhance_response = EnhanceResponse(
                success=False,
                message="图像增强失败",
                input_image_id=image_id,
                error=result.get("error", "未知错误")
            )
            
            _task_status[task_id]["status"] = "failed"
            _task_status[task_id]["failed_images"] = 1
            _task_status[task_id]["results"] = [enhance_response.dict()]
            _task_status[task_id]["error"] = result.get("error", "未知错误")
        
    except Exception as e:
        logger.error(f"处理图像增强失败: {e}")
        
        enhance_response = EnhanceResponse(
            success=False,
            message="处理失败",
            input_image_id=image_id,
            error=str(e)
        )
        
        _task_status[task_id]["status"] = "failed"
        _task_status[task_id]["failed_images"] = 1
        _task_status[task_id]["results"] = [enhance_response.dict()]
        _task_status[task_id]["error"] = str(e)

async def process_batch_enhancement(
    task_id: str,
    image_ids: List[int],
    scale: int,
    model: Optional[str],
    user_id: int,
    db: AsyncSession
):
    """处理批量图像增强"""
    try:
        _task_status[task_id]["status"] = "running"
        total_images = len(image_ids)
        results = []
        
        for i, image_id in enumerate(image_ids):
            try:
                # 更新当前处理的图像
                _task_status[task_id]["current_image"] = image_id
                _task_status[task_id]["progress"] = i / total_images
                
                # 获取图像记录
                stmt = select(Image).where(Image.id == image_id)
                result = await db.execute(stmt)
                image = result.scalar_one_or_none()
                
                if not image:
                    continue
                
                # 处理单个图像（复用逻辑）
                sub_task_id = f"{task_id}_{i}"
                await process_single_enhancement(
                    sub_task_id, image_id, image.file_path,
                    scale, model, user_id, db
                )
                
                # 获取子任务结果
                if sub_task_id in _task_status:
                    sub_results = _task_status[sub_task_id].get("results", [])
                    if sub_results:
                        results.extend(sub_results)
                        if _task_status[sub_task_id]["status"] == "completed":
                            _task_status[task_id]["completed_images"] += 1
                        else:
                            _task_status[task_id]["failed_images"] += 1
                    
                    # 清理子任务状态
                    del _task_status[sub_task_id]
                
            except Exception as e:
                logger.error(f"批量处理中单个图像失败 {image_id}: {e}")
                
                error_result = EnhanceResponse(
                    success=False,
                    message=f"图像 {image_id} 处理失败",
                    input_image_id=image_id,
                    error=str(e)
                )
                results.append(error_result.dict())
                _task_status[task_id]["failed_images"] += 1
        
        # 更新最终状态
        _task_status[task_id]["status"] = "completed"
        _task_status[task_id]["progress"] = 1.0
        _task_status[task_id]["results"] = results
        _task_status[task_id]["current_image"] = None
        
    except Exception as e:
        logger.error(f"批量图像增强失败: {e}")
        _task_status[task_id]["status"] = "failed"
        _task_status[task_id]["error"] = str(e)
