/**
 * 头部导航组件 - 简化版，无需认证
 */
import React from 'react';
import { BellIcon, CpuChipIcon } from '@heroicons/react/24/outline';

const Header: React.FC = () => {
  return (
    <header className="bg-white shadow-sm border-b border-gray-200 h-16 fixed top-0 left-0 right-0 z-30">
      <div className="h-full px-6 flex items-center justify-between">
        {/* Logo和标题 */}
        <div className="flex items-center space-x-3">
          <div className="w-8 h-8 bg-primary-500 rounded-lg flex items-center justify-center">
            <CpuChipIcon className="w-5 h-5 text-white" />
          </div>
          <h1 className="text-xl font-bold text-gray-900">
            AI图像处理工作流
          </h1>
        </div>

        {/* 右侧状态信息 */}
        <div className="flex items-center space-x-4">
          {/* 系统状态 */}
          <div className="flex items-center space-x-2">
            <div className="w-3 h-3 bg-green-400 rounded-full animate-pulse"></div>
            <span className="text-sm text-gray-600">系统正常运行</span>
          </div>
          
          {/* 通知图标 */}
          <button className="p-2 text-gray-400 hover:text-gray-600 relative">
            <BellIcon className="w-6 h-6" />
            <span className="absolute top-0 right-0 block h-2 w-2 rounded-full bg-red-400 ring-2 ring-white"></span>
          </button>
        </div>
      </div>
    </header>
  );
};

export default Header;