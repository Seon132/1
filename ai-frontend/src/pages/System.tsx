/**
 * 系统监控页面
 */
import React, { useState, useEffect } from 'react';
import { 
  CpuChipIcon, 
  CircleStackIcon, 
  ServerIcon, 
  SignalIcon, 
  ExclamationTriangleIcon,
  CheckCircleIcon,
  ClockIcon,
  ChartBarIcon,
  DocumentTextIcon
} from '@heroicons/react/24/outline';

interface SystemMetrics {
  cpu_usage: number;
  memory_usage: number;
  disk_usage: number;
  network_io: {
    bytes_sent: number;
    bytes_received: number;
  };
  active_tasks: number;
  total_files: number;
  uptime: number;
}

interface ServiceStatus {
  name: string;
  status: 'running' | 'stopped' | 'error';
  port?: number;
  uptime: number;
  last_check: string;
}

interface SystemLog {
  id: string;
  timestamp: string;
  level: 'info' | 'warning' | 'error' | 'debug';
  source: string;
  message: string;
}

const System: React.FC = () => {
  const [metrics, setMetrics] = useState<SystemMetrics | null>(null);
  const [services, setServices] = useState<ServiceStatus[]>([]);
  const [logs, setLogs] = useState<SystemLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedLogLevel, setSelectedLogLevel] = useState('all');
  const [autoRefresh, setAutoRefresh] = useState(true);

  // 模拟数据
  const mockMetrics: SystemMetrics = {
    cpu_usage: 45.2,
    memory_usage: 67.8,
    disk_usage: 34.1,
    network_io: {
      bytes_sent: 1024 * 1024 * 150, // 150MB
      bytes_received: 1024 * 1024 * 89, // 89MB
    },
    active_tasks: 3,
    total_files: 1247,
    uptime: 86400 * 2 + 3600 * 5 + 60 * 23, // 2天5小时23分钟
  };

  const mockServices: ServiceStatus[] = [
    {
      name: 'FastAPI 服务器',
      status: 'running',
      port: 8000,
      uptime: 86400 * 2,
      last_check: new Date().toISOString(),
    },
    {
      name: 'Celery Worker',
      status: 'running',
      uptime: 86400 * 2 - 3600,
      last_check: new Date().toISOString(),
    },
    {
      name: 'Redis 缓存',
      status: 'running',
      port: 6379,
      uptime: 86400 * 7,
      last_check: new Date().toISOString(),
    },
    {
      name: '文件存储服务',
      status: 'running',
      uptime: 86400 * 2,
      last_check: new Date().toISOString(),
    },
  ];

  const mockLogs: SystemLog[] = [
    {
      id: '1',
      timestamp: new Date(Date.now() - 60000).toISOString(),
      level: 'info',
      source: 'API',
      message: '用户上传图像: example.jpg (2.3MB)',
    },
    {
      id: '2',
      timestamp: new Date(Date.now() - 120000).toISOString(),
      level: 'info',
      source: 'Worker',
      message: 'Google Lens 搜索任务完成，找到 5 个相似结果',
    },
    {
      id: '3',
      timestamp: new Date(Date.now() - 300000).toISOString(),
      level: 'warning',
      source: 'System',
      message: '内存使用率超过 60%，建议清理缓存',
    },
    {
      id: '4',
      timestamp: new Date(Date.now() - 600000).toISOString(),
      level: 'info',
      source: 'API',
      message: 'Real-ESRGAN 增强任务启动',
    },
    {
      id: '5',
      timestamp: new Date(Date.now() - 900000).toISOString(),
      level: 'error',
      source: 'Worker',
      message: 'TinEye API 连接超时，正在重试',
    },
    {
      id: '6',
      timestamp: new Date(Date.now() - 1200000).toISOString(),
      level: 'info',
      source: 'System',
      message: '系统健康检查通过',
    },
  ];

  useEffect(() => {
    // 模拟数据加载
    setTimeout(() => {
      setMetrics(mockMetrics);
      setServices(mockServices);
      setLogs(mockLogs);
      setLoading(false);
    }, 1000);
  }, []);

  useEffect(() => {
    if (!autoRefresh) return;

    const interval = setInterval(() => {
      // 模拟实时数据更新
      setMetrics(prev => prev ? {
        ...prev,
        cpu_usage: Math.max(10, Math.min(90, prev.cpu_usage + (Math.random() - 0.5) * 10)),
        memory_usage: Math.max(20, Math.min(85, prev.memory_usage + (Math.random() - 0.5) * 5)),
        disk_usage: prev.disk_usage,
        network_io: {
          bytes_sent: prev.network_io.bytes_sent + Math.random() * 1024 * 100,
          bytes_received: prev.network_io.bytes_received + Math.random() * 1024 * 80,
        },
        active_tasks: Math.max(0, Math.min(10, prev.active_tasks + Math.floor((Math.random() - 0.5) * 3))),
        uptime: prev.uptime + 5,
      } : null);

      // 随机添加新日志
      if (Math.random() < 0.3) {
        const newLog: SystemLog = {
          id: Date.now().toString(),
          timestamp: new Date().toISOString(),
          level: ['info', 'warning', 'error'][Math.floor(Math.random() * 3)] as any,
          source: ['API', 'Worker', 'System'][Math.floor(Math.random() * 3)],
          message: [
            '新的搜索任务已开始',
            '文件上传完成',
            '缓存已清理',
            '健康检查通过',
            'API 响应时间正常',
          ][Math.floor(Math.random() * 5)],
        };
        setLogs(prev => [newLog, ...prev.slice(0, 49)]);
      }
    }, 5000);

    return () => clearInterval(interval);
  }, [autoRefresh]);

  const formatBytes = (bytes: number) => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  const formatUptime = (seconds: number) => {
    const days = Math.floor(seconds / (24 * 3600));
    const hours = Math.floor((seconds % (24 * 3600)) / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    
    if (days > 0) return `${days}天 ${hours}小时 ${minutes}分钟`;
    if (hours > 0) return `${hours}小时 ${minutes}分钟`;
    return `${minutes}分钟`;
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'running':
        return 'text-green-600 bg-green-100';
      case 'stopped':
        return 'text-gray-600 bg-gray-100';
      case 'error':
        return 'text-red-600 bg-red-100';
      default:
        return 'text-gray-600 bg-gray-100';
    }
  };

  const getLogLevelColor = (level: string) => {
    switch (level) {
      case 'error':
        return 'text-red-600 bg-red-50 border-red-200';
      case 'warning':
        return 'text-yellow-600 bg-yellow-50 border-yellow-200';
      case 'info':
        return 'text-blue-600 bg-blue-50 border-blue-200';
      case 'debug':
        return 'text-gray-600 bg-gray-50 border-gray-200';
      default:
        return 'text-gray-600 bg-gray-50 border-gray-200';
    }
  };

  const getUsageColor = (usage: number) => {
    if (usage < 50) return 'bg-green-500';
    if (usage < 80) return 'bg-yellow-500';
    return 'bg-red-500';
  };

  const filteredLogs = selectedLogLevel === 'all' 
    ? logs 
    : logs.filter(log => log.level === selectedLogLevel);

  if (loading) {
    return (
      <div className="p-6 max-w-7xl mx-auto">
        <div className="flex items-center justify-center h-64">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-500"></div>
          <span className="ml-2 text-gray-600">加载中...</span>
        </div>
      </div>
    );
  }

  return (
    <div className="p-6 max-w-7xl mx-auto">
      <div className="mb-8">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-3xl font-bold text-gray-900 mb-2">系统监控</h1>
            <p className="text-gray-600">实时监控系统状态和性能指标</p>
          </div>
          <div className="flex items-center space-x-4">
            <label className="flex items-center">
              <input
                type="checkbox"
                checked={autoRefresh}
                onChange={(e) => setAutoRefresh(e.target.checked)}
                className="w-4 h-4 text-primary-600 border-gray-300 rounded focus:ring-primary-500"
              />
              <span className="ml-2 text-sm text-gray-700">自动刷新</span>
            </label>
            <div className="text-sm text-gray-500">
              最后更新: {new Date().toLocaleTimeString('zh-CN')}
            </div>
          </div>
        </div>
      </div>

      {/* 系统概览卡片 */}
      {metrics && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
          {/* CPU 使用率 */}
          <div className="bg-white rounded-lg border border-gray-200 p-6">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center">
                <div className="w-8 h-8 bg-blue-100 rounded-lg flex items-center justify-center mr-3">
                  <CpuChipIcon className="h-5 w-5 text-blue-600" />
                </div>
                <div>
                  <p className="text-sm font-medium text-gray-600">CPU 使用率</p>
                  <p className="text-2xl font-bold text-gray-900">{metrics.cpu_usage.toFixed(1)}%</p>
                </div>
              </div>
            </div>
            <div className="w-full bg-gray-200 rounded-full h-2">
              <div 
                className={`h-2 rounded-full transition-all ${getUsageColor(metrics.cpu_usage)}`}
                style={{ width: `${metrics.cpu_usage}%` }}
              ></div>
            </div>
          </div>

          {/* 内存使用率 */}
          <div className="bg-white rounded-lg border border-gray-200 p-6">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center">
                <div className="w-8 h-8 bg-green-100 rounded-lg flex items-center justify-center mr-3">
                  <CircleStackIcon className="h-5 w-5 text-green-600" />
                </div>
                <div>
                  <p className="text-sm font-medium text-gray-600">内存使用率</p>
                  <p className="text-2xl font-bold text-gray-900">{metrics.memory_usage.toFixed(1)}%</p>
                </div>
              </div>
            </div>
            <div className="w-full bg-gray-200 rounded-full h-2">
              <div 
                className={`h-2 rounded-full transition-all ${getUsageColor(metrics.memory_usage)}`}
                style={{ width: `${metrics.memory_usage}%` }}
              ></div>
            </div>
          </div>

          {/* 活跃任务 */}
          <div className="bg-white rounded-lg border border-gray-200 p-6">
            <div className="flex items-center">
              <div className="w-8 h-8 bg-purple-100 rounded-lg flex items-center justify-center mr-3">
                <ChartBarIcon className="h-5 w-5 text-purple-600" />
              </div>
              <div>
                <p className="text-sm font-medium text-gray-600">活跃任务</p>
                <p className="text-2xl font-bold text-gray-900">{metrics.active_tasks}</p>
              </div>
            </div>
          </div>

          {/* 系统运行时间 */}
          <div className="bg-white rounded-lg border border-gray-200 p-6">
            <div className="flex items-center">
              <div className="w-8 h-8 bg-orange-100 rounded-lg flex items-center justify-center mr-3">
                <ClockIcon className="h-5 w-5 text-orange-600" />
              </div>
              <div>
                <p className="text-sm font-medium text-gray-600">运行时间</p>
                <p className="text-lg font-bold text-gray-900">{formatUptime(metrics.uptime)}</p>
              </div>
            </div>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
        {/* 服务状态 */}
        <div className="bg-white rounded-lg border border-gray-200 p-6">
          <div className="flex items-center justify-between mb-6">
            <h2 className="text-lg font-semibold text-gray-900">服务状态</h2>
            <div className="flex items-center space-x-2 text-sm text-green-600">
              <CheckCircleIcon className="h-4 w-4" />
              <span>全部正常</span>
            </div>
          </div>

          <div className="space-y-4">
            {services.map((service, index) => (
              <div key={index} className="flex items-center justify-between p-4 bg-gray-50 rounded-lg">
                <div className="flex items-center space-x-3">
                  <div className="flex items-center space-x-2">
                    <ServerIcon className="h-5 w-5 text-gray-400" />
                    <span className="font-medium text-gray-900">{service.name}</span>
                  </div>
                  {service.port && (
                    <span className="px-2 py-1 bg-gray-200 rounded text-xs font-mono">:{service.port}</span>
                  )}
                </div>
                <div className="flex items-center space-x-3">
                  <span className="text-xs text-gray-500">
                    {formatUptime(service.uptime)}
                  </span>
                  <span className={`px-2 py-1 rounded-full text-xs font-medium ${getStatusColor(service.status)}`}>
                    {service.status === 'running' ? '运行中' : 
                     service.status === 'stopped' ? '已停止' : '错误'}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* 网络状态 */}
        {metrics && (
          <div className="bg-white rounded-lg border border-gray-200 p-6">
            <div className="flex items-center justify-between mb-6">
              <h2 className="text-lg font-semibold text-gray-900">网络状态</h2>
              <SignalIcon className="h-5 w-5 text-gray-400" />
            </div>

            <div className="space-y-6">
              <div className="grid grid-cols-2 gap-4">
                <div className="text-center">
                  <div className="text-sm text-gray-500 mb-1">已发送</div>
                  <div className="text-lg font-semibold text-green-600">
                    {formatBytes(metrics.network_io.bytes_sent)}
                  </div>
                </div>
                <div className="text-center">
                  <div className="text-sm text-gray-500 mb-1">已接收</div>
                  <div className="text-lg font-semibold text-blue-600">
                    {formatBytes(metrics.network_io.bytes_received)}
                  </div>
                </div>
              </div>

              <div className="border-t border-gray-200 pt-4">
                <div className="flex items-center justify-between text-sm">
                  <span className="text-gray-500">磁盘使用率</span>
                  <span className="font-medium">{metrics.disk_usage.toFixed(1)}%</span>
                </div>
                <div className="w-full bg-gray-200 rounded-full h-2 mt-2">
                  <div 
                    className={`h-2 rounded-full transition-all ${getUsageColor(metrics.disk_usage)}`}
                    style={{ width: `${metrics.disk_usage}%` }}
                  ></div>
                </div>
              </div>

              <div className="border-t border-gray-200 pt-4">
                <div className="text-sm text-gray-500 mb-2">文件统计</div>
                <div className="text-2xl font-bold text-gray-900">{metrics.total_files.toLocaleString()}</div>
                <div className="text-xs text-gray-500">总文件数量</div>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* 系统日志 */}
      <div className="bg-white rounded-lg border border-gray-200 p-6">
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-lg font-semibold text-gray-900">系统日志</h2>
          <div className="flex items-center space-x-4">
            <select
              value={selectedLogLevel}
              onChange={(e) => setSelectedLogLevel(e.target.value)}
              className="px-3 py-1 border border-gray-300 rounded-md shadow-sm focus:ring-primary-500 focus:border-primary-500"
            >
              <option value="all">全部级别</option>
              <option value="error">错误</option>
              <option value="warning">警告</option>
              <option value="info">信息</option>
              <option value="debug">调试</option>
            </select>
          </div>
        </div>

        <div className="space-y-2 max-h-96 overflow-y-auto">
          {filteredLogs.map((log) => (
            <div
              key={log.id}
              className={`p-3 rounded-md border text-sm ${getLogLevelColor(log.level)}`}
            >
              <div className="flex items-start justify-between">
                <div className="flex-1">
                  <div className="flex items-center space-x-3 mb-1">
                    <span className="font-medium uppercase text-xs">
                      {log.level}
                    </span>
                    <span className="text-gray-500 text-xs">
                      [{log.source}]
                    </span>
                    <span className="text-gray-500 text-xs">
                      {new Date(log.timestamp).toLocaleString('zh-CN')}
                    </span>
                  </div>
                  <p className="text-gray-900">{log.message}</p>
                </div>
              </div>
            </div>
          ))}
        </div>

        {filteredLogs.length === 0 && (
          <div className="text-center py-8">
            <DocumentTextIcon className="mx-auto h-12 w-12 text-gray-400 mb-4" />
            <p className="text-gray-500">没有找到日志记录</p>
          </div>
        )}
      </div>
    </div>
  );
};

export default System;