/**
 * 主应用组件 - 直接访问，无需认证
 */
import React from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';

// Layout
import Layout from '@/components/Layout/Layout';

// Pages
import Dashboard from '@/pages/Dashboard';
import Images from '@/pages/Images';
import Workflows from '@/pages/Workflows';
import Tasks from '@/pages/Tasks';
import Enhance from '@/pages/Enhance';
import System from '@/pages/System';
import Settings from '@/pages/Settings';

// Components
import FileUpload from '@/components/Upload/FileUpload';
import AutomatedWorkflowComponent from '@/components/Workflow/AutomatedWorkflow';
import ImageSearch from '@/components/Search/ImageSearch';

const App: React.FC = () => {
  return (
    <Router>
      <div className="min-h-screen bg-gray-50">
        <Routes>
          {/* 直接访问路由，无需认证 */}
          <Route
            path="/*"
            element={<Layout />}
          >
            {/* 嵌套路由 */}
            <Route index element={<Dashboard />} />
            <Route path="upload" element={<FileUpload />} />
            <Route path="images" element={<Images />} />
            <Route path="search" element={<ImageSearch />} />
            <Route path="workflows" element={<Workflows />} />
            <Route path="automated-workflow" element={<AutomatedWorkflowComponent />} />
            <Route path="tasks" element={<Tasks />} />
            <Route path="enhance" element={<Enhance />} />
            <Route path="system" element={<System />} />
            <Route path="settings" element={<Settings />} />
          </Route>

          {/* 404页面 */}
          <Route
            path="*"
            element={
              <div className="min-h-screen flex items-center justify-center">
                <div className="text-center">
                  <h1 className="text-4xl font-bold text-gray-900">404</h1>
                  <p className="text-gray-600">页面未找到</p>
                </div>
              </div>
            }
          />
        </Routes>
      </div>
    </Router>
  );
};

export default App;