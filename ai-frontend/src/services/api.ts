/**
 * API服务层 - 与后端API完全匹配
 */
import axios, { AxiosInstance } from 'axios';
import type {
  ApiResponse,
  LoginRequest,
  LoginResponse,
  UploadResponse,
  ImageInfo,
  SearchRequest,
  SearchResponse,
  WorkflowRequest,
  Workflow,
  Task,
  SystemStatus,
} from '@/types';

class ApiService {
  private api: AxiosInstance;

  constructor() {
    this.api = axios.create({
      baseURL: '/api/v1',
      timeout: 30000,
      headers: {
        'Content-Type': 'application/json',
      },
    });

    // 请求拦截器 - 添加认证token
    this.api.interceptors.request.use((config) => {
      const token = localStorage.getItem('access_token');
      if (token) {
        config.headers.Authorization = `Bearer ${token}`;
      }
      return config;
    });

    // 响应拦截器 - 处理通用错误
    this.api.interceptors.response.use(
      (response) => response.data,
      (error) => {
        if (error.response?.status === 401) {
          localStorage.removeItem('access_token');
          window.location.href = '/login';
        }
        return Promise.reject(error);
      }
    );
  }

  // ==================== 认证相关 API ====================
  async login(data: LoginRequest): Promise<LoginResponse> {
    const response = await this.api.post('/auth/login', data);
    return response.data;
  }

  async logout(): Promise<void> {
    await this.api.post('/auth/logout');
    localStorage.removeItem('access_token');
  }

  async refreshToken(): Promise<LoginResponse> {
    const response = await this.api.post('/auth/refresh');
    return response.data;
  }

  // ==================== 文件上传 API ====================
  async uploadFile(file: File): Promise<UploadResponse> {
    const formData = new FormData();
    formData.append('file', file);
    
    const response = await this.api.post('/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  }

  // ==================== 图像管理 API ====================
  async getImages(page = 1, limit = 20): Promise<ApiResponse<{ images: ImageInfo[]; total: number }>> {
    const response = await this.api.get('/images', {
      params: { page, limit },
    });
    return response;
  }

  async getImageById(id: string): Promise<ImageInfo> {
    const response = await this.api.get(`/images/${id}`);
    return response.data;
  }

  async deleteImage(id: string): Promise<void> {
    await this.api.delete(`/images/${id}`);
  }

  // ==================== 搜索相关 API ====================
  async searchImage(data: SearchRequest): Promise<SearchResponse> {
    const response = await this.api.post('/search', data);
    return response.data;
  }

  async getSearchHistory(page = 1, limit = 20): Promise<ApiResponse<{ searches: any[]; total: number }>> {
    const response = await this.api.get('/search/history', {
      params: { page, limit },
    });
    return response;
  }

  // ==================== 工作流管理 API ====================
  async createWorkflow(data: WorkflowRequest): Promise<Workflow> {
    const response = await this.api.post('/workflows', data);
    return response.data;
  }

  async getWorkflows(page = 1, limit = 20): Promise<ApiResponse<{ workflows: Workflow[]; total: number }>> {
    const response = await this.api.get('/workflows', {
      params: { page, limit },
    });
    return response;
  }

  async getWorkflowById(id: string): Promise<Workflow> {
    const response = await this.api.get(`/workflows/${id}`);
    return response.data;
  }

  async startWorkflow(id: string): Promise<void> {
    await this.api.post(`/workflows/${id}/start`);
  }

  async pauseWorkflow(id: string): Promise<void> {
    await this.api.post(`/workflows/${id}/pause`);
  }

  async cancelWorkflow(id: string): Promise<void> {
    await this.api.post(`/workflows/${id}/cancel`);
  }

  async deleteWorkflow(id: string): Promise<void> {
    await this.api.delete(`/workflows/${id}`);
  }

  // ==================== 任务管理 API ====================
  async getTasks(page = 1, limit = 20): Promise<ApiResponse<{ tasks: Task[]; total: number }>> {
    const response = await this.api.get('/tasks', {
      params: { page, limit },
    });
    return response;
  }

  async getTaskById(id: string): Promise<Task> {
    const response = await this.api.get(`/tasks/${id}`);
    return response.data;
  }

  async cancelTask(id: string): Promise<void> {
    await this.api.post(`/tasks/${id}/cancel`);
  }

  // ==================== 图像增强 API ====================
  async enhanceImage(imageId: string, options: Record<string, any>): Promise<ApiResponse> {
    const response = await this.api.post('/enhance', {
      image_id: imageId,
      ...options,
    });
    return response;
  }

  // ==================== 系统管理 API ====================
  async getSystemStatus(): Promise<SystemStatus> {
    const response = await this.api.get('/system/status');
    return response.data;
  }

  async getSystemLogs(page = 1, limit = 50): Promise<ApiResponse<{ logs: any[]; total: number }>> {
    const response = await this.api.get('/system/logs', {
      params: { page, limit },
    });
    return response;
  }

  // ==================== 自动化工作流 API ====================
  async createAutomatedWorkflow(options: Record<string, any>): Promise<ApiResponse> {
    const response = await this.api.post('/automated-workflow/create', options);
    return response;
  }

  async getAutomatedWorkflowStatus(id: string): Promise<ApiResponse> {
    const response = await this.api.get(`/automated-workflow/status/${id}`);
    return response;
  }

  async uploadAndStartWorkflow(id: string, file: File): Promise<ApiResponse> {
    const formData = new FormData();
    formData.append('image', file);
    
    const response = await this.api.post(`/automated-workflow/upload-and-start/${id}`, formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response;
  }
}

export const apiService = new ApiService();
export default apiService;