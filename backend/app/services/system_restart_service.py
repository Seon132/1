"""
系统重启服务
安全的应用程序重启机制，支持Supervisor和Docker环境
"""

import os
import sys
import json
import asyncio
import subprocess
import signal
import logging
import tempfile
from typing import Dict, Any, Optional, List
from datetime import datetime
from pathlib import Path

from loguru import logger
from app.core.config import settings


class SystemRestartService:
    """系统重启服务"""
    
    def __init__(self):
        self.restart_methods = {
            "supervisor": self._supervisor_restart,
            "systemd": self._systemd_restart,
            "docker": self._docker_restart,
            "process": self._process_restart
        }
        self.detected_method = self._detect_environment()
    
    def _detect_environment(self) -> str:
        """检测当前运行环境并选择最佳重启方法"""
        try:
            # 检查是否在Docker容器中
            if os.path.exists('/.dockerenv') or os.getenv('DOCKER_CONTAINER'):
                logger.info("检测到Docker环境")
                return "docker"
            
            # 检查是否有Supervisor
            try:
                result = subprocess.run(['which', 'supervisorctl'], 
                                     capture_output=True, text=True, timeout=5)
                if result.returncode == 0:
                    logger.info("检测到Supervisor环境")
                    return "supervisor"
            except (subprocess.TimeoutExpired, FileNotFoundError):
                pass
            
            # 检查是否有systemd
            try:
                result = subprocess.run(['which', 'systemctl'], 
                                     capture_output=True, text=True, timeout=5)
                if result.returncode == 0:
                    logger.info("检测到systemd环境")
                    return "systemd"
            except (subprocess.TimeoutExpired, FileNotFoundError):
                pass
            
            # 默认使用进程重启
            logger.info("使用进程重启方法")
            return "process"
            
        except Exception as e:
            logger.error(f"环境检测失败: {e}")
            return "process"
    
    async def restart_service(self, service_name: str, user_id: str) -> Dict[str, Any]:
        """
        重启指定服务
        
        Args:
            service_name: 服务名称
            user_id: 执行重启的用户ID
            
        Returns:
            Dict[str, Any]: 重启结果
        """
        restart_method = self.restart_methods.get(self.detected_method, self._process_restart)
        
        try:
            logger.info(f"用户 {user_id} 请求重启服务: {service_name} (方法: {self.detected_method})")
            
            # 执行预重启清理
            await self._pre_restart_cleanup()
            
            # 记录重启操作
            restart_info = {
                "service": service_name,
                "method": self.detected_method,
                "user_id": user_id,
                "timestamp": datetime.utcnow().isoformat(),
                "pid": os.getpid()
            }
            
            # 执行重启
            result = await restart_method(service_name, restart_info)
            
            logger.info(f"重启操作完成: {result}")
            return result
            
        except Exception as e:
            error_result = {
                "status": "error",
                "message": f"重启失败: {str(e)}",
                "service": service_name,
                "method": self.detected_method,
                "timestamp": datetime.utcnow().isoformat()
            }
            logger.error(f"重启操作失败: {error_result}")
            return error_result
    
    async def _pre_restart_cleanup(self):
        """重启前的清理工作"""
        try:
            logger.info("执行重启前清理...")
            
            # 1. 关闭WebSocket连接
            try:
                from ..websocket_manager import connection_manager
                await connection_manager.disconnect_all()
                logger.info("WebSocket连接已关闭")
            except Exception as e:
                logger.warning(f"关闭WebSocket连接失败: {e}")
            
            # 2. 停止Celery任务
            try:
                from ..core.celery_app import celery_app
                # 停止所有活跃任务
                inspect = celery_app.control.inspect()
                active_tasks = inspect.active()
                if active_tasks:
                    for worker, tasks in active_tasks.items():
                        for task in tasks:
                            celery_app.control.revoke(task['id'], terminate=True)
                logger.info("Celery任务已停止")
            except Exception as e:
                logger.warning(f"停止Celery任务失败: {e}")
            
            # 3. 关闭数据库连接
            try:
                from ..db.session import engine
                await engine.dispose()
                logger.info("数据库连接已关闭")
            except Exception as e:
                logger.warning(f"关闭数据库连接失败: {e}")
            
            # 4. 清理临时文件
            try:
                import tempfile
                import glob
                temp_dir = tempfile.gettempdir()
                temp_files = glob.glob(os.path.join(temp_dir, "temp_img_*"))
                for temp_file in temp_files:
                    try:
                        os.remove(temp_file)
                    except:
                        pass
                logger.info(f"清理了 {len(temp_files)} 个临时文件")
            except Exception as e:
                logger.warning(f"清理临时文件失败: {e}")
                
            # 给其他服务一些时间来完成清理
            await asyncio.sleep(2)
            
        except Exception as e:
            logger.error(f"重启前清理失败: {e}")
    
    async def _supervisor_restart(self, service_name: str, restart_info: Dict[str, Any]) -> Dict[str, Any]:
        """通过Supervisor重启服务"""
        try:
            # 假设supervisor配置文件中的程序名是 imageai_app
            supervisor_program = "imageai_app"
            
            # 执行supervisor重启命令
            cmd = ['supervisorctl', 'restart', supervisor_program]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            
            if result.returncode == 0:
                return {
                    "status": "success",
                    "message": f"Supervisor重启成功: {supervisor_program}",
                    "method": "supervisor",
                    "output": result.stdout.strip(),
                    **restart_info
                }
            else:
                return {
                    "status": "error",
                    "message": f"Supervisor重启失败: {result.stderr}",
                    "method": "supervisor",
                    **restart_info
                }
                
        except subprocess.TimeoutExpired:
            return {
                "status": "error",
                "message": "Supervisor重启超时",
                "method": "supervisor",
                **restart_info
            }
        except Exception as e:
            return {
                "status": "error", 
                "message": f"Supervisor重启异常: {str(e)}",
                "method": "supervisor",
                **restart_info
            }
    
    async def _systemd_restart(self, service_name: str, restart_info: Dict[str, Any]) -> Dict[str, Any]:
        """通过systemd重启服务"""
        try:
            # 假设systemd服务名是 imageai.service
            systemd_service = "imageai.service"
            
            cmd = ['sudo', 'systemctl', 'restart', systemd_service]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            
            if result.returncode == 0:
                return {
                    "status": "success",
                    "message": f"systemd重启成功: {systemd_service}",
                    "method": "systemd",
                    **restart_info
                }
            else:
                return {
                    "status": "error",
                    "message": f"systemd重启失败: {result.stderr}",
                    "method": "systemd", 
                    **restart_info
                }
                
        except Exception as e:
            return {
                "status": "error",
                "message": f"systemd重启异常: {str(e)}",
                "method": "systemd",
                **restart_info
            }
    
    async def _docker_restart(self, service_name: str, restart_info: Dict[str, Any]) -> Dict[str, Any]:
        """通过Docker重启容器"""
        try:
            container_name = os.getenv("CONTAINER_NAME", "imageai_app")
            
            # 方法1：通过docker命令重启
            cmd = ['docker', 'restart', container_name]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            
            if result.returncode == 0:
                return {
                    "status": "success",
                    "message": f"Docker容器重启成功: {container_name}",
                    "method": "docker",
                    **restart_info
                }
            else:
                # 方法2：通过信号触发重启
                os.kill(1, signal.SIGUSR1)  # 向容器的PID 1发送重启信号
                return {
                    "status": "success",
                    "message": "Docker容器重启信号已发送",
                    "method": "docker_signal",
                    **restart_info
                }
                
        except Exception as e:
            return {
                "status": "error",
                "message": f"Docker重启异常: {str(e)}",
                "method": "docker",
                **restart_info
            }
    
    async def _process_restart(self, service_name: str, restart_info: Dict[str, Any]) -> Dict[str, Any]:
        """通过进程重启应用程序"""
        try:
            logger.info("准备执行进程重启...")
            
            # 保存重启状态到临时文件
            restart_state_file = os.path.join(tempfile.gettempdir(), "imageai_restart_state.json")
            with open(restart_state_file, 'w', encoding='utf-8') as f:
                json.dump(restart_info, f, ensure_ascii=False, indent=2)
            
            # 延迟重启，让当前请求能够正常返回
            asyncio.create_task(self._delayed_restart(2))
            
            return {
                "status": "success", 
                "message": f"应用程序重启已计划，2秒后执行",
                "method": "process",
                "note": "当前请求将正常完成，然后重启",
                **restart_info
            }
            
        except Exception as e:
            return {
                "status": "error",
                "message": f"进程重启准备失败: {str(e)}",
                "method": "process",
                **restart_info
            }
    
    async def _delayed_restart(self, delay_seconds: int):
        """延迟重启执行"""
        try:
            logger.info(f"应用程序将在 {delay_seconds} 秒后重启...")
            await asyncio.sleep(delay_seconds)
            
            logger.info("正在执行应用程序重启...")
            
            # 方法1：使用exec重启（推荐）
            try:
                # 保留原始参数重启
                python_path = sys.executable
                script_args = [python_path] + sys.argv
                
                logger.info(f"重启命令: {' '.join(script_args)}")
                os.execv(python_path, script_args)
                
            except Exception as e:
                logger.error(f"exec重启失败: {e}")
                
                # 方法2：启动新进程并退出当前进程
                script_path = Path(__file__).parent.parent / "main.py"
                if script_path.exists():
                    subprocess.Popen([sys.executable, str(script_path)] + sys.argv[1:])
                    logger.info("新进程已启动，当前进程即将退出")
                    os._exit(0)
                else:
                    logger.error("找不到main.py文件，重启失败")
                    
        except Exception as e:
            logger.error(f"延迟重启执行失败: {e}")
    
    def get_restart_status(self) -> Dict[str, Any]:
        """获取重启功能状态"""
        try:
            import tempfile
            import json
            
            restart_state_file = os.path.join(tempfile.gettempdir(), "imageai_restart_state.json")
            
            status_info = {
                "environment": self.detected_method,
                "available_methods": list(self.restart_methods.keys()),
                "pid": os.getpid(),
                "startup_time": datetime.utcnow().isoformat(),
                "last_restart": None
            }
            
            # 检查上次重启状态
            if os.path.exists(restart_state_file):
                try:
                    with open(restart_state_file, 'r', encoding='utf-8') as f:
                        last_restart = json.load(f)
                        status_info["last_restart"] = last_restart
                        
                    # 清理状态文件
                    os.remove(restart_state_file)
                    
                except Exception as e:
                    logger.warning(f"读取重启状态文件失败: {e}")
            
            return status_info
            
        except Exception as e:
            logger.error(f"获取重启状态失败: {e}")
            return {
                "environment": "unknown",
                "available_methods": [],
                "error": str(e)
            }


# 全局重启服务实例
_restart_service = None

def get_restart_service() -> SystemRestartService:
    """获取全局重启服务实例"""
    global _restart_service
    if _restart_service is None:
        _restart_service = SystemRestartService()
    return _restart_service


async def graceful_restart_application(service_name: str, user_id: str) -> Dict[str, Any]:
    """
    优雅重启应用程序
    
    Args:
        service_name: 服务名称
        user_id: 执行重启的用户ID
        
    Returns:
        Dict[str, Any]: 重启结果
    """
    restart_service = get_restart_service()
    return await restart_service.restart_service(service_name, user_id)


# 导出
__all__ = [
    'SystemRestartService', 
    'get_restart_service',
    'graceful_restart_application'
]