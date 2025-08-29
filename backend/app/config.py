from pydantic_settings import BaseSettings
from typing import Optional
import os

class Settings(BaseSettings):
    # 应用配置
    app_name: str = "AI搜图Agent"
    app_version: str = "1.0.0"
    debug: bool = False
    
    # 数据库配置
    database_url: str = "postgresql://postgres:password@localhost:5432/ai_search_db"
    
    # Redis配置
    redis_url: str = "redis://localhost:6379/0"
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    redis_password: Optional[str] = None
    
    # JWT配置
    secret_key: str = "your-secret-key-here"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    
    # CORS配置
    allowed_origins: list = ["http://localhost:3000", "http://127.0.0.1:3000"]
    
    # 文件上传配置
    UPLOAD_DIR: str = "uploads"
    MAX_FILE_SIZE: int = 10 * 1024 * 1024  # 10MB
    ALLOWED_EXTENSIONS: list = ["jpg", "jpeg", "png", "gif", "bmp", "webp"]
    
    # WebSocket配置
    websocket_host: str = "0.0.0.0"
    websocket_port: int = 8001
    
    # 任务队列配置
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"
    
    # OpenAI配置
    openai_api_key: Optional[str] = None
    openai_base_url: Optional[str] = None
    
    # 监控配置
    enable_metrics: bool = True
    metrics_port: int = 8002
    
    # Google扩展配置
    google_extension_enabled: bool = False
    google_extension_id: Optional[str] = None
    google_extension_timeout: int = 30
    chrome_path: Optional[str] = None
    
    # Topaz AI配置
    topaz_enabled: bool = False
    topaz_executable_path: Optional[str] = None
    topaz_models_path: Optional[str] = None
    topaz_timeout: int = 300
    topaz_default_scale: int = 2
    
    class Config:
        env_file = ".env"
        case_sensitive = False
        extra = "ignore"  # 忽略额外的环境变量

# 创建全局设置实例
settings = Settings()

# 确保上传目录存在
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
