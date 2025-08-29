"""
Real-ESRGAN图像增强服务
集成了Real-ESRGAN的核心功能用于图像超分辨率处理
"""

import cv2
import os
import torch
import numpy as np
from pathlib import Path
from typing import Optional, Dict, Any, Tuple
from datetime import datetime
import logging
import asyncio
from concurrent.futures import ThreadPoolExecutor

# 导入本地的BasicSR模块
import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "third_party"))

try:
    from basicsr.archs.rrdbnet_arch import RRDBNet
    from basicsr.archs.srvgg_arch import SRVGGNetCompact
    from basicsr.utils.download_util import load_file_from_url
    BASICSR_AVAILABLE = True
    logging.info("✅ 成功导入本地BasicSR模块")
except ImportError as e:
    BASICSR_AVAILABLE = False
    SRVGGNetCompact = None
    logging.warning(f"❌ BasicSR导入失败: {e}，将使用简化模式")

from app.core.config import settings

logger = logging.getLogger(__name__)

class RealESRGANer:
    """Real-ESRGAN图像增强器 - 从源代码移植的核心实现"""
    
    def __init__(self, 
                 scale: int,
                 model_path: str,
                 dni_weight=None,
                 model=None,
                 tile: int = 0,
                 tile_pad: int = 10,
                 pre_pad: int = 10,
                 half: bool = False,
                 device=None,
                 gpu_id=None):
        """
        初始化Real-ESRGAN增强器
        
        Args:
            scale: 放大倍数
            model_path: 模型文件路径
            model: 网络模型
            tile: 分块处理大小
            tile_pad: 分块边界填充
            pre_pad: 预填充大小
            half: 是否使用半精度
            device: 计算设备
            gpu_id: GPU ID
        """
        self.scale = scale
        self.tile_size = tile
        self.tile_pad = tile_pad
        self.pre_pad = pre_pad
        self.mod_scale = None
        self.half = half

        # 初始化设备
        if gpu_id:
            self.device = torch.device(
                f'cuda:{gpu_id}' if torch.cuda.is_available() else 'cpu') if device is None else device
        else:
            self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu') if device is None else device

        # 初始化模型
        if not BASICSR_AVAILABLE:
            logger.warning("BasicSR未安装，使用简化版本的Real-ESRGAN功能")
            self.simple_mode = True
            # 使用简化的双立方插值作为fallback
            self.model = None
        else:
            self.simple_mode = False
            # 加载模型
            if isinstance(model_path, list):
                # DNI模式
                assert len(model_path) == len(dni_weight), 'model_path and dni_weight should have the same length.'
                loadnet = self._dni(model_path[0], model_path[1], dni_weight)
            else:
                # 标准模式
                if model_path.startswith('https://'):
                    model_path = load_file_from_url(
                        url=model_path, 
                        model_dir=os.path.join(settings.BASE_DIR, 'weights'), 
                        progress=True, 
                        file_name=None
                    )
                loadnet = torch.load(model_path, map_location=torch.device('cpu'))

            # 加载模型权重
            if 'params_ema' in loadnet:
                keyname = 'params_ema'
            else:
                keyname = 'params'
            model.load_state_dict(loadnet[keyname], strict=True)

            model.eval()
            self.model = model.to(self.device)
            if self.half:
                self.model = self.model.half()

    def _dni(self, net_a: str, net_b: str, dni_weight: list, key: str = 'params', loc: str = 'cpu'):
        """深度网络插值"""
        net_a = torch.load(net_a, map_location=torch.device(loc))
        net_b = torch.load(net_b, map_location=torch.device(loc))
        for k, v_a in net_a[key].items():
            net_a[key][k] = dni_weight[0] * v_a + dni_weight[1] * net_b[key][k]
        return net_a

    def _pre_process(self, img: np.ndarray):
        """预处理图像"""
        img = torch.from_numpy(np.transpose(img, (2, 0, 1))).float()
        self.img = img.unsqueeze(0).to(self.device)
        if self.half:
            self.img = self.img.half()

        # 预填充
        if self.pre_pad != 0:
            self.img = torch.nn.functional.pad(self.img, (0, self.pre_pad, 0, self.pre_pad), 'reflect')
        
        # 模块填充以确保边界可分割
        if self.scale == 2:
            self.mod_scale = 2
        elif self.scale == 1:
            self.mod_scale = 4
            
        if self.mod_scale is not None:
            self.mod_pad_h, self.mod_pad_w = 0, 0
            _, _, h, w = self.img.size()
            if (h % self.mod_scale != 0):
                self.mod_pad_h = (self.mod_scale - h % self.mod_scale)
            if (w % self.mod_scale != 0):
                self.mod_pad_w = (self.mod_scale - w % self.mod_scale)
            self.img = torch.nn.functional.pad(self.img, (0, self.mod_pad_w, 0, self.mod_pad_h), 'reflect')

    def _process(self):
        """模型推理"""
        self.output = self.model(self.img)

    def _post_process(self):
        """后处理"""
        # 移除额外的填充
        if self.mod_scale is not None:
            _, _, h, w = self.output.size()
            self.output = self.output[:, :, 0:h - self.mod_pad_h * self.scale, 0:w - self.mod_pad_w * self.scale]
        # 移除预填充
        if self.pre_pad != 0:
            _, _, h, w = self.output.size()
            self.output = self.output[:, :, 0:h - self.pre_pad * self.scale, 0:w - self.pre_pad * self.scale]
        return self.output

    @torch.no_grad()
    def enhance(self, img: np.ndarray, outscale: Optional[float] = None, alpha_upsampler: str = 'realesrgan') -> Tuple[np.ndarray, str]:
        """
        增强图像
        
        Args:
            img: 输入图像（numpy数组）
            outscale: 输出缩放比例
            alpha_upsampler: Alpha通道上采样器
            
        Returns:
            增强后的图像和模式
        """
        h_input, w_input = img.shape[0:2]
        
        # 简化模式：使用双立方插值
        if self.simple_mode:
            logger.info("使用简化模式进行图像增强（双立方插值）")
            scale = outscale if outscale else self.scale
            new_width = int(w_input * scale)
            new_height = int(h_input * scale)
            
            if len(img.shape) == 2:
                img_mode = 'L'
                output = cv2.resize(img, (new_width, new_height), interpolation=cv2.INTER_CUBIC)
            elif img.shape[2] == 4:
                img_mode = 'RGBA'  
                output = cv2.resize(img, (new_width, new_height), interpolation=cv2.INTER_CUBIC)
            else:
                img_mode = 'RGB'
                output = cv2.resize(img, (new_width, new_height), interpolation=cv2.INTER_CUBIC)
            
            return output, img_mode
        
        # 完整模式：使用Real-ESRGAN模型
        # 图像预处理
        img = img.astype(np.float32)
        if np.max(img) > 256:  # 16位图像
            max_range = 65535
            logger.info('检测到16位输入图像')
        else:
            max_range = 255
        img = img / max_range
        
        if len(img.shape) == 2:  # 灰度图
            img_mode = 'L'
            img = cv2.cvtColor(img, cv2.COLOR_GRAY2RGB)
        elif img.shape[2] == 4:  # RGBA图像
            img_mode = 'RGBA'
            alpha = img[:, :, 3]
            img = img[:, :, 0:3]
            img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            if alpha_upsampler == 'realesrgan':
                alpha = cv2.cvtColor(alpha, cv2.COLOR_GRAY2RGB)
        else:
            img_mode = 'RGB'
            img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

        # 处理主图像（不包括alpha通道）
        self._pre_process(img)
        if self.tile_size > 0:
            self._tile_process()
        else:
            self._process()
        output_img = self._post_process()
        output_img = output_img.data.squeeze().float().cpu().clamp_(0, 1).numpy()
        output_img = np.transpose(output_img[[2, 1, 0], :, :], (1, 2, 0))
        
        if img_mode == 'L':
            output_img = cv2.cvtColor(output_img, cv2.COLOR_BGR2GRAY)

        # 处理alpha通道
        if img_mode == 'RGBA':
            if alpha_upsampler == 'realesrgan':
                self._pre_process(alpha)
                if self.tile_size > 0:
                    self._tile_process()
                else:
                    self._process()
                output_alpha = self._post_process()
                output_alpha = output_alpha.data.squeeze().float().cpu().clamp_(0, 1).numpy()
                output_alpha = np.transpose(output_alpha[[2, 1, 0], :, :], (1, 2, 0))
                output_alpha = cv2.cvtColor(output_alpha, cv2.COLOR_BGR2GRAY)
            else:
                h, w = alpha.shape[0:2]
                output_alpha = cv2.resize(alpha, (w * self.scale, h * self.scale), interpolation=cv2.INTER_LINEAR)

            # 合并alpha通道
            output_img = cv2.cvtColor(output_img, cv2.COLOR_BGR2BGRA)
            output_img[:, :, 3] = output_alpha

        # 输出处理
        if max_range == 65535:  # 16位图像
            output = (output_img * 65535.0).round().astype(np.uint16)
        else:
            output = (output_img * 255.0).round().astype(np.uint8)

        if outscale is not None and outscale != float(self.scale):
            output = cv2.resize(
                output, (
                    int(w_input * outscale),
                    int(h_input * outscale),
                ), interpolation=cv2.INTER_LANCZOS4)

        return output, img_mode

    def _tile_process(self):
        """分块处理大图像以避免显存不足"""
        import math
        
        batch, channel, height, width = self.img.shape
        output_height = height * self.scale
        output_width = width * self.scale
        output_shape = (batch, channel, output_height, output_width)

        self.output = self.img.new_zeros(output_shape)
        tiles_x = math.ceil(width / self.tile_size)
        tiles_y = math.ceil(height / self.tile_size)

        for y in range(tiles_y):
            for x in range(tiles_x):
                # 提取分块
                ofs_x = x * self.tile_size
                ofs_y = y * self.tile_size
                
                input_start_x = ofs_x
                input_end_x = min(ofs_x + self.tile_size, width)
                input_start_y = ofs_y
                input_end_y = min(ofs_y + self.tile_size, height)

                # 添加填充的分块区域
                input_start_x_pad = max(input_start_x - self.tile_pad, 0)
                input_end_x_pad = min(input_end_x + self.tile_pad, width)
                input_start_y_pad = max(input_start_y - self.tile_pad, 0)
                input_end_y_pad = min(input_end_y + self.tile_pad, height)

                input_tile_width = input_end_x - input_start_x
                input_tile_height = input_end_y - input_start_y
                input_tile = self.img[:, :, input_start_y_pad:input_end_y_pad, input_start_x_pad:input_end_x_pad]

                # 放大分块
                try:
                    with torch.no_grad():
                        output_tile = self.model(input_tile)
                except RuntimeError as error:
                    logger.error(f'处理分块时出错: {error}')
                    raise

                # 输出分块区域
                output_start_x = input_start_x * self.scale
                output_end_x = input_end_x * self.scale
                output_start_y = input_start_y * self.scale
                output_end_y = input_end_y * self.scale

                # 无填充的输出分块区域
                output_start_x_tile = (input_start_x - input_start_x_pad) * self.scale
                output_end_x_tile = output_start_x_tile + input_tile_width * self.scale
                output_start_y_tile = (input_start_y - input_start_y_pad) * self.scale
                output_end_y_tile = output_start_y_tile + input_tile_height * self.scale

                # 将分块放入输出图像
                self.output[:, :, output_start_y:output_end_y,
                            output_start_x:output_end_x] = output_tile[:, :, output_start_y_tile:output_end_y_tile,
                                                                       output_start_x_tile:output_end_x_tile]


