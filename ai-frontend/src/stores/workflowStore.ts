/**
 * 工作流状态管理 - Zustand
 */
import { create } from 'zustand';
import apiService from '@/services/api';
import wsService from '@/services/websocket';
import type { Workflow, WorkflowRequest } from '@/types';

interface WorkflowState {
  workflows: Workflow[];
  currentWorkflow: Workflow | null;
  isLoading: boolean;
  error: string | null;
  total: number;
  page: number;
  limit: number;
}

interface WorkflowActions {
  fetchWorkflows: (page?: number, limit?: number) => Promise<void>;
  createWorkflow: (data: WorkflowRequest) => Promise<Workflow>;
  getWorkflow: (id: string) => Promise<void>;
  startWorkflow: (id: string) => Promise<void>;
  pauseWorkflow: (id: string) => Promise<void>;
  cancelWorkflow: (id: string) => Promise<void>;
  deleteWorkflow: (id: string) => Promise<void>;
  clearError: () => void;
  setCurrentWorkflow: (workflow: Workflow | null) => void;
  updateWorkflowProgress: (id: string, progress: number) => void;
  updateWorkflowStatus: (id: string, status: Workflow['status']) => void;
}

export const useWorkflowStore = create<WorkflowState & WorkflowActions>((set, get) => ({
  // State
  workflows: [],
  currentWorkflow: null,
  isLoading: false,
  error: null,
  total: 0,
  page: 1,
  limit: 20,

  // Actions
  fetchWorkflows: async (page = 1, limit = 20) => {
    try {
      set({ isLoading: true, error: null, page, limit });
      
      const response = await apiService.getWorkflows(page, limit);
      
      set({
        workflows: response.data?.workflows || [],
        total: response.data?.total || 0,
        isLoading: false,
      });
    } catch (error: any) {
      set({
        error: error.response?.data?.message || '获取工作流列表失败',
        isLoading: false,
      });
    }
  },

  createWorkflow: async (data: WorkflowRequest) => {
    try {
      set({ isLoading: true, error: null });
      
      const workflow = await apiService.createWorkflow(data);
      
      set(state => ({
        workflows: [workflow, ...state.workflows],
        isLoading: false,
      }));
      
      return workflow;
    } catch (error: any) {
      set({
        error: error.response?.data?.message || '创建工作流失败',
        isLoading: false,
      });
      throw error;
    }
  },

  getWorkflow: async (id: string) => {
    try {
      set({ isLoading: true, error: null });
      
      const workflow = await apiService.getWorkflowById(id);
      
      set({
        currentWorkflow: workflow,
        isLoading: false,
      });
    } catch (error: any) {
      set({
        error: error.response?.data?.message || '获取工作流详情失败',
        isLoading: false,
      });
    }
  },

  startWorkflow: async (id: string) => {
    try {
      await apiService.startWorkflow(id);
      
      // 连接WebSocket监听工作流状态变化
      await wsService.connect(`/workflow/${id}`);
      
      // 订阅进度更新
      wsService.subscribe('progress', (data) => {
        get().updateWorkflowProgress(id, data.progress);
      });
      
      // 订阅状态变化
      wsService.subscribe('status_change', (data) => {
        get().updateWorkflowStatus(id, data.status);
      });
      
      // 更新工作流状态为运行中
      get().updateWorkflowStatus(id, 'running');
      
    } catch (error: any) {
      set({
        error: error.response?.data?.message || '启动工作流失败',
      });
    }
  },

  pauseWorkflow: async (id: string) => {
    try {
      await apiService.pauseWorkflow(id);
      get().updateWorkflowStatus(id, 'paused');
    } catch (error: any) {
      set({
        error: error.response?.data?.message || '暂停工作流失败',
      });
    }
  },

  cancelWorkflow: async (id: string) => {
    try {
      await apiService.cancelWorkflow(id);
      get().updateWorkflowStatus(id, 'idle');
      wsService.disconnect(); // 断开WebSocket连接
    } catch (error: any) {
      set({
        error: error.response?.data?.message || '取消工作流失败',
      });
    }
  },

  deleteWorkflow: async (id: string) => {
    try {
      await apiService.deleteWorkflow(id);
      
      set(state => ({
        workflows: state.workflows.filter(w => w.id !== id),
        currentWorkflow: state.currentWorkflow?.id === id ? null : state.currentWorkflow,
      }));
    } catch (error: any) {
      set({
        error: error.response?.data?.message || '删除工作流失败',
      });
    }
  },

  clearError: () => set({ error: null }),

  setCurrentWorkflow: (workflow: Workflow | null) => set({ currentWorkflow: workflow }),

  updateWorkflowProgress: (id: string, progress: number) => {
    set(state => ({
      workflows: state.workflows.map(w => 
        w.id === id ? { ...w, progress } : w
      ),
      currentWorkflow: state.currentWorkflow?.id === id 
        ? { ...state.currentWorkflow, progress }
        : state.currentWorkflow,
    }));
  },

  updateWorkflowStatus: (id: string, status: Workflow['status']) => {
    set(state => ({
      workflows: state.workflows.map(w => 
        w.id === id ? { ...w, status } : w
      ),
      currentWorkflow: state.currentWorkflow?.id === id 
        ? { ...state.currentWorkflow, status }
        : state.currentWorkflow,
    }));
  },
}));