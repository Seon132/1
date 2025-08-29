# manual_llava_download.py
import os
import requests
from pathlib import Path
import json
import time

class ManualLLaVADownloader:
    def __init__(self, local_model_dir="./local_models"):
        self.local_dir = Path(local_model_dir)
        self.local_dir.mkdir(exist_ok=True)
        
        self.llava_dir = self.local_dir / "llava-1.5-7b-hf"
        self.llava_dir.mkdir(exist_ok=True)
        
    def download_file_with_progress(self, url, local_path):
        """带进度条的文件下载"""
        print(f"📥 下载: {url.split('/')[-1]}")
        
        try:
            # 添加请求头避免被拦截
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            
            response = requests.get(url, stream=True, headers=headers, timeout=30)
            response.raise_for_status()
            
            total_size = int(response.headers.get('content-length', 0))
            
            with open(local_path, 'wb') as file:
                downloaded = 0
                start_time = time.time()
                
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        file.write(chunk)
                        downloaded += len(chunk)
                        
                        if total_size > 0:
                            progress = (downloaded / total_size) * 100
                            elapsed = time.time() - start_time
                            if elapsed > 0:
                                speed = downloaded / elapsed / 1024 / 1024  # MB/s
                                print(f"\r进度: {progress:.1f}% ({downloaded/1024/1024:.1f}MB/{total_size/1024/1024:.1f}MB) 速度: {speed:.1f}MB/s", end='', flush=True)
            
            print(f"\n✅ 完成: {local_path.name}")
            return True
            
        except Exception as e:
            print(f"\n❌ 下载失败: {e}")
            return False
    
    def create_download_links(self):
        """生成LLaVA模型的直接下载链接"""
        base_url = "https://huggingface.co/llava-hf/llava-1.5-7b-hf/resolve/main"
        
        # 核心文件列表（按优先级排序）
        essential_files = {
            "config.json": f"{base_url}/config.json",
            "preprocessor_config.json": f"{base_url}/preprocessor_config.json", 
            "tokenizer_config.json": f"{base_url}/tokenizer_config.json",
            "tokenizer.json": f"{base_url}/tokenizer.json",
            "special_tokens_map.json": f"{base_url}/special_tokens_map.json",
            "vocab.json": f"{base_url}/vocab.json",
            "merges.txt": f"{base_url}/merges.txt",
            "generation_config.json": f"{base_url}/generation_config.json",
        }
        
        # 模型权重文件（大文件）
        model_files = {
            "pytorch_model-00001-of-00003.bin": f"{base_url}/pytorch_model-00001-of-00003.bin",
            "pytorch_model-00002-of-00003.bin": f"{base_url}/pytorch_model-00002-of-00003.bin", 
            "pytorch_model-00003-of-00003.bin": f"{base_url}/pytorch_model-00003-of-00003.bin",
            "pytorch_model.bin.index.json": f"{base_url}/pytorch_model.bin.index.json"
        }
        
        return essential_files, model_files
    
    def check_existing_files(self):
        """检查已存在的文件"""
        essential_files, model_files = self.create_download_links()
        all_files = {**essential_files, **model_files}
        
        existing = []
        missing = []
        
        for filename in all_files.keys():
            file_path = self.llava_dir / filename
            if file_path.exists():
                size_mb = file_path.stat().st_size / (1024*1024)
                existing.append((filename, size_mb))
            else:
                missing.append(filename)
        
        return existing, missing
    
    def download_llava_manual(self, download_weights=True):
        """手动下载LLaVA模型"""
        print("🚀 开始手动下载LLaVA模型...")
        print(f"📁 保存路径: {self.llava_dir.absolute()}")
        
        # 检查已有文件
        existing, missing = self.check_existing_files()
        
        if existing:
            print(f"\n📋 已存在的文件 ({len(existing)}个):")
            for filename, size_mb in existing:
                print(f"  ✅ {filename} ({size_mb:.1f}MB)")
        
        if missing:
            print(f"\n📋 缺失的文件 ({len(missing)}个):")
            for filename in missing:
                print(f"  ❌ {filename}")
        
        essential_files, model_files = self.create_download_links()
        
        # 1. 下载配置文件（小文件，快速）
        print(f"\n📋 步骤1: 下载配置文件...")
        config_success = 0
        for filename, url in essential_files.items():
            if filename in [f[0] for f in existing]:
                print(f"⏭️  跳过已存在: {filename}")
                config_success += 1
                continue
                
            if self.download_file_with_progress(url, self.llava_dir / filename):
                config_success += 1
            else:
                print(f"❌ 下载失败: {filename}")
        
        print(f"\n✅ 配置文件完成: {config_success}/{len(essential_files)}")
        
        # 2. 下载模型权重（大文件，可选）
        if download_weights:
            print(f"\n🤖 步骤2: 下载模型权重文件...")
            
            # 计算需要下载的权重大小
            weights_to_download = [f for f in model_files.keys() if f not in [f[0] for f in existing]]
            if weights_to_download:
                print(f"需要下载 {len(weights_to_download)} 个权重文件 (~4-5GB每个)")
                user_confirm = input("这将下载约13GB数据，继续吗？(y/N): ")
                
                if user_confirm.lower() == 'y':
                    weight_success = 0
                    for filename, url in model_files.items():
                        if filename in [f[0] for f in existing]:
                            print(f"⏭️  跳过已存在: {filename}")
                            weight_success += 1
                            continue
                            
                        print(f"\n🔽 下载权重文件 {weight_success+1}/{len(model_files)}")
                        if self.download_file_with_progress(url, self.llava_dir / filename):
                            weight_success += 1
                        else:
                            print(f"❌ 下载失败: {filename}")
                            print("💡 提示: 可以稍后重新运行脚本继续下载")
                    
                    print(f"\n🎯 权重文件完成: {weight_success}/{len(model_files)}")
                else:
                    print("⏭️  跳过权重文件下载")
            else:
                print("✅ 所有权重文件已存在")
        
        print(f"\n✅ 手动下载完成！模型路径: {self.llava_dir}")
        
        # 验证下载完整性
        self.verify_download()
        
        return str(self.llava_dir)
    
    def verify_download(self):
        """验证下载完整性"""
        print("\n🔍 验证下载完整性...")
        
        existing, missing = self.check_existing_files()
        total_files = len(existing) + len(missing)
        
        if not missing:
            print("🎉 所有文件下载完成！")
            total_size = sum(size for _, size in existing)
            print(f"📊 总大小: {total_size:.1f}MB")
        else:
            print(f"⚠️  仍有 {len(missing)} 个文件缺失:")
            for filename in missing[:5]:  # 只显示前5个
                print(f"  - {filename}")
            if len(missing) > 5:
                print(f"  ... 还有 {len(missing)-5} 个文件")

