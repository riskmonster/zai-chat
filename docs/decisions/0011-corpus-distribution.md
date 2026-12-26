# ADR-0011：语料库分发方案（shared_documents 托管与服务器物化）

状态：已实施（方案 C：阿里云 OSS + manifest 增量物化）日期：2026-12-26

## 背景

`backend/shared_documents/`（1.6GB，1391 文件，792 个登记语料文件）是 literature 技能的唯一事实源。当前部署链路（`scripts/deploy-backend.mjs`
tar|ssh + `docker-compose.production.yml`
绑定挂载）已把它纳入每次部署包——1.6GB 随每次发版全量传输，且语料更新与代码发版强耦合。

约束事实：

- corpus MCP 全链路（`registry`/`ranking`/`excerpt`/`render`/`parsers`）只消费
  **本地可 seek 的文件路径**（`corpus_root()/rel` → `Path` →
  pymupdf4llm/markdownify）。代码层不存在也不应引入「直接读网络地址」的解析路径。
- 文件大小分布：仅 1 个文件 >100MB（`医学免疫学-第7版` PDF，259MB），其余均 <50MB。
- 注册表元数据（`app/domains/rag_document/*.meta.yaml`、`index.json`、`mirror.yaml`）体积小、与代码强耦合，**留在主代码库**，不随语料分发。
- 服务器为阿里云 ECS（`/opt/zai-chat`），compose 已将 `../backend/shared_documents` 只读挂载至
  `/app/shared_documents`。

## 方案对比

### A. GitHub 私有仓库 + Git LFS（用户提议）

- 语料入独立私有 repo，>100MB 文件走 LFS；服务器侧 `git clone` + `git lfs pull` 到
  `/opt/zai-chat/backend/shared_documents`（或独立 `CORPUS_ROOT` 目录）。
- 应用代码零改动：本地路径契约不变，compose 挂载不变。
- 优点：语料有版本史、增量拉取（服务器保留 .git，二次部署只传 delta）、与代码仓库解耦。
- 缺点：
  - LFS 配额：免费档 1GB 存储/1GB 月流量，1.6GB 需付费 Data Pack（$5/月/50GB）。
  - 首次 clone ~1.6GB；GitHub 对 >1GB 仓库不友好（软限制）。
  - 服务器需配置 GitHub 凭据（deploy key 或 PAT），凭据落服务器。
  - **版权风险**：语料含商业医学教材 PDF，上传至任何第三方托管（含私有仓库）仍受版权约束，需确认持有分发权利。

### B. GitHub Release Assets

- 语料打包为 tar.zst 分卷（单文件 <2GB 上限），挂到私有 repo 的 Release；服务器用 token 下载解压。
- 优点：无需 LFS 配额；asset 不可变，适合「按版本快照」分发。
- 缺点：无增量（每次更新全量下载）；分卷管理繁琐；私有 repo asset 下载需
  `Accept: application/octet-stream` + token，脚本复杂度高于 A。

### C. 对象存储（阿里云 OSS，本账号已有）

- 语料上传 OSS bucket（建议私有 + 自定义域名/CDN），仓库内维护
  `corpus-manifest.json`（版本号 + 文件清单 sha256 + 总大小）；服务器 init/ 部署脚本按 manifest 增量下载到
  `CORPUS_ROOT`（可用 docker named volume）。
- 优点：增量同步、成本低（OSS 按量极少）、与阿里云部署同域无跨境问题、不引入 GitHub 凭据；manifest 校验防半包。
- 缺点：需要一次性上传脚本与 manifest 生成；版本语义需自建（git tag 对应）。

### D. 维持现状（tar|ssh 全量）

- 已实施，零新增组件；缺点是每次发版 1.6GB 全量传输、语料更新必须走发版。

## 推荐

**C（OSS + manifest）为首选**，A 为用户指定 GitHub 时的可行次选。

理由：

1. 代码契约不变是硬约束——任何方案都只改「provisioning 层」，应用代码继续消费本地
   `CORPUS_ROOT`，不存在「代码引用网络地址」的改造。
2. 语料 1.6GB 的正确分发模式是对象存储 + 清单增量同步，而非 git/LFS（git 对大二进制非增量友好，LFS 计费与带宽配额不匹配此规模）。
3. 若坚持 GitHub：选 A（私有 repo + LFS + 服务器 git lfs pull），先确认版权与 LFS 配额，再实施。

## 若选 A 的实施要点（备查）

1. 新建私有 repo `corpus`，`.gitattributes` 声明 `*.pdf filter=lfs`；仅迁移 `shared_documents/`
   正文，`_quarantine/`、`_derived/`、本地工作文件不入库（或单独 ignore）。
2. 服务器：`git clone` 到 `/opt/zai-chat/corpus`（或直接
   `/opt/zai-chat/backend/shared_documents`），deploy key 只读授权； `deploy-backend.mjs`
   在 sync 后追加 `git -C <dir> pull --ff-only && git lfs pull`。
3. compose 挂载路径相应调整（若 clone 到独立目录，改 `CORPUS_ROOT` env 指向）。
4. `index.json`/`index.yaml` 的 `corpus_root` 已固定为
   `/app/shared_documents`，与容器内挂载点一致，无需再改。
5. 风险：LFS 配额、私有 repo 可见性、教材版权。

## 影响面

- 应用代码：零改动（本地路径契约不变）。
- 部署：`deploy-backend.mjs` syncExcludes 需按方案回退/调整；compose 挂载与 `CORPUS_ROOT`
  env 按物化目录对齐。
- 测试：provisioning 脚本属部署层，无单测要求；可加 manifest 校验的 integration 冒烟（可选）。
