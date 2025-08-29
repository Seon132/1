#!/usr/bin/env python3
"""
AI搜图Agent后端服务启动脚本

支持多种启动模式：
- 开发模式：python run.py dev
- 生产模式：python run.py prod
- Celery Worker：python run.py worker
- 完整服务：python run.py all
"""

import os
import sys
import subprocess
import signal
import time
from pathlib import Path
from typing import List, Optional
from multiprocessing import Process
from loguru import logger

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from app.core.config import settings

class ServiceManager:
    """服务管理器"""
    
    def __init__(self):
        self.processes: List[Process] = []
        self.running = False
    
    def start_api_server(self, mode: str = "dev"):
        """启动API服务器"""
        logger.info(f"🚀 启动API服务器 ({mode}模式)...")
        
        if mode == "dev":
            # 开发模式 - 使用uvicorn的reload功能
            cmd = [
                sys.executable, "-m", "uvicorn",
                "app.main:app",
                "--host", settings.HOST,
                "--port", str(settings.PORT),
                "--reload",
                "--log-level", "debug" if settings.DEBUG else "info"
            ]
        else:
            # 生产模式 - 使用gunicorn
            cmd = [
                sys.executable, "-m", "gunicorn",
                "app.main:app",
                "-w", "4",  # 4个worker进程
                "-k", "uvicorn.workers.UvicornWorker",
                "--bind", f"{settings.HOST}:{settings.PORT}",
                "--log-level", "info",
                "--access-logfile", "-",
                "--error-logfile", "-"
            ]
        
        try:
            process = subprocess.Popen(cmd, cwd=project_root)
            return process
        except Exception as e:
            logger.error(f"启动API服务器失败: {e}")
            return None
    
    def start_celery_worker(self, concurrency: int = 4):
        """启动Celery Worker"""
        logger.info(f"🔄 启动Celery Worker (并发数: {concurrency})...")
        
        cmd = [
            sys.executable, "-m", "celery",
            "-A", "app.tasks.celery_app",
            "worker",
            "--loglevel=info",
            f"--concurrency={concurrency}",
            "--pool=prefork",
            "--queues=default,image_processing,ai_analysis"
        ]
        
        # Windows平台需要特殊处理
        if os.name == 'nt':
            cmd.extend(["--pool=solo"])  # Windows使用solo pool
        
        try:
            process = subprocess.Popen(cmd, cwd=project_root)
            return process
        except Exception as e:
            logger.error(f"启动Celery Worker失败: {e}")
            return None
    
    def start_celery_beat(self):
        """启动Celery Beat调度器"""
        logger.info("⏰ 启动Celery Beat调度器...")
        
        cmd = [
            sys.executable, "-m", "celery",
            "-A", "app.tasks.celery_app",
            "beat",
            "--loglevel=info",
            "--schedule=/tmp/celerybeat-schedule",
            "--pidfile=/tmp/celerybeat.pid"
        ]
        
        try:
            process = subprocess.Popen(cmd, cwd=project_root)
            return process
        except Exception as e:
            logger.error(f"启动Celery Beat失败: {e}")
            return None
    
    def start_flower_monitor(self, port: int = 5555):
        """启动Flower监控界面"""
        logger.info(f"🌸 启动Flower监控界面 (端口: {port})...")
        
        cmd = [
            sys.executable, "-m", "celery",
            "-A", "app.tasks.celery_app",
            "flower",
            f"--port={port}",
            "--basic_auth=admin:admin123"
        ]
        
        try:
            process = subprocess.Popen(cmd, cwd=project_root)
            return process
        except Exception as e:
            logger.error(f"启动Flower监控失败: {e}")
            return None
    
    def check_dependencies(self):
        """检查依赖服务"""
        logger.info("🔍 检查依赖服务...")
        
        # 检查Redis连接
        try:
            import redis
            r = redis.from_url(settings.REDIS_URL)
            r.ping()
            logger.success("✅ Redis连接正常")
        except Exception as e:
            logger.error(f"❌ Redis连接失败: {e}")
            return False
        
        # 检查数据库连接
        try:
            import asyncio
            from app.database import database
            
            async def check_db():
                return await database.health_check()
            
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            db_ok = loop.run_until_complete(check_db())
            loop.close()
            
            if db_ok:
                logger.success("✅ 数据库连接正常")
            else:
                logger.error("❌ 数据库连接失败")
                return False
        except Exception as e:
            logger.error(f"❌ 数据库检查失败: {e}")
            return False
        
        # 检查上传目录
        try:
            os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
            os.makedirs(os.path.join(settings.UPLOAD_DIR, "images"), exist_ok=True)
            os.makedirs(os.path.join(settings.UPLOAD_DIR, "temp"), exist_ok=True)
            logger.success("✅ 上传目录准备完成")
        except Exception as e:
            logger.error(f"❌ 创建上传目录失败: {e}")
            return False
        
        return True
    
    def setup_signal_handlers(self):
        """设置信号处理器"""
        def signal_handler(signum, frame):
            logger.info(f"收到信号 {signum}，正在关闭服务...")
            self.stop_all()
            sys.exit(0)
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
    
    def stop_all(self):
        """停止所有服务"""
        logger.info("🛑 正在停止所有服务...")
        self.running = False
        
        for process in self.processes:
            try:
                if process.poll() is None:  # 进程仍在运行
                    process.terminate()
                    process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                logger.warning(f"强制终止进程 {process.pid}")
                process.kill()
            except Exception as e:
                logger.error(f"停止进程失败: {e}")
        
        self.processes.clear()
        logger.success("✅ 所有服务已停止")
    
    def run_dev_mode(self):
        """开发模式"""
        logger.info("🔧 启动开发模式...")
        
        if not self.check_dependencies():
            logger.error("依赖检查失败，退出")
            return
        
        self.setup_signal_handlers()
        
        # 启动API服务器
        api_process = self.start_api_server("dev")
        if api_process:
            self.processes.append(api_process)
        
        # 启动Celery Worker
        worker_process = self.start_celery_worker(2)  # 开发模式使用较少的worker
        if worker_process:
            self.processes.append(worker_process)
        
        self.running = True
        self.wait_for_processes()
    
    def run_prod_mode(self):
        """生产模式"""
        logger.info("🏭 启动生产模式...")
        
        if not self.check_dependencies():
            logger.error("依赖检查失败，退出")
            return
        
        self.setup_signal_handlers()
        
        # 启动API服务器
        api_process = self.start_api_server("prod")
        if api_process:
            self.processes.append(api_process)
        
        # 启动Celery Worker
        worker_process = self.start_celery_worker(4)
        if worker_process:
            self.processes.append(worker_process)
        
        # 启动Celery Beat
        beat_process = self.start_celery_beat()
        if beat_process:
            self.processes.append(beat_process)
        
        self.running = True
        self.wait_for_processes()
    
    def run_worker_only(self):
        """仅启动Worker"""
        logger.info("👷 启动Celery Worker...")
        
        if not self.check_dependencies():
            logger.error("依赖检查失败，退出")
            return
        
        self.setup_signal_handlers()
        
        # 启动Celery Worker
        worker_process = self.start_celery_worker(4)
        if worker_process:
            self.processes.append(worker_process)
        
        self.running = True
        self.wait_for_processes()
    
    def run_all_services(self):
        """启动所有服务"""
        logger.info("🚀 启动所有服务...")
        
        if not self.check_dependencies():
            logger.error("依赖检查失败，退出")
            return
        
        self.setup_signal_handlers()
        
        # 启动API服务器
        api_process = self.start_api_server("prod")
        if api_process:
            self.processes.append(api_process)
        
        # 启动Celery Worker
        worker_process = self.start_celery_worker(4)
        if worker_process:
            self.processes.append(worker_process)
        
        # 启动Celery Beat
        beat_process = self.start_celery_beat()
        if beat_process:
            self.processes.append(beat_process)
        
        # 启动Flower监控
        flower_process = self.start_flower_monitor()
        if flower_process:
            self.processes.append(flower_process)
        
        self.running = True
        self.wait_for_processes()
    
    def wait_for_processes(self):
        """等待进程运行"""
        logger.info("✅ 服务启动完成，按 Ctrl+C 停止")
        
        try:
            while self.running:
                # 检查进程状态
                for process in self.processes[:]:
                    if process.poll() is not None:
                        logger.warning(f"进程 {process.pid} 已退出")
                        self.processes.remove(process)
                
                if not self.processes:
                    logger.error("所有进程都已退出")
                    break
                
                time.sleep(1)
        
        except KeyboardInterrupt:
            logger.info("收到中断信号")
        
        finally:
            self.stop_all()

