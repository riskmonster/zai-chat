# 生产服务器部署

## 配置

非敏感目标配置位于 `deploy/production.json`。root 密码不进入仓库，保存在 Windows 凭据管理器的
`zai-chat-prod-ssh` 项中。

生产环境文件为服务器上的 `/opt/zai-chat/deploy/backend.env.production`，不得提交到 Git。

微信 AppSecret 通过安全提示写入服务器，不把明文放进聊天或仓库：

```powershell
.\deploy\set-wechat-secret.ps1
```

Context7 API key 通过标准输入传给服务器上的配置更新脚本，不进入命令行参数或 Git：

```powershell
$secret | ssh root@host "python3 /opt/zai-chat/deploy/update-context7-secret.py /opt/zai-chat/deploy/backend.env.production"
```

## 服务器目录

```text
/opt/zai-chat/
├── backend/
├── deploy/
│   ├── backend.env.production
│   ├── docker-compose.production.yml
│   └── nginx-flumenflow-api.conf
└── backups/
```

## 部署

推荐使用仓库脚本（自动 tar 同步、清理僵尸 compose 进程、45 分钟构建超时、健康检查后自动清理悬空镜像/停止容器/>24h 构建缓存）：

```bash
pnpm deploy:backend          # 完整部署
pnpm deploy:backend -- --sync-only   # 仅同步代码
pnpm deploy:backend -- --skip-corpus-sync   # 语料卷已预热并校验后跳过 OSS 同步
```

服务器上手动构建（语料分发见下节）：

```bash
cd /opt/zai-chat
docker compose \
  --env-file deploy/backend.env.production \
  -f deploy/docker-compose.production.yml \
  build
docker compose \
  --env-file deploy/backend.env.production \
  -f deploy/docker-compose.production.yml \
  run --rm --build corpus-sync
docker compose \
  --env-file deploy/backend.env.production \
  -f deploy/docker-compose.production.yml \
  up -d
```

## 语料库分发（ADR-0011）

`backend/shared_documents`（约 1.6GB）不进代码部署包、不进镜像。分发链路：

1. **Manifest**：`app/domains/rag_document/corpus-manifest.json` 随代码打包，登记每个语料文件的
   `path + sha256 + size`（792 个文件）。语料变更后在 `backend/` 下重新生成：

   ```bash
   .venv/Scripts/python.exe -m app.domains.rag_document.distribution manifest
   ```

2. **上传 OSS**（一次性/语料更新时，本机执行，需 OSS 写权限 AK）：

   ```bash
   set OSS_BUCKET=... && set OSS_ENDPOINT=... && set OSS_ACCESS_KEY_ID=... && set OSS_ACCESS_KEY_SECRET=...
   .venv/Scripts/python.exe -m app.domains.rag_document.distribution push
   ```

   对象键为 `<OSS_CORPUS_PREFIX><corpus_path>`（默认
   `corpus/`），私有 bucket 通过 V1 签名 URL 读写。

3. **服务器物化**：`deploy-backend.mjs` 在 `up -d` 前自动执行
   `docker compose run --rm --build corpus-sync`——按 manifest 校验 `zai-chat-corpus`
   卷内文件（size+sha256），缺失/不一致的从 OSS 增量下载，api/worker 以只读方式挂载该卷到
   `/app/shared_documents`。

   校验全量命中时不发起任何网络请求，也不要求 OSS 凭据；仅当存在缺失/过期文件时才读取
   `OSS_*`。语料 manifest 未变更的常规发版无需配置 OSS。

服务器 `backend.env.production` 仅在语料 manifest 变更、需要增量下载时才需配置
`OSS_BUCKET`、`OSS_ENDPOINT`、`OSS_ACCESS_KEY_ID`、`OSS_ACCESS_KEY_SECRET`
（建议只读 AK 供 sync；push 用另行持有的写 AK 在本机执行）。未配置时若语料卷缺文件，`corpus-sync`
会以 `missing OSS env vars` 明确失败——此时应先在本机 `distribution push`
上传语料并补齐服务器凭据，或人工把语料同步进卷后用 `--skip-corpus-sync` 部署。

Nginx 必须在现有 `flumenflow.net` server block 中加入 `/api/` 反代，然后执行：

```bash
nginx -t
systemctl reload nginx
curl -fsS https://flumenflow.net/api/v1/health
```

### 回退

修改 Nginx 前先复制配置到 `/root/zai-chat-deploy-backups/`。后端回退使用上一个 Git
commit 重新构建；数据库迁移只做向前迁移，涉及破坏性迁移前必须先备份 PostgreSQL volume。
