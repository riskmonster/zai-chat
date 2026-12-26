# 后端测试矩阵（文献解答 / corpus 链路口径）

事实源：ADR-0010（corpus MCP 极简 token 编排）。本矩阵描述最新完整链路各环节的测试覆盖。

## 链路总览

```
用户消息 → rules.yaml 确定性匹配（无 LLM）
  → dispatch_run_tools → corpus.* MCP 工具（进程内, local_mcp）
  → excerpt 摘录(~2.8KB) 注入 system prompt
  → LLM 极简输入输出（depth 字数契约）
```

corpus 模块结构（`app/capabilities/mcp_modules/corpus/`）：`registry.py`（扫描+缓存）、`ranking.py`（tokenize/BM25/select）、`excerpt.py`（命中窗口摘录）、`render.py`（解析缓存+markdown 组装）、`parsers.py`（格式分发+denoise）、`server.py`（MCP 薄壳）。

## 矩阵

| 链路环节                   | 口径                                                                                                                                                                          | 测试层               | 用例位置                                                                                                       |
| -------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------- | -------------------------------------------------------------------------------------------------------------- |
| 规则匹配 literature-corpus | `skill_in:[literature]` → invoke `corpus.read_discipline_documents`，args 透传 `{{params.discipline}}/{{params.lang}}/{{question}}`                                           | unit                 | `tests/unit/capabilities/test_tool_runtime.py`（literature dispatch 段）                                       |
| 规则噪音收敛               | `profile-lookup` 限定 `skill_in:[chat]`，非 chat 技能不再触发 TOOL_NOT_ALLOWED                                                                                                | unit                 | `test_tool_runtime.py`（规则加载/匹配断言随全量用例覆盖）                                                      |
| 工具白名单门禁             | `prompts.main.tools` 声明 3 个 corpus 工具，子技能并集继承                                                                                                                    | contract             | `test_prompt_catalog.py::test_literature_skill_tools_whitelist_corpus_module`                                  |
| skill.yaml 参数契约        | `discipline` 枚举 == `mirror.yaml` 注册表学科（排除「其他」）；全部用户参数为引导式枚举（除内部 `sub_skill`）                                                                 | contract             | `test_literature_skill_disciplines_match_mirror_registry`、`test_literature_params_are_guided_enum_selections` |
| prompt 瘦身不变量          | 输出字数契约/免责声明/「唯一事实源」/「语料库未收录相关文献」固定回执在 main.md；子域不重复定义门禁                                                                           | contract             | `test_literature_prompt_keeps_deterministic_orchestration_contract`                                            |
| 格式分发解析               | `.pdf`→pymupdf4llm（无 OCR，页数上限）+`denoise_markdown`、`.html`→markdownify、`.md/.txt` 等直通；未知后缀报 `UnsupportedFormatError`                                        | unit                 | `tests/unit/capabilities/mcp_modules/corpus/test_parsers.py`                                                   |
| 学科选择/排序              | `tokenize`（词元+CJK bigram、保留词频）→ `BM25Okapi`（lru_cache 按注册表 tuple）；kind 先验 textbook>guideline>…；lang 收敛 zh/jp 层                                          | unit                 | `test_documents.py`（normalize_lang/query_terms/tokenize/select_* 段）                                         |
| 注册表缓存                 | `registry_stamp` 覆盖 `*.meta.{yaml,yml,json}`+`index.json`（与 loader 同口径）                                                                                               | unit                 | `test_documents.py::testregistry_stamp_covers_all_meta_suffixes`                                               |
| excerpt 摘录               | per-term 命中配额（50/term、500 总量）→ ±250 chars 窗口合并 → 预算 2400+per-file 800；无命中退回文件头 500                                                                    | unit                 | `test_documents.py` excerpt 段（含 per-term 配额用例）                                                         |
| 渲染组装                   | `render_documents` excerpt/全文双模式、总预算截断、解析失败汇总「解析跳过」段                                                                                                 | unit                 | `test_documents.py::test_render_documents_*`                                                                   |
| MCP server 工具            | `list_discipline_documents`/`read_corpus_document`/`read_discipline_documents`（`excerpt` 默认 True）；`read_corpus_document` 注册表成员校验 + 路径穿越拒绝 + 走 LRU 解析缓存 | integration          | `tests/integration/tools/test_corpus.py`（InMemoryTransport 真实语料）                                         |
| `/mcp/*` 鉴权              | `mcp_internal_token` 未配置时 `/mcp/*` 一律 401（fail-closed）；已配置时 Bearer 校验                                                                                          | —                    | 中间件逻辑，HTTP 层无现有测试（内部调用走 InMemoryTransport 不经 HTTP）                                        |
| 模块注册                   | `McpModuleRegistry` 自动扫描 → `corpus`+`profile`；`MCP_MODULES` allowlist                                                                                                    | unit                 | `tests/unit/capabilities/mcp_modules/test_registry.py`、`test_local_mcp.py`                                    |
| 文档翻译门禁               | 意图判定与 skill 无关：方向关键词 / 泛化翻译措辞+ja `target_lang` / 显式非日文方向通知；params 单独永不触发                                                                   | unit                 | `test_document_translation.py`（新签名无 skill_id）                                                            |
| 翻译子技能 doc_type        | `translate-clinical`→paper（literature 子技能，现行）；`translate-general`/`translate-medical` 已删→other                                                                     | unit                 | `test_document_translation.py::test_resolve_doc_type_*`                                                        |
| 技能目录下发               | `/skills` 返回 literature + translate-clinical；前端由 `useSkillCatalog` 动态拉取，每次页面显示刷新                                                                           | contract+integration | `tests/integration/api/test_skills.py`、前端 `tests/unit/shared/skills/useSkillCatalog.test.ts`                |
| 翻译流水线 e2e             | 显式非日文 `target_lang`+翻译措辞 → notice 不建 job；附件继承 follow-up 派发                                                                                                  | integration          | `tests/integration/api/test_document_translation_flow.py`                                                      |

## 兼容性说明

- `translate` skill 已从目录移除，历史会话在读取、发送、重试和已排队运行执行前统一归一化：
  `translate-medical` → `literature/translate-clinical`，`translate-general` 与无子域绑定 →
  `chat/chat-write`，同时丢弃不兼容的旧参数。
- 文献远程检索工具链（`tools/literature/`、`config/tools/literature/`、`deploy/mcp-servers/`
  jstage+pubmed-cinii sidecar）已整体移除——语料事实源唯一收敛至 corpus MCP。
- corpus 工具超时/预算覆盖在 `config/tools/corpus/*.yaml`；excerpt 产出 ~2.8KB < dispatcher
  `tool_note_max_chars=3000`，不依赖全局配置。
- 子技能 id `translate-clinical` 为历史命名（现承载临床医学域）；它是稳定接口 ID，既用于 `/skills`
  契约，也用于旧会话兼容映射，因此保留不动。

## 已知遗留（非测试缺口，待修复项）

- 扫描版 PDF（无文本层）解析出空内容，`render_documents`
  如实返回空段；如语料扫描件占比高需再议 OCR/docling。
- `parsers.py` 对 pymupdf/pymupdf4llm 使用 `Any`（无类型存根），可后续收窄为 Protocol。
- `_parse_cached` LRU（64 条）无主动失效，依赖 stat key 自然过期，内存占用有界。
