# 聊天技能引导式入口与结构化渲染 — 口径分析与闭环方案

> 状态：分析完成，**暂不实施**。本文档是实施依据。范围：literature 技能（当前唯一 `ui.visible`
> 技能）的前后端完整链路。

---

## 1. 现状链路核实（代码证据）

### 1.1 技能进入聊天页

```
技能卡片/子技能 → parseChatPanelEntry (chat-entry.model.ts)
  → entry = { kind:'new', skillId, subSkillId, params }
  → resolveChatSkillPreset → placeholder/suggestions/paramsSchema
  → useChatDetailPage: isSkillEntry = entry.kind==='new' && skillId!==null
  → chat-detail-view renderEmptyContent(): isSkillEntry → return null
```

**发现的问题**：

| #   | 现状                                                                                                      | 证据                                                                 |
| --- | --------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------- |
| F1  | `suggestions` 已从 `/skills` 下发并解析进 preset，但**全前端无任何渲染点**——死数据                        | `chat-skills.ts:64` 解析后无消费者（grep 全仓仅 service/store 透传） |
| F2  | 技能入口空态 `renderEmptyContent` 显式返回 `null`，用户进入后只有输入框 placeholder，无任何引导           | `chat-detail-view.tsx:96-98`                                         |
| F3  | 无打招呼消息、无 SOP 步骤展示；后端 `sop` 机制存在但 literature 只声明 `answer` 终态步，无 `collect` 表单 | `skill.yaml:63-65`                                                   |
| F4  | 会话是首条消息时才懒创建（`submit_message` 内），入口页无 conversation 可挂持久化 greeting                | `conversations.py:197`                                               |

### 1.2 消息渲染协议（前后端契约）

后端 `MessageContent` union（`schemas/message.py`）：

| type               | 结构                                    | 前端 ChatRender kind | 当前渲染                                     |
| ------------------ | --------------------------------------- | -------------------- | -------------------------------------------- |
| `text`             | `{text}`                                | markdown（兜底映射） | bubble / markdown                            |
| `markdown`         | `{result:{text}}`                       | `markdown`           | Fluxdown `@fluxdown/taro`                    |
| `table`            | `{result:{columns,rows}}`               | `table`              | TableRender 自绘 grid                        |
| `form`             | `{result:{title,submitLabel,fields[]}}` | `form`               | ChatForm（Taroify Form）                     |
| `blocks`           | `{result:{blocks[]}}`                   | `blocks`             | 5 种 atom（markdown/card/list/table/source） |
| `doc`              | `{blocks[]}`（历史兼容）                | `doc`                | 同 blocks                                    |
| `translation_jobs` | `{result:{jobs[]}}`                     | —（extra 面板）      | TranslationJobPanelView                      |

前端分发：`chat-types.ts` content→`ChatRender`；`CHAT_RENDERERS`
注册表（`blocks/registry.ts`）按 kind 分发；`ChatRenderers` 支持业务覆盖。

### 1.3 布局现状

| 元素               | 现状                                                                                           | 问题                                                                                   |
| ------------------ | ---------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------- |
| assistant 普通消息 | `.chat-message__body` `max-width:74%` + bubble 气泡样式                                        | AI 长回答被限制在 74% 宽气泡内，不符合移动端 AI 聊天「回答满宽」范式                   |
| 结构化内容         | `--structured`/`--document` body 已 `width:100%`（`message-list.scss:107-112`），bubble 去边框 | markdown/table/form/blocks 已走满宽通道，但**判定在消息项层而非内容层**                |
| markdown           | `.chat-markdown` width:100% + Fluxdown `--fluxdown-taro-*` token                               | 容器满宽但被 74% body 夹住；表格/代码块横向滚动依赖 Fluxdown 内部                      |
| form               | `.chat-form` Taroify Form 变量已 token 化，字段满宽                                            | collect form 仅 SOP `when` 命中才发出；literature 无 collect 步 → 用户从未见过引导表单 |
| 空态               | `chat-detail-welcome` 仅居中 icon；`isSkillEntry` 时连 icon 都不渲染                           | 无能力说明、无步骤、无教材入口                                                         |