def create_local_model_loader():
    """创建本地模型加载器"""
    code = '''
# local_llava_loader.py - 从本地路径加载LLaVA
import os
from pathlib import Path
from transformers import AutoProcessor, AutoModelForVision2Seq
import torch
import time

class LocalLLaVALoader:
    def __init__(self, local_model_path="./local_models/llava-1.5-7b-hf"):
        self.model_path = Path(local_model_path)
        self.processor = None
        self.model = None
        
    def check_model_files(self):
        """检查模型文件是否完整"""
        required_files = [
            "config.json",
            "tokenizer.json", 
            "preprocessor_config.json",
            "pytorch_model.bin.index.json"
        ]
        
        missing_files = []
        for file in required_files:
            if not (self.model_path / file).exists():
                missing_files.append(file)
        
        return missing_files
        
    def load_model(self):
        """从本地路径加载模型"""
        if not self.model_path.exists():
            raise FileNotFoundError(f"模型路径不存在: {self.model_path}")
        
        # 检查文件完整性
        missing_files = self.check_model_files()
        if missing_files:
            print(f"⚠️  缺失关键文件: {missing_files}")
            print("💡 请运行 manual_llava_download.py 下载完整模型")
            return False
        
        print(f"📂 从本地加载LLaVA: {self.model_path}")
        
        try:
            start_time = time.time()
            
            # 加载处理器
            print("📦 加载处理器...")
            self.processor = AutoProcessor.from_pretrained(
                str(self.model_path),
                local_files_only=True  # 强制使用本地文件
            )
            
            # 加载模型
            print("🤖 加载模型 (可能需要几分钟)...")
            self.model = AutoModelForVision2Seq.from_pretrained(
                str(self.model_path),
                local_files_only=True,
                torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
                device_map="auto" if torch.cuda.is_available() else "cpu"
            )
            
            load_time = time.time() - start_time
            print(f"✅ LLaVA本地模型加载成功！({load_time:.1f}秒)")
            return True
            
        except Exception as e:
            print(f"❌ 本地模型加载失败: {e}")
            return False
    
    def analyze_image(self, image_path, prompt="请详细描述这张图片"):
        """使用本地LLaVA分析图片"""
        if not self.model or not self.processor:
            print("❌ 模型未加载，请先调用load_model()")
            return None
            
        from PIL import Image
        
        try:
            start_time = time.time()
            
            # 加载图片
            image = Image.open(image_path).convert('RGB')
            
            # 构建输入
            messages = [{"role": "user", "content": [
                {"type": "text", "text": prompt},
                {"type": "image", "image": image}
            ]}]
            
            # 处理输入
            inputs = self.processor.apply_chat_template(
                messages, 
                return_tensors="pt"
            )
            
            # 生成回复
            print("🔍 正在分析图片...")
            with torch.no_grad():
                outputs = self.model.generate(
                    **inputs,
                    max_new_tokens=512,
                    do_sample=True,
                    temperature=0.7
                )
            
            # 解码结果
            response = self.processor.decode(outputs[0], skip_special_tokens=True)
            description = response.split("assistant")[-1].strip()
            
            analysis_time = time.time() - start_time
            print(f"✅ 分析完成 ({analysis_time:.1f}秒)")
            
            return {
                "description": description,
                "analysis_time": analysis_time,
                "success": True
            }
            
        except Exception as e:
            print(f"❌ 图像分析失败: {e}")
            return {
                "description": f"分析失败: {str(e)}",
                "success": False
            }

# 使用示例
def test_local_llava():
    """测试本地LLaVA"""
    loader = LocalLLaVALoader("./local_models/llava-1.5-7b-hf")
    
    print("🧪 测试本地LLaVA模型...")
    
    if loader.load_model():
        print("🎯 模型加载成功，可以开始分析图片！")
        
        # 提供使用示例
        print("\\n💡 使用方法:")
        print("result = loader.analyze_image('your_image.jpg', '描述这张图片')")
        print("print(result['description'])")
        
        return loader
    else:
        print("❌ 本地LLaVA不可用，请先下载模型文件")
        return None

if __name__ == "__main__":
    test_local_llava()
'''
    
    with open("local_llava_loader.py", "w", encoding="utf-8") as f:
        f.write(code)
    
    print("✅ 创建了本地模型加载器: local_llava_loader.py")

