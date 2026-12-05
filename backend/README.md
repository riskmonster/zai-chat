# FastAPI Backend

## 能力

- 微信 `code` 登录与 `users` upsert；
- Access JWT、refresh token 轮换和退出登录撤销；
- 当前用户默认会话的单条消息幂等写入；
- 当前用户消息游标分页读取；
- PostgreSQL 表结构由 Alembic 管理。

阶段一不调用 AI 模型，不创建 run，也不实现 SSE。完整会话和流式能力继续使用根目录 OpenAPI 中保留的后续契约。

## 环境

复制 `.env.example` 为 `.env`，至少配置：

```text
DATABASE_URL
WX_APP_ID
WX_APP_SECRET
WX_API_BASE_URL
JWT_SECRET
```

`WX_APP_SECRET` 只能存在于后端环境。未配置时登录接口返回
`503 WECHAT_NOT_CONFIGURED`，不会尝试伪造登录。

## 初始化

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\alembic.exe upgrade head
```

## 启动

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

OpenAPI 文档：`http://127.0.0.1:8000/docs`

## 本地完整流程

没有真实微信 AppSecret 时，可启动本地微信上游模拟器：

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn tools.mock_wechat_server:app --host 127.0.0.1 --port 8010
```

后端环境配置为：

```text
WX_APP_SECRET=local-e2e-secret
WX_API_BASE_URL=http://127.0.0.1:8010
```

微信开发者工具将 `wx.login` 返回固定 code 后，可验证：

```text
小程序 wx.login
-> FastAPI /auth/wx-login
-> 本地 jscode2session mock
-> users upsert
-> JWT
-> POST /messages
-> messages 落库
-> GET /messages 回读
```

## 验证

```powershell
cd backend
.\.venv\Scripts\python.exe -m ruff check app tests alembic tools
.\.venv\Scripts\python.exe -m ruff format --check app tests alembic tools
.\.venv\Scripts\pyright.exe --pythonpath .\.venv\Scripts\python.exe
.\.venv\Scripts\python.exe -m pytest -q
```

测试使用真实 PostgreSQL 连接和可替换的微信客户端，覆盖登录、JWT、消息幂等、用户隔离、refresh
token 轮换及退出撤销。
