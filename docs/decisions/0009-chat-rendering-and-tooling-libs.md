# ADR-0009：引入 Markdown 渲染与工程化工具库

- 状态：Accepted（分阶段实施）
- 日期：2026-10-13

## 背景

AI 聊天消息当前以纯 `<Text>{message.text}</Text>`
渲染（`src/shared/ui/chat-panel/views/ChatPanelView.tsx`），生产日志已出现 `###`
等 Markdown 原文直出。日期格式化、SSE 运行时校验、包体可观测性均为手写或缺失。调研了 Iconify、weapp-tailwindcss、towxml、dayjs、valibot、vite-bundle-visualizer 等候选。

## 决策

分四阶段引入，互不阻塞、独立 PR：

1. **P0 `@fluxdown/taro`**：聊天消息 Markdown 渲染。原生支持 `text` +
   `streaming`，匹配 SSE 流式场景；封装为 `src/shared/ui/markdown/`（View+Hook+Model），仅经
   `shell.ts` 导出。
2. **P1 `dayjs`**：统一 `src/shared/lib/datetime.ts` 入口，替换 `chat-detail-page.model.ts` 手写
   `formatChatDayLabel`，会话列表补相对时间。
3. **P2 `valibot`**：`chat-stream.service.ts` 的 `JSON.parse(payload) as ChatRunEvent`
   裸断言改为 schema 校验，脏数据走结构化错误。
4. **P3 `vite-bundle-visualizer`**：release 构建输出 `.release/weapp/bundle-stats.html` 体积报告。

## 原因

- Markdown 是当前最大的用户可见缺口，AI 回复必然包含标记语法。
- `@fluxdown/taro` 是 Taro
  React 官方目标方案，流式 API 与本项目 SSE 架构天然契合；towxml 需原生组件注册、破坏三层结构且有内存泄露反馈。
- dayjs 体积小（~2KB gzip），是日期处理事实标准。
- valibot 比 zod 更小且 tree-shake 友好，适合边界校验。
- 包体 782KB/2MB 上限，需要可观测性支撑后续体积治理。

## 不采用

- **Iconify**：小程序 WXML 不支持内联 SVG，仅 data-URI 背景图路线可行；当前 18 个图标全部被
  `@taroify/icons` 覆盖，无缺口不引入。
- **weapp-tailwindcss**：与 Sass+Taroify 形成双样式体系而非替代；WXSS 选择器受限、H5 需另配管线；ADR-0001 已否决首版引入。
- **lodash / immer**：现有函数规模不需要；Zustand 显式 transition 已足够。
- **剪贴板/图片预览**：`Taro.setClipboardData`/`Taro.previewImage` 内置能力已覆盖。
- **`@tanstack/react-virtual`**：微信小程序兼容性未验证，待长列表成为性能瓶颈再评估。
- **highlight.js / shiki**：包体过大，Markdown 代码块用等宽字体 +底色降级即可。
- **Sentry 类监控**：小程序端无成熟方案。

## 实施约束

- 每库独立 PR，独立过交付门禁，不与其他变更混提。
- Markdown POC 先行：验证 `@fluxdown/taro` 与 Taro 4.3.2
  patch 兼容性及包体增量（红线 <300KB），失败回退 towxml 或 markdown-it 自绘。
- dayjs 只允许经 `@/shared/lib/datetime` 引入，业务页禁止直接import（可在 `lint:architecture`
  固化）。
- 样式冻结期内不新增视觉常量；Markdown 主题 token 映射现有 Taroify CSS 变量，不引入新色板。
- 退出条件：POC 失败、包体超限、或上线 7 天观察期出现渲染/性能回归，则回退并记录原因。

## 验证结果

- **P0 Markdown**：`@fluxdown/taro@0.1.5` 采用
  `FluxdownLite`（lite 预设，不含 katex/prism 重依赖），封装为 `src/shared/ui/markdown/`
  三层组件，仅 assistant 消息启用；主题令牌映射 `var(--app-*)`
  全局变量，字号对齐 30rpx 正文字阶。`pnpm build:weapp` 与 `build:h5`
  均通过，Fluxdown 样式进入 vendors.wxss。
- **兼容性问题与修复**：vfile@6.0.3 的 `#min*` 包内导入被 Taro 小程序构建链改写为 `#min*.weapp`
  导致解析失败，已通过 `patches/vfile@6.0.3.patch`（pnpm patch）将三个导入改写为 `./min*.browser.js`
  相对路径根治；`vite-bundle-visualizer@1.2.1` 与 Taro
  vite4/rollup3 不兼容（index.html 入口错误），改用 `rollup-plugin-visualizer@5.12.0`（CJS、rollup
  2-4 兼容）。
- **P1 dayjs**：`src/shared/lib/datetime.ts` 统一
  `formatConversationTime`/`formatChatDayLabel`，替换两处手写实现，新增
  `tests/unit/shared/lib/datetime.test.ts` 6 例。
- **P2 valibot**：`parseChatRunEvent` 由手写断言改为 `v.variant('type')` schema +
  `safeParse`，非法 payload 仍抛 `Invalid SSE event`；`chat-events.ts` 可选字段补 `| undefined`
  以兼容 `exactOptionalPropertyTypes`。
- **P3 visualizer**：`config/prod.ts` 通过 `compiler.vitePlugins` 注入
  `rollup-plugin-visualizer`，生产构建输出 `.release/bundle-stats.{weapp,h5}.html`（已 gitignore）。
- **门禁**：`format:check`、`contract:check`、`typecheck`、`lint`
  （含 architecture）、`test:run`（96 例）、`build:weapp`、 `build:h5` 全部通过。
- **待观察**：模拟器内 markdown 实际渲染效果（主题 var() 映射、rem 单位、代码块/表格降级）与包体增量需真机验收；
  `vendors.js` 743.99kB（gzip 230kB），上线后对比 `.release/weapp/quality-report.json` 的 `__APP__`
  体积。
