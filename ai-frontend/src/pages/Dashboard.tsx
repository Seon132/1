/**
 * 仪表盘页面 - 系统总览
 */
import React, { useEffect, useState } from 'react';
import {
  CloudArrowUpIcon,
  PhotoIcon,
  PlayIcon,
  ListBulletIcon,
  ChartBarIcon,
  CheckCircleIcon,
  ExclamationTriangleIcon,
  ClockIcon,
} from '@heroicons/react/24/outline';
import apiService from '@/services/api';
import type { SystemStatus } from '@/types';

const Dashboard: React.FC = () => {
  const [systemStatus, setSystemStatus] = useState<SystemStatus | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadSystemStatus();
  }, []);

  const loadSystemStatus = async () => {
    try {
      setLoading(true);
      const status = await apiService.getSystemStatus();
      setSystemStatus(status);
    } catch (error) {
      console.error('Failed to load system status:', error);
    } finally {
      setLoading(false);
    }
  };

  const stats = [
    {
      name: '总图像数',
      value: '1,234',
      change: '+12%',
      changeType: 'positive',
      icon: PhotoIcon,
    },
    {
      name: '活跃工作流',
      value: '23',
      change: '+5%',
      changeType: 'positive',
      icon: PlayIcon,
    },
    {
      name: '处理任务',
      value: '45',
      change: '+8%',
      changeType: 'positive',
      icon: ListBulletIcon,
    },
    {
      name: '系统负载',
      value: '68%',
      change: '-2%',
      changeType: 'negative',
      icon: ChartBarIcon,
    },
  ];

  const recentActivities = [
    {
      id: 1,
      type: 'upload',
      message: '新图像上传完成',
      time: '5分钟前',
      icon: CloudArrowUpIcon,
      status: 'success',
    },
    {
      id: 2,
      type: 'workflow',
      message: '工作流 "图像增强" 执行完成',
      time: '10分钟前',
      icon: CheckCircleIcon,
      status: 'success',
    },
    {
      id: 3,
      type: 'system',
      message: '系统负载较高，建议优化',
      time: '15分钟前',
      icon: ExclamationTriangleIcon,
      status: 'warning',
    },
    {
      id: 4,
      type: 'task',
      message: '批量处理任务正在执行',
      time: '20分钟前',
      icon: ClockIcon,
      status: 'info',
    },
  ];

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-600"></div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* 页面标题 */}
      <div>
        <h1 className="text-2xl font-bold text-gray-900">系统仪表盘</h1>
        <p className="mt-1 text-sm text-gray-500">
          AI图像处理工作流系统总览
        </p>
      </div>

      {/* 统计卡片 */}
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
        {stats.map((item) => (
          <div
            key={item.name}
            className="relative bg-white pt-5 px-4 pb-12 sm:pt-6 sm:px-6 shadow rounded-lg overflow-hidden"
          >
            <dt>
              <div className="absolute bg-primary-500 rounded-md p-3">
                <item.icon className="h-6 w-6 text-white" aria-hidden="true" />
              </div>
              <p className="ml-16 text-sm font-medium text-gray-500 truncate">
                {item.name}
              </p>
            </dt>
            <dd className="ml-16 pb-6 flex items-baseline sm:pb-7">
              <p className="text-2xl font-semibold text-gray-900">{item.value}</p>
              <p
                className={`ml-2 flex items-baseline text-sm font-semibold ${
                  item.changeType === 'positive'
                    ? 'text-green-600'
                    : 'text-red-600'
                }`}
              >
                {item.change}
              </p>
            </dd>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* 系统状态 */}
        <div className="bg-white shadow rounded-lg p-6">
          <h3 className="text-lg leading-6 font-medium text-gray-900 mb-4">
            系统状态
          </h3>
          
          {systemStatus ? (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <span className="text-sm text-gray-500">整体状态</span>
                <span
                  className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${
                    systemStatus.status === 'healthy'
                      ? 'bg-green-100 text-green-800'
                      : systemStatus.status === 'warning'
                      ? 'bg-yellow-100 text-yellow-800'
                      : 'bg-red-100 text-red-800'
                  }`}
                >
                  {systemStatus.status === 'healthy' ? '健康' : 
                   systemStatus.status === 'warning' ? '警告' : '错误'}
                </span>
              </div>
              
              <div className="space-y-2">
                <div className="flex justify-between">
                  <span className="text-sm text-gray-500">内存使用</span>
                  <span className="text-sm text-gray-900">{systemStatus.memory_usage}%</span>
                </div>
                <div className="w-full bg-gray-200 rounded-full h-2">
                  <div
                    className="bg-primary-600 h-2 rounded-full"
                    style={{ width: `${systemStatus.memory_usage}%` }}
                  />
                </div>
              </div>

              <div className="space-y-2">
                <div className="flex justify-between">
                  <span className="text-sm text-gray-500">CPU使用</span>
                  <span className="text-sm text-gray-900">{systemStatus.cpu_usage}%</span>
                </div>
                <div className="w-full bg-gray-200 rounded-full h-2">
                  <div
                    className="bg-green-600 h-2 rounded-full"
                    style={{ width: `${systemStatus.cpu_usage}%` }}
                  />
                </div>
              </div>
            </div>
          ) : (
            <p className="text-gray-500">系统状态加载中...</p>
          )}
        </div>

        {/* 最近活动 */}
        <div className="bg-white shadow rounded-lg p-6">
          <h3 className="text-lg leading-6 font-medium text-gray-900 mb-4">
            最近活动
          </h3>
          <div className="flow-root">
            <ul className="-mb-8">
              {recentActivities.map((activity, index) => (
                <li key={activity.id}>
                  <div className="relative pb-8">
                    {index !== recentActivities.length - 1 && (
                      <span
                        className="absolute top-4 left-4 -ml-px h-full w-0.5 bg-gray-200"
                        aria-hidden="true"
                      />
                    )}
                    <div className="relative flex space-x-3">
                      <div>
                        <span
                          className={`h-8 w-8 rounded-full flex items-center justify-center ring-8 ring-white ${
                            activity.status === 'success'
                              ? 'bg-green-500'
                              : activity.status === 'warning'
                              ? 'bg-yellow-500'
                              : 'bg-blue-500'
                          }`}
                        >
                          <activity.icon className="h-5 w-5 text-white" />
                        </span>
                      </div>
                      <div className="min-w-0 flex-1 pt-1.5 flex justify-between space-x-4">
                        <div>
                          <p className="text-sm text-gray-500">
                            {activity.message}
                          </p>
                        </div>
                        <div className="text-right text-sm whitespace-nowrap text-gray-500">
                          {activity.time}
                        </div>
                      </div>
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Dashboard;