# AI 搜图 Agent

一个基于现代Web技术栈构建的AI图像搜索和处理工作流系统。

## ✨ 功能特性

### 🎯 核心功能模块
- **仪表盘** - 系统总览和数据展示
- **图像管理** - 上传、管理已有图像资源
- **多引擎搜索** - 集成Google Lens、TinEye、Baidu图像搜索
- **工作流管理** - 创建和管理图像处理工作流
- **任务管理** - 查看和跟踪任务执行状态
- **图像增强** - AI驱动的图像增强处理
- **系统监控** - 实时系统状态和日志监控
- **系统设置** - 灵活的系统配置管理
- **自动化工作流** - 一键式自动化处理流程

### 🔍 搜索引擎
- **Google Lens** - 基于Chrome浏览器的图像识别搜索
- **TinEye** - 反向图像搜索和相似图像检测
- **Baidu** - 百度图像搜索引擎
- **并行搜索** - 多引擎同时搜索，提升效率
- **真实搜索结果** - 禁用模拟数据，确保搜索结果真实性

## 🚀 技术栈

### 前端
- **React 18** - 现代化用户界面框架
- **TypeScript** - 类型安全的JavaScript超集
- **Vite** - 快速的构建工具和开发服务器
- **Ant Design** - 企业级UI设计语言和组件库
- **Zustand** - 轻量级状态管理
- **React Router** - 客户端路由
- **Axios** - HTTP客户端
- **Socket.IO** - 实时通信

### 后端
- **FastAPI** - 高性能Python Web框架
- **SQLAlchemy** - 强大的ORM工具
- **Celery** - 分布式任务队列
- **Redis** - 内存数据库和缓存
- **Selenium** - 浏览器自动化
- **Uvicorn** - ASGI服务器

## 📦 项目结构

```
AI 搜图agent/
├── ai-frontend/           # 前端应用
│   ├── src/
│   │   ├── components/    # React组件
│   │   ├── pages/         # 页面组件
│   │   ├── services/      # API服务
│   │   ├── stores/        # 状态管理
│   │   └── types/         # TypeScript类型定义
│   ├── package.json
│   └── vite.config.ts
└── backend/              # 后端API
    ├── app/
    │   ├── api/          # API路由
    │   ├── services/     # 业务逻辑
    │   ├── models/       # 数据模型
    │   ├── workers/      # Celery任务
    │   └── main.py       # 应用入口
    ├── requirements.txt
    └── logs/             # 应用日志
```

## 🛠️ 快速开始

### 环境要求
- Node.js >= 18.0.0
- Python >= 3.8
- Redis 服务器
- Google Chrome 浏览器

### 安装步骤

1. **克隆项目**
   ```bash
   git clone https://github.com/Seon132/yidingchenggong.git
   cd yidingchenggong
   ```

2. **启动后端**
   ```bash
   cd backend
   pip install -r requirements.txt
   uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```

3. **启动前端**
   ```bash
   cd ai-frontend
   npm install
   npm run dev
   ```

4. **访问应用**
   - 前端: http://localhost:5173
   - 后端API: http://localhost:8000
   - API文档: http://localhost:8000/docs

## 🎮 使用说明

1. **登录系统** - 访问登录页面进行身份验证
2. **上传图像** - 在图像管理页面上传待搜索的图片
3. **搜索图像** - 使用多引擎搜索功能查找相似图片
4. **查看结果** - 在搜索结果页面查看找到的相关图像
5. **创建工作流** - 设置自动化的图像处理流程
6. **监控系统** - 通过系统监控页面查看运行状态

## 📝 许可证

MIT License

## 👥 贡献

欢迎提交Issue和Pull Request来改进此项目！

---

Built with ❤️ using modern web technologies
