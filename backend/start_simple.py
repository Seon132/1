#!/usr/bin/env python3
"""
简化的AI搜图Agent后端服务启动脚本
跳过依赖检查，直接启动API服务器
"""

import os
import sys
import subprocess
from pathlib import Path
from loguru import logger

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

def start_api_server_simple():
    """简单启动API服务器"""
    logger.info("🚀 启动API服务器（简化模式）...")
    
    # 设置环境变量以控制日志
    env = os.environ.copy()
    env["LOG_LEVEL"] = "INFO"
    env["SQLALCHEMY_WARN"] = "1"  # 只显示警告级别以上的SQLAlchemy日志
    
    cmd = [
        sys.executable, "-m", "uvicorn",
        "app.main:app",
        "--host", "0.0.0.0",
        "--port", "8000",
        "--reload",
        "--log-level", "info"
    ]
    
    try:
        logger.info(f"执行命令: {' '.join(cmd)}")
        process = subprocess.run(cmd, cwd=project_root, env=env)
        return process.returncode == 0
    except Exception as e:
        logger.error(f"启动API服务器失败: {e}")
        return False

def main():
    """主函数"""
    # 配置日志
    logger.remove()
    logger.add(
        sys.stdout,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <level>{message}</level>",
        level="INFO"
    )
    
    logger.info("🔧 AI搜图Agent后端服务 - 简化启动模式")
    logger.info("🔄 跳过依赖检查，直接启动API服务器...")
    
    if start_api_server_simple():
        logger.success("✅ API服务器启动成功")
    else:
        logger.error("❌ API服务器启动失败")
        sys.exit(1)

if __name__ == "__main__":
    main()