class RealESRGANService:
    """Real-ESRGAN图像增强服务"""
    
    def __init__(self):
        self.models_dir = Path(settings.BASE_DIR) / "weights"
        self.models_dir.mkdir(exist_ok=True)
        self.executor = ThreadPoolExecutor(max_workers=2)
        self.models = {}  # 缓存加载的模型
        
    def _get_model_config(self, model_name: str) -> Dict[str, Any]:
        """获取模型配置"""
        if not BASICSR_AVAILABLE:
            # 简化模式配置
            simple_configs = {
                'RealESRGAN_x4plus': {'netscale': 4, 'model': None},
                'RealESRNet_x4plus': {'netscale': 4, 'model': None}, 
                'RealESRGAN_x4plus_anime_6B': {'netscale': 4, 'model': None},
                'RealESRGAN_x2plus': {'netscale': 2, 'model': None},
                'realesr-animevideov3': {'netscale': 4, 'model': None},
                'realesr-general-x4v3': {'netscale': 4, 'model': None}
            }
            
            if model_name not in simple_configs:
                raise ValueError(f"不支持的模型: {model_name}")
            
            return simple_configs[model_name]
            
        # 使用已导入的BasicSR模块
        
        configs = {
            'RealESRGAN_x4plus': {
                'model': RRDBNet(num_in_ch=3, num_out_ch=3, num_feat=64, num_block=23, num_grow_ch=32, scale=4),
                'netscale': 4,
                'file_url': ['https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth']
            },
            'RealESRNet_x4plus': {
                'model': RRDBNet(num_in_ch=3, num_out_ch=3, num_feat=64, num_block=23, num_grow_ch=32, scale=4),
                'netscale': 4,
                'file_url': ['https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.1/RealESRNet_x4plus.pth']
            },
            'RealESRGAN_x4plus_anime_6B': {
                'model': RRDBNet(num_in_ch=3, num_out_ch=3, num_feat=64, num_block=6, num_grow_ch=32, scale=4),
                'netscale': 4,
                'file_url': ['https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.2.4/RealESRGAN_x4plus_anime_6B.pth']
            },
            'RealESRGAN_x2plus': {
                'model': RRDBNet(num_in_ch=3, num_out_ch=3, num_feat=64, num_block=23, num_grow_ch=32, scale=2),
                'netscale': 2,
                'file_url': ['https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.1/RealESRGAN_x2plus.pth']
            }
        }
        
        # 如果可以导入SRVGGNetCompact，添加相应的模型
        if SRVGGNetCompact:
            configs.update({
                'realesr-animevideov3': {
                    'model': SRVGGNetCompact(num_in_ch=3, num_out_ch=3, num_feat=64, num_conv=16, upscale=4, act_type='prelu'),
                    'netscale': 4,
                    'file_url': ['https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesr-animevideov3.pth']
                },
                'realesr-general-x4v3': {
                    'model': SRVGGNetCompact(num_in_ch=3, num_out_ch=3, num_feat=64, num_conv=32, upscale=4, act_type='prelu'),
                    'netscale': 4,
                    'file_url': [
                        'https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesr-general-wdn-x4v3.pth',
                        'https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesr-general-x4v3.pth'
                    ]
                }
            })
        
        if model_name not in configs:
            raise ValueError(f"不支持的模型: {model_name}")
            
        return configs[model_name]

    async def _load_model(self, model_name: str, **kwargs) -> RealESRGANer:
        """异步加载模型"""
        if model_name in self.models:
            return self.models[model_name]
            
        def _load():
            config = self._get_model_config(model_name)
            
            if not BASICSR_AVAILABLE:
                # 简化模式：创建简单的增强器
                upsampler = RealESRGANer(
                    scale=config['netscale'],
                    model_path=None,  # 简化模式不需要模型路径
                    model=config['model'],  # None
                    tile=0,  # 简化模式不支持分块
                    tile_pad=0,
                    pre_pad=0,
                    half=False,
                    gpu_id=None
                )
                logger.info(f"使用简化模式创建 {model_name} 增强器")
                return upsampler
            
            # 完整模式：加载真实模型
            model_path = self.models_dir / f"{model_name}.pth"
            if not model_path.exists():
                # 下载模型
                logger.info(f"下载模型 {model_name}...")
                from basicsr.utils.download_util import load_file_from_url
                for url in config['file_url']:
                    model_path = load_file_from_url(
                        url=url, 
                        model_dir=str(self.models_dir), 
                        progress=True, 
                        file_name=None
                    )
                    break
            
            # 创建增强器
            upsampler = RealESRGANer(
                scale=config['netscale'],
                model_path=str(model_path),
                model=config['model'],
                tile=kwargs.get('tile', 0),
                tile_pad=kwargs.get('tile_pad', 10),
                pre_pad=kwargs.get('pre_pad', 0),
                half=kwargs.get('half', not kwargs.get('fp32', False)),
                gpu_id=kwargs.get('gpu_id', None)
            )
            
            return upsampler
        
        # 在线程池中加载模型
        loop = asyncio.get_event_loop()
        upsampler = await loop.run_in_executor(self.executor, _load)
        
        # 缓存模型
        self.models[model_name] = upsampler
        logger.info(f"模型 {model_name} 加载成功")
        
        return upsampler

    async def enhance_image(
        self,
        image_path: str,
        model_name: str = "RealESRGAN_x4plus",
        outscale: float = 4.0,
        **kwargs
    ) -> Dict[str, Any]:
        """
        增强图像
        
        Args:
            image_path: 输入图像路径
            model_name: 使用的模型名称
            outscale: 输出缩放比例
            **kwargs: 其他参数
            
        Returns:
            增强结果
        """
        try:
            start_time = datetime.now()
            
            # 验证输入文件
            input_path = Path(image_path)
            if not input_path.exists():
                raise FileNotFoundError(f"输入文件不存在: {image_path}")
            
            # 加载模型
            upsampler = await self._load_model(model_name, **kwargs)
            
            # 异步处理图像
            def _enhance():
                # 读取图像
                img = cv2.imread(str(input_path), cv2.IMREAD_UNCHANGED)
                if img is None:
                    raise ValueError(f"无法读取图像文件: {image_path}")
                
                # 增强图像
                try:
                    output, img_mode = upsampler.enhance(img, outscale=outscale)
                    return output, img_mode
                except Exception as e:
                    logger.error(f"图像增强失败: {e}")
                    raise
            
            # 在线程池中处理
            loop = asyncio.get_event_loop()
            output, img_mode = await loop.run_in_executor(self.executor, _enhance)
            
            # 生成输出文件名
            output_dir = input_path.parent / "enhanced"
            output_dir.mkdir(exist_ok=True)
            
            suffix = kwargs.get('suffix', 'enhanced')
            if kwargs.get('ext', 'auto') == 'auto':
                extension = input_path.suffix[1:]
            else:
                extension = kwargs.get('ext')
                
            if img_mode == 'RGBA':
                extension = 'png'
                
            output_filename = f"{input_path.stem}_{suffix}.{extension}"
            output_path = output_dir / output_filename
            
            # 保存结果
            def _save():
                cv2.imwrite(str(output_path), output)
                return str(output_path)
            
            saved_path = await loop.run_in_executor(self.executor, _save)
            
            end_time = datetime.now()
            processing_time = (end_time - start_time).total_seconds()
            
            # 获取文件信息
            output_size = output_path.stat().st_size
            original_size = input_path.stat().st_size
            
            return {
                "success": True,
                "input_path": str(input_path),
                "output_path": saved_path,
                "model_used": model_name,
                "outscale": outscale,
                "img_mode": img_mode,
                "processing_time": processing_time,
                "original_size": original_size,
                "enhanced_size": output_size,
                "size_ratio": output_size / original_size if original_size > 0 else 0,
                "timestamp": end_time.isoformat()
            }
            
        except Exception as e:
            logger.error(f"图像增强服务失败: {e}")
            return {
                "success": False,
                "error": str(e),
                "input_path": image_path,
                "model_used": model_name,
                "timestamp": datetime.now().isoformat()
            }

    def get_available_models(self) -> list:
        """获取可用的模型列表"""
        return [
            "RealESRGAN_x4plus",
            "RealESRNet_x4plus", 
            "RealESRGAN_x4plus_anime_6B",
            "RealESRGAN_x2plus",
            "realesr-animevideov3",
            "realesr-general-x4v3"
        ]

    async def cleanup(self):
        """清理资源"""
        self.models.clear()
        self.executor.shutdown(wait=True)