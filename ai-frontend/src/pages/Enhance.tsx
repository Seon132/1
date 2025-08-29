/**
 * 图像增强页面
 */
import React, { useState, useCallback } from 'react';
import { CloudArrowUpIcon, PhotoIcon, SparklesIcon, ArrowDownTrayIcon, EyeIcon, Cog6ToothIcon } from '@heroicons/react/24/outline';

interface EnhanceTask {
  id: string;
  original_file: string;
  enhanced_file?: string;
  method: 'real-esrgan' | 'esrgan' | 'waifu2x' | 'lanczos';
  scale_factor: number;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  progress: number;
  created_at: string;
  completed_at?: string;
  error_message?: string;
  file_size_before: number;
  file_size_after?: number;
}

const Enhance: React.FC = () => {
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [enhanceMethod, setEnhanceMethod] = useState<'real-esrgan' | 'esrgan' | 'waifu2x' | 'lanczos'>('real-esrgan');
  const [scaleFactor, setScaleFactor] = useState(2);
  const [dragOver, setDragOver] = useState(false);
  const [tasks, setTasks] = useState<EnhanceTask[]>([]);
  const [processing, setProcessing] = useState(false);

  const enhanceMethods = [
    {
      id: 'real-esrgan',
      name: 'Real-ESRGAN',
      description: '最新的深度学习增强算法，适合真实照片',
      scales: [2, 4],
      quality: '优秀',
      speed: '中等',
    },
    {
      id: 'esrgan',
      name: 'ESRGAN',
      description: '经典的生成对抗网络算法，效果稳定',
      scales: [2, 4],
      quality: '良好',
      speed: '较慢',
    },
    {
      id: 'waifu2x',
      name: 'Waifu2x',
      description: '专为动漫图像设计的增强算法',
      scales: [2],
      quality: '良好',
      speed: '快速',
    },
    {
      id: 'lanczos',
      name: 'Lanczos',
      description: '传统插值算法，速度快但效果一般',
      scales: [2, 3, 4, 8],
      quality: '一般',
      speed: '最快',
    },
  ];

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(true);
  }, []);

  const handleDragLeave = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
  }, []);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    const files = Array.from(e.dataTransfer.files).filter(file => 
      file.type.startsWith('image/')
    );
    setSelectedFiles(prev => [...prev, ...files]);
  }, []);

  const handleFileSelect = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) {
      const files = Array.from(e.target.files);
      setSelectedFiles(prev => [...prev, ...files]);
    }
  }, []);

  const removeFile = (index: number) => {
    setSelectedFiles(prev => prev.filter((_, i) => i !== index));
  };

  const startEnhancement = async () => {
    if (selectedFiles.length === 0) return;

    setProcessing(true);
    
    const newTasks: EnhanceTask[] = selectedFiles.map((file, index) => ({
      id: `enhance_${Date.now()}_${index}`,
      original_file: file.name,
      method: enhanceMethod,
      scale_factor: scaleFactor,
      status: 'pending',
      progress: 0,
      created_at: new Date().toISOString(),
      file_size_before: file.size,
    }));

    setTasks(prev => [...newTasks, ...prev]);
    setSelectedFiles([]);

    // 模拟增强处理
    for (let i = 0; i < newTasks.length; i++) {
      const task = newTasks[i];
      
      // 开始处理
      setTimeout(() => {
        setTasks(prev => prev.map(t => 
          t.id === task.id ? { ...t, status: 'processing' } : t
        ));
      }, i * 1000);

      // 模拟进度更新
      const progressInterval = setInterval(() => {
        setTasks(prev => prev.map(t => {
          if (t.id === task.id && t.status === 'processing') {
            const newProgress = Math.min(t.progress + Math.random() * 15, 100);
            if (newProgress >= 100) {
              clearInterval(progressInterval);
              return {
                ...t,
                status: 'completed',
                progress: 100,
                completed_at: new Date().toISOString(),
                enhanced_file: `enhanced_${t.original_file}`,
                file_size_after: Math.round(t.file_size_before * scaleFactor * scaleFactor * 0.8),
              };
            }
            return { ...t, progress: newProgress };
          }
          return t;
        }));
      }, 500);

      // 清理定时器
      setTimeout(() => {
        clearInterval(progressInterval);
      }, 10000);
    }

    setProcessing(false);
  };

  const formatFileSize = (bytes: number) => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  const getMethodInfo = (methodId: string) => {
    return enhanceMethods.find(m => m.id === methodId) || enhanceMethods[0];
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'completed':
        return 'text-green-600 bg-green-100';
      case 'processing':
        return 'text-blue-600 bg-blue-100';
      case 'failed':
        return 'text-red-600 bg-red-100';
      default:
        return 'text-gray-600 bg-gray-100';
    }
  };

  return (
    <div className="p-6 max-w-7xl mx-auto">
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-gray-900 mb-2">图像增强</h1>
        <p className="text-gray-600">使用AI算法提升图像质量和分辨率</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-8">
        {/* 文件上传区域 */}
        <div className="lg:col-span-2">
          <div className="bg-white rounded-lg border border-gray-200 p-6">
            <h2 className="text-lg font-semibold text-gray-900 mb-4">选择图像文件</h2>
            
            {/* 拖拽上传区域 */}
            <div
              className={`relative border-2 border-dashed rounded-lg p-8 text-center transition-colors mb-6 ${
                dragOver
                  ? 'border-primary-500 bg-primary-50'
                  : 'border-gray-300 hover:border-gray-400'
              }`}
              onDragOver={handleDragOver}
              onDragLeave={handleDragLeave}
              onDrop={handleDrop}
            >
              <input
                type="file"
                multiple
                accept="image/*"
                onChange={handleFileSelect}
                className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
                disabled={processing}
              />
              
              <CloudArrowUpIcon className="mx-auto h-12 w-12 text-gray-400 mb-4" />
              <p className="text-lg font-medium text-gray-900 mb-1">
                拖拽图像到此处或点击选择
              </p>
              <p className="text-sm text-gray-600">
                支持 JPG, PNG, WebP 等格式，最大 50MB
              </p>
            </div>

            {/* 已选择的文件 */}
            {selectedFiles.length > 0 && (
              <div>
                <h3 className="text-sm font-medium text-gray-900 mb-3">
                  已选择 {selectedFiles.length} 个文件
                </h3>
                <div className="space-y-2 max-h-40 overflow-y-auto">
                  {selectedFiles.map((file, index) => (
                    <div key={index} className="flex items-center justify-between bg-gray-50 p-3 rounded-md">
                      <div className="flex items-center space-x-3">
                        <PhotoIcon className="h-5 w-5 text-gray-400" />
                        <div>
                          <p className="text-sm font-medium text-gray-900 truncate">{file.name}</p>
                          <p className="text-xs text-gray-500">{formatFileSize(file.size)}</p>
                        </div>
                      </div>
                      <button
                        onClick={() => removeFile(index)}
                        className="text-red-600 hover:text-red-800 text-sm"
                      >
                        移除
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* 开始处理按钮 */}
            <button
              onClick={startEnhancement}
              disabled={selectedFiles.length === 0 || processing}
              className="w-full mt-6 flex items-center justify-center space-x-2 px-4 py-3 bg-primary-600 text-white rounded-md hover:bg-primary-700 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {processing ? (
                <>
                  <div className="animate-spin rounded-full h-5 w-5 border-b-2 border-white"></div>
                  <span>处理中...</span>
                </>
              ) : (
                <>
                  <SparklesIcon className="h-5 w-5" />
                  <span>开始增强 ({selectedFiles.length} 个文件)</span>
                </>
              )}
            </button>
          </div>
        </div>

        {/* 设置面板 */}
        <div className="space-y-6">
          {/* 增强算法选择 */}
          <div className="bg-white rounded-lg border border-gray-200 p-6">
            <h2 className="text-lg font-semibold text-gray-900 mb-4">增强算法</h2>
            
            <div className="space-y-3">
              {enhanceMethods.map((method) => (
                <label key={method.id} className="block">
                  <div className={`border rounded-lg p-4 cursor-pointer transition-colors ${
                    enhanceMethod === method.id
                      ? 'border-primary-500 bg-primary-50'
                      : 'border-gray-200 hover:border-gray-300'
                  }`}>
                    <div className="flex items-center space-x-3">
                      <input
                        type="radio"
                        name="enhance_method"
                        value={method.id}
                        checked={enhanceMethod === method.id}
                        onChange={(e) => setEnhanceMethod(e.target.value as any)}
                        className="text-primary-600 focus:ring-primary-500"
                      />
                      <div className="flex-1">
                        <div className="flex items-center justify-between">
                          <h3 className="text-sm font-medium text-gray-900">{method.name}</h3>
                          <div className="flex items-center space-x-2 text-xs">
                            <span className="text-gray-500">质量: {method.quality}</span>
                            <span className="text-gray-500">速度: {method.speed}</span>
                          </div>
                        </div>
                        <p className="text-xs text-gray-600 mt-1">{method.description}</p>
                      </div>
                    </div>
                  </div>
                </label>
              ))}
            </div>
          </div>

          {/* 放大倍数 */}
          <div className="bg-white rounded-lg border border-gray-200 p-6">
            <h2 className="text-lg font-semibold text-gray-900 mb-4">放大倍数</h2>
            
            <div className="space-y-3">
              {getMethodInfo(enhanceMethod).scales.map((scale) => (
                <label key={scale} className="flex items-center">
                  <input
                    type="radio"
                    name="scale_factor"
                    value={scale}
                    checked={scaleFactor === scale}
                    onChange={(e) => setScaleFactor(Number(e.target.value))}
                    className="w-4 h-4 text-primary-600 border-gray-300 focus:ring-primary-500"
                  />
                  <span className="ml-3 text-sm text-gray-900">{scale}x 放大</span>
                </label>
              ))}
            </div>

            <div className="mt-4 text-xs text-gray-500">
              <p>放大倍数越高，处理时间越长，文件大小越大</p>
            </div>
          </div>

          {/* 处理统计 */}
          <div className="bg-white rounded-lg border border-gray-200 p-6">
            <h2 className="text-lg font-semibold text-gray-900 mb-4">处理统计</h2>
            
            <div className="space-y-3 text-sm">
              <div className="flex justify-between">
                <span className="text-gray-600">总任务:</span>
                <span className="font-medium">{tasks.length}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">处理中:</span>
                <span className="font-medium text-blue-600">
                  {tasks.filter(t => t.status === 'processing').length}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">已完成:</span>
                <span className="font-medium text-green-600">
                  {tasks.filter(t => t.status === 'completed').length}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-600">失败:</span>
                <span className="font-medium text-red-600">
                  {tasks.filter(t => t.status === 'failed').length}
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* 处理任务列表 */}
      {tasks.length > 0 && (
        <div className="bg-white rounded-lg border border-gray-200 p-6">
          <div className="flex items-center justify-between mb-6">
            <h2 className="text-lg font-semibold text-gray-900">处理任务</h2>
            <span className="text-sm text-gray-500">{tasks.length} 个任务</span>
          </div>

          <div className="space-y-4">
            {tasks.map((task) => (
              <div key={task.id} className="border border-gray-200 rounded-lg p-4">
                <div className="flex items-start justify-between mb-3">
                  <div className="flex-1">
                    <div className="flex items-center space-x-3 mb-2">
                      <PhotoIcon className="h-5 w-5 text-gray-400" />
                      <h3 className="font-medium text-gray-900">{task.original_file}</h3>
                      <span className={`px-2 py-1 rounded-full text-xs font-medium ${getStatusColor(task.status)}`}>
                        {task.status === 'pending' ? '等待中' :
                         task.status === 'processing' ? '处理中' :
                         task.status === 'completed' ? '已完成' : '失败'}
                      </span>
                    </div>
                    
                    <div className="flex items-center space-x-4 text-sm text-gray-500">
                      <span>算法: {getMethodInfo(task.method).name}</span>
                      <span>倍数: {task.scale_factor}x</span>
                      <span>原大小: {formatFileSize(task.file_size_before)}</span>
                      {task.file_size_after && (
                        <span>增强后: {formatFileSize(task.file_size_after)}</span>
                      )}
                    </div>
                  </div>

                  <div className="flex items-center space-x-2">
                    {task.status === 'completed' && (
                      <>
                        <button
                          className="p-2 text-gray-600 hover:bg-gray-50 rounded-md"
                          title="预览对比"
                        >
                          <EyeIcon className="h-4 w-4" />
                        </button>
                        <button
                          className="p-2 text-gray-600 hover:bg-gray-50 rounded-md"
                          title="下载增强图像"
                        >
                          <ArrowDownTrayIcon className="h-4 w-4" />
                        </button>
                      </>
                    )}
                  </div>
                </div>

                {/* 进度条 */}
                {(task.status === 'processing' || task.status === 'completed') && (
                  <div>
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-sm font-medium text-gray-700">进度</span>
                      <span className="text-sm font-medium text-gray-900">{Math.round(task.progress)}%</span>
                    </div>
                    <div className="w-full bg-gray-200 rounded-full h-2">
                      <div 
                        className={`h-2 rounded-full transition-all ${
                          task.status === 'completed' ? 'bg-green-500' : 'bg-blue-500'
                        }`}
                        style={{ width: `${task.progress}%` }}
                      ></div>
                    </div>
                  </div>
                )}

                {/* 错误信息 */}
                {task.error_message && (
                  <div className="mt-3 bg-red-50 border border-red-200 rounded-md p-3">
                    <p className="text-sm text-red-700">{task.error_message}</p>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 空状态 */}
      {tasks.length === 0 && (
        <div className="bg-white rounded-lg border border-gray-200 p-12 text-center">
          <SparklesIcon className="mx-auto h-12 w-12 text-gray-400 mb-4" />
          <h3 className="text-lg font-medium text-gray-900 mb-2">开始图像增强</h3>
          <p className="text-gray-500 mb-4">
            选择图像文件并配置增强参数，让AI帮您提升图像质量
          </p>
          <div className="flex items-center justify-center space-x-6 text-sm text-gray-500">
            <div className="text-center">
              <div className="text-2xl mb-1">🔍</div>
              <span>细节增强</span>
            </div>
            <div className="text-center">
              <div className="text-2xl mb-1">📈</div>
              <span>分辨率提升</span>
            </div>
            <div className="text-center">
              <div className="text-2xl mb-1">✨</div>
              <span>噪点清除</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default Enhance;