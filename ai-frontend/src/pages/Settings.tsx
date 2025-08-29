/**
 * 系统设置页面
 */
import React, { useState, useEffect } from 'react';
import { 
  Cog6ToothIcon, 
  GlobeAltIcon, 
  ServerIcon, 
  PhotoIcon, 
  ShieldCheckIcon,
  DocumentTextIcon,
  CheckIcon,
  ExclamationTriangleIcon,
  InformationCircleIcon
} from '@heroicons/react/24/outline';

interface SystemSettings {
  // API 设置
  search_engines: {
    google_lens: { enabled: boolean; api_key?: string; rate_limit: number };
    tineye: { enabled: boolean; api_key?: string; rate_limit: number };
    baidu: { enabled: boolean; rate_limit: number };
    yandex: { enabled: boolean; api_key?: string; rate_limit: number };
  };
  
  // 文件设置
  file_settings: {
    max_file_size: number; // MB
    allowed_formats: string[];
    storage_path: string;
    cleanup_days: number;
  };

  // 增强设置
  enhancement_settings: {
    default_method: 'real-esrgan' | 'esrgan' | 'waifu2x' | 'lanczos';
    default_scale: number;
    gpu_enabled: boolean;
    concurrent_tasks: number;
  };

  // 系统设置
  system_settings: {
    log_level: 'debug' | 'info' | 'warning' | 'error';
    auto_cleanup: boolean;
    backup_enabled: boolean;
    backup_interval: number; // hours
  };
}

