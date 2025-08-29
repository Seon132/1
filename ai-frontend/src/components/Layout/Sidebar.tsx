/**
 * 侧边栏导航组件 - 完全匹配后端API模块
 */
import React from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import {
  HomeIcon,
  CloudArrowUpIcon,
  MagnifyingGlassIcon,
  Cog6ToothIcon,
  PhotoIcon,
  PlayIcon,
  ListBulletIcon,
  ChartBarIcon,
  WrenchScrewdriverIcon,
} from '@heroicons/react/24/outline';

interface NavItem {
  name: string;
  path: string;
  icon: React.ComponentType<any>;
  description: string;
}

const navigation: NavItem[] = [
  {
    name: '仪表盘',
    path: '/',
    icon: HomeIcon,
    description: '系统总览'
  },
  {
    name: '文件上传',
    path: '/upload',
    icon: CloudArrowUpIcon,
    description: '上传图像文件'
  },
  {
    name: '图像管理',
    path: '/images',
    icon: PhotoIcon,
    description: '管理已上传的图像'
  },
  {
    name: '图像搜索',
    path: '/search',
    icon: MagnifyingGlassIcon,
    description: '多引擎图像搜索'
  },
  {
    name: '工作流管理',
    path: '/workflows',
    icon: PlayIcon,
    description: '创建和管理工作流'
  },
  {
    name: '自动化工作流',
    path: '/automated-workflow',
    icon: WrenchScrewdriverIcon,
    description: '一键式自动化处理'
  },
  {
    name: '任务管理',
    path: '/tasks',
    icon: ListBulletIcon,
    description: '查看任务状态'
  },
  {
    name: '图像增强',
    path: '/enhance',
    icon: WrenchScrewdriverIcon,
    description: 'AI图像增强处理'
  },
  {
    name: '系统监控',
    path: '/system',
    icon: ChartBarIcon,
    description: '系统状态和日志'
  },
  {
    name: '系统设置',
    path: '/settings',
    icon: Cog6ToothIcon,
    description: '系统配置管理'
  },
];

const Sidebar: React.FC = () => {
  const location = useLocation();

  return (
    <nav className="fixed left-0 top-16 bottom-0 w-64 bg-white shadow-lg border-r border-gray-200 overflow-y-auto">
      <div className="p-4">
        <div className="space-y-1">
          {navigation.map((item) => {
            const isActive = location.pathname === item.path;
            const Icon = item.icon;
            
            return (
              <NavLink
                key={item.path}
                to={item.path}
                className={`group flex items-center px-3 py-2 text-sm font-medium rounded-md transition-colors ${
                  isActive
                    ? 'bg-primary-50 text-primary-700 border-r-2 border-primary-500'
                    : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
                }`}
              >
                <Icon
                  className={`mr-3 h-5 w-5 flex-shrink-0 ${
                    isActive 
                      ? 'text-primary-500' 
                      : 'text-gray-400 group-hover:text-gray-500'
                  }`}
                />
                <div>
                  <div className="font-medium">{item.name}</div>
                  <div className="text-xs text-gray-500 mt-0.5">
                    {item.description}
                  </div>
                </div>
              </NavLink>
            );
          })}
        </div>
      </div>
    </nav>
  );
};

export default Sidebar;