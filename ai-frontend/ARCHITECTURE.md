# AI图像处理工作流 - 前后端架构对应关系

## 📍 系统配置信息

**创建时间：** 2025-08-29
**后端端口：** 8000
**前端端口：** 5176
**前端目录：** `ai-frontend/`

## 🏗️ 架构匹配关系

### 后端模块 ↔ 前端页面对应

| 后端API路由 | 前端页面 | 功能描述 |
|------------|----------|----------|
| `/api/v1/auth/*` | `/login` | 用户认证登录 |
| `/api/v1/upload/*` | `/upload` | 文件上传模块 |
| `/api/v1/images/*` | `/images` | 图像管理页面 |
| `/api/v1/search/*` | `/search` | 图像搜索功能 |
| `/api/v1/workflows/*` | `/workflows` | 工作流管理 |
| `/api/v1/automated-workflow/*` | `/automated-workflow` | 自动化工作流 |
| `/api/v1/tasks/*` | `/tasks` | 任务管理页面 |
| `/api/v1/enhance/*` | `/enhance` | 图像增强功能 |
| `/api/v1/system/*` | `/system` | 系统监控页面 |
| `/ws/*` | WebSocket连接 | 实时状态更新 |

### 技术栈

**后端 (端口8000)：**
- FastAPI
- SQLAlchemy + PostgreSQL/SQLite  
- WebSocket实时通信
- Celery异步任务处理
- Redis缓存

**前端 (端口5174)：**
- Vite + React 18 + TypeScript
- TailwindCSS样式框架
- Zustand状态管理
- React Router v6路由
- Axios API客户端
- React Hook Form表单管理

## 🔗 API连接配置

### Vite代理配置
```typescript
server: {
  port: 5175,
  proxy: {
    '/api': {
      target: 'http://localhost:8000',
      changeOrigin: true,
    },
    '/ws': {
      target: 'ws://localhost:8000',
      ws: true,
    }
  }
}
```

### CORS配置
后端已配置允许前端端口5174访问：
```python
ALLOWED_ORIGINS = [
  "http://localhost:5175",
  "http://127.0.0.1:5175",
  # ... 其他端口
]
```

## 🚀 启动命令

```bash
# 启动后端 (端口8000)
cd backend
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# 启动前端 (端口5174)
cd ai-frontend  
npm run dev
```

## 🔓 无需认证

系统已简化为无需登录即可使用，直接访问前端页面即可使用所有功能：
- 文件上传
- 图像搜索
- 工作流管理
- 图像增强
- 自动化工作流

## 🎯 访问地址

- **前端界面：** http://localhost:5176
- **后端API：** http://localhost:8000
- **API文档：** http://localhost:8000/docs

---

**重要提醒：** 
这是与当前后端架构完全匹配的前端版本，请使用此配置进行开发和部署。
前端目录为 `ai-frontend/`，端口为 5174。