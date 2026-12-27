---
name: release
description: >-
  zai-chat 前后端生产发版一体化 SOP：本地提交 → 后端阿里云部署（deploy:backend， 含 corpus-sync
  语料卷物化）→ 微信小程序上传开发版（release:all / sop:* 状态机） →
  公众平台人工节点。当用户说「发版」「发生产」「部署」「release:all」「deploy:backend」
  「sop:upload」「按 SOP 发版」或要求把改动发布到生产时使用。只查状态用 sop:status， 只部署后端用
  deploy:backend，只有小程序上传用 release:all / sop:upload。
---

# zai-chat 前后端发版 SOP

事实源：`AGENTS.md`
发版 SOP 节、`deploy/README.md`、`docs/release/wechat-release.md`。本 skill 是执行编排与踩坑备忘，命令细节以仓库脚本为准。

## 入口边界（先分清，再动手）

| 命令                                                                             | 用途                                                                     | 写状态机             |
| -------------------------------------------------------------------------------- | ------------------------------------------------------------------------ | -------------------- |
| `pnpm release:all`                                                               | 小程序发版唯一入口：质量门禁 → sop:doctor → 构建 → 上传开发版 → 提审材料 | 是                   |
| `pnpm sop:doctor/preview/upload/status/stage/packet`                             | 小程序发版分步入口（同一 sop.mjs）                                       | 是                   |
| `pnpm deploy:backend`                                                            | 后端同步 + 服务器 compose 重建 + 健康检查                                | 否（后端无状态机）   |
| `pnpm release:preflight/preview/upload`、`build:weapp:release`、`release:verify` | CI workflow 与排障用的底层入口                                           | 否，**本地发版勿用** |

## 标准流程

### 0. 前置

- `git status` 干净；正式上传要求 clean worktree（`--allow-dirty` 仅限本地诊断）。
- 判定范围：`git log`/`git diff` 确认本次是否含 `backend/`、`deploy/`、`docs/api/`
  变更——有则必须先走后端部署（小程序依赖的新 API 要先上线）。
- Windows 一律 `pnpm.cmd`；长任务放后台并轮询输出，重启类 CLI 不与其他命令并发。

### 1. 后端（仅当 backend/deploy 有变更，或用户要求）

```bash
cd backend && ./.venv/Scripts/python.exe -m pytest tests/unit tests/contract -q
./.venv/Scripts/python.exe -m ruff check app tests alembic
./.venv/Scripts/pyright.exe --pythonpath ./.venv/Scripts/python.exe
cd .. && pnpm.cmd deploy:backend
```

- 脚本流程：tar 镜像同步 `backend/`+`deploy/`（排除 `.env`/`.venv`/密钥/env.production）→ 服务器
  `compose build` → `run --rm --build corpus-sync` → `up -d` → 公网健康检查
  `https://flumenflow.net/api/v1/health`（30×10s）。
- **corpus-sync 机制**：`corpus-tools` profile 的一次性服务，按
  `app/domains/rag_document/corpus-manifest.json` 校验 `zai-chat-corpus`
  卷（size+sha256）。全量命中时零网络、**不需要 OSS 凭据**；仅 manifest 变更需增量下载时才要求服务器
  `backend.env.production` 配 `OSS_BUCKET/ENDPOINT/ ACCESS_KEY_ID/ACCESS_KEY_SECRET`（只读 AK）。
- `--skip-corpus-sync`
  只在卷已按 manifest 校验完整时使用；用前先在服务器跑全量 sha256 校验（方法见踩坑记录），不得当常规手段。
- `--sync-only` 仅同步代码；`--skip-health` 仅排障。
- 数据库迁移由 api 容器启动时 `alembic upgrade heads`
  自动执行，只向前兼容；破坏性迁移前先备份 postgres volume（命令见 `deploy/README.md`）。

### 2. 小程序

```bash
pnpm.cmd release:all
```

内部顺序：`format:check → contract:check → typecheck → lint → test:run` → `sop:doctor`（私钥/GitHub
Env/后端健康/tools 探测）→ release 构建 + 产物 SHA256 manifest → `miniprogram-ci` 上传开发版 → 生成
`.release/weapp/review-packet.md`。版本号 = `package.json version-commit8`。

本地演练：`pnpm release:all -- --dry-run`（不联网、不跑门禁）。

### 3. 人工节点（miniprogram-ci 不支持提审，必须人工）

1. 公众平台「版本管理」把本次开发版设为体验版；
2. 体验成员扫码验收（登录/消息/SSE/tabbar/安全区）→
   `pnpm sop:stage -- experience-verified --note "..."`；
3. 按 `.release/weapp/review-packet.md` 填类目/隐私/UGC 声明并提交审核 → `sop:stage -- submitted`；
4. `approved` → 公众平台全量/分阶段发布 → `sop:stage -- released`； `rejected` → 修复后重新
   `release:all`，勿重复传同一错误版本。

随时 `pnpm sop:status` 查看状态机与下一步。

## 踩坑记录（均已在代码/文档固化，复发时先查这里）

- **corpus-sync 跑旧镜像**：profile 服务不被 `compose build` 构建，必须
  `run --rm --build`（已固化在 deploy-backend.mjs）。手动执行时同样要带 `--build`。
- **OSS 凭据缺失误报**：sync 已改为懒加载——卷命中 manifest 时不读 `OSS_*`；若报
  `missing OSS env vars` 说明确有文件缺失/过期，须补凭据或人工同步卷，不是配置错误。
- **miniprogram-ci 句柄不退出**：sop.mjs 在 main 结束后显式
  `process.exit`；若自写调用方复现卡住，照此处理。
- **服务器镜像同步是 mirror 语义**：tar 解包会删除服务器端多余文件；
  `backend.env.production`、`shared_documents`
  等靠 exclude/白名单保护，新增服务器本地产物时必须同步更新 `syncExcludes` 与 mirror 迁移清单。
- **私钥必须在仓库外**：`WECHAT_CI_PRIVATE_KEY_PATH` 指向仓库内会被 doctor 拒绝；仓库内出现 `*.key`
  直接 blocker。
- **上传密钥 IP 白名单**：`ip not in whitelist`/`invalid ip` = runner 出口 IP 与公众平台不一致，用
  `sop:doctor` 输出的 egressIp 核对。
- **质量报告**：仅 `PACKAGE_SIZE_LIMIT` 失败阻断上传；其余 advisory 只警告。
- **后端部署顺序**：先后端后小程序。反过来会让新版小程序打到旧 API。

## 回滚

- 后端：`git checkout <上一个稳定 commit>` 后 `pnpm deploy:backend`；Nginx 变更先备份
  `/root/zai-chat-deploy-backups/` 再 `nginx -t && reload`。
- 小程序：公众平台把上一线上版本重新发布；标准模式无 API 回退。
- 数据库迁移只向前，回滚代码前确认新迁移对旧代码兼容。

## 验证清单

- [ ] `pnpm sop:status` 显示 `uploaded`（或更后阶段）
- [ ] 后端 `https://flumenflow.net/api/v1/health` 200
- [ ] `.release/weapp/review-packet.md` 已生成且 `RELEASE_REVIEW_*` 无「待填写」
- [ ] 服务器 `docker compose ... ps` 中 api/worker healthy
