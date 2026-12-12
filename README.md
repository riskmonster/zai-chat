# 小翟 AI

微信小程序优先的 AI 聊天智能体。仓库名
`zai-chat`，产品品牌为“小翟 AI”；H5 只保证可编译，不作为首要目标。

## 当前能力

- 微信 `code` 登录、JWT access/refresh 会话、退出撤销与用户隔离。
- 会话、消息、generation run 的持久化、游标分页、幂等提交、取消和重试。
- 微信端 chunked SSE、run 快照对账和消息回读；普通 JSON API 走 OpenAPI 生成客户端。
- 用户自带模型密钥（BYOK）：模型配置接口 +
  LiteLLM 流式调用，内置 DeepSeek、通义千问、OpenAI、智谱 GLM、Kimi、FastGPT 与自定义 OpenAI-compatible 服务。
- Context7 文档检索 skill：后端通过 Context7 MCP 检索文档，作为 run 上下文。
- 小程序页面：登录、会话列表、聊天详情、技能入口、我的、模型设置与自定义 tabbar。

聊天主链路当前以默认会话持久化为准；通用会话读写、重命名和删除 API 已在契约与前端状态层可用。

## 技术栈

- 前端：Taro 4.3.2、React 18.3.1、TypeScript 5.9.3、Sass 1.108.1、Taroify 1.0.6、Zustand 5.1.0、Vite
  4.5.14。
- 测试：Vitest 5.1.0，测试侧 Vite 8.3.6。
- 后端：FastAPI、SQLAlchemy 2 Async、asyncpg、Alembic、Procrastinate、LiteLLM、Context7 MCP，Python
  `>=3.12`。
- 数据库：PostgreSQL，库名 `zai-wp-chat`。
- 契约：OpenAPI 3.1 + SSE，事实源在 `docs/api/`。

## 目录

```text
src/pages/                  Taro 路由与页面组合
src/features/               auth、chat、model-config 等业务模块
src/shared/                 API、SSE、UI shell、通用库
src/generated/openapi/      OpenAPI 生成物，禁止手改
backend/app/                FastAPI 后端
backend/alembic/            数据库迁移
docs/api/                   OpenAPI 与 SSE 契约
docs/release/               微信发布与 SOP
```

## 快速开始

环境要求：Node.js `>=22.12 <25`，pnpm `>=10.34.9 <11`。

```bash
pnpm install
```

启动后端：

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

`backend/.env` 至少配置：

```text
DATABASE_URL
WX_APP_ID
WX_APP_SECRET
WX_API_BASE_URL
CONTEXT7_API_KEY
JWT_SECRET
MODEL_CREDENTIALS_KEY
```

启动小程序构建：

```bash
pnpm dev:weapp    # watch 构建到 dist/weapp
pnpm build:weapp  # 微信产物
pnpm build:h5     # H5 产物，仅保证可编译
```

微信开发者工具导入本仓库，`project.config.json` 的 `miniprogramRoot` 为 `./dist/weapp`。

## API 契约

- [OpenAPI](./docs/api/openapi.yaml)
- [SSE 事件](./docs/api/sse-events.md)
- [API 约定](./docs/api/README.md)

重新生成并校验普通 JSON 客户端：

```bash
pnpm contract:check
```

SSE 不进入普通 JSON 请求适配器，由 `src/shared/api/sse/` 与 `src/features/chat/api/chat-stream.ts`
承载。

## 验证

```bash
pnpm check
```

等价于格式、契约、类型、Lint、测试、工具链和双端构建。后端单独验证：

```powershell
cd backend
.\.venv\Scripts\python.exe -m ruff check app tests alembic tools
.\.venv\Scripts\python.exe -m ruff format --check app tests alembic tools
.\.venv\Scripts\pyright.exe --pythonpath .\.venv\Scripts\python.exe
.\.venv\Scripts\python.exe -m pytest -q
```

## 发布

复制 `.env.release.example` 为 `.env.release.local`，填写
`TARO_APP_ID`、`TARO_APP_API_BASE_URL`、提审材料字段和
`WECHAT_CI_PRIVATE_KEY_PATH`。私钥文件必须放在仓库外。

```powershell
pnpm release:all              # 质量门禁 → doctor → 构建 → 上传开发版 → 生成提审材料
pnpm release:all -- --dry-run # 本地演练，不联网上传
```

体验版设置、提交审核和正式发布仍在微信公众平台人工完成。完整流程见
[微信小程序发布闭环](./docs/release/wechat-release.md) 与
[开发模式全流程 SOP](./docs/release/wechat-development-mode-sop.md)。

## 文档

- [文档索引](./docs/README.md)
- [产品需求](./docs/product/prd.md)
- [技术架构](./docs/architecture/technical-architecture.md)
- [架构决策](./docs/decisions/)
- [后端说明](./backend/README.md)

## License

[MIT](./LICENSE)
