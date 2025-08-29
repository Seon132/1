/**
 * 任务管理页面
 */
import React, { useState, useEffect } from 'react';
import { PlayIcon, StopIcon, TrashIcon, ClockIcon, CheckCircleIcon, XCircleIcon, ExclamationTriangleIcon, ArrowPathIcon } from '@heroicons/react/24/outline';

interface Task {
  id: string;
  name: string;
  type: 'upload' | 'search' | 'enhance' | 'workflow' | 'export';
  status: 'pending' | 'running' | 'completed' | 'failed' | 'cancelled';
  progress: number;
  created_at: string;
  started_at?: string;
  completed_at?: string;
  error_message?: string;
  result?: any;
  metadata: {
    file_count?: number;
    file_size?: number;
    engines?: string[];
    workflow_id?: string;
  };
}

const Tasks: React.FC = () => {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [loading, setLoading] = useState(true);
  const [filterStatus, setFilterStatus] = useState('all');
  const [filterType, setFilterType] = useState('all');

  const mockTasks: Task[] = [
    {
      id: 'task_1',
      name: '批量图像上传',
      type: 'upload',
      status: 'completed',
      progress: 100,
      created_at: '2025-01-20T10:30:00Z',
      started_at: '2025-01-20T10:30:05Z',
      completed_at: '2025-01-20T10:32:15Z',
      metadata: { file_count: 15, file_size: 45600000 },
      result: { uploaded: 15, failed: 0 },
    },
    {
      id: 'task_2',
      name: '多引擎图像搜索',
      type: 'search',
      status: 'running',
      progress: 65,
      created_at: '2025-01-20T11:00:00Z',
      started_at: '2025-01-20T11:00:10Z',
      metadata: { file_count: 1, engines: ['google_lens', 'tineye', 'baidu'] },
    },
    {
      id: 'task_3',
      name: 'Real-ESRGAN图像增强',
      type: 'enhance',
      status: 'pending',
      progress: 0,
      created_at: '2025-01-20T11:15:00Z',
      metadata: { file_count: 8, file_size: 12400000 },
    },
    {
      id: 'task_4',
      name: '自动化工作流执行',
      type: 'workflow',
      status: 'failed',
      progress: 45,
      created_at: '2025-01-20T09:45:00Z',
      started_at: '2025-01-20T09:45:15Z',
      error_message: '搜索引擎API连接超时',
      metadata: { workflow_id: 'wf_123' },
    },
    {
      id: 'task_5',
      name: '搜索结果导出',
      type: 'export',
      status: 'completed',
      progress: 100,
      created_at: '2025-01-20T08:20:00Z',
      started_at: '2025-01-20T08:20:05Z',
      completed_at: '2025-01-20T08:21:30Z',
      metadata: { file_count: 3 },
      result: { exported_files: 3, format: 'json' },
    },
  ];

  useEffect(() => {
    // 模拟数据加载
    setTimeout(() => {
      setTasks(mockTasks);
      setLoading(false);
    }, 500);

    // 模拟实时更新
    const interval = setInterval(() => {
      setTasks(prev => prev.map(task => {
        if (task.status === 'running' && task.progress < 100) {
          const newProgress = Math.min(task.progress + Math.random() * 10, 100);
          return {
            ...task,
            progress: newProgress,
            ...(newProgress >= 100 ? {
              status: 'completed' as const,
              completed_at: new Date().toISOString()
            } : {})
          };
        }
        return task;
      }));
    }, 2000);

    return () => clearInterval(interval);
  }, []);

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'completed':
        return 'text-green-600 bg-green-100';
      case 'running':
        return 'text-blue-600 bg-blue-100';
      case 'failed':
        return 'text-red-600 bg-red-100';
      case 'cancelled':
        return 'text-yellow-600 bg-yellow-100';
      case 'pending':
      default:
        return 'text-gray-600 bg-gray-100';
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'completed':
        return <CheckCircleIcon className="h-5 w-5 text-green-600" />;
      case 'running':
        return <div className="animate-spin rounded-full h-5 w-5 border-b-2 border-blue-600"></div>;
      case 'failed':
        return <XCircleIcon className="h-5 w-5 text-red-600" />;
      case 'cancelled':
        return <ExclamationTriangleIcon className="h-5 w-5 text-yellow-600" />;
      case 'pending':
      default:
        return <ClockIcon className="h-5 w-5 text-gray-600" />;
    }
  };

  const getTypeIcon = (type: string) => {
    switch (type) {
      case 'upload':
        return '📤';
      case 'search':
        return '🔍';
      case 'enhance':
        return '✨';
      case 'workflow':
        return '⚙️';
      case 'export':
        return '📥';
      default:
        return '📄';
    }
  };

  const getTypeName = (type: string) => {
    switch (type) {
      case 'upload':
        return '文件上传';
      case 'search':
        return '图像搜索';
      case 'enhance':
        return '图像增强';
      case 'workflow':
        return '工作流';
      case 'export':
        return '结果导出';
      default:
        return '其他';
    }
  };

  const cancelTask = (taskId: string) => {
    setTasks(prev => prev.map(task => 
      task.id === taskId && (task.status === 'pending' || task.status === 'running')
        ? { ...task, status: 'cancelled' }
        : task
    ));
  };

  const deleteTask = (taskId: string) => {
    setTasks(prev => prev.filter(task => task.id !== taskId));
  };

  const retryTask = (taskId: string) => {
    setTasks(prev => prev.map(task => 
      task.id === taskId && task.status === 'failed'
        ? { ...task, status: 'pending', progress: 0, error_message: undefined }
        : task
    ));
  };

  const filteredTasks = tasks.filter(task => {
    const matchesStatus = filterStatus === 'all' || task.status === filterStatus;
    const matchesType = filterType === 'all' || task.type === filterType;
    return matchesStatus && matchesType;
  });

  const formatDuration = (start: string, end?: string) => {
    const startTime = new Date(start).getTime();
    const endTime = end ? new Date(end).getTime() : Date.now();
    const duration = Math.floor((endTime - startTime) / 1000);
    
    if (duration < 60) return `${duration}秒`;
    if (duration < 3600) return `${Math.floor(duration / 60)}分${duration % 60}秒`;
    return `${Math.floor(duration / 3600)}小时${Math.floor((duration % 3600) / 60)}分`;
  };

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
        <h1 className="text-3xl font-bold text-gray-900 mb-2">任务管理</h1>
        <p className="text-gray-600">查看和管理系统任务执行状态</p>
      </div>

      {/* 统计概览 */}
      <div className="grid grid-cols-1 md:grid-cols-5 gap-4 mb-6">
        <div className="bg-white rounded-lg border border-gray-200 p-4">
          <div className="flex items-center">
            <div className="w-8 h-8 bg-gray-100 rounded-lg flex items-center justify-center mr-3">
              📄
            </div>
            <div>
              <p className="text-sm font-medium text-gray-600">总任务</p>
              <p className="text-2xl font-bold text-gray-900">{tasks.length}</p>
            </div>
          </div>
        </div>
        
        <div className="bg-white rounded-lg border border-gray-200 p-4">
          <div className="flex items-center">
            <div className="w-8 h-8 bg-blue-100 rounded-lg flex items-center justify-center mr-3">
              <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-blue-600"></div>
            </div>
            <div>
              <p className="text-sm font-medium text-gray-600">运行中</p>
              <p className="text-2xl font-bold text-blue-600">
                {tasks.filter(t => t.status === 'running').length}
              </p>
            </div>
          </div>
        </div>

        <div className="bg-white rounded-lg border border-gray-200 p-4">
          <div className="flex items-center">
            <div className="w-8 h-8 bg-green-100 rounded-lg flex items-center justify-center mr-3">
              <CheckCircleIcon className="h-4 w-4 text-green-600" />
            </div>
            <div>
              <p className="text-sm font-medium text-gray-600">已完成</p>
              <p className="text-2xl font-bold text-green-600">
                {tasks.filter(t => t.status === 'completed').length}
              </p>
            </div>
          </div>
        </div>

        <div className="bg-white rounded-lg border border-gray-200 p-4">
          <div className="flex items-center">
            <div className="w-8 h-8 bg-red-100 rounded-lg flex items-center justify-center mr-3">
              <XCircleIcon className="h-4 w-4 text-red-600" />
            </div>
            <div>
              <p className="text-sm font-medium text-gray-600">失败</p>
              <p className="text-2xl font-bold text-red-600">
                {tasks.filter(t => t.status === 'failed').length}
              </p>
            </div>
          </div>
        </div>

        <div className="bg-white rounded-lg border border-gray-200 p-4">
          <div className="flex items-center">
            <div className="w-8 h-8 bg-gray-100 rounded-lg flex items-center justify-center mr-3">
              <ClockIcon className="h-4 w-4 text-gray-600" />
            </div>
            <div>
              <p className="text-sm font-medium text-gray-600">待处理</p>
              <p className="text-2xl font-bold text-gray-600">
                {tasks.filter(t => t.status === 'pending').length}
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* 筛选器 */}
      <div className="bg-white rounded-lg border border-gray-200 p-4 mb-6">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between space-y-4 sm:space-y-0">
          <div className="flex items-center space-x-4">
            <div className="flex items-center space-x-2">
              <label className="text-sm font-medium text-gray-700">状态:</label>
              <select
                value={filterStatus}
                onChange={(e) => setFilterStatus(e.target.value)}
                className="px-3 py-1 border border-gray-300 rounded-md shadow-sm focus:ring-primary-500 focus:border-primary-500"
              >
                <option value="all">全部</option>
                <option value="pending">待处理</option>
                <option value="running">运行中</option>
                <option value="completed">已完成</option>
                <option value="failed">失败</option>
                <option value="cancelled">已取消</option>
              </select>
            </div>

            <div className="flex items-center space-x-2">
              <label className="text-sm font-medium text-gray-700">类型:</label>
              <select
                value={filterType}
                onChange={(e) => setFilterType(e.target.value)}
                className="px-3 py-1 border border-gray-300 rounded-md shadow-sm focus:ring-primary-500 focus:border-primary-500"
              >
                <option value="all">全部</option>
                <option value="upload">文件上传</option>
                <option value="search">图像搜索</option>
                <option value="enhance">图像增强</option>
                <option value="workflow">工作流</option>
                <option value="export">结果导出</option>
              </select>
            </div>
          </div>

          <div className="text-sm text-gray-500">
            显示 {filteredTasks.length} / {tasks.length} 个任务
          </div>
        </div>
      </div>

      {/* 任务列表 */}
      {filteredTasks.length > 0 ? (
        <div className="space-y-4">
          {filteredTasks.map((task) => (
            <div
              key={task.id}
              className="bg-white rounded-lg border border-gray-200 p-6 hover:shadow-sm transition-shadow"
            >
              <div className="flex items-start justify-between mb-4">
                <div className="flex-1">
                  <div className="flex items-center space-x-3 mb-2">
                    <span className="text-xl">{getTypeIcon(task.type)}</span>
                    <h3 className="text-lg font-semibold text-gray-900">{task.name}</h3>
                    <div className="flex items-center space-x-2">
                      {getStatusIcon(task.status)}
                      <span className={`px-2 py-1 rounded-full text-xs font-medium ${getStatusColor(task.status)}`}>
                        {task.status === 'pending' ? '待处理' :
                         task.status === 'running' ? '运行中' :
                         task.status === 'completed' ? '已完成' :
                         task.status === 'failed' ? '失败' : '已取消'}
                      </span>
                    </div>
                    <span className="px-2 py-1 bg-gray-100 rounded-full text-xs font-medium text-gray-700">
                      {getTypeName(task.type)}
                    </span>
                  </div>

                  <div className="flex items-center space-x-6 text-sm text-gray-500 mb-3">
                    <span>创建时间: {new Date(task.created_at).toLocaleString('zh-CN')}</span>
                    {task.started_at && (
                      <span>运行时长: {formatDuration(task.started_at, task.completed_at)}</span>
                    )}
                    {task.metadata.file_count && (
                      <span>文件数量: {task.metadata.file_count}</span>
                    )}
                  </div>

                  {/* 进度条 */}
                  {(task.status === 'running' || task.status === 'completed') && (
                    <div className="mb-3">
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
                    <div className="bg-red-50 border border-red-200 rounded-md p-3 mb-3">
                      <p className="text-sm text-red-700">{task.error_message}</p>
                    </div>
                  )}

                  {/* 任务结果 */}
                  {task.result && task.status === 'completed' && (
                    <div className="bg-green-50 border border-green-200 rounded-md p-3">
                      <p className="text-sm text-green-700">
                        {task.type === 'upload' && `成功上传 ${task.result.uploaded} 个文件`}
                        {task.type === 'export' && `导出 ${task.result.exported_files} 个文件 (${task.result.format}格式)`}
                        {task.type === 'search' && '搜索完成，已获取结果'}
                        {task.type === 'enhance' && '图像增强处理完成'}
                        {task.type === 'workflow' && '工作流执行完成'}
                      </p>
                    </div>
                  )}
                </div>

                {/* 操作按钮 */}
                <div className="flex items-center space-x-2">
                  {task.status === 'running' && (
                    <button
                      onClick={() => cancelTask(task.id)}
                      className="p-2 text-yellow-600 hover:bg-yellow-50 rounded-md"
                      title="取消任务"
                    >
                      <StopIcon className="h-5 w-5" />
                    </button>
                  )}
                  
                  {task.status === 'failed' && (
                    <button
                      onClick={() => retryTask(task.id)}
                      className="p-2 text-blue-600 hover:bg-blue-50 rounded-md"
                      title="重试任务"
                    >
                      <ArrowPathIcon className="h-5 w-5" />
                    </button>
                  )}

                  {(task.status === 'completed' || task.status === 'failed' || task.status === 'cancelled') && (
                    <button
                      onClick={() => deleteTask(task.id)}
                      className="p-2 text-red-600 hover:bg-red-50 rounded-md"
                      title="删除任务"
                    >
                      <TrashIcon className="h-5 w-5" />
                    </button>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="bg-white rounded-lg border border-gray-200 p-12 text-center">
          <ClockIcon className="mx-auto h-12 w-12 text-gray-400 mb-4" />
          <h3 className="text-lg font-medium text-gray-900 mb-2">
            {tasks.length === 0 ? '还没有任务' : '没有找到匹配的任务'}
          </h3>
          <p className="text-gray-500">
            {tasks.length === 0 
              ? '上传文件或执行工作流后将在这里显示任务' 
              : '尝试调整筛选条件查看其他任务'
            }
          </p>
        </div>
      )}
    </div>
  );
};

export default Tasks;