# AGENTS.md

## 项目定位

- 产品：微信小程序优先的 AI 聊天智能体。
- 技术栈：Taro 4.3.2 + React 18 + TypeScript + Sass + Taroify + Zustand。
- 后端：FastAPI + PostgreSQL，通过 OpenAPI/SSE 契约对接。
- 当前阶段：微信登录、默认会话消息持久化和回读已接入；AI run/SSE 待接入。

## 必须遵守

- 微信小程序是第一目标，H5 只保证可编译。
- 不直接调用模型供应商，不把任何密钥写入 `TARO_APP_*`。
- 普通 JSON API 使用 OpenAPI 生成客户端和 `@/shared/api/openapi-request`。
- SSE 只使用 `@/shared/api/sse`，不得塞入普通 JSON 请求适配器。
- `src/generated/openapi/**` 是生成物，禁止手改。
- 契约事实源：`docs/api/openapi.yaml`、`docs/api/sse-events.md`。
- 状态使用显式状态机，不用多个布尔值表达聊天运行状态。
- Store 只保存可序列化状态与同步 transition，网络与 SSE 副作用进入 feature application 层。
- 状态管理统一使用 Zustand，分两级：
  - 共享/持久状态用 `create()` 模块单例（`features/*/store/`、`shared/ui/*/*.store.ts`）；
  - 页面级与组件级状态用 `createStore()` 实例级 store，hook 内 `useState(() => createXxxStore())`
    初始化，组件卸载即回收，禁止手写 listeners/`useSyncExternalStore`。
- 页面 hook 中的鉴权守卫统一使用 `useRequireAuth()`（`features/auth/public`），Router 跳转拦截由
  `src/app.ts` 注册的鉴权中间件负责，不得在页面重复实现守卫。
- 页面只组合 feature public API、shared UI 和 Taro 路由生命周期。
- 基础组件统一从 `@/shared/ui/shell` 引入，禁止业务模块直接导入 Taro/Taroify UI 包。
- 样式文件统一放 `src/styles/` 并镜像所属模块目录，禁止在业务目录内保留 `.scss`；组件内以
  `@/styles/...` 侧效导入，且必须位于相对导入之前。
- 每个页面目录统一采用 `views/`、`models/`、`hooks/` 三层结构（范式见 `src/pages/login`）：
  - `index.tsx`/`detail.tsx` 只做组合：调用页面 hook 并渲染对应 View，不写 JSX 编排与业务逻辑；
  - `hooks/` 承载全部页面状态、副作用（`useState`/`useEffect`/`useDidShow`、Taro
    API、Controller 调用）与 actions；
  - `models/` 只放类型、纯函数与文案常量，不依赖 React、Taro 或传输层；
  - `views/` 是纯渲染层，只消费 `model`/`actions` props，不得使用 React hooks、Taro
    API 或 Controller；
  - 每个 View 配套同名 `*-view.model.ts` 定义 props 契约，引用 `models/` 中的 Controller 类型。
- 交互型 View 必须采用 `View + use同名Hook + Model` 三层结构。
- View 只做 JSX 编排，不得持有 `useState`、`useEffect`、Taro API 或 Controller 调用。
- 组件 Props、局部状态、动作、常量和纯函数统一放入同名 `*.model.ts`。
- `model` 表示类型与纯逻辑层；`Modal` 只表示弹窗组件，不作为通用目录名。
- 不新增自定义样式、视觉常量或手写图标；优先编排 Taroify/Taro 组件能力。
- 本轮样式文件版本冻结，仅允许逻辑与组件编排改造。
- ESLint 使用 TypeScript ESLint `strict-type-checked` 与
  `stylistic-type-checked`，所有 warning 均按失败处理。
- 禁止内联 `eslint-disable`；lint 命令统一启用 `--no-inline-config`。
- 源码禁止 `console.*`、`any`、不安全调用、隐式返回边界类型和嵌套三元表达式。
- Prettier 使用严格统一配置；提交前必须通过 `pnpm format:check`。
- 命名规则必须通过 `@typescript-eslint/naming-convention`，不得用注释绕过。
- React 组件函数使用 PascalCase，自定义 Hook 使用 `use` + 大写字母开头。
- 普通函数、参数和变量使用 strictCamelCase；布尔变量必须以 `is/has/can/should/did/will` 开头。
- 类型、接口、枚举和泛型参数使用 StrictPascalCase，接口禁止 `I` 前缀。
- 交互组件使用 `PascalCase.tsx`、`usePascalCase.ts`、`PascalCase.model.ts`。
- 普通模块使用 kebab-case；Taro 路由 `index.tsx`、`detail.tsx` 是框架例外。
- 文件名和目录名必须通过 `pnpm lint:names`，不得引入第二套文件命名插件。
- Hook 文件位置由 `eslint-plugin-check-file` 静态强制：`hooks/` 目录只允许 `use*` 文件，`use*`
  文件必须位于 `hooks/` 或 feature `ui/` 组件目录内。
