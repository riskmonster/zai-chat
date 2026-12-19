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
```

服务器上手动构建：

```bash
cd /opt/zai-chat
docker compose \
  --env-file deploy/backend.env.production \
  -f deploy/docker-compose.production.yml \
  up -d --build
```

Nginx 必须在现有 `flumenflow.net` server block 中加入 `/api/` 反代，然后执行：

```bash
nginx -t
systemctl reload nginx
curl -fsS https://flumenflow.net/api/v1/health
```

### 回退

修改 Nginx 前先复制配置到 `/root/zai-chat-deploy-backups/`。后端回退使用上一个 Git
commit 重新构建；数据库迁移只做向前迁移，涉及破坏性迁移前必须先备份 PostgreSQL volume。
