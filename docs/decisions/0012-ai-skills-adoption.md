# ADR-0012：AI Skills 采用与触发边界

状态：已配置（OpenSpec 项目级启用；Superpowers 选择性启用；Ponytail 显式试验）日期：2027-01-02

## 背景

`web-chat-app-dev` 已有严格的
`AGENTS.md`、OpenAPI/SSE 契约、单元与契约测试、微信模拟器验收和发版 SOP。引入外部 skills 的目的，是补足变更级规格、系统调试、完成前验证和精简实现，而不是增加第二套工程规范。

调研时工作区已有 27 个修改文件和 2 个未跟踪目录，因此本次只新增或配置 skill 相关文件，不改应用代码，不自动创建 worktree，也不把全量方法论注入日常会话。

## 决策

### 1. OpenSpec：默认启用

- 全局 CLI：`@fission-ai/openspec@2.5.0`，匿名遥测已关闭。
- 项目配置：`openspec/config.yaml`，`skillsScope: project`，语言 zh-CN，使用轻量 `core` profile。
- Codex skills 位于 `.agents/skills/openspec-*`（该目录被本仓库既有 `.gitignore`
  忽略，仅在本机工作区生效）；变更与现行规格写入受 Git 管理的 `openspec/`。
- 用于中大型、跨层、行为可验收的变更；不用于琐碎修复或纯样式微调。
- OpenSpec 只管理行为增量、验收场景、设计取舍和任务归档。`AGENTS.md` 仍是工程规则事实源，
  `docs/api/openapi.yaml` 与 `docs/api/sse-events.md` 仍是接口传输事实源，既有 PRD/ADR 不批量迁移。

### 2. Superpowers：选择性启用

- 安装官方 `obra/superpowers` v7.1.0 Codex 插件，不修改上游 skill 内容；供应商归档保存在
  `~/.codex/vendor/superpowers-v7.1.0`。
- 默认不运行 `using-superpowers` 全量引导。Bug 使用 `systematic-debugging`；完成前使用
  `verification-before-completion`；大型任务使用计划与审查；逻辑和契约改动使用 TDD。
- 纯展示 UI、配置或无意义单测边界不强套 TDD；子代理与 worktree 仅在用户明确授权且基线干净时使用。
- 与 OpenSpec 同时使用时，不生成第二份 Superpowers 计划，由 OpenSpec tasks 作为唯一计划载体。

### 3. Ponytail：默认关闭，显式试验

- 安装官方 `DietrichGebert/ponytail` v5.4.0 Codex 插件；供应商归档保存在
  `~/.codex/vendor/ponytail-v5.4.0`，仅将本地 marketplace 的插件来源改为该本地归档以适配网络。
- `%APPDATA%\ponytail\config.json` 设置 `defaultMode: off`、`quietStartup: true`。
- 仅在用户明确要求试验或直接调用对应 skill 时启用，先试
  `full`。不得覆盖项目分层、契约、校验、安全、可访问性及交付门禁。
- 至少对 3 个典型任务记录代码增删、新增依赖、耗时、门禁结果和返工情况，再决定是否继续。

### 4. 暂不启用

- Impeccable：当前为微信小程序优先且处于样式冻结期，Web 检测器与 live 改版不能替代微信运行时验收。待样式冻结解除且明确进入 H5/设计系统升级时，再评估只读
  `critique`/`audit`。
- Webdesign Agency Skills：停更的 Claude Code 专用命令集合，与当前 Codex/Impeccable
  v4 不兼容，不安装。

## 影响

- 应用源码、依赖、构建与发版链路零改动。
- `AGENTS.md` 新增 skill 触发优先级与例外，防止外部 skill 覆盖仓库规则或用户自动执行要求。
- OpenSpec 会在后续中大型变更中新增 `openspec/changes/<change>/`
  文档并在完成后归档；小型任务不强制。
- Superpowers/Ponytail 为 Codex 用户级插件，升级前应固定评审版本，不直接追随 `main`。

## 回退

- OpenSpec：移除项目内 `openspec/` 与 `.agents/skills/openspec*`，需要时卸载全局
  `@fission-ai/openspec`。
- Superpowers：`codex plugin remove superpowers@superpowers-dev`，再移除对应 marketplace/归档。
- Ponytail：`codex plugin remove ponytail@ponytail`，再移除对应 marketplace/归档与
  `%APPDATA%\ponytail\config.json`。