def show_help():
    """显示帮助信息"""
    print("""
AI搜图Agent后端服务启动脚本

用法:
    python run.py <mode> [options]

模式:
    dev     - 开发模式 (API服务器 + 少量Worker)
    prod    - 生产模式 (API服务器 + Worker + Beat调度器)
    worker  - 仅启动Celery Worker
    all     - 启动所有服务 (API + Worker + Beat + Flower监控)
    help    - 显示此帮助信息

示例:
    python run.py dev          # 开发模式
    python run.py prod         # 生产模式
    python run.py worker       # 仅Worker
    python run.py all          # 所有服务

环境变量:
    DATABASE_URL    - 数据库连接URL
    REDIS_URL       - Redis连接URL
    OPENAI_API_KEY  - OpenAI API密钥
    DEBUG           - 调试模式 (true/false)
    
服务端口:
    API服务器: {settings.HOST}:{settings.PORT}
    Flower监控: http://localhost:5555 (用户名: admin, 密码: admin123)
""")

def main():
    """主函数"""
    # 配置日志
    logger.remove()
    logger.add(
        sys.stdout,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <level>{message}</level>",
        level="INFO"
    )
    
    if len(sys.argv) < 2:
        show_help()
        return
    
    mode = sys.argv[1].lower()
    manager = ServiceManager()
    
    if mode == "dev":
        manager.run_dev_mode()
    elif mode == "prod":
        manager.run_prod_mode()
    elif mode == "worker":
        manager.run_worker_only()
    elif mode == "all":
        manager.run_all_services()
    elif mode in ["help", "-h", "--help"]:
        show_help()
    else:
        logger.error(f"未知模式: {mode}")
        show_help()
        sys.exit(1)

if __name__ == "__main__":
    main()