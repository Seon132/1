/**
 * 图像管理页面
 */
import React, { useState, useEffect } from 'react';
import { PhotoIcon, EyeIcon, TrashIcon, ArrowDownTrayIcon, FunnelIcon } from '@heroicons/react/24/outline';

interface ImageFile {
  file_id: string;
  filename: string;
  original_filename: string;
  file_size: number;
  content_type: string;
  upload_time: string;
  description?: string;
}

const Images: React.FC = () => {
  const [images, setImages] = useState<ImageFile[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedImages, setSelectedImages] = useState<string[]>([]);
  const [filterType, setFilterType] = useState('all');
  const [sortBy, setSortBy] = useState('upload_time');
  const [searchQuery, setSearchQuery] = useState('');

  useEffect(() => {
    fetchImages();
  }, []);

  const fetchImages = async () => {
    try {
      const response = await fetch('/api/v1/images');
      if (response.ok) {
        const data = await response.json();
        setImages(data.files || []);
      }
    } catch (error) {
      console.error('获取图像失败:', error);
    } finally {
      setLoading(false);
    }
  };

  const formatFileSize = (bytes: number) => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  const formatDate = (dateString: string) => {
    return new Date(dateString).toLocaleString('zh-CN');
  };

  const toggleSelectImage = (fileId: string) => {
    setSelectedImages(prev => 
      prev.includes(fileId) 
        ? prev.filter(id => id !== fileId)
        : [...prev, fileId]
    );
  };

  const selectAllImages = () => {
    setSelectedImages(selectedImages.length === images.length ? [] : images.map(img => img.file_id));
  };

  const deleteSelectedImages = async () => {
    if (selectedImages.length === 0) return;
    
    try {
      for (const fileId of selectedImages) {
        await fetch(`/api/v1/images/${fileId}`, {
          method: 'DELETE',
        });
      }
      setSelectedImages([]);
      fetchImages();
    } catch (error) {
      console.error('删除图像失败:', error);
    }
  };

  const filteredImages = images.filter(img => {
    const matchesSearch = img.original_filename.toLowerCase().includes(searchQuery.toLowerCase()) ||
                         (img.description || '').toLowerCase().includes(searchQuery.toLowerCase());
    const matchesFilter = filterType === 'all' || img.content_type.includes(filterType);
    return matchesSearch && matchesFilter;
  });

  const sortedImages = [...filteredImages].sort((a, b) => {
    switch (sortBy) {
      case 'name':
        return a.original_filename.localeCompare(b.original_filename);
      case 'size':
        return b.file_size - a.file_size;
      case 'upload_time':
      default:
        return new Date(b.upload_time).getTime() - new Date(a.upload_time).getTime();
    }
  });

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
        <h1 className="text-3xl font-bold text-gray-900 mb-2">图像管理</h1>
        <p className="text-gray-600">管理和查看已上传的图像文件</p>
      </div>

      {/* 控制栏 */}
      <div className="bg-white rounded-lg border border-gray-200 p-4 mb-6">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between space-y-4 lg:space-y-0">
          {/* 搜索 */}
          <div className="flex-1 max-w-md">
            <input
              type="text"
              placeholder="搜索图像名称或描述..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:ring-primary-500 focus:border-primary-500"
            />
          </div>

          {/* 筛选和排序 */}
          <div className="flex items-center space-x-4">
            <div className="flex items-center space-x-2">
              <FunnelIcon className="h-5 w-5 text-gray-400" />
              <select
                value={filterType}
                onChange={(e) => setFilterType(e.target.value)}
                className="px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:ring-primary-500 focus:border-primary-500"
              >
                <option value="all">所有类型</option>
                <option value="jpeg">JPEG</option>
                <option value="png">PNG</option>
                <option value="webp">WebP</option>
                <option value="bmp">BMP</option>
              </select>
            </div>

            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              className="px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:ring-primary-500 focus:border-primary-500"
            >
              <option value="upload_time">上传时间</option>
              <option value="name">文件名</option>
              <option value="size">文件大小</option>
            </select>
          </div>
        </div>

        {/* 批量操作 */}
        {images.length > 0 && (
          <div className="flex items-center justify-between mt-4 pt-4 border-t border-gray-200">
            <div className="flex items-center space-x-4">
              <label className="flex items-center">
                <input
                  type="checkbox"
                  checked={selectedImages.length === images.length}
                  onChange={selectAllImages}
                  className="w-4 h-4 text-primary-600 border-gray-300 rounded focus:ring-primary-500"
                />
                <span className="ml-2 text-sm text-gray-700">
                  全选 ({selectedImages.length}/{images.length})
                </span>
              </label>
            </div>

            {selectedImages.length > 0 && (
              <button
                onClick={deleteSelectedImages}
                className="flex items-center space-x-2 px-3 py-1 text-red-600 hover:bg-red-50 rounded-md"
              >
                <TrashIcon className="h-4 w-4" />
                <span>删除选中 ({selectedImages.length})</span>
              </button>
            )}
          </div>
        )}
      </div>

      {/* 图像网格 */}
      {sortedImages.length > 0 ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 gap-4">
          {sortedImages.map((image) => (
            <div
              key={image.file_id}
              className={`bg-white rounded-lg border-2 overflow-hidden hover:shadow-md transition-all cursor-pointer ${
                selectedImages.includes(image.file_id) ? 'border-primary-500 shadow-md' : 'border-gray-200'
              }`}
              onClick={() => toggleSelectImage(image.file_id)}
            >
              {/* 图像预览 */}
              <div className="aspect-w-1 aspect-h-1 bg-gray-100">
                <div className="w-full h-48 bg-gray-100 flex items-center justify-center">
                  <PhotoIcon className="h-12 w-12 text-gray-400" />
                  <div className="absolute inset-0 flex items-center justify-center bg-black bg-opacity-0 hover:bg-opacity-20 transition-opacity">
                    <EyeIcon className="h-6 w-6 text-white opacity-0 hover:opacity-100" />
                  </div>
                </div>
              </div>

              {/* 图像信息 */}
              <div className="p-3">
                <div className="flex items-center justify-between mb-2">
                  <input
                    type="checkbox"
                    checked={selectedImages.includes(image.file_id)}
                    onChange={() => toggleSelectImage(image.file_id)}
                    onClick={(e) => e.stopPropagation()}
                    className="w-4 h-4 text-primary-600 border-gray-300 rounded focus:ring-primary-500"
                  />
                  <span className="text-xs text-gray-500 uppercase">
                    {image.content_type.split('/')[1]}
                  </span>
                </div>

                <h3 className="font-medium text-gray-900 text-sm truncate mb-1">
                  {image.original_filename}
                </h3>
                
                <div className="text-xs text-gray-500 space-y-1">
                  <div>{formatFileSize(image.file_size)}</div>
                  <div>{formatDate(image.upload_time)}</div>
                </div>

                {image.description && (
                  <p className="text-xs text-gray-600 mt-2 line-clamp-2">
                    {image.description}
                  </p>
                )}

                {/* 操作按钮 */}
                <div className="flex items-center justify-between mt-3 pt-2 border-t border-gray-100">
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      // 预览功能
                    }}
                    className="flex items-center space-x-1 text-xs text-gray-600 hover:text-primary-600"
                  >
                    <EyeIcon className="h-3 w-3" />
                    <span>预览</span>
                  </button>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      // 下载功能
                    }}
                    className="flex items-center space-x-1 text-xs text-gray-600 hover:text-primary-600"
                  >
                    <ArrowDownTrayIcon className="h-3 w-3" />
                    <span>下载</span>
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="bg-white rounded-lg border border-gray-200 p-12 text-center">
          <PhotoIcon className="mx-auto h-12 w-12 text-gray-400 mb-4" />
          <h3 className="text-lg font-medium text-gray-900 mb-2">
            {searchQuery || filterType !== 'all' ? '没有找到匹配的图像' : '还没有上传图像'}
          </h3>
          <p className="text-gray-500 mb-4">
            {searchQuery || filterType !== 'all' 
              ? '尝试调整搜索条件或筛选器' 
              : '开始上传图像文件来管理您的图片库'
            }
          </p>
          {!searchQuery && filterType === 'all' && (
            <button
              onClick={() => window.location.href = '/upload'}
              className="inline-flex items-center px-4 py-2 bg-primary-600 text-white rounded-md hover:bg-primary-700"
            >
              <PhotoIcon className="h-5 w-5 mr-2" />
              上传图像
            </button>
          )}
        </div>
      )}

      {/* 统计信息 */}
      {images.length > 0 && (
        <div className="mt-6 text-center text-sm text-gray-500">
          共 {images.length} 张图像，
          {searchQuery || filterType !== 'all' ? `显示 ${sortedImages.length} 张` : ''}
          总大小 {formatFileSize(images.reduce((total, img) => total + img.file_size, 0))}
        </div>
      )}
    </div>
  );
};

export default Images;