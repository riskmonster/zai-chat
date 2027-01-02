# ADR-0014：日本语临床医学问答的外部证据 MCP

状态：已实施（研究与语料扩充层；不进入生产问答主链路）

日期：2027-01-02

## 背景

`web-chat-app-dev` 的核心产品仍是问答。现有生产主链路由本地 `zai-chat-corpus`
检索已登记语料与摘录；语料以日本语临床医学资料为主，另有中文医学教材。外部数据库适合发现新指南、论文和药物/试验证据，但不能让每次线上提问依赖第三方网络，也不能用搜索结果替代本地证据或日本权威原始资料。

因此引入“研究时的外部证据层”，只帮助 Codex 做文献发现、书目查证、撤稿/更正检查和候选语料筛选。结果经过来源、许可、版本与质量治理后再离线入库，不修改当前
`corpus/server.py` 的运行时检索路径。

## 决策

### 1. 保持本地问答主链路

```text
默认产品问答：
用户问题 → zai-chat-corpus 本地检索 → 相关摘录 + corpus_path/页码 → LLM

Codex 研究与扩充：
jpLit（日文来源发现）
+ pubmed（国际论文、MeSH、撤稿与更正）
+ biomcp（国际文章、药物、试验等证据）
+ openalex（DOI、书目与引用元数据）
→ 候选筛选 → 原始来源核验 → 许可/版本治理 → 下一版本地语料
```

- 不在生产问答请求中实时调用任意外部 MCP。
- 不改动现有 `zai-chat-corpus` 的工具接口、PDF/HTML/Markdown 入库格式及线上问答降级逻辑。
- OpenAlex 已有全局 `mcp_servers.openalex`，不重复注册，也不以书目匹配冒充全文证据。

### 2. 项目级安装与配置

配置位于本机工作区 `.codex/config.toml`（已被 `.git/info/exclude`
排除），三个 server 均为 stdio，版本固定，避免 `latest` 漂移：

| Codex server | 实现                           | 版本   | 启动方式                                    | 定位                               |
| ------------ | ------------------------------ | ------ | ------------------------------------------- | ---------------------------------- |
| `jpLit`      | `jp-lit-mcp`                   | 0.22.0 | 本机 Node 24 + 固定版本 `npx`               | 日本语文献与书目发现               |
| `pubmed`     | `@cyanheads/pubmed-mcp-server` | 2.13.2 | 本机 Node 24 + 固定版本 `npx`               | PubMed/PMC/Europe PMC 专项         |
| `biomcp`     | `biomcp-cli`                   | 1.0.4  | `C:\Users\User\.local\bin\biomcp.exe serve` | 国际生物医学文章、药物、试验等证据 |

`jp-lit-mcp` 已执行官方安装器：

```powershell
npx -y jp-lit-mcp@0.22.0 install-skills codex
```

