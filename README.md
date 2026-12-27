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

## 后端生产发版（阿里云）

目标环境：阿里云 ECS `8.133.255.47`（Ubuntu 22.04），代码与编排在 `/opt/zai-chat`，由
`deploy/docker-compose.production.yml` 拉起 `postgres` + `api`（绑定 `127.0.0.1:8000`）+ `worker`
三个服务；Nginx 站点 `flumenflow.net` 将 `/api/` 反代到 API，公网健康检查地址
`https://flumenflow.net/api/v1/health`。非敏感目标参数的事实源是 `deploy/production.json`。

### 认证

- SSH 使用部署私钥 `C:\Users\User\.ssh\zai_chat_deploy_ed25519` （`production.json` 的
  `ssh.identityFile`），root 密码不写入仓库，仅作应急通道保管在 Windows 凭据管理器
  `zai-chat-prod-ssh`。
- 服务器环境文件 `/opt/zai-chat/deploy/backend.env.production`
  不随代码同步，密钥永不进 Git 与聊天记录。

### 标准发版

```powershell
pnpm deploy:backend
```

等价于 `node scripts/deploy-backend.mjs`，流程：

1. 本地 `tar` 打包 `backend/` + `deploy/`（排除 `.env`、`.venv`、缓存、
   `backend.env.production`、`*.local.yaml` 等敏感/本地产物）；
2. `scp`/`ssh` 管道解包到服务器 `/opt/zai-chat`；
3. 服务器执行 `docker compose build`，随后 `run --rm --build corpus-sync` 按 `corpus-manifest.json`
   校验/增量物化 `zai-chat-corpus` 语料卷（卷内文件全部命中时不读 `OSS_*`
   凭据；仅 manifest 变更需下载时才要求 OSS 配置，见 `deploy/README.md`）；
4. `docker compose up -d` 重建并启动 `api`/`worker`（`api` 启动自动执行 `alembic upgrade heads`）；
5. 轮询公网健康检查，30 次 × 10s 超时判失败，最后清理悬空镜像/停止容器/>24h 构建缓存。

可选参数：`--sync-only` 只同步代码不重建容器；`--skip-health` 跳过健康检查（仅排障用）；
`--skip-corpus-sync` 跳过语料卷同步（仅当卷已按 manifest 校验完整时使用，见 `deploy/README.md`）。

### 数据库迁移

`api` 容器启动命令内置 `alembic upgrade heads`，发版重建时自动执行向前迁移； `worker` 依赖 `api`
healthy 后启动，不重复迁移。迁移只做向前兼容：含破坏性变更（删列/改类型）前必须先备份 Postgres
volume，在服务器上执行：

```bash
cd /opt/zai-chat
docker run --rm -v zai-chat_zai-chat-postgres:/data -v "$PWD:/backup" alpine \
  tar czf "/backup/pg-$(date +%Y%m%d-%H%M).tgz" -C /data .
```

### 环境变量变更

`deploy/backend.env.production.example`
是变量清单模板，但**服务器上的 env 文件不会自动同步**。新增后端配置项时：

1. 先在 example 中登记；
2. 发版后登录服务器手工把新变量追加到 `/opt/zai-chat/deploy/backend.env.production`；
3. `docker compose ... up -d api worker` 重建对应服务使其生效。

密钥类变量走安全通道更新，不经命令行参数或聊天明文：

```powershell
# 微信 AppSecret（交互式隐藏输入，自动重启 api 并做凭据探测）
.\deploy\set-wechat-secret.ps1

# Context7 API key（stdin 传入，服务器端脚本改写 env）
$secret | ssh -i C:\Users\User\.ssh\zai_chat_deploy_ed25519 root@8.133.255.47 `
  "python3 /opt/zai-chat/deploy/update-context7-secret.py /opt/zai-chat/deploy/backend.env.production"
```

其他密钥（`JWT_SECRET`、`MODEL_CREDENTIALS_KEY`、`API_KEY_21ST`、 `PLATFORM_LLM_*`
等）直接编辑服务器 env 文件后重建服务；轮换 `MODEL_CREDENTIALS_KEY` 时用
`MODEL_CREDENTIALS_PREVIOUS_KEYS` 保留旧钥一代。

### 验证与排障

```powershell
curl.exe -fsS https://flumenflow.net/api/v1/health
ssh -i C:\Users\User\.ssh\zai_chat_deploy_ed25519 root@8.133.255.47 `
  "cd /opt/zai-chat && docker compose --env-file deploy/backend.env.production -f deploy/docker-compose.production.yml ps"
ssh -i C:\Users\User\.ssh\zai_chat_deploy_ed25519 root@8.133.255.47 `
  "docker logs --tail 200 zai-chat-api-1"
```

### 回滚

- 代码回滚：本地 `git checkout <上一个稳定 commit>` 后重新执行
  `pnpm deploy:backend`（构建自包含该 commit 的 `backend/` 内容）；
- Nginx 配置变更前必须先备份到 `/root/zai-chat-deploy-backups/`， `nginx -t` 通过后才
  `systemctl reload nginx`；
- 数据库迁移不可回退，回滚代码前确认新迁移对旧代码兼容。

## 文档

- [文档索引](./docs/README.md)
- [产品需求](./docs/product/prd.md)
- [技术架构](./docs/architecture/technical-architecture.md)
- [架构决策](./docs/decisions/)
- [后端说明](./backend/README.md)

## License

[MIT](./LICENSE)
