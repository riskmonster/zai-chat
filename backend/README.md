# FastAPI Backend

## 能力

- 微信 `code` 登录与 `users` upsert；
- Access JWT、refresh token 轮换和退出登录撤销；
- 当前用户默认会话的单条消息幂等写入；
- 当前用户消息游标分页读取；
- 用户消息、助手占位消息和异步 Context7 generation run；
- run 查询、SSE 回放、取消和重试；
- PostgreSQL 表结构由 Alembic 管理。

Context7 通过官方 MCP 主机的 `resolve-library-id → query-docs` 工具链检索，并使用后端进程级
共享 HTTP 客户端与连接池；模型供应商密钥只存在于后端环境变量。

## 环境

复制 `.env.example` 为 `.env`，至少配置：

```text
DATABASE_URL
WX_APP_ID
WX_APP_SECRET
WX_API_BASE_URL
CONTEXT7_API_KEY
JWT_SECRET
```

`WX_APP_SECRET` 只能存在于后端环境。未配置时登录接口返回
`503 WECHAT_NOT_CONFIGURED`，不会尝试伪造登录。

Context7 连接池、并发、超时、重试和缓存参数见 `.env.example`。发布前置检查会调用
`/api/v1/health/context7`，上游不可用或密钥未配置时阻止发布。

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
-> POST /conversations/{userId}/messages
-> queued run + messages 落库
-> GET /runs/{runId}/events
-> Context7 + SSE done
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
token 轮换、run/SSE 回放、取消、重试，以及 Context7 并发、重试、单飞、缓存和日志脱敏。
