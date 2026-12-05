# Zai Chat MP

微信小程序优先的 AI 聊天智能体前端。

当前技术基线：

- Taro 4.3.2
- React 18.3.1
- TypeScript 5.9.3
- Sass 1.108.1
- Taroify
- Zustand
- 构建 Vite 4.5.14
- Vitest 5.1.0 + 测试 Vite 8.3.6
- FastAPI + SQLAlchemy 2 Async + asyncpg + PostgreSQL
- OpenAPI 3.1 + SSE

## 开始

```bash
pnpm install
pnpm dev:weapp
```

DevTools 可运行构建：

```bash
pnpm build:weapp
pnpm build:h5
```

正式发布构建必须提供真实 HTTPS API origin：

```powershell
Copy-Item .env.release.example .env.release.local
pnpm release:preflight
pnpm build:weapp:release
```

`.env.release.local` 已被 Git 忽略；缺少地址、使用 HTTP 或占位域名时， `build:weapp:release`
会直接失败，避免再次生成“可上传但请求不可达”的包。

预览和上传开发版：

```powershell
$env:WECHAT_CI_PRIVATE_KEY_PATH = 'C:\secure\private.YOUR_APPID.key'
pnpm release:preview
pnpm release:upload
```

当前单主体小程序的体验版设置、提交审核和正式发布仍需在微信公众平台完成。完整账号准备、CI 环境、状态机、回退步骤和错误处理见
[微信小程序发布闭环](./docs/release/wechat-release.md)。

开发模式的自动 SOP、官方 API 矩阵和人工资料清单见
[开发模式全流程 SOP](./docs/release/wechat-development-mode-sop.md)。

将微信开发者工具项目目录指向本仓库，`project.config.json` 中的 `miniprogramRoot` 为
`./dist/weapp`。微信产物为 `dist/weapp`，H5 产物为 `dist/h5`，两者互不覆盖。

## 接口契约

- [OpenAPI](./docs/api/openapi.yaml)
- [SSE 事件](./docs/api/sse-events.md)

重新生成普通 JSON API 客户端：

```bash
pnpm contract:check
```

## 验证

```bash
pnpm contract:check
pnpm format:check
pnpm typecheck
pnpm test:typecheck
pnpm lint
pnpm lint:styles
pnpm test:run
pnpm toolchain:check
pnpm build:weapp
pnpm build:h5
```

小程序构建和测试使用两条隔离的 Vite 通道，详见
[ADR-0004](./docs/decisions/0004-toolchain-lanes.md)。

静态检查覆盖 TypeScript 严格模式、类型感知 ESLint、架构边界、Vitest/Testing
Library、SCSS、Prettier、Knip 和 Git hooks，详见
[ADR-0005](./docs/decisions/0005-static-analysis.md)。

## 当前范围

- 已实现会话列表、聊天输入骨架、我的页面和自定义 tabbar。
- 已接入 Taroify 按需样式。
- 已生成 OpenAPI 客户端。
- 已实现微信 chunked SSE 传输、SSE parser 和增量 UTF-8 解码。
- 已实现微信 code 登录、JWT 会话、默认会话单条消息幂等写入和游标回读。
- PostgreSQL 数据库 `zai-wp-chat` 及其 `users`、`messages` 表已由 Alembic 创建。
- 完整会话、run、SSE 和真实模型回复仍保留给后续阶段。
- 真实微信登录运行前需在后端 `.env` 配置 `WX_APP_SECRET`。
- 本地没有真实微信密钥时，可通过 `backend/tools/mock_wechat_server.py`
  跑通完整登录、发消息、落库和回读流程。

后端启动、数据库迁移和测试命令见 [backend/README.md](./backend/README.md)。
