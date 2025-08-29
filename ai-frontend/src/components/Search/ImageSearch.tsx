/**
 * 图像搜索组件
 */
import React, { useState } from 'react';
import { MagnifyingGlassIcon, PhotoIcon, GlobeAltIcon } from '@heroicons/react/24/outline';

interface SearchResult {
  url: string;
  title: string;
  source: string;
  similarity?: number;
}

const ImageSearch: React.FC = () => {
  const [searchFile, setSearchFile] = useState<File | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [searching, setSearching] = useState(false);
  const [results, setResults] = useState<SearchResult[]>([]);
  const [selectedEngines, setSelectedEngines] = useState(['google_lens', 'tineye', 'baidu']);

  const searchEngines = [
    { id: 'google_lens', name: 'Google Lens', enabled: true },
    { id: 'tineye', name: 'TinEye', enabled: true },
    { id: 'baidu', name: '百度识图', enabled: true },
    { id: 'yandex', name: 'Yandex', enabled: false },
  ];

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      setSearchFile(e.target.files[0]);
    }
  };

  const toggleEngine = (engineId: string) => {
    setSelectedEngines(prev => 
      prev.includes(engineId) 
        ? prev.filter(id => id !== engineId)
        : [...prev, engineId]
    );
  };

  const handleSearch = async () => {
    if (!searchFile && !searchQuery) return;
    
    setSearching(true);
    setResults([]);

    try {
      let response;
      
      if (searchFile) {
        // 以图搜图
        const formData = new FormData();
        formData.append('file', searchFile);
        formData.append('engines', selectedEngines.join(','));
        
        response = await fetch('/api/v1/search/by-image', {
          method: 'POST',
          body: formData,
        });
      } else if (searchQuery) {
        // 文本搜索
        const formData = new FormData();
        formData.append('query', searchQuery);
        formData.append('engines', selectedEngines.join(','));
        
        response = await fetch('/api/v1/search/by-text', {
          method: 'POST',
          body: formData,
        });
      }
      
      if (response && response.ok) {
        const data = await response.json();
        
        if (data.success) {
          const apiResults: SearchResult[] = data.results.map((result: any) => ({
            url: result.thumbnail_url || result.url,
            title: result.title,
            source: result.source,
            similarity: result.similarity
          }));
          
          setResults(apiResults);
        } else {
          console.error('搜索失败:', data.message);
          alert('搜索失败: ' + data.message);
        }
      } else {
        throw new Error('API请求失败');
      }
    } catch (error) {
      console.error('搜索失败:', error);
      alert('搜索失败，请检查网络连接');
    } finally {
      setSearching(false);
    }
  };

  return (
    <div className="p-6 max-w-6xl mx-auto">
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-gray-900 mb-2">图像搜索</h1>
        <p className="text-gray-600">使用多个搜索引擎查找相似图像</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-8">
        {/* 搜索输入区域 */}
        <div className="lg:col-span-2 space-y-6">
          {/* 文件上传搜索 */}
          <div className="bg-white rounded-lg border border-gray-200 p-6">
            <h2 className="text-lg font-semibold text-gray-900 mb-4">以图搜图</h2>
            
            <div className="space-y-4">
              <input
                type="file"
                accept="image/*"
                onChange={handleFileSelect}
                className="w-full text-sm text-gray-500 file:mr-4 file:py-2 file:px-4 file:rounded-full file:border-0 file:text-sm file:font-semibold file:bg-primary-50 file:text-primary-700 hover:file:bg-primary-100"
              />
              
              {searchFile && (
                <div className="flex items-center space-x-2 text-sm text-gray-600 bg-gray-50 p-3 rounded-md">
                  <PhotoIcon className="h-5 w-5" />
                  <span>{searchFile.name}</span>
                </div>
              )}
            </div>
          </div>

          {/* 文本搜索 */}
          <div className="bg-white rounded-lg border border-gray-200 p-6">
            <h2 className="text-lg font-semibold text-gray-900 mb-4">关键词搜索</h2>
            
            <div className="flex space-x-2">
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="输入描述关键词..."
                className="flex-1 px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:ring-primary-500 focus:border-primary-500"
              />
            </div>
          </div>

          {/* 搜索按钮 */}
          <button
            onClick={handleSearch}
            disabled={(!searchFile && !searchQuery) || searching}
            className="w-full flex items-center justify-center space-x-2 px-4 py-3 bg-primary-600 text-white rounded-md hover:bg-primary-700 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {searching ? (
              <>
                <div className="animate-spin rounded-full h-5 w-5 border-b-2 border-white"></div>
                <span>搜索中...</span>
              </>
            ) : (
              <>
                <MagnifyingGlassIcon className="h-5 w-5" />
                <span>开始搜索</span>
              </>
            )}
          </button>
        </div>

        {/* 搜索引擎选择 */}
        <div className="bg-white rounded-lg border border-gray-200 p-6">
          <h2 className="text-lg font-semibold text-gray-900 mb-4">搜索引擎</h2>
          
          <div className="space-y-3">
            {searchEngines.map((engine) => (
              <label key={engine.id} className="flex items-center space-x-3">
                <input
                  type="checkbox"
                  checked={selectedEngines.includes(engine.id)}
                  onChange={() => toggleEngine(engine.id)}
                  disabled={!engine.enabled}
                  className="w-4 h-4 text-primary-600 border-gray-300 rounded focus:ring-primary-500"
                />
                <div className="flex items-center space-x-2">
                  <GlobeAltIcon className="h-4 w-4 text-gray-400" />
                  <span className={`text-sm ${engine.enabled ? 'text-gray-900' : 'text-gray-400'}`}>
                    {engine.name}
                  </span>
                  {!engine.enabled && (
                    <span className="text-xs text-gray-400">(暂不可用)</span>
                  )}
                </div>
              </label>
            ))}
          </div>

          <div className="mt-4 text-xs text-gray-500">
            <p>已选择 {selectedEngines.length} 个搜索引擎</p>
          </div>
        </div>
      </div>

      {/* 搜索结果 */}
      {results.length > 0 && (
        <div className="bg-white rounded-lg border border-gray-200 p-6">
          <div className="flex items-center justify-between mb-6">
            <h2 className="text-lg font-semibold text-gray-900">搜索结果</h2>
            <span className="text-sm text-gray-500">找到 {results.length} 个结果</span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {results.map((result, index) => (
              <div key={index} className="border border-gray-200 rounded-lg overflow-hidden hover:shadow-md transition-shadow">
                <div className="aspect-w-16 aspect-h-9 bg-gray-100">
                  <img
                    src={result.url}
                    alt={result.title}
                    className="w-full h-40 object-cover"
                    onError={(e) => {
                      (e.target as HTMLImageElement).src = 'data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMjAwIiBoZWlnaHQ9IjE2MCIgdmlld0JveD0iMCAwIDIwMCAxNjAiIGZpbGw9Im5vbGUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxyZWN0IHdpZHRoPSIyMDAiIGhlaWdodD0iMTYwIiBmaWxsPSIjRjNGNEY2Ii8+CjxwYXRoIGZpbGwtcnVsZT0iZXZlbm9kZCIgY2xpcC1ydWxlPSJldmVub2RkIiBkPSJNMTAwIDgwQzEwMy4zMTQgODAgMTA2IDc3LjMxNCAxMDYgNzRDMTA2IDcwLjY4NiAxMDMuMzE0IDY4IDEwMCA2OEM5Ni42ODYgNjggOTQgNzAuNjg2IDk0IDc0Qzk0IDc3LjMxNCA5Ni42ODYgODAgMTAwIDgwWk04NCA5NkMxMDEuNjczIDk2IDExNiA4MS42NzMgMTE2IDY0QzExNiA0Ni4zMjcgMTAxLjY3MyAzMiA4NCAzMkM2Ni4zMjcgMzIgNTIgNDYuMzI3IDUyIDY0QzUyIDgxLjY3MyA2Ni4zMjcgOTYgODQgOTZaIiBmaWxsPSIjOTU5REExIi8+Cjwvc3ZnPgo=';
                    }}
                  />
                </div>
                <div className="p-4">
                  <h3 className="font-medium text-gray-900 text-sm truncate">{result.title}</h3>
                  <div className="flex items-center justify-between mt-2">
                    <span className="text-xs text-gray-500">{result.source}</span>
                    {result.similarity && (
                      <span className="text-xs text-green-600">
                        相似度 {(result.similarity * 100).toFixed(0)}%
                      </span>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 空状态 */}
      {!searching && results.length === 0 && (
        <div className="bg-white rounded-lg border border-gray-200 p-12 text-center">
          <MagnifyingGlassIcon className="mx-auto h-12 w-12 text-gray-400 mb-4" />
          <h3 className="text-lg font-medium text-gray-900 mb-2">开始搜索图像</h3>
          <p className="text-gray-500">上传图像文件或输入关键词来搜索相似图像</p>
        </div>
      )}
    </div>
  );
};

export default ImageSearch;