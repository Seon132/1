// API响应基础接口
export interface ApiResponse<T = any> {
  success: boolean;
  data?: T;
  message?: string;
  error?: string;
}

// 用户认证相关
export interface LoginRequest {
  username: string;
  password: string;
}

export interface LoginResponse {
  access_token: string;
  refresh_token: string;
  user: User;
}

export interface User {
  id: number;
  username: string;
  email: string;
  role: string;
  is_active: boolean;
}

// 文件上传相关
export interface UploadResponse {
  id: string;
  filename: string;
  path: string;
  size: number;
  content_type: string;
  created_at: string;
}

// 图像处理相关
export interface ImageInfo {
  id: string;
  filename: string;
  path: string;
  size: number;
  content_type: string;
  metadata?: Record<string, any>;
  created_at: string;
  updated_at: string;
}

// 搜索相关
export interface SearchRequest {
  image_id?: string;
  image_url?: string;
  engines: string[];
  max_results?: number;
}

export interface SearchResult {
  id: string;
  url: string;
  title: string;
  source: string;
  similarity: number;
  thumbnail?: string;
}

export interface SearchResponse {
  results: SearchResult[];
  total: number;
  engines_used: string[];
}

// 工作流相关
export interface WorkflowRequest {
  name: string;
  description?: string;
  config: Record<string, any>;
}

export interface Workflow {
  id: string;
  name: string;
  description?: string;
  status: 'idle' | 'running' | 'completed' | 'failed' | 'paused';
  progress: number;
  config: Record<string, any>;
  results?: Record<string, any>;
  error_message?: string;
  created_at: string;
  updated_at: string;
  started_at?: string;
  completed_at?: string;
}

// 任务管理相关
export interface Task {
  id: string;
  type: string;
  status: 'pending' | 'running' | 'completed' | 'failed';
  progress: number;
  result?: any;
  error?: string;
  created_at: string;
  updated_at: string;
}

// WebSocket消息类型
export interface WSMessage {
  type: 'progress' | 'status_change' | 'error' | 'complete';
  data: any;
  timestamp: string;
}

// 系统状态相关
export interface SystemStatus {
  status: 'healthy' | 'warning' | 'error';
  services: ServiceStatus[];
  memory_usage: number;
  cpu_usage: number;
  disk_usage: number;
}

export interface ServiceStatus {
  name: string;
  status: 'up' | 'down';
  response_time?: number;
  error?: string;
}