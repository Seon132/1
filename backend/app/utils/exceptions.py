"""
自定义异常类
"""

from typing import Any, Dict, Optional


class APIException(Exception):
    """API基础异常类"""
    
    def __init__(
        self,
        message: str,
        status_code: int = 500,
        error_code: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        self.message = message
        self.status_code = status_code
        self.error_code = error_code or self.__class__.__name__
        self.details = details or {}
        super().__init__(self.message)


class ValidationError(APIException):
    """验证错误"""
    
    def __init__(
        self,
        message: str = "验证失败",
        field: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            status_code=400,
            error_code="VALIDATION_ERROR",
            details={"field": field, **(details or {})},
        )


class NotFoundError(APIException):
    """资源未找到错误"""
    
    def __init__(
        self,
        message: str = "资源未找到",
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
    ):
        super().__init__(
            message=message,
            status_code=404,
            error_code="NOT_FOUND_ERROR",
            details={"resource_type": resource_type, "resource_id": resource_id},
        )


class InvalidFileTypeError(APIException):
    """无效文件类型错误"""
    
    def __init__(
        self,
        message: str = "不支持的文件类型",
        file_type: Optional[str] = None,
        supported_types: Optional[list] = None,
    ):
        super().__init__(
            message=message,
            status_code=400,
            error_code="INVALID_FILE_TYPE",
            details={"file_type": file_type, "supported_types": supported_types},
        )


class FileSizeExceededError(APIException):
    """文件大小超限错误"""
    
    def __init__(
        self,
        message: str = "文件大小超过限制",
        file_size: Optional[int] = None,
        max_size: Optional[int] = None,
    ):
        super().__init__(
            message=message,
            status_code=413,
            error_code="FILE_SIZE_EXCEEDED",
            details={"file_size": file_size, "max_size": max_size},
        )


class ImageProcessingError(APIException):
    """图像处理错误"""
    
    def __init__(
        self,
        message: str = "图像处理失败",
        operation: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            status_code=500,
            error_code="IMAGE_PROCESSING_ERROR",
            details={"operation": operation, **(details or {})},
        )
        super().__init__(
            message=message,
            status_code=404,
            error_code="NOT_FOUND",
            details={
                "resource_type": resource_type,
                "resource_id": resource_id,
            },
        )


class PermissionError(APIException):
    """权限错误"""
    
    def __init__(
        self,
        message: str = "权限不足",
        required_permission: Optional[str] = None,
    ):
        super().__init__(
            message=message,
            status_code=403,
            error_code="PERMISSION_DENIED",
            details={"required_permission": required_permission},
        )


class AIProcessingError(APIException):
    """AI处理错误"""
    
    def __init__(
        self,
        message: str = "AI处理失败",
        processing_step: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            status_code=500,
            error_code="AI_PROCESSING_ERROR",
            details={
                "processing_step": processing_step,
                **(details or {}),
            },
        )


class ToolNotAvailableError(APIException):
    """工具不可用错误"""
    
    def __init__(
        self,
        message: str = "工具不可用",
        tool_name: Optional[str] = None,
        reason: Optional[str] = None,
    ):
        super().__init__(
            message=message,
            status_code=503,
            error_code="TOOL_NOT_AVAILABLE",
            details={
                "tool_name": tool_name,
                "reason": reason,
            },
        )


class ToolExecutionError(APIException):
    """工具执行错误"""
    
    def __init__(
        self,
        message: str = "工具执行失败",
        tool_name: Optional[str] = None,
        error_details: Optional[str] = None,
    ):
        super().__init__(
            message=message,
            status_code=500,
            error_code="TOOL_EXECUTION_ERROR",
            details={
                "tool_name": tool_name,
                "error_details": error_details,
            },
        )


class WorkflowError(APIException):
    """工作流错误"""
    
    def __init__(
        self,
        message: str = "工作流执行失败",
        workflow_id: Optional[str] = None,
        step: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            status_code=500,
            error_code="WORKFLOW_ERROR",
            details={
                "workflow_id": workflow_id,
                "step": step,
                **(details or {}),
            },
        )


class RateLimitError(APIException):
    """速率限制错误"""
    
    def __init__(
        self,
        message: str = "请求过于频繁",
        retry_after: Optional[int] = None,
    ):
        super().__init__(
            message=message,
            status_code=429,
            error_code="RATE_LIMIT_EXCEEDED",
            details={"retry_after": retry_after},
        )


class StorageError(APIException):
    """存储错误"""
    
    def __init__(
        self,
        message: str = "存储操作失败",
        operation: Optional[str] = None,
        file_path: Optional[str] = None,
    ):
        super().__init__(
            message=message,
            status_code=500,
            error_code="STORAGE_ERROR",
            details={
                "operation": operation,
                "file_path": file_path,
            },
        )


class DatabaseError(APIException):
    """数据库错误"""
    
    def __init__(
        self,
        message: str = "数据库操作失败",
        operation: Optional[str] = None,
        table: Optional[str] = None,
    ):
        super().__init__(
            message=message,
            status_code=500,
            error_code="DATABASE_ERROR",
            details={
                "operation": operation,
                "table": table,
            },
        )


class ExternalServiceError(APIException):
    """外部服务错误"""
    
    def __init__(
        self,
        message: str = "外部服务调用失败",
        service_name: Optional[str] = None,
        status_code: int = 502,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            status_code=status_code,
            error_code="EXTERNAL_SERVICE_ERROR",
            details={
                "service_name": service_name,
                **(details or {}),
            },
        )


class WorkflowNotFoundError(NotFoundError):
    """工作流未找到错误"""
    
    def __init__(
        self,
        workflow_id: Optional[str] = None,
        message: str = "工作流未找到",
    ):
        super().__init__(
            message=message,
            resource_type="workflow",
            resource_id=workflow_id,
        )


class InvalidWorkflowStateError(ValidationError):
    """无效工作流状态错误"""
    
    def __init__(
        self,
        current_state: Optional[str] = None,
        expected_state: Optional[str] = None,
        message: str = "工作流状态无效",
    ):
        super().__init__(
            message=message,
            details={
                "current_state": current_state,
                "expected_state": expected_state,
            },
        )


class ImageNotFoundError(NotFoundError):
    """图像未找到错误"""
    
    def __init__(
        self,
        image_id: Optional[str] = None,
        message: str = "图像未找到",
    ):
        super().__init__(
            message=message,
            resource_type="image",
            resource_id=image_id,
        )


class InvalidImageFormatError(ValidationError):
    """无效图像格式错误"""
    
    def __init__(
        self,
        format_type: Optional[str] = None,
        message: str = "图像格式无效",
    ):
        super().__init__(
            message=message,
            details={
                "format_type": format_type,
            },
        )


class FileSizeExceededError(ValidationError):
    """文件大小超限错误"""
    
    def __init__(
        self,
        file_size: Optional[int] = None,
        max_size: Optional[int] = None,
        message: str = "文件大小超出限制",
    ):
        super().__init__(
            message=message,
            details={
                "file_size": file_size,
                "max_size": max_size,
            },
        )


class ImageProcessingError(APIException):
    """图像处理错误"""
    
    def __init__(
        self,
        message: str = "图像处理失败",
        processing_step: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            message=message,
            status_code=500,
            error_code="IMAGE_PROCESSING_ERROR",
            details={
                "processing_step": processing_step,
                **(details or {}),
            },
        )