"""
Topaz启动诊断脚本
帮助诊断Topaz启动问题
"""

import subprocess
import sys
import time
from pathlib import Path

def diagnose_topaz():
    """诊断Topaz启动问题"""
    topaz_path = r"C:\Users\丁翔宇\Desktop\Topaz Gigapixel AI 8.2.0 Win系统中文版\汉化补丁\Topaz Gigapixel AI.exe"
    
    print(f"诊断Topaz启动问题...")
    print(f"Topaz路径: {topaz_path}")
    
    # 1. 检查文件是否存在
    if not Path(topaz_path).exists():
        print("❌ 错误：Topaz可执行文件不存在")
        return
    else:
        print("✅ Topaz可执行文件存在")
    
    # 2. 检查文件权限
    try:
        file_path = Path(topaz_path)
        if file_path.is_file():
            print("✅ 文件路径有效")
        else:
            print("❌ 错误：路径不是一个文件")
            return
    except Exception as e:
        print(f"❌ 错误：无法访问文件 - {e}")
        return
    
    # 3. 尝试启动进程
    print("\n正在尝试启动Topaz进程...")
    try:
        process = subprocess.Popen(
            [topaz_path],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        
        print(f"✅ 进程已启动，PID: {process.pid}")
        
        # 等待几秒钟检查进程状态
        time.sleep(3)
        
        poll_result = process.poll()
        if poll_result is None:
            print("✅ 进程正在运行")
            
            # 终止测试进程
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
            print("✅ 测试完成，进程已终止")
            
        else:
            print(f"❌ 进程已退出，返回码: {poll_result}")
            
            # 获取错误输出
            stdout, stderr = process.communicate()
            if stdout:
                print(f"标准输出: {stdout.decode('utf-8', errors='ignore')}")
            if stderr:
                print(f"错误输出: {stderr.decode('utf-8', errors='ignore')}")
    
    except PermissionError:
        print("❌ 权限错误：可能需要管理员权限运行")
    except FileNotFoundError:
        print("❌ 文件未找到错误")
    except Exception as e:
        print(f"❌ 启动失败: {e}")
    
    # 4. 建议
    print("\n建议解决方案:")
    print("1. 尝试手动双击运行Topaz，确认能正常启动")
    print("2. 如果需要管理员权限，请以管理员身份运行Python脚本")
    print("3. 检查防病毒软件是否阻止了程序运行")
    print("4. 确认Topaz许可证和激活状态")


if __name__ == "__main__":
    diagnose_topaz()
