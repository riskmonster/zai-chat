# 0010 corpus MCP 极简 token 编排设计

状态：提议日期：2026-12-26

## 背景与口径

文献解答（`literature` skill）检索链路已确定为：rules.yaml 确定性匹配 → `corpus.*`
local_mcp 工具（进程内 MCP）→ 结果注入 system prompt → LLM 组词。本决策只约束
**LLM 的输入/输出 token 成本**：LLM 保留用于答案组词，但注入内容与产出都必须极简；检索本身不经过 LLM。

## 现状 token 构成（单轮 literature run）

输入侧（system + context）：

| 来源                                    | 体量           | 说明                                         |
| --------------------------------------- | -------------- | -------------------------------------------- |
| `rules/global.md`                       | ~334 B         | 已极简，不动                                 |
| `literature/main.md`                    | ~7.2 KB        | 含语言边界/学科枚举/教材原文等门禁           |
| `literature/subs/translate-clinical.md` | ~4.3 KB        | 与 main 大量重复上述门禁                     |
| envelope 输出指令                       | ~1.5 KB        | 固定成本，不动                               |
| corpus tool note                        | ≤3000 chars/条 | `tool_note_max_chars` 截断，取头部而非相关段 |
| history                                 | ≤20 条         | `llm_context_message_limit` 条数已限         |

输出侧：`llm_max_tokens=2048`，envelope JSON 包装占固定开销。

核心问题：

1. **note 截断是任意头部截断**——3000 chars 恰好约一页 PDF，丢掉的是相关段落而非无关前缀；
2. **skill prompt 11.5
   KB 且 main/sub 重复**——语言边界、discipline 枚举、教材原文规则在两处各写一遍；
3. **输出无字数契约**——`depth` 参数只有枚举值，prompt 未约束体量，模型倾向输出完整 markdown 长文。

## 设计

### 1. 语料注入改「相关度窗口摘录」（excerpt）

在 `documents.py` 增加纯函数 `excerpt_markdown(markdown, terms, *, window, max_chars)`：

- 用 `query_terms` 的同一套词元在解析后 markdown 上定位命中；
- 命中点 ±`window`（默认 250 chars）取窗口，重叠合并、按出现顺序去重；
- 窗口预算按文件均分，总预算 `excerpt_total_chars`（默认 2400 chars，3 文件 × ~800 含 header）；
- 无命中时退回文件头部 `fallback_chars`（默认 500）；
- 全文 markdown 仍走现有 `(path, mtime, size, 预算)`
  LRU 缓存，excerpt 是纯字符串操作，不增加解析成本。

`read_discipline_documents` 增加 `excerpt: bool = True`
参数（默认开）；rules.yaml 不传参即生效。`read_corpus_document`
保持现状（显式路径读取，供原文回取/外部 MCP 使用）。

预算口径：excerpt 产出控制在 ~2400 chars + headers < 3000， **不触碰
`tool_note_max_chars`/`tool_notes_total_chars` 全局配置**，与其他技能的 note 预算互不影响。

教材原文回取的取舍：excerpt 窗口对「整章原文」诉求不够，依赖 prompt 既有「追问获取原文」规则——LLM 可基于摘录提示用户锁定章节，下一轮 question 命中更精确窗口。若后续需要整章直取，再加章节级参数（本次不做）。

### 2. Skill prompt 去重瘦身

`main.md` 与 `translate-clinical.md` 重复的三块规则只保留一处：

- 语言边界（响应语言/检索收敛/中文解释例外）→ 只留 `main.md`；
- 学科枚举与收敛 → 只留 `main.md`（子域继承主提示词，无需重复）；
- 教材原文回取与追问 → 只留 `main.md`，子域仅保留临床证据分级等域内知识结构。

目标：skill 注入部分 11.5 KB → ≤5 KB（约省 3–4k input tokens/轮）。 `global.md`、envelope 指令不动。

### 3. 输出字数契约

`main.md` 输出契约增加 depth→体量映射：

| depth    | 正文字数上限 |
| -------- | ------------ |
| 简明速览 | ≤200 字      |
| 详细展开 | ≤600 字      |
| 循证详解 | ≤1200 字     |

配套规则：

- 引用固定单行 `[n] corpus_path`（或书名+章节），禁止大段复述语料原文；
- 语料无命中时声明「语料库未收录」并给通用知识回答，不得填充长文；
- `llm_max_tokens=2048` 不变（envelope JSON 固定开销已含在内）。

### 4. 不做的事

- 不改 `direct: true`（本口径 LLM 参与组词）；
- 不改 history 条数限制（20 条已有界；按字符截断历史列为后续可选项）；
- 不改 `TOOL_NOTE_*` 全局预算（excerpt 已在既有预算内收敛）；
- 不动检索排序/解析链路（前次审阅的安全与健壮性问题另行修复）。

## 验收

- 单测：`excerpt_markdown` 命中窗口合并/无命中回退/预算截断； `render_documents`
  excerpt 模式输出 ≤预算；
- 契约：rules.yaml 编译通过、literature skill tools 白名单不变；
- 估算：单轮 input token 较现状下降（prompt 瘦身 ~3–4k +
  note 内容相关性提升不增加体积）；output 由 prompt 契约约束。