### 1.4 后端能力面全枚举

**技能（10 个 manifest，`config/prompts/skills/`）**：about、chat、context7-docs、design、food、home、learn、literature、travel、wear。仅
`literature` `ui.visible=true`。

**工具层（`config/tools/` + `rules.yaml` 8 条路由规则）**：

| 能力域     | 工具                                                                                                    | 触发方式                                  |
| ---------- | ------------------------------------------------------------------------------------------------------- | ----------------------------------------- |
| corpus MCP | `corpus.list_discipline_documents` / `corpus.read_corpus_document` / `corpus.read_discipline_documents` | literature prompt_tools 白名单 + LLM 调用 |
| 文档检索   | `context7.query_docs`                                                                                   | rules: skill_in/doc_query/library_hint    |
| 联网搜索   | `web.search`（dhole/tavily/web 三实现）                                                                 | rules: web_query/chat 时效词              |
| 设计参考   | `design.search_reference`                                                                               | rules: design skill/param/关键词          |
| 用户档案   | `profile.get_user_profile`                                                                              | rules: chat+关键词（已加 skill_in 门禁）  |
| 高德地图   | `amap.place_search`/`around`/`geo`/`driving`/`weather`                                                  | rules: amap_query/travel skill            |

**领域 API**：auth、users、chat(conversations/messages)、translation(直传/jobs)、audio、meta(health/tools/skills/about)、rag_document(corpus
distribution)。

**语料注册表**（`app/domains/rag_document/`）：`zh/`6 学科 + `jp/`20 学科 meta.yaml，entry 含
`kind/discipline/lang/title/book_title/attrs(society/year)/source_url/note`；`catalog.scan_corpus()`
为唯一事实源，corpus MCP registry 同源。

### 1.5 「教材名称中日文枚举」数据可得性

- `DocumentSpec`（catalog.py）暴露
  `discipline/lang/kind/book_title/source_url/license`，zh/jp 两层按 discipline 对齐（mirror.yaml 校验教材数目标）
- `normalize.title_key` 已有中日标题归一化能力
- 但 `attrs.year/society` 等字段在 `scan_corpus` 中**未透传**（`_to_loaded` 有，`DocumentSpec`
  丢弃）——枚举端点若要年份/学会需补字段
- DB 侧
  `corpus_collections`/`corpus_items`（`service.refresh_metadata`）是另一份物化视图，语料 MCP 实际读文件系统注册表，**不读 DB**——枚举端点应以文件系统注册表为准，避免双口径

---

## 2. 口径 1：前端优化清单

### 2.1 满屏渲染（核心）

移动端 AI 聊天最佳范式（zspace/setproduct/designify 调研结论）：AI 回答**不使用气泡**、内容满宽、与用户消息形成视觉层级对比。

- [ ] **F5**
      assistant 消息按**内容类型**分通道：含结构化 render（markdown/table/form/blocks/新 kinds）→ 满宽无气泡；纯
      `text` 短回复 → 保留 bubble
- [ ] 判定下沉到 `chat-types.ts` 映射层：输出 `ChatRender` 时附带
      `variant: 'structured'|'plain'`，`ChatMessageItemView` 据此选 body
      class（替代现在按 message 级猜测的 document/structured）
- [ ] markdown 满屏后：标题/列表/引用/代码块排版沿用 Fluxdown token；`.chat-markdown`
      已 width:100% 无需改
- [ ] table/form/blocks 已在 structured 通道，随 F5 自动满屏

### 2.2 布局组件化（Taro Flex）

- [ ] message row/empty/greeting 容器改用 `Flex`（`direction/justify/align/gutter`）编排，手写 flex
      scss 仅保留语义修饰
- [ ] greeting 区块用 `Flex direction='vertical'` + `Card`/`Cell` 组合，不引入新样式体系
- [ ] 注意：AGENTS.md「本轮样式文件版本冻结」与本任务「全局样式美化」冲突——实施时需确认是否解冻
      `src/styles/shared/ui/chat/**` 与 `src/styles/package-chat/pages/chat/detail.scss`

### 2.3 markdown / form 细节

