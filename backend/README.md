# FastAPI Backend

## 能力

- 微信 `code` 登录与 `users` upsert；
- Access JWT、refresh token 轮换和退出登录撤销；
- 当前用户默认会话的单条消息幂等写入；
- 当前用户消息游标分页读取；
- 用户消息、助手占位消息和异步 Context7 generation run；
- run 查询、SSE 回放、取消和重试；
- PostgreSQL 表结构由 Alembic 管理。

外部工具通过 `app/capabilities/tools/` 子域接入：Context7 使用官方 MCP 主机的
`resolve-library-id → query-docs` 工具链，设计参考工具调用远端只读 MCP `find` 接口；
`web.search` 是默认联网搜索能力，由 provider 链驱动（Tavily keyed 优先、ddgs 免密
兜底），路由规则只感知 `web.search` 不感知具体提供方；
所有下游客户端由进程级 `ToolHost` 统一装配与复用，模型供应商密钥只存在于后端环境变量。

## 技能提示词

- `config/prompts/rules/global.md` 为每次 LLM 调用前注入的固定全局规则；
  每个技能是 `config/prompts/skills/<skill_id>/` 目录，提示词与属性配置分离：
  `main.md` 为一级提示词正文、`subs/<sub_skill_id>.md` 为二级分类提示词片段
  （均为纯 markdown，不允许 front-matter，正文使用 `{{var}}` 占位符）；
  `skill.yaml` 为编排 AST——技能身份/UI/`params_schema` 之外，`prompts:` 节将
  `main` 与每个 `subs` 节点映射到各自可调用的 `tools` 白名单（tools 为节点间并集，
  sub 可省略声明以参照 main），loader 强制 `subs/*.md` 与 `prompts.subs`
  双向一一对应；不允许在 `skills/` 下平铺文件。
- 节点级 `sop:` 声明确定性标准作业流程：`collect` 步骤携带 `when` 条件
  （与 `rules.yaml` 同一套条件 AST 操作符，作用域为 question+合并后 params）
  与 `form` 表单（复用 `FormResult` 契约，field.key 必须 ∈ `params_schema.properties`）；
  run 执行时在 credential 检查前按序求值，首个命中的 collect 步骤直接落库 form
  信封并完成 run（不调 LLM），参数到位后进入 answer 阶段。sub 节点的 `sop`
  为参属扩展：声明的步骤插入到 `main` 首个 `answer` 步之前，与 main 步骤合并
  为一条有序流程（省略/`[]` 即纯继承），实现「领域通用收集 → 子域收敛」的
  多级表单编排。
- `app/capabilities/prompts/` 按文件 mtime 热加载（修改即生效，坏文件保留上一份），
  `manifest_digest` 由全部提示词内容计算并落库到 `generation_runs`，保证 retry 可复现。
- `GET /api/v1/skills` 下发技能目录；`POST /conversations/{id}/messages` 支持
  `skillId`/`subSkillId`/`params`，params 按 `skill.yaml` 的 `params_schema` 校验。
- 结构化输出为全量契约：每次 run 都以 `response_format={"type":"json_object"}`
  调用模型并注入信封指令（`services/llm/structured.py`），模型须返回
  `{"type":"markdown|table|form","result":{...}}`；流结束后经 pydantic
  `TypeAdapter` 校验，失败降级为 `markdown` 信封。所有 assistant 消息
  （含 cancelled/failed）统一以信封形态落库，run 不发送 SSE `delta`，
  客户端在 `done` 后拉取消息按 `content.type` 渲染。

## 工具路由（自定义接口调用）

- `config/tools/rules.yaml` 是声明式路由规则：`when` 条件 AST
  （`all`/`any`/`not`/`skill_in`/`sub_skill_is`/`param_exists`/`param_eq`/`keyword_any`）
  命中后按序执行 `then` 中的 `invoke` 动作；`{{question}}`、`{{params.<key>}}` 等
  占位符在执行时解析，`note_template` 支持 `{{result}}` 包裹工具产出，
  `error_note` 为失败降级文案。文件按 mtime 热加载，坏文件保留上一份。