- Model 不得依赖 React、Taro、Zustand、OpenAPI DTO 或传输层。
- 不得跨 feature 导入内部文件；跨功能组合放在 `src/pages`。
- 新组件优先使用 Taro 组件和 Taroify 按需组件。
- 不新增第二套状态库、样式框架或跨端框架。
- `taro-hooks` v2 必须配合 `@taro-hooks/plugin-react`（已在 `config/index.ts`
  plugins 注册），它通过 vite alias 提供 `@taro-hooks/core`；缺插件时构建报
  `Rollup failed to resolve import "@taro-hooks/core"`。

## 目录

```text
src/pages/                  Taro 路由页面，统一 views/models/hooks 三层，
                           页面级实例 store 放各页 store/ 目录（*.store.ts）
src/features/chat/          聊天 API、模型、Controller、Store 和 UI
src/features/auth/          认证模型、Store 和持久化适配
src/features/model-config/  BYOK 模型配置 API、Controller 和类型
src/shared/api/             普通请求与通用 SSE 传输
src/shared/ui/              无业务含义的共享 UI
src/shared/ui/shell.ts      外部基础组件唯一导出口
src/shared/lib/             错误、ID 等通用能力
src/generated/openapi/      OpenAPI 生成代码
src/custom-tab-bar/         Taro 强制约定入口（custom-tab-bar/index 薄 shim）
src/shared/ui/custom-tab-bar/  自定义 tabbar 组件、hook、model、Zustand store
src/styles/                 全部样式文件，镜像 src 目录结构
                           （src/pages/chat/index.scss → src/styles/pages/chat/index.scss）
docs/api/                   API/SSE 契约
```

## 命令

```bash
pnpm install
pnpm typecheck
pnpm lint
pnpm test:run
pnpm contract:check
pnpm build:weapp
pnpm check:release-env
pnpm release:preflight
pnpm build:weapp:release
pnpm release:preview
pnpm release:upload
pnpm sop:doctor
pnpm sop:preview
pnpm sop:upload
pnpm sop:status
pnpm build:h5
pnpm deploy:backend          # 同步 backend/+deploy/ 到阿里云并 docker compose 重建（--sync-only 仅同步）

cd backend
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check app tests alembic tools
.\.venv\Scripts\pyright.exe --pythonpath .\.venv\Scripts\python.exe
```

Windows 使用 `pnpm.cmd`。

## 本地调试（绕过真实微信登录）

小程序默认构建指向生产域名；本地联调走「mock 微信上游 + 本地后端」：

1. `backend/.env` 配置
   `WX_APP_SECRET=local-e2e-secret`、`WX_API_BASE_URL=http://127.0.0.1:8010`（已 gitignore，不提交）。
2. `.env.development.local`（已 gitignore）写 `TARO_APP_API_BASE_URL=http://127.0.0.1:8000`，覆盖
   `.env.development` 的生产域名。
3. 三个进程：`backend/.venv/Scripts/python.exe -m uvicorn tools.mock_wechat_server:app --port 8010`、`uvicorn app.main:app --port 8000`、`pnpm exec taro build --type weapp --watch`（必须带
   `--watch` 才会加载 development 环境变量；`pnpm build:weapp` 是 production 模式会打生产域名）。
4. 微信开发者工具需勾选「不校验合法域名」才能请求 `http://127.0.0.1:8000`。
5. mock 接受任意 `wx.login` code，登录链路与生产一致（users upsert → JWT）。

## 微信开发者工具 CLI（wechatide）

发版自动化入口。官方用法：`wechatide -c <clientName> <toolName> [flags]`，本项目 clientName 固定为
`devin`（首次使用触发开发者工具内授权）。

- 状态门禁（每会话首次必跑）： `wechatide -c devin check_wechatide_status --skill-version 0.4.2`
  须确认 `versionRelation: equal` 且 `loginExpired: false`；返回 `pending + taskId`
  的 auth/login 任务需在开发者工具内完成授权后用 `polling_task_result` 轮询。
- Git Bash 中 `wechatide` 不在 PATH，用 `cmd //c "wechatide ..."` 或绝对路径
  `"C:\Program Files (x86)\Tencent\微信web开发者工具\wechatide.cmd" ...` 调用。
