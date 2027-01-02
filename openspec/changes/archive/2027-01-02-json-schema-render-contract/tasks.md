# Tasks

## 1. 后端：渲染信封 schema 事实源与导出

- [x] 1.1 在 `backend/scripts/export_render_schema.py` 增加 `MessageContent` JSON
      Schema 导出入口，生成 `docs/api/render-envelope.schema.json` 并提交；验证命令
      `cd backend; .venv\Scripts\python.exe scripts/export_render_schema.py` 生成的文件非空且含
      `markdown`/`table`/`form`/`blocks` 分支
- [x] 1.2 新增 `backend/tests/contract/test_render_envelope_schema.py`：断言 Pydantic
      `MessageContent` 导出 schema 与提交文件一致，且 `openapi.yaml` 的 `MessageContent`
      组件允许类型与分支必填字段与提交文件一致；验证
      `cd backend; .venv\Scripts\python.exe -m pytest tests/contract/test_render_envelope_schema.py -q`
- [x] 1.3 更新 `docs/api/README.md` 说明 `render-envelope.schema.json`
      的事实源与再生成方式；验证文档命令与脚本路径一致

## 2. 后端：`params_schema` 改用 `jsonschema`

- [x] 2.1 在 `backend/pyproject.toml` 增加 `jsonschema` 运行时依赖并同步 `requirements.lock`；验证
      `cd backend; .venv\Scripts\python.exe -c "import jsonschema"` 成功
- [x] 2.2 重写 `backend/app/capabilities/prompts/params.py` 的 `validate_skill_params` 使用
      `jsonschema` 校验，删除手写 `_validate_value`/`_matches_json_type`，保留
      `MAX_PARAM_STRING_LENGTH`/`MAX_PARAMS_COUNT` 外层护栏；验证现有
      `backend/tests/unit/**/params*` 与契约测试通过
- [x] 2.3 新增 `backend/tests/unit/capabilities/test_params.py`（沿用 `capabilities/`
      平铺测试布局，而非新建 `prompts/` 子目录）：覆盖
      `pattern`、`format`、`required`、嵌套对象、数组 `items`、未知字段与非法枚举被拒；验证
      `cd backend; .venv\Scripts\python.exe -m pytest tests/unit/capabilities/test_params.py -q`
- [x] 2.4 后端质量门禁：`cd backend; .venv\Scripts\python.exe -m ruff check app tests alembic` 与
      `pyright --pythonpath .venv\Scripts\python.exe` 通过

## 3. 前端：回读消息内容运行时校验

- [x] 3.1 在根 `package.json` 增加 `@cfworker/json-schema` 依赖；验证 `pnpm install`
      成功且无 lock 冲突
- [x] 3.2 新增 `src/pages/chat/models/chat-render-validator.ts`：加载镜像到
      `src/pages/chat/models/render-envelope.schema.json` 的 schema 并暴露
      `validateMessageContent`，非法内容返回安全降级 content；在 `chat-view-model.ts`
      的渲染映射前接入校验；验证 `pnpm test:run` 相关用例通过
- [x] 3.3 新增 `tests/unit/pages/chat/chat-render-validator.test.ts`：合法
      `markdown`/`table`/`form`/`blocks` 通过，缺字段/未知 `type` 降级为纯文本；验证
      `pnpm --dir tests test:run -- chat-render-validator` 通过
- [x] 3.4 前端质量门禁：`pnpm typecheck`、`pnpm lint` 通过

## 4. 前端：valibot SSE schema 收紧与 parity

- [x] 4.1 `src/pages/chat/services/chat-stream.service.ts` 的 `chatRunEventSchema`
      各事件对象改为严格对象，对齐 `additionalProperties: false`，并把 `sequence` 下界与 `usage`
      字段收紧为整数非负；验证 `pnpm test:run` SSE 用例通过
- [x] 4.2 新增 `tests/contract/sse-schema-parity.test.ts`，并同步 `docs/api/sse-event.schema.json`
      的 `done.suggestions`：断言 valibot schema 的事件类型枚举、必填字段与未知字段拒绝和 JSON
      Schema 对齐；验证 `pnpm test:contract` 通过

## 5. 集成门禁

- [x] 5.1 后端契约与单测全量：`cd backend; .venv\Scripts\python.exe -m pytest tests/unit tests/contract -q`
      通过（330 passed）
- [x] 5.2 前端契约与全量：`pnpm contract:check`、`pnpm typecheck`、`pnpm lint`、`pnpm test:run`
      通过（295 passed）
- [x] 5.3 构建与格式：`pnpm build:weapp`、`pnpm build:h5` 通过；`format:check`
      对本次全部改动文件通过，全量命令仅被会话期间并行新增的未跟踪文件
      `docs/architecture/chat-interaction-design.md` 阻断（未改动该文件）
- [x] 5.4 微信开发者工具模拟器抽查：devtools 登录有效、项目可打开，Console 仅存在既有 `scope.record`
      警告、无新增错误；`render-chain-contract.test.ts`
      已证明合法 markdown 长文渲染链路无损耗，非法信封降级由 `chat-render-validator.test.ts`
      覆盖（模拟器截图因 automator 就绪超时未取得，改用 Console 取证）

## Workflow follow-up

- 交付门禁与适用的微信模拟器证据通过后，再归档本 change 并将 `chat/render-contract` 合并进现行规格。
