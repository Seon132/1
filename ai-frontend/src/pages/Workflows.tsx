/**
 * 工作流管理页面
 */
import React, { useState, useEffect } from 'react';
import { PlayIcon, PlusIcon, PencilIcon, TrashIcon, ClockIcon, CheckCircleIcon, XCircleIcon, Cog6ToothIcon } from '@heroicons/react/24/outline';

interface WorkflowTemplate {
  id: string;
  name: string;
  description: string;
  steps: WorkflowStep[];
  created_at: string;
  updated_at: string;
  status: 'active' | 'inactive';
  usage_count: number;
}

interface WorkflowStep {
  id: string;
  name: string;
  type: 'upload' | 'search' | 'enhance' | 'analyze' | 'export';
  config: Record<string, any>;
  order: number;
}

interface WorkflowExecution {
  id: string;
  template_id: string;
  template_name: string;
  status: 'running' | 'completed' | 'failed' | 'paused';
  progress: number;
  created_at: string;
  completed_at?: string;
  error_message?: string;
}

const Workflows: React.FC = () => {
  const [activeTab, setActiveTab] = useState<'templates' | 'executions'>('templates');
  const [templates, setTemplates] = useState<WorkflowTemplate[]>([]);
  const [executions, setExecutions] = useState<WorkflowExecution[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreateDialog, setShowCreateDialog] = useState(false);

  const defaultTemplates: WorkflowTemplate[] = [
    {
      id: '1',
      name: '基础图像搜索流程',
      description: '上传图像 → 多引擎搜索 → 结果聚合',
      steps: [
        { id: '1', name: '图像上传', type: 'upload', config: {}, order: 1 },
        { id: '2', name: '多引擎搜索', type: 'search', config: { engines: ['google_lens', 'tineye', 'baidu'] }, order: 2 },
        { id: '3', name: '结果聚合', type: 'analyze', config: {}, order: 3 },
      ],
      created_at: '2025-01-20T10:00:00Z',
      updated_at: '2025-01-20T10:00:00Z',
      status: 'active',
      usage_count: 15,
    },
    {
      id: '2',
      name: '图像增强与搜索',
      description: '图像增强 → 搜索优化 → 导出结果',
      steps: [
        { id: '1', name: '图像上传', type: 'upload', config: {}, order: 1 },
        { id: '2', name: '图像增强', type: 'enhance', config: { method: 'real-esrgan' }, order: 2 },
        { id: '3', name: '搜索处理', type: 'search', config: {}, order: 3 },
        { id: '4', name: '结果导出', type: 'export', config: {}, order: 4 },
      ],
      created_at: '2025-01-19T15:30:00Z',
      updated_at: '2025-01-20T09:15:00Z',
      status: 'active',
      usage_count: 8,
    },
    {
      id: '3',
      name: '批量处理流程',
      description: '批量上传 → 并行处理 → 统计分析',
      steps: [
        { id: '1', name: '批量上传', type: 'upload', config: { batch: true }, order: 1 },
        { id: '2', name: '图像分析', type: 'analyze', config: {}, order: 2 },
        { id: '3', name: '搜索处理', type: 'search', config: {}, order: 3 },
      ],
      created_at: '2025-01-18T14:00:00Z',
      updated_at: '2025-01-18T14:00:00Z',
      status: 'inactive',
      usage_count: 3,
    },
  ];

  const mockExecutions: WorkflowExecution[] = [
    {
      id: 'exec_1',
      template_id: '1',
      template_name: '基础图像搜索流程',
      status: 'completed',
      progress: 100,
      created_at: '2025-01-20T11:30:00Z',
      completed_at: '2025-01-20T11:35:00Z',
    },
    {
      id: 'exec_2',
      template_id: '2',
      template_name: '图像增强与搜索',
      status: 'running',
      progress: 65,
      created_at: '2025-01-20T12:00:00Z',
    },
    {
      id: 'exec_3',
      template_id: '1',
      template_name: '基础图像搜索流程',
      status: 'failed',
      progress: 45,
      created_at: '2025-01-20T10:45:00Z',
      error_message: '搜索引擎连接超时',
    },
  ];

  useEffect(() => {
    // 模拟数据加载
    setTimeout(() => {
      setTemplates(defaultTemplates);
      setExecutions(mockExecutions);
      setLoading(false);
    }, 500);
  }, []);

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'active':
      case 'completed':
        return 'text-green-600 bg-green-100';
      case 'running':
        return 'text-blue-600 bg-blue-100';
      case 'failed':
        return 'text-red-600 bg-red-100';
      case 'inactive':
      case 'paused':
        return 'text-gray-600 bg-gray-100';
      default:
        return 'text-gray-600 bg-gray-100';
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'completed':
        return <CheckCircleIcon className="h-4 w-4 text-green-600" />;
      case 'running':
        return <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-blue-600"></div>;
      case 'failed':
        return <XCircleIcon className="h-4 w-4 text-red-600" />;
      case 'paused':
        return <ClockIcon className="h-4 w-4 text-yellow-600" />;
      default:
        return <ClockIcon className="h-4 w-4 text-gray-600" />;
    }
  };

  const getStepTypeIcon = (type: string) => {
    switch (type) {
      case 'upload':
        return '📤';
      case 'search':
        return '🔍';
      case 'enhance':
        return '✨';
      case 'analyze':
        return '📊';
      case 'export':
        return '📥';
      default:
        return '⚙️';
    }
  };

  const executeWorkflow = async (templateId: string) => {
    // 模拟启动工作流
    console.log(`启动工作流: ${templateId}`);
    const newExecution: WorkflowExecution = {
      id: `exec_${Date.now()}`,
      template_id: templateId,
      template_name: templates.find(t => t.id === templateId)?.name || '未知工作流',
      status: 'running',
      progress: 0,
      created_at: new Date().toISOString(),
    };
    setExecutions(prev => [newExecution, ...prev]);
    setActiveTab('executions');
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
        <h1 className="text-3xl font-bold text-gray-900 mb-2">工作流管理</h1>
        <p className="text-gray-600">创建、管理和执行自动化工作流程</p>
      </div>

      {/* 标签页导航 */}
      <div className="mb-6">
        <div className="border-b border-gray-200">
          <nav className="-mb-px flex space-x-8">
            <button
              onClick={() => setActiveTab('templates')}
              className={`py-2 px-1 border-b-2 font-medium text-sm ${
                activeTab === 'templates'
                  ? 'border-primary-500 text-primary-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
              }`}
            >
              工作流模板 ({templates.length})
            </button>
            <button
              onClick={() => setActiveTab('executions')}
              className={`py-2 px-1 border-b-2 font-medium text-sm ${
                activeTab === 'executions'
                  ? 'border-primary-500 text-primary-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
              }`}
            >
              执行记录 ({executions.length})
            </button>
          </nav>
        </div>
      </div>

      {/* 工作流模板标签页 */}
      {activeTab === 'templates' && (
        <div>
          {/* 操作按钮 */}
          <div className="mb-6 flex justify-between items-center">
            <div className="flex space-x-3">
              <button
                onClick={() => setShowCreateDialog(true)}
                className="flex items-center space-x-2 px-4 py-2 bg-primary-600 text-white rounded-md hover:bg-primary-700"
              >
                <PlusIcon className="h-5 w-5" />
                <span>创建工作流</span>
              </button>
            </div>
            <div className="text-sm text-gray-500">
              {templates.filter(t => t.status === 'active').length} 个活跃模板
            </div>
          </div>

          {/* 模板列表 */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {templates.map((template) => (
              <div
                key={template.id}
                className="bg-white rounded-lg border border-gray-200 p-6 hover:shadow-md transition-shadow"
              >
                <div className="flex items-start justify-between mb-4">
                  <div className="flex-1">
                    <div className="flex items-center space-x-3 mb-2">
                      <h3 className="text-lg font-semibold text-gray-900">{template.name}</h3>
                      <span className={`px-2 py-1 rounded-full text-xs font-medium ${getStatusColor(template.status)}`}>
                        {template.status === 'active' ? '活跃' : '停用'}
                      </span>
                    </div>
                    <p className="text-gray-600 text-sm mb-3">{template.description}</p>
                    <div className="flex items-center space-x-4 text-xs text-gray-500">
                      <span>已使用 {template.usage_count} 次</span>
                      <span>更新于 {new Date(template.updated_at).toLocaleDateString('zh-CN')}</span>
                    </div>
                  </div>
                  <div className="flex items-center space-x-2">
                    <button
                      onClick={() => executeWorkflow(template.id)}
                      disabled={template.status === 'inactive'}
                      className="p-2 text-green-600 hover:bg-green-50 rounded-md disabled:opacity-50 disabled:cursor-not-allowed"
                      title="执行工作流"
                    >
                      <PlayIcon className="h-5 w-5" />
                    </button>
                    <button
                      className="p-2 text-gray-600 hover:bg-gray-50 rounded-md"
                      title="编辑工作流"
                    >
                      <PencilIcon className="h-5 w-5" />
                    </button>
                    <button
                      className="p-2 text-red-600 hover:bg-red-50 rounded-md"
                      title="删除工作流"
                    >
                      <TrashIcon className="h-5 w-5" />
                    </button>
                  </div>
                </div>

                {/* 步骤预览 */}
                <div className="border-t border-gray-200 pt-4">
                  <h4 className="text-sm font-medium text-gray-900 mb-3">工作流步骤 ({template.steps.length})</h4>
                  <div className="flex items-center space-x-2 overflow-x-auto">
                    {template.steps.map((step, index) => (
                      <div key={step.id} className="flex items-center space-x-2 flex-shrink-0">
                        <div className="flex items-center space-x-2 px-3 py-1 bg-gray-50 rounded-md">
                          <span className="text-sm">{getStepTypeIcon(step.type)}</span>
                          <span className="text-xs font-medium text-gray-700 whitespace-nowrap">
                            {step.name}
                          </span>
                        </div>
                        {index < template.steps.length - 1 && (
                          <div className="text-gray-400 text-sm">→</div>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 执行记录标签页 */}
      {activeTab === 'executions' && (
        <div>
          <div className="mb-6 text-sm text-gray-500">
            {executions.filter(e => e.status === 'running').length} 个正在运行，
            {executions.filter(e => e.status === 'completed').length} 个已完成
          </div>

          <div className="space-y-4">
            {executions.map((execution) => (
              <div
                key={execution.id}
                className="bg-white rounded-lg border border-gray-200 p-6"
              >
                <div className="flex items-start justify-between mb-4">
                  <div className="flex-1">
                    <div className="flex items-center space-x-3 mb-2">
                      <h3 className="text-lg font-medium text-gray-900">{execution.template_name}</h3>
                      <div className="flex items-center space-x-2">
                        {getStatusIcon(execution.status)}
                        <span className={`px-2 py-1 rounded-full text-xs font-medium ${getStatusColor(execution.status)}`}>
                          {execution.status === 'running' ? '运行中' :
                           execution.status === 'completed' ? '已完成' :
                           execution.status === 'failed' ? '失败' : '暂停'}
                        </span>
                      </div>
                    </div>
                    <div className="flex items-center space-x-4 text-sm text-gray-500">
                      <span>开始时间: {new Date(execution.created_at).toLocaleString('zh-CN')}</span>
                      {execution.completed_at && (
                        <span>完成时间: {new Date(execution.completed_at).toLocaleString('zh-CN')}</span>
                      )}
                    </div>
                  </div>
                  <div className="flex items-center space-x-2">
                    <span className="text-sm font-medium text-gray-900">{execution.progress}%</span>
                    <button
                      className="p-2 text-gray-600 hover:bg-gray-50 rounded-md"
                      title="查看详情"
                    >
                      <Cog6ToothIcon className="h-5 w-5" />
                    </button>
                  </div>
                </div>

                {/* 进度条 */}
                <div className="mb-4">
                  <div className="w-full bg-gray-200 rounded-full h-2">
                    <div 
                      className={`h-2 rounded-full transition-all ${
                        execution.status === 'completed' ? 'bg-green-500' :
                        execution.status === 'failed' ? 'bg-red-500' :
                        execution.status === 'running' ? 'bg-blue-500' : 'bg-gray-400'
                      }`}
                      style={{ width: `${execution.progress}%` }}
                    ></div>
                  </div>
                </div>

                {/* 错误信息 */}
                {execution.error_message && (
                  <div className="bg-red-50 border border-red-200 rounded-md p-3">
                    <p className="text-sm text-red-700">{execution.error_message}</p>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 空状态 */}
      {((activeTab === 'templates' && templates.length === 0) || 
        (activeTab === 'executions' && executions.length === 0)) && (
        <div className="bg-white rounded-lg border border-gray-200 p-12 text-center">
          <Cog6ToothIcon className="mx-auto h-12 w-12 text-gray-400 mb-4" />
          <h3 className="text-lg font-medium text-gray-900 mb-2">
            {activeTab === 'templates' ? '还没有工作流模板' : '还没有执行记录'}
          </h3>
          <p className="text-gray-500 mb-4">
            {activeTab === 'templates' 
              ? '创建您的第一个自动化工作流模板' 
              : '执行工作流后将在这里显示记录'
            }
          </p>
          {activeTab === 'templates' && (
            <button
              onClick={() => setShowCreateDialog(true)}
              className="inline-flex items-center px-4 py-2 bg-primary-600 text-white rounded-md hover:bg-primary-700"
            >
              <PlusIcon className="h-5 w-5 mr-2" />
              创建工作流
            </button>
          )}
        </div>
      )}
    </div>
  );
};

export default Workflows;