- 业务 scene 文档真源在 skillPath：
  `C:\Program Files (x86)\Tencent\微信web开发者工具\resources\app.asar.unpacked\wechatide-skill\`
- 常用工具：`login`（扫码）、`open_project_window` / `close_project_window`、 `project_list` /
  `project_import`、`build_npm`、`auto_preview`（真机预览）、
  `create_preview_qrcode`、`upload`（体验版）、`get_simulator_console` / `get_simulator_network` /
  `simulator_screenshot`（取证）、`simulator_set_device` / `simulator_set_darkmode`、`compile_wxml`
  / `compile_wxss`（只读诊断）。
- 与本仓库 SOP 脚本配合：先 `pnpm sop:doctor`/`sop:stage` 完成构建与产物校验，再用 `wechatide`
  打开项目窗口、编译预览或上传；`sop:preview`/`sop:upload`
  内部已封装对应 CLI 调用，优先走 SOP 而非手写 wechatide 命令。
- 详细场景路由见 `.agents/skills/wechatide-skill/SKILL.md`。

## 发版 SOP（小程序）

### 凭据存放规则（强制）

| 资料                                 | 存放位置                                                                                                                                       | 禁止                         |
| ------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------- |
| 代码上传私钥                         | `C:\Users\User\.wechat-ci\zai-chat\private.wx0b7d4bcc943343c6.key`（仓库外），`.env.release.local` 只存 `WECHAT_CI_PRIVATE_KEY_PATH`           | 写入仓库、`TARO_APP_*`、日志 |
| AppID / API 域名 / robot             | `.env.release.local`（已 gitignore）                                                                                                           | 提交到 Git                   |
| 提审资料（类目/版本说明/测试账号等） | `.env.release.local` 的 `RELEASE_REVIEW_*` 变量                                                                                                | —                            |
| 微信 AppSecret                       | 服务器 `/opt/zai-chat/deploy/backend.env.production`，用 `deploy/set-wechat-secret.ps1` 写入                                                   | 聊天明文、仓库               |
| 公众平台账号密码                     | 仅人工登录公众平台时使用，存密码管理器                                                                                                         | 写入任何 env/仓库文件        |
| SSH 部署                             | `~/.ssh/zai_chat_deploy_ed25519` + 凭据管理器 `zai-chat-prod-ssh`；服务器 `/opt/zai-chat`（阿里云 8.133.255.47，Ubuntu 22.04，docker compose） | —                            |

### 后端部署（阿里云）

```bash
pnpm deploy:backend          # tar 同步 backend/+deploy/（排除 .env/.venv/密钥）→ 服务器 docker compose up -d --build → 健康检查
pnpm deploy:backend -- --sync-only   # 只同步代码不重建
```

服务器非 Git 仓库，部署一律走该脚本；`backend.env.production`
只存在于服务器，同步时被排除不会被覆盖。容器启动自动执行 `alembic upgrade heads`。Nginx 变更仍按
`deploy/README.md` 手动执行并先备份到 `/root/zai-chat-deploy-backups/`。

### 一键发版

```bash
pnpm release:all        # = 质量门禁(format/contract/typecheck/lint/test) → sop:doctor → 构建 → 上传开发版 → 生成提审材料
pnpm release:all -- --dry-run   # 本地演练，不联网上传
```

正式上传要求 Git 工作区干净；`--allow-dirty` 仅限本地预览诊断。

### 分步命令

```bash
pnpm sop:doctor         # 环境体检（私钥/GitHub Env/后端健康/产物）
pnpm sop:preview        # 生成预览二维码（.release/weapp/preview.png）
pnpm sop:upload         # 上传开发版（体验版）
pnpm sop:status         # 查看状态机与下一步
pnpm sop:stage -- experience-verified --note "..."   # 人工节点打卡
pnpm sop:packet         # 重新生成 .release/weapp/review-packet.md
pnpm build:weapp:release / pnpm release:verify       # 仅构建/校验
```

### 人工节点（不可自动化，miniprogram-ci 不支持提审）

1. `sop:upload` 后在公众平台「版本管理」把对应开发版设为体验版
2. 体验成员扫码验收（登录/消息/SSE/tabbar/安全区），通过后 `sop:stage -- experience-verified`
3. 按 `review-packet.md` 填写类目/隐私/UGC 声明，提交审核，`sop:stage -- submitted`
4. 审核通过 `approved` → 公众平台全量/分阶段发布 → `sop:stage -- released`
5. 驳回 `rejected` → 修复后重新走 `release:all`（勿重复传同一错误版本）

状态机：`prepared → built → preview-generated → uploaded → experience-verified → submitted → approved|rejected → released|rolled-back`，详见
`docs/release/wechat-release.md`。

## 交付门禁

1. `pnpm contract:check`
2. `pnpm typecheck`
3. `pnpm lint`
4. `pnpm test:run`
5. `pnpm build:weapp`
6. `pnpm format:check`
7. 微信开发者工具 Console 无新增错误
8. 自定义 tabbar、Taroify、聊天输入区和安全区可见
