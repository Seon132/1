"""
应用配置管理
"""

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from typing import List, Optional
import os
from pathlib import Path


class Settings(BaseSettings):
    """应用配置类"""
    
    # 路径配置
    BASE_DIR: Path = Path(__file__).parent.parent.parent
    UPLOAD_DIR: Path = BASE_DIR / "uploads"
    
    # 基础配置
    APP_NAME: str = "AI图像处理工作流"
    VERSION: str = "1.0.0"
    DEBUG: bool = Field(default=False, env="DEBUG")
    HOST: str = Field(default="0.0.0.0", env="HOST")
    PORT: int = Field(default=8000, env="PORT")
    
    # 安全配置
    SECRET_KEY: str = Field(env="SECRET_KEY")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    SESSION_EXPIRE_DAYS: int = 30
    
    # CORS配置
    ALLOWED_ORIGINS: List[str] = Field(
        default=[
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:3001",
            "http://127.0.0.1:3001",
            "http://localhost:5174",
            "http://127.0.0.1:5174",
            "http://localhost:5175",
            "http://127.0.0.1:5175",
            "http://localhost:5176",
            "http://127.0.0.1:5176",
        ],
        env="ALLOWED_ORIGINS"
    )
    
    # 数据库配置
    POSTGRES_USER: str = Field(default="imageai_user", env="POSTGRES_USER")
    POSTGRES_PASSWORD: str = Field(env="POSTGRES_PASSWORD")
    POSTGRES_SERVER: str = Field(default="localhost", env="POSTGRES_SERVER")
    POSTGRES_PORT: str = Field(default="5432", env="POSTGRES_PORT")
    POSTGRES_DB: str = Field(default="imageai_db", env="POSTGRES_DB")
    
    DATABASE_URL: Optional[str] = Field(default=None, env="DATABASE_URL")
    DATABASE_ECHO: bool = Field(default=False, env="DATABASE_ECHO")
    
    # 连接池配置
    DB_POOL_SIZE: int = Field(default=10, env="DB_POOL_SIZE")
    DB_MAX_OVERFLOW: int = Field(default=20, env="DB_MAX_OVERFLOW")
    DB_POOL_TIMEOUT: int = Field(default=30, env="DB_POOL_TIMEOUT")
    
    # Redis配置
    REDIS_URL: str = Field(default="redis://localhost:6379/0", env="REDIS_URL")
    REDIS_PASSWORD: Optional[str] = Field(default=None, env="REDIS_PASSWORD")
    
    # Celery配置
    CELERY_BROKER_URL: str = Field(default="redis://localhost:6379/1", env="CELERY_BROKER_URL")
    CELERY_RESULT_BACKEND: str = Field(default="redis://localhost:6379/2", env="CELERY_RESULT_BACKEND")
    
    # 文件存储配置
    UPLOAD_DIR: str = Field(default="./uploads", env="UPLOAD_DIR")
    MAX_FILE_SIZE: int = Field(default=50 * 1024 * 1024, env="MAX_FILE_SIZE")  # 50MB
    ALLOWED_IMAGE_TYPES: List[str] = Field(
        default=["image/jpeg", "image/jpg", "image/png", "image/webp", "image/bmp"],
        env="ALLOWED_IMAGE_TYPES"
    )
    
    # Google搜图扩展配置
    GOOGLE_EXTENSION_ENABLED: bool = Field(default=True)
    GOOGLE_EXTENSION_ID: Optional[str] = Field(default=None)
    GOOGLE_EXTENSION_TIMEOUT: int = Field(default=30)
    CHROME_PATH: Optional[str] = Field(default=None)
    
    # AI服务配置
    AI_SERVICE_TIMEOUT: int = Field(default=60, env="AI_SERVICE_TIMEOUT")
    
    # Topaz配置 - 已禁用，使用Real-ESRGAN替代
    TOPAZ_ENABLED: bool = Field(default=False, env="TOPAZ_ENABLED")
    TOPAZ_EXECUTABLE_PATH: Optional[str] = Field(default=None, env="TOPAZ_EXECUTABLE_PATH")
    TOPAZ_MODELS_PATH: Optional[str] = Field(default=None, env="TOPAZ_MODELS_PATH")
    TOPAZ_TIMEOUT: int = Field(default=300, env="TOPAZ_TIMEOUT")  # 5分钟
    TOPAZ_DEFAULT_SCALE: int = Field(default=2, env="TOPAZ_DEFAULT_SCALE")
    
    # 工作流配置
    WORKFLOW_TIMEOUT: int = Field(default=600, env="WORKFLOW_TIMEOUT")  # 10分钟
    MAX_CONCURRENT_WORKFLOWS: int = Field(default=5, env="MAX_CONCURRENT_WORKFLOWS")
    WORKFLOW_CLEANUP_DAYS: int = Field(default=7, env="WORKFLOW_CLEANUP_DAYS")
    
    # 日志配置
    LOG_LEVEL: str = Field(default="INFO", env="LOG_LEVEL")
    LOG_FILE: Optional[str] = Field(default=None, env="LOG_FILE")
    LOG_ROTATION: str = Field(default="1 day", env="LOG_ROTATION")
    LOG_RETENTION: str = Field(default="30 days", env="LOG_RETENTION")
    
    # 监控配置
    ENABLE_METRICS: bool = Field(default=True, env="ENABLE_METRICS")
    METRICS_PORT: int = Field(default=8001, env="METRICS_PORT")
    
    # 速率限制配置
    RATE_LIMIT_ENABLED: bool = Field(default=True, env="RATE_LIMIT_ENABLED")
    RATE_LIMIT_REQUESTS: int = Field(default=100, env="RATE_LIMIT_REQUESTS")
    RATE_LIMIT_WINDOW: int = Field(default=60, env="RATE_LIMIT_WINDOW")  # 秒
    
    # 图像处理配置
    MAX_FILE_SIZE: int = Field(default=50 * 1024 * 1024, env="MAX_FILE_SIZE")  # 50MB
    ALLOWED_IMAGE_TYPES: List[str] = Field(
        default=["JPEG", "JPG", "PNG", "WebP", "BMP", "TIFF"],
        env="ALLOWED_IMAGE_TYPES"
    )
    
    # Real-ESRGAN配置
    REAL_ESRGAN_ENABLED: bool = Field(default=True, env="REAL_ESRGAN_ENABLED")
    REAL_ESRGAN_MODEL_DIR: Path = BASE_DIR / "weights"
    REAL_ESRGAN_DEFAULT_MODEL: str = Field(default="RealESRGAN_x4plus", env="REAL_ESRGAN_DEFAULT_MODEL")
    
    # 搜索引擎配置
    SEARCH_ENGINES_ENABLED: bool = Field(default=True, env="SEARCH_ENGINES_ENABLED")
    DEFAULT_SEARCH_ENGINES: List[str] = Field(
        default=["google_lens", "tineye", "baidu"],
        env="DEFAULT_SEARCH_ENGINES"
    )
    
    # AWS S3配置（可选）
    AWS_ACCESS_KEY_ID: Optional[str] = Field(default=None, env="AWS_ACCESS_KEY_ID")
    AWS_SECRET_ACCESS_KEY: Optional[str] = Field(default=None, env="AWS_SECRET_ACCESS_KEY")
    AWS_REGION: str = Field(default="us-east-1", env="AWS_REGION")
    S3_BUCKET: Optional[str] = Field(default=None, env="S3_BUCKET")
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        
        # 构建数据库URL（如果未直接提供）
        if not self.DATABASE_URL:
            # 临时使用SQLite直到PostgreSQL配置完成
            self.DATABASE_URL = "sqlite:///./test.db"
        
        # 确保上传目录存在
        os.makedirs(self.UPLOAD_DIR, exist_ok=True)
        
        # 验证必需的配置
        if not self.SECRET_KEY:
            raise ValueError("SECRET_KEY environment variable is required")
    
    @property
    def database_url_async(self) -> str:
        """异步数据库URL"""
        if self.DATABASE_URL.startswith("postgresql://"):
            return self.DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://", 1)
        return self.DATABASE_URL
    
    @property
    def is_production(self) -> bool:
        """是否为生产环境"""
        return not self.DEBUG
    
    @property
    def cors_origins(self) -> List[str]:
        """CORS允许的源"""
        if isinstance(self.ALLOWED_ORIGINS, str):
            return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",")]
        return self.ALLOWED_ORIGINS


# 开发环境配置
class DevelopmentSettings(Settings):
    DEBUG: bool = True
    LOG_LEVEL: str = "DEBUG"
    DATABASE_ECHO: bool = True
    APP_VERSION: str = "1.0.0-dev"
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )


# 生产环境配置
class ProductionSettings(Settings):
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"
    DATABASE_ECHO: bool = False
    RATE_LIMIT_REQUESTS: int = 50  # 生产环境更严格的限制
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )


# 测试环境配置
class TestSettings(Settings):
    DEBUG: bool = True
    DATABASE_URL: str = "sqlite+aiosqlite:///./test.db"
    REDIS_URL: str = "redis://localhost:6379/15"  # 使用不同的Redis数据库
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )


def get_settings() -> Settings:
    """根据环境变量获取配置"""
    env = os.getenv("ENVIRONMENT", "development").lower()
    
    if env == "production":
        return ProductionSettings()
    elif env == "test":
        return TestSettings()
    else:
        return DevelopmentSettings()


# 导出配置实例
settings = get_settings()