- [ ] markdown：确认 Fluxdown streaming（`isStreaming`）在满宽下表格/代码横向滚动不破版；必要时给
      `.chat-markdown` 的表格容器加 `overflow-x:auto` 兜底（属样式改动，同上冻结问题）
- [ ] form：保持 Taroify `Form/Form.Item/Form.Feedback` 现状；`select`
      字段在移动端优先 picker/chips 网格（现有 `--grid/--picker`
      已实现）；submit 后按钮 loading 态确认
- [ ] 自动滚动：维持现有「贴底才跟随 + jump-to-latest」实现（已符合最佳实践），满屏改造后回归验证

### 2.4 打招呼式 SOP 步骤（新机制）

- [ ] 技能入口空态渲染**后端下发的 greeting**：问候语 + 有序步骤卡片（每步含标题/说明/可点击预填 prompt）
- [ ] 点击步骤 → composer
      `initialDraft`/直接填入输入框（复用现有 draft 机制），形成「看步骤→点步骤→提问」闭环
- [ ] greeting 内容**声明在 skill.yaml `ui:` 下**（后端驱动），不在前端硬编码
- [ ] `suggestions` 死数据复活：作为 greeting 步骤的快捷提问 chips 渲染，或并入 steps

---

## 3. 口径 2：后端能力枚举与渲染映射

### 3.1 能力 → Taro 组件映射原则

**枚举出来的实体（能力、教材名、学科、步骤）一律用 Taro/Taroify 组件渲染，不走 markdown。**
markdown 仅保留给 LLM 生成的叙述正文（学科/教材/中日文名称在正文中的行内提及除外——那些是文本不是枚举 UI）。

| 后端下发的结构化实体                | 新增/复用 ChatRender kind     | Taro 组件                                                     |
| ----------------------------------- | ----------------------------- | ------------------------------------------------------------- |
| greeting（问候+步骤+快捷提问）      | `guide`（新）                 | `Flex` + `Card` + `Button`/`Cell`                             |
| 能力清单（本技能能做什么）          | `guide` 内嵌 `capabilities[]` | `Tag`/`Cell` 横排 chips                                       |
| 教材/文献目录枚举                   | `catalog`（新）               | `Cell.Group` + `Tag`(lang/kind) + `Collapse`(discipline 分组) |
| 学科枚举（discipline 清单回退场景） | `catalog` kind=discipline     | `Flex wrap` + `Button` chips                                  |
| markdown 正文                       | `markdown`                    | Fluxdown（不变）                                              |
| table                               | `table`                       | TableRender（不变）                                           |
| form（collect）                     | `form`                        | ChatForm（不变）                                              |
| 文献出处 `[n]` 引用                 | 暂留 markdown 行内            | 后续可升级 `source` block                                     |

### 3.2 后端需新增/扩展的下发面

**(a) `ui.greeting` 声明**（skill.yaml frontmatter 扩展）：

```yaml
ui:
  greeting:
    title: 你好，我是文献解答助手
    subtitle: 基于院内医学语料库的循证问答
    steps:
      - title: 选学科
        hint: 内科学 / 精神病学 / 药理学 …（18 学科）
        prompt: 我想查内科学相关文献
      - title: 描述问题
        hint: 越具体越好，可带教材名
        prompt: 高血压一线用药怎么选
      - title: 选深度
        hint: 简明速览 / 详细展开 / 循证详解
        prompt: 用循证详解讲一下
    capabilities:
      - label: 语料检索
        description: 覆盖中日文教材、指南、共识与论文
      - label: 教材原文
        description: 按书名/章节返回语料库原文
      - label: 循证分级
        description: 区分指南推荐/共识/教材/单项研究
```

- `UiFrontMatter` 增加 `greeting: GreetingSpec | None`（extra=forbid 需同步 schema）
- `/skills` 的 `SkillOut`/`SkillSubSkillOut` 增加 `greeting` 字段透传
- sub_skill 可覆盖 greeting（translate-clinical 临床子技能）

**(b) 教材目录端点** `GET /api/v1/meta/corpus/catalog`：

