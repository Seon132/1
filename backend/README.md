# AI搜图Agent - 后端API

基于FastAPI构建的AI图像搜索和增强后端服务，提供图像上传、反向搜索、AI增强等功能。

## 功能特性

### 核心功能
- 🔍 **图像反向搜索** - 集成Google搜图扩展，支持相似图像搜索
- 🎨 **AI图像增强** - 集成Topaz Gigapixel AI，提供图像超分辨率处理
- 📁 **文件管理** - 支持图像上传、存储、缩略图生成
- 🔄 **工作流管理** - 异步任务处理，支持暂停、恢复、取消
- 📊 **实时监控** - 工具状态监控、系统健康检查

### 技术特性
- ⚡ **高性能** - 基于FastAPI异步框架
- 🔒 **安全认证** - JWT令牌认证、API密钥支持
- 📈 **可扩展** - Redis缓存、Celery任务队列
- 🐳 **容器化** - Docker支持，便于部署
- 📝 **完整文档** - OpenAPI自动生成文档

## 项目结构

```
backend/
├── app/
│   ├── api/                    # API路由
│   │   └── v1/
│   │       ├── __init__.py
│   │       ├── health.py       # 健康检查
│   │       ├── upload.py       # 文件上传
│   │       ├── workflow.py     # 工作流管理
│   │       └── tools.py        # 工具状态
│   ├── core/                   # 核心配置
│   │   ├── __init__.py
│   │   ├── config.py           # 应用配置
│   │   ├── database.py         # 数据库连接
│   │   ├── middleware.py       # 中间件
│   │   └── security.py         # 安全认证
│   ├── models/                 # 数据模型
│   │   ├── __init__.py
│   │   └── workflow.py         # 工作流模型
│   ├── services/               # 业务逻辑
│   │   ├── __init__.py
│   │   ├── workflow_service.py # 工作流服务
│   │   ├── image_service.py    # 图像服务
│   │   ├── tool_service.py     # 工具服务
│   │   └── ai_service.py       # AI处理服务
│   ├── utils/                  # 工具函数
│   │   ├── __init__.py
│   │   ├── exceptions.py       # 自定义异常
│   │   ├── validators.py       # 验证器
│   │   └── helpers.py          # 辅助函数
│   └── main.py                 # 应用入口
├── tests/                      # 测试文件
├── uploads/                    # 上传文件目录
├── logs/                       # 日志文件目录
├── requirements.txt            # Python依赖
├── Dockerfile                  # Docker配置
├── .env.example               # 环境变量示例
└── README.md                  # 项目说明
```

## 快速开始

### 环境要求

- Python 3.11+
- Redis 6.0+
- PostgreSQL 13+ (生产环境)
- SQLite (开发环境)

### 安装步骤

1. **克隆项目**
```bash
git clone <repository-url>
cd backend
```

2. **创建虚拟环境**
```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或
venv\Scripts\activate     # Windows
```

3. **安装依赖**
```bash
pip install -r requirements.txt
```

4. **配置环境变量**
```bash
cp .env.example .env
# 编辑 .env 文件，配置数据库、Redis等
```

5. **启动服务**
```bash
# 开发模式
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# 生产模式
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

### Docker部署

1. **构建镜像**
```bash
docker build -t ai-search-agent-backend .
```

2. **运行容器**
```bash
docker run -d \
  --name ai-search-backend \
  -p 8000:8000 \
  -e DATABASE_URL=postgresql://user:pass@host:5432/db \
  -e REDIS_URL=redis://redis:6379/0 \
  -v ./uploads:/app/uploads \
  ai-search-agent-backend
```

## API文档

启动服务后，访问以下地址查看API文档：

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **OpenAPI JSON**: http://localhost:8000/openapi.json

## 主要API端点

### 健康检查
- `GET /health` - 基础健康检查
- `GET /health/detailed` - 详细健康检查
- `GET /health/ready` - 就绪检查
- `GET /health/live` - 存活检查

### 文件上传
- `POST /api/v1/upload/image` - 单个图像上传
- `POST /api/v1/upload/images` - 批量图像上传
- `GET /api/v1/upload/images` - 获取图像列表
- `DELETE /api/v1/upload/image/{image_id}` - 删除图像

### 工作流管理
- `POST /api/v1/workflow/start` - 启动工作流
- `GET /api/v1/workflow/{workflow_id}` - 获取工作流状态
- `POST /api/v1/workflow/{workflow_id}/pause` - 暂停工作流
- `POST /api/v1/workflow/{workflow_id}/resume` - 恢复工作流
- `DELETE /api/v1/workflow/{workflow_id}` - 取消工作流

### 工具状态
- `GET /api/v1/tools/status` - 获取所有工具状态
- `GET /api/v1/tools/google/status` - Google扩展状态
- `GET /api/v1/tools/topaz/status` - Topaz AI状态
- `POST /api/v1/tools/refresh` - 刷新工具状态

## 配置说明

### 环境变量

| 变量名 | 说明 | 默认值 |
|--------|------|--------|
| `APP_NAME` | 应用名称 | AI搜图Agent |
| `DEBUG` | 调试模式 | false |
| `DATABASE_URL` | 数据库连接 | sqlite:///./app.db |
| `REDIS_URL` | Redis连接 | redis://localhost:6379/0 |
| `SECRET_KEY` | JWT密钥 | 需要设置 |
| `UPLOAD_DIR` | 上传目录 | ./uploads |
| `MAX_FILE_SIZE` | 最大文件大小 | 10MB |

### 外部工具配置

#### Google搜图扩展
```env
GOOGLE_EXTENSION_ENABLED=true
GOOGLE_EXTENSION_PATH=/path/to/extension
CHROME_DRIVER_PATH=/path/to/chromedriver
```

#### Topaz Gigapixel AI
```env
TOPAZ_ENABLED=true
TOPAZ_EXECUTABLE_PATH=/path/to/topaz
TOPAZ_MODELS_PATH=/path/to/models
```

## 开发指南

### 代码规范

- 使用 Black 进行代码格式化
- 使用 isort 进行导入排序
- 使用 flake8 进行代码检查

```bash
# 格式化代码
black app/
isort app/

# 检查代码
flake8 app/
```

### 测试

```bash
# 运行所有测试
pytest

# 运行测试并生成覆盖率报告
pytest --cov=app --cov-report=html
```

### 数据库迁移

```bash
# 生成迁移文件
alembic revision --autogenerate -m "描述"

# 执行迁移
alembic upgrade head
```

## 监控和日志

### 日志配置

日志使用 Loguru 库，支持多种输出格式：

```python
# 配置示例
logger.add(
    "logs/app.log",
    rotation="1 day",
    retention="30 days",
    level="INFO"
)
```

### 监控指标

- 请求响应时间
- 错误率统计
- 系统资源使用
- 工具状态监控

## 故障排除

### 常见问题

1. **数据库连接失败**
   - 检查 `DATABASE_URL` 配置
   - 确认数据库服务运行正常

2. **Redis连接失败**
   - 检查 `REDIS_URL` 配置
   - 确认Redis服务运行正常

3. **文件上传失败**
   - 检查上传目录权限
   - 确认文件大小限制

4. **外部工具不可用**
   - 检查工具路径配置
   - 确认工具安装正确

### 日志查看

```bash
# 查看应用日志
tail -f logs/app.log

# 查看错误日志
grep ERROR logs/app.log
```

## 贡献指南

1. Fork 项目
2. 创建功能分支
3. 提交更改
4. 推送到分支
5. 创建 Pull Request

## 许可证

MIT License

## 联系方式

如有问题或建议，请提交 Issue 或联系开发团队。