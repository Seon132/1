#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Celery启动脚本
用于启动Celery worker和beat调度器
"""

import os
import sys
import subprocess
import signal
import time
from pathlib import Path
from typing import List, Optional

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from app.core.celery_app import celery_app


class CeleryManager:
    """Celery进程管理器"""
    
    def __init__(self):
        self.processes: List[subprocess.Popen] = []
        self.running = False
        
    def start_worker(self, 
                    queues: Optional[List[str]] = None,
                    concurrency: int = 4,
                    loglevel: str = "info",
                    worker_name: Optional[str] = None) -> subprocess.Popen:
        """
        启动Celery worker
        
        Args:
            queues: 要处理的队列列表
            concurrency: 并发数
            loglevel: 日志级别
            worker_name: Worker名称
            
        Returns:
            subprocess.Popen: Worker进程
        """
        cmd = [
            sys.executable, "-m", "celery", 
            "-A", "app.core.celery_app:celery_app",
            "worker",
            "--loglevel", loglevel,
            "--concurrency", str(concurrency)
        ]
        
        if queues:
            cmd.extend(["--queues", ",".join(queues)])
            
        if worker_name:
            cmd.extend(["--hostname", f"{worker_name}@%h"])
            
        print(f"启动Worker: {' '.join(cmd)}")
        
        process = subprocess.Popen(
            cmd,
            cwd=project_root,
            env=os.environ.copy()
        )
        
        self.processes.append(process)
        return process
    
    def start_beat(self, loglevel: str = "info") -> subprocess.Popen:
        """
        启动Celery beat调度器
        
        Args:
            loglevel: 日志级别
            
        Returns:
            subprocess.Popen: Beat进程
        """
        cmd = [
            sys.executable, "-m", "celery",
            "-A", "app.core.celery_app:celery_app",
            "beat",
            "--loglevel", loglevel,
            "--schedule", "celerybeat-schedule"
        ]
        
        print(f"启动Beat调度器: {' '.join(cmd)}")
        
        process = subprocess.Popen(
            cmd,
            cwd=project_root,
            env=os.environ.copy()
        )
        
        self.processes.append(process)
        return process
    
    def start_flower(self, port: int = 5555, loglevel: str = "info") -> subprocess.Popen:
        """
        启动Flower监控界面
        
        Args:
            port: 端口号
            loglevel: 日志级别
            
        Returns:
            subprocess.Popen: Flower进程
        """
        cmd = [
            sys.executable, "-m", "celery",
            "-A", "app.core.celery_app:celery_app",
            "flower",
            "--port", str(port),
            "--loglevel", loglevel
        ]
        
        print(f"启动Flower监控: {' '.join(cmd)}")
        print(f"Flower将在 http://localhost:{port} 启动")
        
        process = subprocess.Popen(
            cmd,
            cwd=project_root,
            env=os.environ.copy()
        )
        
        self.processes.append(process)
        return process
    
    def stop_all(self):
        """停止所有进程"""
        print("正在停止所有Celery进程...")
        
        for process in self.processes:
            if process.poll() is None:  # 进程仍在运行
                try:
                    process.terminate()
                    # 等待进程优雅退出
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    # 强制杀死进程
                    process.kill()
                    process.wait()
                except Exception as e:
                    print(f"停止进程时出错: {e}")
        
        self.processes.clear()
        self.running = False
        print("所有进程已停止")
    
    def signal_handler(self, signum, frame):
        """信号处理器"""
        print(f"\n收到信号 {signum}，正在关闭...")
        self.stop_all()
        sys.exit(0)
    
    def start_all(self, 
                 include_flower: bool = False,
                 flower_port: int = 5555,
                 loglevel: str = "info"):
        """
        启动所有服务
        
        Args:
            include_flower: 是否启动Flower监控
            flower_port: Flower端口
            loglevel: 日志级别
        """
        # 注册信号处理器
        signal.signal(signal.SIGINT, self.signal_handler)
        signal.signal(signal.SIGTERM, self.signal_handler)
        
        try:
            print("=" * 50)
            print("启动AI图像搜索系统 - Celery服务")
            print("=" * 50)
            
            # 启动专门的worker处理不同类型的任务
            
            # 1. 图像处理Worker (高优先级)
            self.start_worker(
                queues=["image_processing", "feature_extraction", "ai_analysis"],
                concurrency=2,
                loglevel=loglevel,
                worker_name="image_worker"
            )
            
            # 2. 搜索Worker (中优先级)
            self.start_worker(
                queues=["image_search", "text_search", "advanced_search"],
                concurrency=3,
                loglevel=loglevel,
                worker_name="search_worker"
            )
            
            # 3. 批处理Worker (中优先级)
            self.start_worker(
                queues=["batch_processing", "index_building"],
                concurrency=1,
                loglevel=loglevel,
                worker_name="batch_worker"
            )
            
            # 4. 系统维护Worker (低优先级)
            self.start_worker(
                queues=["system_monitoring", "system_maintenance", "maintenance"],
                concurrency=1,
                loglevel=loglevel,
                worker_name="system_worker"
            )
            
            # 5. 默认Worker (处理其他任务)
            self.start_worker(
                queues=["default"],
                concurrency=2,
                loglevel=loglevel,
                worker_name="default_worker"
            )
            
            # 启动Beat调度器
            self.start_beat(loglevel=loglevel)
            
            # 可选启动Flower监控
            if include_flower:
                self.start_flower(port=flower_port, loglevel=loglevel)
            
            self.running = True
            
            print("\n" + "=" * 50)
            print("所有Celery服务已启动")
            print(f"Worker数量: {len([p for p in self.processes if 'worker' in str(p.args)])}")
            print(f"Beat调度器: 已启动")
            if include_flower:
                print(f"Flower监控: http://localhost:{flower_port}")
            print("按 Ctrl+C 停止所有服务")
            print("=" * 50)
            
            # 保持主进程运行
            while self.running:
                time.sleep(1)
                
                # 检查进程状态
                for i, process in enumerate(self.processes[:]):
                    if process.poll() is not None:
                        print(f"警告: 进程 {i} 已退出，退出码: {process.returncode}")
                        self.processes.remove(process)
        
        except KeyboardInterrupt:
            print("\n收到中断信号")
        except Exception as e:
            print(f"启动过程中出错: {e}")
        finally:
            self.stop_all()


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Celery服务启动器")
    parser.add_argument("--flower", action="store_true", help="启动Flower监控界面")
    parser.add_argument("--flower-port", type=int, default=5555, help="Flower端口号")
    parser.add_argument("--loglevel", default="info", 
                       choices=["debug", "info", "warning", "error", "critical"],
                       help="日志级别")
    parser.add_argument("--worker-only", action="store_true", help="仅启动worker")
    parser.add_argument("--beat-only", action="store_true", help="仅启动beat调度器")
    parser.add_argument("--queues", help="指定队列（逗号分隔）")
    parser.add_argument("--concurrency", type=int, default=4, help="并发数")
    
    args = parser.parse_args()
    
    manager = CeleryManager()
    
    if args.worker_only:
        # 仅启动worker
        queues = args.queues.split(",") if args.queues else None
        worker = manager.start_worker(
            queues=queues,
            concurrency=args.concurrency,
            loglevel=args.loglevel
        )
        
        try:
            worker.wait()
        except KeyboardInterrupt:
            manager.stop_all()
    
    elif args.beat_only:
        # 仅启动beat调度器
        beat = manager.start_beat(loglevel=args.loglevel)
        
        try:
            beat.wait()
        except KeyboardInterrupt:
            manager.stop_all()
    
    else:
        # 启动所有服务
        manager.start_all(
            include_flower=args.flower,
            flower_port=args.flower_port,
            loglevel=args.loglevel
        )


if __name__ == "__main__":
    main()