- 数据源：`catalog.scan_corpus()`（文件系统注册表，单一事实源；**不读 DB**）
- 响应：`{disciplines: [{name, lang, kinds: {textbook: {count}, guideline: {...}}, items: [{kind, title, bookTitle, year?, society?, lang, corpusPath}]}]}`
  按 discipline 分组、zh/jp 双语对照
- `DocumentSpec`/`LoadedEntry` 需补透传 `attrs.year/society`（当前 scan 丢弃）
- 缓存：复用 `registry_stamp` lru_cache 模式，catalog 响应按 stamp 缓存
- 鉴权：`CurrentUserDep` 同其他 meta 端点

**(c) 学科枚举**：literature `params_schema.discipline.enum`
已是 18 学科枚举——greeting/表单直接复用，无需新端点；若未来 discipline 枚举与注册表漂移，可加 contract 测试对齐（registry
disciplines vs skill.yaml enum）

### 3.3 后端驱动闭环

```
skill.yaml ui.greeting ──→ SkillManifest ──→ GET /skills ──→ skill-catalog.service
                                                        └→ ChatSkill.greeting
meta/corpus/catalog ──→ corpus catalog service ──→ 前端 catalog store
                                                        ↓
                              chat-detail 空态（isSkillEntry）
                                ├─ GuideRender（问候+步骤+能力 chips）
                                └─ CatalogRender（教材中日对照，折叠分组）
                                                        ↓ 点击步骤/教材
                              composer draft 填入「学科+教材名+问题」→ submitMessage
                                                        ↓
                              literature main.md + params → rules → corpus MCP
                                                        ↓
                              markdown/table/form envelope → 满宽结构化渲染
```

**关键决策：greeting 不落库**。它是 UI 引导而非对话内容；会话懒创建意味着首条用户消息前无 conversation 可挂。历史会话重进时不再展示 greeting（用户已进入对话流），符合「打招呼只在入口」语义。若后续要求持久化，可在
`create_conversation` 时由后端补发一条 `guide` 类型 assistant message——当前不做。

---

## 4. 详细实施清单

### 4.1 后端

| #   | 任务                                                                                                                        | 文件                                                                                   |
| --- | --------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------- |
| B1  | `UiFrontMatter` 增加 `greeting`/`capabilities` schema（`GreetingSpec`/`GuideStep`/`CapabilityItem` models，extra=forbid）   | `capabilities/prompts/manifest.py`                                                     |
| B2  | `SkillOut`/`SkillSubSkillOut` 增加 `greeting` 透传                                                                          | `schemas/skill.py`、`api/v1/meta/skills.py`                                            |
| B3  | literature `skill.yaml` 填写 greeting/capabilities；translate-clinical 子技能按需覆盖                                       | `config/prompts/skills/literature/skill.yaml`                                          |
| B4  | `DocumentSpec`/`scan_corpus` 透传 `attrs.year/society`（或新增 `CatalogEntry` 投影不改 DocumentSpec）                       | `domains/rag_document/catalog.py`、`loader.py`                                         |
| B5  | 新端点 `GET /meta/corpus/catalog`：scan_corpus→按 discipline+lang 分组→stamp 缓存→`ApiEnvelope`                             | `api/v1/meta/corpus.py`（新）、`domains/rag_document/queries.py` 或新 `catalog_api.py` |
| B6  | routes.yaml + `docs/api/openapi.yaml` 登记新端点与 schema                                                                   | `config/api/routes.yaml`、`docs/api/openapi.yaml`                                      |
| B7  | MessageContent union 增加 `guide`/`catalog` 类型（**仅当选择 envelope 下发时需要**；若 greeting 仅走 /skills 下发则可延后） | `domains/chat/schemas/message.py`                                                      |

### 4.2 前端

