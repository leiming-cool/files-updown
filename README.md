# files-updown
> A sample upload or download system written by python3

> 基于 FastAPI 的轻量级文件上传下载管理 Web 服务，开箱即用。

[![Python](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.100%2B-009688.svg)](https://fastapi.tiangolo.com/)
[![License](https://img.shields.io/badge/license-Apache%202.0-green.svg)](LICENSE)

files-updown 是一个**自包含的文件服务器**：上传、下载、在线预览、权限管理与用户管理一体，数据全部存储于本地（JSON 元数据 + 磁盘文件），不依赖外部数据库或对象存储。

## ✨ 特性

- **📁 文件管理**：上传（分块流式写入，支持大文件）、下载、在线预览、删除
- **🔐 权限控制**：用户隔离（每个用户只能管理自己的文件）+ 管理员全局管理
- **👤 用户体系**：注册 / 登录 / 密码修改 / 邀请码注册，管理员可重置任意用户密码
- **🖥️ Web 界面**：内置的登录 / 注册 / 文件管理前端，无第三方 CDN 依赖
- **⚙️ 可配置**：注册开关、邀请码、单文件最大体积、扩展名黑名单、会话超时、路径限制，均通过环境变量注入
- **🔒 安全**：PBKDF2 加盐哈希存储密码、服务端文件名净化（路径穿越防护）、权限隔离

## 🚀 快速开始

### 环境要求

- Python 3.9+
- pip

### 安装

```bash
# 1. 克隆项目
git clone <your-repo-url> files-updown 
cd files-updown  

# 2. 创建虚拟环境（推荐）
python3 -m venv venv
source venv/bin/activate  # Linux / macOS
# venv\Scripts\activate   # Windows

# 3. 安装依赖
pip install -r requirements.txt
```

### 运行

```bash
# 方式一：直接启动（默认 0.0.0.0:8000）
python run.py

# 方式二：指定参数
python run.py --host 127.0.0.1 --port 8080 --log-level debug

# 方式三：使用启动脚本
./scripts/start_server.sh

# 方式四：作为模块启动
python -m upload_tools
```

启动后访问：

| 地址 | 说明 |
|------|------|
| http://localhost:8000 | 主站（文件管理，需登录） |
| http://localhost:8000/login | 登录页 |
| http://localhost:8000/register | 注册页 |
| http://localhost:8000/docs | OpenAPI 交互式文档 |
| http://localhost:8000/redoc | ReDoc 文档 |

### 初始账户

首次启动时，若数据目录为空，自动创建管理员账户：

- **用户名**：`admin`
- **密码**：`UPLOAD_TOOLS_ADMIN_PASSWORD` 环境变量；未设置则随机生成并**打印到日志**（首次启动后请留意）

> ⚠️ 初始管理员密码会记录在 `data/server.log` 中，建议首次登录后立即修改。

然后**立即修改密码**（`/change-password` 修改的是当前令牌对应用户的密码）：

```bash
# 1. 登录获取 token
TOKEN=$(curl -s -X POST http://localhost:8000/api/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "<initial>"}' \
  | jq -r '.access_token')

# 2. 修改密码（需要验证旧密码）
curl -X POST http://localhost:8000/api/change-password \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"old_password": "<initial>", "new_password": "<new>"}'
```

### 🔒 安全提醒

默认配置倾向于相对安全（邀请码注册、文件路径限制、扩展名过滤），但**开箱即用的情况下**以下风险仍存在：

1. **服务以 `0.0.0.0` 监听** — 若不对公网开放，请改为 `127.0.0.1`（或配置防火墙）
2. **默认管理员密码会打印到日志** — 公开部署前请修改默认密码并清空日志
3. **接口无速率限制** — 生产环境建议通过 Nginx、网关或反代限制请求
4. **用户列表与文件列表可见** — 任何已登录用户可见其他用户的基本信息

生产环境部署时，请根据业务需求评估并收紧配置。

## ⚙️ 配置

所有配置均可通过环境变量注入（`UPLOAD_TOOLS_` 前缀），无需修改代码。
典型部署场景：**Docker 容器** / **Nginx 反向代理** / ** systemd 服务** / **开发环境**。

### 常用配置项

所有配置均可通过环境变量注入（`UPLOAD_TOOLS_` 前缀），或通过 `config.json` 持久化。

| 环境变量 | 对应配置项 | 说明 | 默认值 |
|---------|-----------|------|--------|
| `UPLOAD_TOOLS_DATA_DIR` | `storage.data_dir` | 数据目录（JSON + 上传文件） | `<项目根>/data` |
| `UPLOAD_TOOLS_UPLOAD_DIR` | `storage.upload_dir` | 上传文件存储目录 | `<data_dir>/uploads` |
| `UPLOAD_TOOLS_MAX_FILE_SIZE` | `upload.max_file_size` | 单文件最大体积（**字节**，仅支持数字） | `104857600`（100MB） |
| `UPLOAD_TOOLS_ALLOWED_EXTENSIONS` | `upload.allowed_extensions` | 允许的扩展名（逗号分隔；留空表示全部允许） | 空（全部允许） |
| `UPLOAD_TOOLS_MAX_FILES_PER_USER` | `system.max_files_per_user` | 单用户最大文件数 | `1000` |
| `UPLOAD_TOOLS_SESSION_TIMEOUT` | `system.session_timeout` | 会话超时时间（**秒**，仅支持数字） | `86400` |
| `UPLOAD_TOOLS_ALLOW_REGISTRATION` | `register.allow_registration` | 是否允许注册 | `true` |
| `UPLOAD_TOOLS_INVITE_CODE` | `register.invite_code` | 注册邀请码 | `FILE2024` |
| `UPLOAD_TOOLS_ADMIN_PASSWORD` | —（仅初始化时读取） | 初始 admin 密码；**仅当数据目录为空时生效**，已有数据时不新生成 | 随机 |
| `UPLOAD_TOOLS_CONFIG` | — | 指定 `config.json` 路径 | `<项目根>/config.json` |

> **注意**：监听地址与端口通过 `run.py` 的 `--host` / `--port` 参数控制，非环境变量。

### 配置示例

```bash
# 关闭注册，强制邀请码
export UPLOAD_TOOLS_ALLOW_REGISTRATION=false
export UPLOAD_TOOLS_INVITE_CODE="YourSecretInviteCode"

# 自定义数据目录
export UPLOAD_TOOLS_DATA_DIR="/var/lib/upload-tools"

# 限制文件类型
export UPLOAD_TOOLS_ALLOWED_EXTENSIONS="jpg,png,pdf,zip"
```

### 通过配置文件持久化

环境变量注入的修改是**临时性**的（重启即失效）。若希望**持久化**配置，请编辑项目根目录的
`config.json`：

```json
{
  "register": {
    "allow_registration": true,
    "require_invite_code": true,
    "invite_code": "YourSecretInviteCode"
  },
  "upload": {
    "max_file_size": 104857600,
    "allowed_extensions": ["jpg", "png", "pdf", "zip"]
  },
  "system": {
    "max_files_per_user": 1000,
    "session_timeout": 86400
  },
  "storage": {
    "data_dir": "./data",
    "upload_dir": "./data/uploads"
  }
}
```

（`config.json` 默认已在 `.gitignore` 中，建议创建自己的版本并**勿提交到仓库**。）

## 📖 API 文档

所有端点同时注册 **`/xxx` 与 `/api/xxx` 两种前缀**（等价），输入同时兼容
**表单（`application/x-www-form-urlencoded` / `multipart/form-data`）与 JSON**，
鉴权使用 **`Authorization: Bearer <token>`**。

### 认证

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/register` | 注册（需邀请码） |
| POST | `/login` | 登录，返回访问令牌 |
| POST | `/logout` | 登出（使当前令牌失效） |
| GET | `/me` | 获取当前登录用户信息 |
| POST | `/change-password` | 修改当前用户密码（需验证旧密码） |
| POST | `/reset-password` | 重置密码（管理员可重置任意用户，普通用户仅能重置自己的） |

### 文件

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/upload` | 上传文件（`multipart/form-data`，分块流式写入） |
| GET | `/files` | 文件列表（分页，支持按文件名 / 类型搜索与过滤） |
| GET | `/file/{file_id}` | 获取文件详情 |
| GET | `/download/{username}/{file_id}` | 下载指定用户的文件 |
| DELETE | `/file/{file_id}` | 删除文件（仅文件所有者或管理员） |

### 用户管理

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/users` | 获取用户列表（任意已登录用户可见公开字段） |
| GET | `/users/{username}` | 获取用户详情 |
| POST | `/users/create` | 创建新用户（仅管理员） |
| DELETE | `/users/{username}` | 删除用户（仅管理员，不可删除内置 `admin`） |
| POST | `/users/{username}/change-password` | 修改用户密码（本人需验证旧密码，管理员无需） |

### 系统

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/logs` | 查看服务器日志（默认最近 100 行，`?limit=` 调整，需管理员权限） |
| POST | `/admin/reset` | 管理员重置任意用户密码（无需旧密码） |

### 请求示例

```bash
# 登录获取 token
TOKEN=$(curl -s -X POST http://localhost:8000/api/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "your-password"}' \
  | jq -r '.access_token')

# 上传文件
curl -X POST http://localhost:8000/api/upload \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@/path/to/your/file.jpg"

# 列表
curl -X GET http://localhost:8000/api/files \
  -H "Authorization: Bearer $TOKEN"
```

## 🧪 测试

项目包含 **77 个测试**，覆盖Auth / File / User / Admin / Log 等模块。

```bash
# 运行全部测试（提示：需先安装 dev 依赖）
pip install pytest pytest-asyncio httpx

# 按模块
pytest tests/test_auth.py -v
pytest tests/test_files.py -v
pytest tests/test_users.py -v
```

## 🏗️ 项目结构

```
files-updown/
├── run.py                  # 启动入口（创建 app + 运行 uvicorn）
├── config.example.json      # 配置模板
├── requirements.txt         # 依赖清单
├── pyproject.toml           # 构建配置
├── README.md                # 本文件
├── LICENSE                  # 开源协议（Apache 2.0）
├── .gitignore               # Git 忽略规则
│
├── upload_tools/             # 核心包
│   ├── __init__.py
│   ├── app.py                # FastAPI 工厂
│   ├── config.py             # 配置加载
│   ├── schemas.py            # Pydantic 数据模型
│   ├── security.py           # 密码哈希
│   ├── storage.py            # 数据存储
│   ├── deps.py               # 依赖
│   ├── utils.py              # 工具
│   │
│   ├── routers/              # 路由
│   │   ├── __init__.py
│   │   ├── auth.py           # 认证
│   │   ├── files.py          # 文件管理
│   │   ├── users.py          # 用户管理
│   │   ├── logs.py           # 日志查看
│   │   └── pages.py          # 页面路由
│   │
│   └── static/               # 前端静态文件
│       ├── login.html
│       ├── register.html
│       ├── forgot-password.html
│       └── index.html
│
├── tests/                  # 测试
│   ├── conftest.py          # 测试夹具
│   ├── test_auth.py         # 认证测试
│   ├── test_files.py        # 文件管理测试
│   └── test_users.py        # 用户管理测试
│
└── scripts/                # 脚本
    └── start_server.sh       # 启动脚本
```

## 🔒 安全考虑

- **密码哈希**：使用 PBKDF2-HMAC-SHA256（加盐 + 迭代）
- **文件名安全**：服务端对文件名进行净化，移除危险字符，防止路径穿越
- **权限隔离**：普通用户只能访问自己的文件，管理员可全局管理
- **路径限制**：文件路径基于 `data_dir`，防止恶意构造
- **扩展名过滤**：可配置扩展名黑名单，默认全部允许
- **速率限制**：生产环境建议通过 Nginx 或网关实现

## 📦 部署

### 开发环境

```bash
python run.py --reload
```

### 生产环境（ systemd）

```ini
[Unit]
Description=files-updown
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/opt/files-updown
Environment="UPLOAD_TOOLS_DATA_DIR=/var/lib/files-updown"
ExecStart=/opt/files-updown/venv/bin/python run.py
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

### 使用 Nginx 反向代理

```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        client_max_body_size 100M;
    }
}
```

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！

1. Fork 本仓库
2. 新建特性分支（`git checkout -b feat/xxxx`）
3. 提交变更（`git commit -m 'feat: add new feature'`）
4. 推送分支（`git push origin feat/xxxx`）
5. 提交 Pull Request

## 📄 开源协议

本项目基于 **Apache License 2.0** 协议开源，详见 [LICENSE](LICENSE) 文件。

## 🙏 致谢

- [FastAPI](https://fastapi.tiangolo.com/) - 现代化的 Web 框架
- [uvicorn](https://www.uvicorn.org/) - ASGI 服务器
- [Starlette](https://www.starlette.io/) - ASGI 工具集