- `app/capabilities/tools/` 为工具层：`base.py` 定义 `Tool` 协议
  （`tool_id`/`version`/`timeout_seconds`/`invoke`/`probe`），`runtime.py` 负责规则编译、
  `allowed_tools` 白名单校验（按 run 实际命中的提示词节点取交集）、超时、`tool_invocations` 落库、SSE `tool` 事件与降级；
  每个自定义接口是独立子域目录（`tools/<name>/{client,tool,types}.py`），
  `host.py` 的 `ToolHost` 按 `config/tools/*.yaml` 声明懒加载客户端并在进程生命周期内复用。
- `config/tools/<name>.yaml` 声明工具端点/开关，支持 `${ENV_VAR}` 与 `${ENV_VAR:-default}`
  插值；同名 `<name>.local.yaml`（已 gitignore）做明文密钥覆盖，非 local 文件禁止写
  字面量 `api_key`/`secret`/`token` 字段。配置按 mtime 热加载，坏文件保留上一份。
- 新增接口三步：实现 `tools/<name>/` 子域与 factory → `config/tools/<name>.yaml`
  声明 → `rules.yaml` 加规则 → 需要限定技能范围时在对应 `skills/<id>/skill.yaml`
  的 `prompts.*.tools` 声明 `tool_id`（main 与各 sub 节点分别声明）。

## 平台托管模型

- 配置 `PLATFORM_LLM_API_KEY`（可选 `PLATFORM_LLM_BASE_URL`/`PLATFORM_LLM_MODEL` 覆盖、
  `PLATFORM_LLM_ENABLED` 总开关、`PLATFORM_LLM_DAILY_MESSAGE_LIMIT` 每用户每日上限）后，
  `llm_providers.yaml` 中标记 `managed_key: true` 的供应商在 `GET /llm/providers` 返回
  `managedKeyAvailable=true`，前端可走 `useManagedKey` 免 BYOK 完整链路。
- `user_model_configs.key_source` 区分 `user`/`platform`；platform 行不存用户密钥，
  凭据仅在内存中来自服务端环境变量。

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

Context7 连接池、并发、超时、重试和缓存参数见 `.env.example`（作为 `config/tools/context7.yaml`
中 `${...}` 插值的兜底来源）；设计参考工具的 endpoint/key 在 `config/tools/design.yaml`
及其 `design.local.yaml` 覆盖中配置。发布前置检查会调用 `/api/v1/health/tools`，
任一已启用工具不可用或密钥未配置时阻止发布。

## 初始化

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\alembic.exe upgrade head
```

`requirements.lock` 由 `pyproject.toml` 通过 uv 生成（含 dev extras，universal
多平台 marker），更新依赖后重新生成：

```powershell
.\.venv\Scripts\python.exe -m pip install uv
.\.venv\Scripts\uv.exe pip compile pyproject.toml --extra dev --universal -c requirements.lock -o requirements.lock --python-version 3.12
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
.\.venv\Scripts\python.exe -m uvicorn tests.mocks.mock_wechat_server:app --host 127.0.0.1 --port 8010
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
.\.venv\Scripts\python.exe -m ruff check app tests alembic
.\.venv\Scripts\python.exe -m ruff format --check app tests alembic tools
.\.venv\Scripts\pyright.exe --pythonpath .\.venv\Scripts\python.exe
.\.venv\Scripts\python.exe -m pytest -q
```

测试使用真实 PostgreSQL 连接和可替换的微信客户端，覆盖登录、JWT、消息幂等、用户隔离、refresh
token 轮换、run/SSE 回放、取消、重试，以及 Context7 并发、重试、单飞、缓存和日志脱敏。