| #   | 任务                                                                                                         | 文件                                                                     |
| --- | ------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------ |
| P1  | `chat-content.model.ts` 增加 `guide`/`catalog` ChatRender kind + 类型                                        | `shared/ui/chat/models/chat-content.model.ts`                            |
| P2  | 新渲染器 `GuideRender`（Flex+Card+Button 步骤卡+Tag 能力 chips）、`CatalogRender`（Cell.Group+Tag+Collapse） | `shared/ui/chat/blocks/renderers/`                                       |
| P3  | `CHAT_RENDERERS` 注册新 kind；`chat-types.ts` 映射（若走 envelope）                                          | `blocks/registry.ts`、`pages/chat/models/chat-types.ts`                  |
| P4  | assistant 消息结构化满宽：`ChatRender` 附带 variant，`ChatMessageItemView` 选 body class                     | `chat-message-item-view.model.ts`、`.tsx`、message-list.scss             |
| P5  | `ChatSkill`/`ChatSubSkill` 增加 `greeting`；`skill-catalog.service` 映射                                     | `shared/config/chat-skills.ts`、`shared/skills/skill-catalog.service.ts` |
| P6  | 新 `corpus-catalog.service`（薄路由）+ store；chat detail 空态组合 Guide+Catalog                             | `pages/chat/services/`、`shared/api/`                                    |
| P7  | `chat-detail-view`：`isSkillEntry` 空态渲染 greeting 组件（替换 return null）；步骤点击 → composer draft     | `chat-detail-view.tsx`、`useChatDetailPage.ts`                           |
| P8  | 步骤/教材点击 → 组装 prompt（学科+教材名+问题模板）填入 draft                                                | `chat-detail-page.model.ts`（纯函数）                                    |
| P9  | openapi 重生成：`pnpm contract:check`                                                                        | `src/generated/openapi/**`                                               |

### 4.3 契约与测试

| #   | 任务                                                                                                              |
| --- | ----------------------------------------------------------------------------------------------------------------- |
| T1  | backend contract：skill.yaml greeting schema 校验、`/skills` greeting 字段、`/meta/corpus/catalog` openapi schema |
| T2  | backend unit：catalog 分组/缓存/zh-jp 对齐；greeting spec 校验（steps≤N、prompt≤len）                             |
| T3  | backend integration：`/meta/corpus/catalog` 真实 scan 返回、discipline/lang 过滤                                  |
| T4  | frontend unit：chat-types 映射 guide/catalog、greeting→draft 组装纯函数、空态判定                                 |
| T5  | frontend contract：fixtures↔openapi（catalog 响应、skills greeting）、DTO→领域映射                                |
| T6  | e2e（可选）：技能入口→点步骤→提交→SSE 全链路                                                                      |

### 4.4 部署与回归

- [ ] `alembic`：无 DB 变更（catalog 走文件系统注册表）——确认无需迁移
- [ ] corpus-sync 不受影响；catalog 端点依赖 `CORPUS_ROOT` + 注册表 meta 文件随代码部署
- [ ] 回归：literature 问答 SSE、form collect（其他技能）、translation_jobs 面板、历史消息回读
- [ ] 样式冻结确认（见 2.2 冲突项）

---

## 5. 开放问题

1. **样式冻结冲突**：AGENTS.md 声明「本轮样式文件版本冻结，仅允许逻辑与组件编排改造」，但本任务要求「全局样式美化 markdown/form 满屏」。需确认：本任务是否解冻
   `shared/ui/chat` 与 `package-chat/pages/chat` 样式，或仅允许新增类名不改既有规则。
2. **guide/catalog 是否进 MessageContent union**：当前设计 greeting 仅走
   `/skills`+catalog 端点下发（不落库）。若要求 greeting 进入消息流（如历史会话也展示引导），需新增 envelope 类型 +
   `message_content_to_text` 投影——工作量增加，建议第一期不做。
3. **能力枚举粒度**：`ui.capabilities` 声明式（手写 label/description）vs 从 `prompt_tools`+tool
   yaml 反射生成。推荐声明式——工具元数据面向 LLM 不面向用户，反射会泄漏内部命名。
4. **中日教材对照的配对键**：`title_key`
   归一化能否稳定配对 zh↔jp 同名教材未验证——实施 B5 时需实测配对率，不达标则 catalog 只做分学科平铺不强行配对。
5. **tavily/21st 调研的移动端范式证据**：部分最佳实践来自设计博客（未经真机验证），实施 P4 后建议用微信开发者工具 simulator 截图核对。