def show_download_status():
    """显示当前下载状态"""
    downloader = ManualLLaVADownloader()
    
    print("📊 当前LLaVA模型状态:")
    print("=" * 40)
    
    if downloader.llava_dir.exists():
        existing, missing = downloader.check_existing_files()
        
        if existing:
            total_size = sum(size for _, size in existing)
            print(f"✅ 已下载文件: {len(existing)}个 ({total_size:.1f}MB)")
            
            # 显示配置文件状态
            config_files = ["config.json", "tokenizer.json", "preprocessor_config.json"]
            config_exists = sum(1 for f, _ in existing if f in config_files)
            print(f"  📋 配置文件: {config_exists}/{len(config_files)}")
            
            # 显示权重文件状态
            weight_files = [f for f, _ in existing if f.startswith("pytorch_model")]
            print(f"  🤖 权重文件: {len(weight_files)}/4")
            
        if missing:
            print(f"❌ 缺失文件: {len(missing)}个")
        
        # 判断模型可用性
        essential_missing = [f for f in missing if not f.startswith("pytorch_model")]
        if not essential_missing and any("pytorch_model" in f for f, _ in existing):
            print("🎉 模型基本可用！")
        elif not essential_missing:
            print("⚠️  配置完整，但缺少权重文件")
        else:
            print("❌ 模型不完整，需要继续下载")
    else:
        print("❌ 未找到本地模型文件")

def main():
    print("🎯 LLaVA手动下载工具")
    print("=" * 50)
    
    print("选择操作:")
    print("1. 查看当前下载状态")
    print("2. 仅下载配置文件 (快速，~10MB)")
    print("3. 下载完整模型 (完整功能，~13GB)")
    print("4. 创建本地加载器代码")
    print("5. 恢复中断的下载")
    
    choice = input("请选择 (1-5): ").strip()
    
    if choice == "1":
        show_download_status()
        
    elif choice == "2":
        downloader = ManualLLaVADownloader()
        model_path = downloader.download_llava_manual(download_weights=False)
        print(f"📁 配置文件已下载到: {model_path}")
        print("💡 稍后可以运行选项3下载权重文件")
        
    elif choice == "3":
        downloader = ManualLLaVADownloader()
        model_path = downloader.download_llava_manual(download_weights=True)
        print(f"🎉 模型下载完成到: {model_path}")
        
    elif choice == "4":
        create_local_model_loader()
        print("📝 本地加载器代码已创建: local_llava_loader.py")
        
    elif choice == "5":
        print("🔄 恢复中断的下载...")
        downloader = ManualLLaVADownloader()
        show_download_status()
        print()
        model_path = downloader.download_llava_manual(download_weights=True)
        print("✅ 下载恢复完成")
    
    else:
        print("❌ 无效选择")

if __name__ == "__main__":
    main()