# 我的页设计（Tavily 调研后）

> 设计产物：21st 可点击原型
> [https://21st.dev/a/9ca088d9-26e2-4127-a373-99828b099c39](https://21st.dev/a/9ca088d9-26e2-4127-a373-99828b099c39)

视觉 token 对齐 `src/styles/app.scss`（主色 `--app-primary: #087f68`、背景
`--app-bg: #f6f8f7`、`--app-primary-soft: #e7f4f0` 等），不引入新的视觉体系。

## 调研结论（Tavily）

- 头像居左是个人中心/设置页的主流布局（F 形浏览，左上最先触达）；头像居中更适合社交个人主页。
- 结构为「头（个人信息 + 全局操作）+ 身（功能列表）」；顶部用主色渐变/弥散创建氛围。
- 功能列表按分组呈现（grouped list 是平台既有心智）；8–10 项用 1–2 个分组，7 项以内不必过度分组。
- 破坏性操作（退出登录/删除）置底并与普通列表视觉分离。
- 间距用 8pt 栅格：屏边距 16–24，分组间留白大于组内留白；触达目标 ≥44px。

## 实施规范（已落地）

| 区块     | 规范                                                                                                             |
| -------- | ---------------------------------------------------------------------------------------------------------------- |
| 头图     | 全宽软绿渐变 `135deg #e7f4f0 → #d7ece4`，头像居左 112、昵称 36/700、ID 24、注册时间 22，右侧「编辑资料」描边胶囊 |
| 菜单分组 | 白卡片、圆角 24、左右留白 24、cell 高 104、图标瓷片 64 + 标题 30/500 + 右侧箭头                                  |
| 退出登录 | 独立白卡片、圆角 24、红色文字 28/500，与菜单分组分离置底                                                         |
| 页面底   | `--app-bg` 浅灰底，让白卡片有层次；版本号居中弱化                                                                |

## 对应 src

- 页面视图：[src/pages/me/views/me-view.tsx](../../src/pages/me/views/me-view.tsx)
- 样式：[src/styles/pages/me/index.scss](../../src/styles/pages/me/index.scss)
  - 菜单模型：[src/pages/me/models/me-page.model.ts](../../src/pages/me/models/me-page.model.ts)
  - 页面逻辑：[src/pages/me/hooks/useMePage.ts](../../src/pages/me/hooks/useMePage.ts)

## 已实施（清除历史 / 隐私协议 / 底部文案）

### 清除历史

- 后端：`DELETE /api/v1/conversations`（`operationId: clearConversations`，软删当前用户全部会话，204）。路由清单
  `backend/config/api/routes.yaml` 与 `docs/api/openapi.yaml` 已同步。
- 前端服务：`src/pages/me/services/history.service.ts` → `chatApi.clearConversations()`。
- 组件：`MenuCell` 新增 `onPress`（动作型条目回调，优先级高于 `url`）。
- 交互：`useMePage` 二次确认 Dialog → 调服务 → toast「已清除历史」；聊天列表页在 `useDidShow`
  自动从后端重拉，无需跨页清理 chat store。

### 隐私协议

- 后端：无新接口，复用 `src/shared/config/app-legal.ts` 的 `APP_PRIVACY`（已补正式全文）。
- 前端页面：`src/package-mine/pages/me/privacy/`（静态展示 title/content）。
- 路由：`src/app.config.ts` 的 `package-mine` 已加入 `pages/me/privacy/index`。
- 菜单：`me-page.model.ts` 的通用分组含「清除历史 / 隐私协议 / 关于小翟」三项。

### 底部版本文案

- 底部提示仅保留版本号 `v4.3.2`，移除「Taro React 技术基线」等技术线文案（`ME_FOOTER_COPY` 与
  `ABOUT_PAGE_COPY` 已同步修改）。
