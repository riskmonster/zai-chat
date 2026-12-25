# MCP 文献 sidecar

镜像引入的两个开源 MCP server，供 `backend/config/tools/literature/` 的 `kind: remote_mcp`
工具声明经 compose 内网调用。

| 目录            | 上游仓库                           | 传输                                                                                              | 端口 | 说明                                         |
| --------------- | ---------------------------------- | ------------------------------------------------------------------------------------------------- | ---- | -------------------------------------------- |
| `jstage/`       | Groshan67/jstage-mcp-server        | streamable-HTTP `POST /mcp`                                                                       | 3011 | J-STAGE 文献/期刊/卷期/摘要抓取，免 key      |
| `pubmed-cinii/` | masa061580/pubmed_cinii_mcp_server | streamable-HTTP `POST /mcp/`（上游为 SSE，本地副本改为 streamable-http 以对齐 remote_mcp client） | 8000 | PubMed 搜索/详情/PMC 全文 + CiNii 日本語文献 |

## 环境变量（compose 部署时在 deploy/.env 配置）

- `NCBI_API_KEY` / `NCBI_EMAIL`：PubMed 可选加速（无 key 3 req/s）
- `CINII_APP_ID`：CiNii Research 必需，<https://support.nii.ac.jp/ja/cinii/api/developer> 免费申请

后端工具 endpoint 默认
`http://jstage-mcp:3011/mcp`、`http://pubmed-cinii-mcp:8000/mcp/`；本地开发可用
`backend/config/tools/literature/*.local.yaml`（gitignored）覆盖为
`http://127.0.0.1:3011/mcp`、`http://127.0.0.1:8000/mcp/`。

## 本地验证

```bash
cd deploy/mcp-servers/jstage && npm ci && npm run build
MCP_TRANSPORT_TYPE=http PORT=3011 node build/index.js

cd deploy/mcp-servers/pubmed-cinii && pip install -r requirements.txt
python pubmed_mcp_server.py   # HOST=0.0.0.0 PORT=8000
```