const Settings: React.FC = () => {
  const [settings, setSettings] = useState<SystemSettings | null>(null);
  const [activeTab, setActiveTab] = useState<'search' | 'files' | 'enhancement' | 'system'>('search');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saveStatus, setSaveStatus] = useState<'idle' | 'success' | 'error'>('idle');

  // 默认设置
  const defaultSettings: SystemSettings = {
    search_engines: {
      google_lens: { enabled: true, rate_limit: 100 },
      tineye: { enabled: true, rate_limit: 50 },
      baidu: { enabled: true, rate_limit: 200 },
      yandex: { enabled: false, rate_limit: 30 },
    },
    file_settings: {
      max_file_size: 50,
      allowed_formats: ['jpg', 'jpeg', 'png', 'webp', 'bmp'],
      storage_path: '/uploads',
      cleanup_days: 30,
    },
    enhancement_settings: {
      default_method: 'real-esrgan',
      default_scale: 2,
      gpu_enabled: true,
      concurrent_tasks: 3,
    },
    system_settings: {
      log_level: 'info',
      auto_cleanup: true,
      backup_enabled: true,
      backup_interval: 24,
    },
  };

  useEffect(() => {
    // 模拟加载设置
    setTimeout(() => {
      setSettings(defaultSettings);
      setLoading(false);
    }, 1000);
  }, []);

  const updateSettings = (section: keyof SystemSettings, key: string, value: any) => {
    if (!settings) return;
    
    setSettings({
      ...settings,
      [section]: {
        ...settings[section],
        [key]: value,
      },
    });
  };

  const updateSearchEngine = (engine: string, key: string, value: any) => {
    if (!settings) return;
    
    setSettings({
      ...settings,
      search_engines: {
        ...settings.search_engines,
        [engine]: {
          ...settings.search_engines[engine as keyof typeof settings.search_engines],
          [key]: value,
        },
      },
    });
  };

  const saveSettings = async () => {
    setSaving(true);
    try {
      // 模拟保存API调用
      await new Promise(resolve => setTimeout(resolve, 2000));
      setSaveStatus('success');
      setTimeout(() => setSaveStatus('idle'), 3000);
    } catch (error) {
      setSaveStatus('error');
      setTimeout(() => setSaveStatus('idle'), 3000);
    } finally {
      setSaving(false);
    }
  };

  const resetToDefaults = () => {
    if (confirm('确定要重置所有设置到默认值吗？此操作不可撤销。')) {
      setSettings(defaultSettings);
    }
  };

  const testConnection = async (engine: string) => {
    // 模拟API连接测试
    alert(`正在测试 ${engine} 连接...`);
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

  if (!settings) return null;

  return (
    <div className="p-6 max-w-7xl mx-auto">
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-gray-900 mb-2">系统设置</h1>
        <p className="text-gray-600">配置系统参数和功能选项</p>
      </div>

      {/* 保存状态提示 */}
      {saveStatus !== 'idle' && (
        <div className={`mb-6 p-4 rounded-md border ${
          saveStatus === 'success' 
            ? 'bg-green-50 border-green-200 text-green-700'
            : 'bg-red-50 border-red-200 text-red-700'
        }`}>
          <div className="flex items-center">
            {saveStatus === 'success' ? (
              <CheckIcon className="h-5 w-5 mr-2" />
            ) : (
              <ExclamationTriangleIcon className="h-5 w-5 mr-2" />
            )}
            <span>
              {saveStatus === 'success' ? '设置已成功保存' : '保存设置时出现错误'}
            </span>
          </div>
        </div>
      )}

      <div className="flex flex-col lg:flex-row gap-6">
        {/* 左侧导航 */}
        <div className="lg:w-64">
          <nav className="space-y-1">
            {[
              { id: 'search', name: '搜索引擎', icon: GlobeAltIcon },
              { id: 'files', name: '文件设置', icon: PhotoIcon },
              { id: 'enhancement', name: '图像增强', icon: ServerIcon },
              { id: 'system', name: '系统配置', icon: Cog6ToothIcon },
            ].map((item) => (
              <button
                key={item.id}
                onClick={() => setActiveTab(item.id as any)}
                className={`w-full flex items-center px-3 py-2 text-sm font-medium rounded-md ${
                  activeTab === item.id
                    ? 'bg-primary-50 text-primary-700 border-primary-200'
                    : 'text-gray-600 hover:text-gray-900 hover:bg-gray-50'
                }`}
              >
                <item.icon className="mr-3 h-5 w-5" />
                {item.name}
              </button>
            ))}
          </nav>
        </div>

        {/* 右侧内容 */}
        <div className="flex-1">
          {/* 搜索引擎设置 */}
          {activeTab === 'search' && (
            <div className="bg-white rounded-lg border border-gray-200 p-6">
              <div className="mb-6">
                <h2 className="text-lg font-semibold text-gray-900 mb-2">搜索引擎配置</h2>
                <p className="text-gray-600">配置各个搜索引擎的API密钥和参数</p>
              </div>

              <div className="space-y-6">
                {Object.entries(settings.search_engines).map(([engine, config]) => (
                  <div key={engine} className="border border-gray-200 rounded-lg p-6">
                    <div className="flex items-center justify-between mb-4">
                      <div className="flex items-center space-x-3">
                        <GlobeAltIcon className="h-6 w-6 text-gray-400" />
                        <h3 className="text-lg font-medium capitalize">
                          {engine === 'google_lens' ? 'Google Lens' :
                           engine === 'tineye' ? 'TinEye' :
                           engine === 'baidu' ? '百度识图' :
                           engine === 'yandex' ? 'Yandex' : engine}
                        </h3>
                      </div>
                      <label className="flex items-center">
                        <input
                          type="checkbox"
                          checked={config.enabled}
                          onChange={(e) => updateSearchEngine(engine, 'enabled', e.target.checked)}
                          className="w-4 h-4 text-primary-600 border-gray-300 rounded focus:ring-primary-500"
                        />
                        <span className="ml-2 text-sm text-gray-700">启用</span>
                      </label>
                    </div>

                    {config.enabled && (
                      <div className="space-y-4">
                        {(engine !== 'baidu') && (
                          <div>
                            <label className="block text-sm font-medium text-gray-700 mb-1">
                              API 密钥
                            </label>
                            <div className="flex space-x-2">
                              <input
                                type="password"
                                value={config.api_key || ''}
                                onChange={(e) => updateSearchEngine(engine, 'api_key', e.target.value)}
                                placeholder="输入API密钥..."
                                className="flex-1 px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:ring-primary-500 focus:border-primary-500"
                              />
                              <button
                                onClick={() => testConnection(engine)}
                                className="px-4 py-2 bg-gray-600 text-white rounded-md hover:bg-gray-700"
                              >
                                测试
                              </button>
                            </div>
                          </div>
                        )}
                        
                        <div>
                          <label className="block text-sm font-medium text-gray-700 mb-1">
                            请求限制 (每小时)
                          </label>
                          <input
                            type="number"
                            value={config.rate_limit}
                            onChange={(e) => updateSearchEngine(engine, 'rate_limit', parseInt(e.target.value))}
                            className="w-32 px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:ring-primary-500 focus:border-primary-500"
                          />
                        </div>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* 文件设置 */}
          {activeTab === 'files' && (
            <div className="bg-white rounded-lg border border-gray-200 p-6">
              <div className="mb-6">
                <h2 className="text-lg font-semibold text-gray-900 mb-2">文件上传设置</h2>
                <p className="text-gray-600">配置文件上传限制和存储选项</p>
              </div>

              <div className="space-y-6">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    最大文件大小 (MB)
                  </label>
                  <input
                    type="number"
                    value={settings.file_settings.max_file_size}
                    onChange={(e) => updateSettings('file_settings', 'max_file_size', parseInt(e.target.value))}
                    className="w-32 px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:ring-primary-500 focus:border-primary-500"
                  />
                  <p className="text-sm text-gray-500 mt-1">建议设置在10-100MB之间</p>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    允许的文件格式
                  </label>
                  <div className="grid grid-cols-3 gap-2">
                    {['jpg', 'jpeg', 'png', 'webp', 'bmp', 'gif', 'tiff'].map((format) => (
                      <label key={format} className="flex items-center">
                        <input
                          type="checkbox"
                          checked={settings.file_settings.allowed_formats.includes(format)}
                          onChange={(e) => {
                            const formats = e.target.checked
                              ? [...settings.file_settings.allowed_formats, format]
                              : settings.file_settings.allowed_formats.filter(f => f !== format);
                            updateSettings('file_settings', 'allowed_formats', formats);
                          }}
                          className="w-4 h-4 text-primary-600 border-gray-300 rounded focus:ring-primary-500"
                        />
                        <span className="ml-2 text-sm text-gray-700 uppercase">{format}</span>
                      </label>
                    ))}
                  </div>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    存储路径
                  </label>
                  <input
                    type="text"
                    value={settings.file_settings.storage_path}
                    onChange={(e) => updateSettings('file_settings', 'storage_path', e.target.value)}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:ring-primary-500 focus:border-primary-500"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    自动清理天数
                  </label>
                  <input
                    type="number"
                    value={settings.file_settings.cleanup_days}
                    onChange={(e) => updateSettings('file_settings', 'cleanup_days', parseInt(e.target.value))}
                    className="w-32 px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:ring-primary-500 focus:border-primary-500"
                  />
                  <p className="text-sm text-gray-500 mt-1">0表示不自动清理</p>
                </div>
              </div>
            </div>
          )}

          {/* 图像增强设置 */}
          {activeTab === 'enhancement' && (
            <div className="bg-white rounded-lg border border-gray-200 p-6">
              <div className="mb-6">
                <h2 className="text-lg font-semibold text-gray-900 mb-2">图像增强配置</h2>
                <p className="text-gray-600">配置AI图像增强算法和性能参数</p>
              </div>

              <div className="space-y-6">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    默认增强方法
                  </label>
                  <select
                    value={settings.enhancement_settings.default_method}
                    onChange={(e) => updateSettings('enhancement_settings', 'default_method', e.target.value)}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:ring-primary-500 focus:border-primary-500"
                  >
                    <option value="real-esrgan">Real-ESRGAN</option>
                    <option value="esrgan">ESRGAN</option>
                    <option value="waifu2x">Waifu2x</option>
                    <option value="lanczos">Lanczos</option>
                  </select>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    默认放大倍数
                  </label>
                  <select
                    value={settings.enhancement_settings.default_scale}
                    onChange={(e) => updateSettings('enhancement_settings', 'default_scale', parseInt(e.target.value))}
                    className="w-32 px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:ring-primary-500 focus:border-primary-500"
                  >
                    <option value={2}>2x</option>
                    <option value={4}>4x</option>
                    <option value={8}>8x</option>
                  </select>
                </div>

                <div className="flex items-center">
                  <input
                    type="checkbox"
                    checked={settings.enhancement_settings.gpu_enabled}
                    onChange={(e) => updateSettings('enhancement_settings', 'gpu_enabled', e.target.checked)}
                    className="w-4 h-4 text-primary-600 border-gray-300 rounded focus:ring-primary-500"
                  />
                  <label className="ml-2 text-sm text-gray-700">
                    启用GPU加速
                    {settings.enhancement_settings.gpu_enabled && (
                      <span className="ml-2 px-2 py-1 bg-green-100 text-green-700 rounded text-xs">推荐</span>
                    )}
                  </label>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    并发任务数量
                  </label>
                  <input
                    type="number"
                    min="1"
                    max="10"
                    value={settings.enhancement_settings.concurrent_tasks}
                    onChange={(e) => updateSettings('enhancement_settings', 'concurrent_tasks', parseInt(e.target.value))}
                    className="w-32 px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:ring-primary-500 focus:border-primary-500"
                  />
                  <p className="text-sm text-gray-500 mt-1">建议根据系统性能调整</p>
                </div>
              </div>
            </div>
          )}

          {/* 系统配置 */}
          {activeTab === 'system' && (
            <div className="bg-white rounded-lg border border-gray-200 p-6">
              <div className="mb-6">
                <h2 className="text-lg font-semibold text-gray-900 mb-2">系统配置</h2>
                <p className="text-gray-600">配置日志、备份和维护选项</p>
              </div>

              <div className="space-y-6">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    日志级别
                  </label>
                  <select
                    value={settings.system_settings.log_level}
                    onChange={(e) => updateSettings('system_settings', 'log_level', e.target.value)}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:ring-primary-500 focus:border-primary-500"
                  >
                    <option value="debug">调试 (DEBUG)</option>
                    <option value="info">信息 (INFO)</option>
                    <option value="warning">警告 (WARNING)</option>
                    <option value="error">错误 (ERROR)</option>
                  </select>
                </div>

                <div className="space-y-4">
                  <div className="flex items-center">
                    <input
                      type="checkbox"
                      checked={settings.system_settings.auto_cleanup}
                      onChange={(e) => updateSettings('system_settings', 'auto_cleanup', e.target.checked)}
                      className="w-4 h-4 text-primary-600 border-gray-300 rounded focus:ring-primary-500"
                    />
                    <label className="ml-2 text-sm text-gray-700">启用自动清理</label>
                  </div>

                  <div className="flex items-center">
                    <input
                      type="checkbox"
                      checked={settings.system_settings.backup_enabled}
                      onChange={(e) => updateSettings('system_settings', 'backup_enabled', e.target.checked)}
                      className="w-4 h-4 text-primary-600 border-gray-300 rounded focus:ring-primary-500"
                    />
                    <label className="ml-2 text-sm text-gray-700">启用自动备份</label>
                  </div>
                </div>

                {settings.system_settings.backup_enabled && (
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">
                      备份间隔 (小时)
                    </label>
                    <input
                      type="number"
                      min="1"
                      max="168"
                      value={settings.system_settings.backup_interval}
                      onChange={(e) => updateSettings('system_settings', 'backup_interval', parseInt(e.target.value))}
                      className="w-32 px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:ring-primary-500 focus:border-primary-500"
                    />
                  </div>
                )}
              </div>
            </div>
          )}

          {/* 保存按钮 */}
          <div className="mt-8 flex items-center justify-between bg-white rounded-lg border border-gray-200 p-6">
            <div className="flex items-center text-sm text-gray-600">
              <InformationCircleIcon className="h-5 w-5 mr-2" />
              <span>设置将立即生效，无需重启服务</span>
            </div>
            <div className="flex space-x-3">
              <button
                onClick={resetToDefaults}
                className="px-4 py-2 border border-gray-300 text-gray-700 rounded-md hover:bg-gray-50"
              >
                重置默认
              </button>
              <button
                onClick={saveSettings}
                disabled={saving}
                className="flex items-center space-x-2 px-6 py-2 bg-primary-600 text-white rounded-md hover:bg-primary-700 disabled:opacity-50"
              >
                {saving ? (
                  <>
                    <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-white"></div>
                    <span>保存中...</span>
                  </>
                ) : (
                  <>
                    <CheckIcon className="h-4 w-4" />
                    <span>保存设置</span>
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Settings;