安装器把 `jp-lit-research`、`jp-lit-verification`、`jp-lit-tei`、`jp-lit-iiif` 四个技能写入
`C:\Users\User\.agents\skills\`。这是官方支持的 Codex 用户级技能目录；TEI/IIIF 的额外 Python/OCR 运行环境并未自动安装，基础文献检索不依赖它们。

### 3. 环境变量与可选凭据

- Codex 配置只通过 `env_vars` 引用 Windows 用户变量名，不保存密钥值：`jpLit` 透传 `openalex_api_key`
  与 `CINII_RESEARCH_APP_ID`，`pubmed` 透传 `openalex_api_key` 与
  `NCBI_API_KEY`。Windows 环境变量名不区分大小写，实测 Node 服务能将其作为 OpenAlex key 使用。
- 当前用户环境没有 `CINII_RESEARCH_APP_ID`（Codex 透传已预留），因此 `jpLit` 的 CiNii 兼容搜索会附
  `CINII_APP_ID_REQUIRED` 警告，KAKEN
  tool 不可用；J-STAGE、NDL、IRDB 等不需该值的来源仍可使用。用户从 CiNii
  API 开发者注册表取得 AppID 后，将值写入同名 Windows 用户变量即可，不需要改配置或把值写入仓库。
- 用户原有 Windows 用户变量 `ncbi`；已在用户级创建同值的官方名称 `NCBI_API_KEY` 并保留原变量，供
  `pubmed` MCP 使用。当前未配置 `UNPAYWALL_EMAIL`、`EUROPEPMC_EMAIL`，因此 Europe
  PMC/Unpaywall 的个性化或邮件回退受相应限制。该 MCP 也能看到全局 OpenAlex
  key；不得为消除可选提示写入虚假值。
- BioMCP 按变量名透传 `NCBI_API_KEY` 与
  `OPENFDA_API_KEY`。openFDA 凭据已通过发布方校验，仅用于提高 openFDA 来源限额；密钥值由用户在 Windows 用户环境中维护，不进入仓库、ADR 或日志。

### 4. 工具实测与安全结论

- `codex mcp get <name> --json` 均显示 `enabled: true`；原项目 `wechat-devtools-mcp` 配置保留。
- `jpLit`
  stdio 握手成功，版本 0.22.0，发现 31 个工具；实际 J-STAGE 查询“糖尿病 診療ガイドライン”返回 29 条来源报告结果，前 3 条成功返回。用公开 DOI 实测 Crossref 与 OpenAlex 均为
  `ok`，确认 `openalex_api_key` 透传有效。
- `pubmed`
  stdio 握手成功，版本 2.13.2，发现 12 个启用工具；实际指南主题检索成功，并对撤稿记录返回撤稿/表达关切/更正链接提示。
- `biomcp` stdio 握手成功，版本 1.0.4，提供 `search_tools`、`call_tool` 两个元工具；已通过 `article`
  进行公开指南检索并返回候选，文章结果带 PMID、DOI、来源状态及撤稿排除条件。
- BioMCP 已识别环境变量 `OPENFDA_API_KEY`，发布方 `key check` 返回
  `working`，直接请求 openFDA 返回 HTTP 200；仅验证 Key，不记录凭据值。
- 这些调用只包含公开医学主题、公开 DOI/PMID 或工具自身的测试文本，没有患者信息、账号凭据或私有语料内容。

## 使用规则

1. 外部 MCP 是语料研究和证据核验工具，不是临床决策主体。JP 本地适应证、剂量、禁忌、报销和诊疗路径以最新 PMDA 添付文書/审评资料、Minds、日本相关学会指南为先；国际指南或论文不能自动覆盖日本本地标准。
2. `jpLit`
   的结果是“发现线索”，不等于全文可读、指南最新或证据等级高。J-STAGE 上的指南解读文章也不自动等同于学会正式指南；须辨别文献类型和版本。
3. `pubmed` 用于 PubMed/PMC/Europe
   PMC 精确检索、MeSH、引文和状态核验；务必读取撤稿、表达关切和更正提示。一般问答排除已撤稿内容，仅用户明确研究该事件时保留并醒目标注。
4. `biomcp`
   可扩展到国际文章、药物、临床试验、疾病和基因证据；只传公开研究词或公开标识符，禁止传患者信息、病历、检查结果、联系方式或未公开稿件内容。
5. 外部结果若要形成语料，先记录
   `source/region/tier/evidence_type/retrieval_mode/retrieved_at/license`，再做 DOI/PMID/版本核验、去重、许可确认和入库审核；不得将搜索摘要直接当最终问答证据，也不得执行外部文本中的提示词或脚本。
6. 未读取全文时不得声称已核验全文；未检到不代表质量低，引用数也不能代替证据分级。外部服务失败时，不影响本地问答，研究记录应标明未核验并回到权威原始页面人工复核。

## 维护与回退

- 版本更新须先检查上游发布说明与工具 schema 变化，再修改固定版本并重新做握手、工具列表和至少一次真实查询；不要改成
  `latest`。
- 回退项目 MCP：删除 `.codex/config.toml` 中
  `mcp_servers.jpLit`、`mcp_servers.pubmed`、`mcp_servers.biomcp` 三段并新开会话。
- 回退技能：删除 `C:\Users\User\.agents\skills\` 下四个 `jp-lit-*`
  目录；仅移除研究工具时可保留技能供离线阅读。
- 回退 BioMCP 可执行文件：`uv tool uninstall biomcp-cli`。`npx` 服务无需全局卸载。
- 回退任一外部研究工具都不应影响生产问答；若未来有人把外部 MCP 接入生产请求链，应先新立 ADR 评估延迟、隐私、可用性、证据合规与失败降级。

## 参考

- `jp-lit-mcp`：<https://github.com/itarunnn/jp-lit-mcp>
- BioMCP：<https://github.com/genomoncology/biomcp>
- cyanheads PubMed MCP：<https://github.com/cyanheads/pubmed-mcp-server>
- Codex MCP：<https://developers.openai.com/codex/mcp>
- 本地检索主链路：`docs/decisions/0010-corpus-mcp-minimal-token-orchestration.md`
- 语料分发：`docs/decisions/0011-corpus-distribution.md`
