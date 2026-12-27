# 微信小程序发布闭环

本流程面向当前单主体微信小程序。自动化的终点是上传开发版；体验版确认、提交审核和正式发布仍在微信公众平台完成。

## 1. 能力边界

- `miniprogram-ci` 支持预览、上传、构建 npm、代码质量检查和源码映射获取。
- `miniprogram-ci` 不提供设置体验版、提交审核或发布的命令。
- 微信官方的 `submitAudit`、`release`、`grayRelease` 和 `revertCodeRelease`
  接口仅支持第三方平台代小程序调用。
- 如需完全无人值守提审和发布，必须升级为第三方平台模式，不能只修改当前 CI 配置。

## 2. 账号准备

1. 小程序管理员进入「微信公众平台 → 管理 → 开发管理 → 开发设置 → 小程序代码上传」。
2. 生成「代码上传密钥」并立即保存到密码管理器。
3. 配置发布 runner 的固定公网出口 IP 白名单。
4. 在公众平台配置生产 API 的 request、socket、uploadFile 和 downloadFile 合法域名。
5. 添加覆盖 AI 聊天功能的已审核服务类目，准备用户隐私保护指引和 UGC 内容安全说明。

代码上传密钥只允许通过 `WECHAT_CI_PRIVATE_KEY` 环境变量或本机 `WECHAT_CI_PRIVATE_KEY_PATH`
提供。禁止写入：

- 任何 `TARO_APP_*` 变量；
- `project.config.json`；
- Git、构建日志或上传制品；
- 聊天消息、截图和文档。

## 3. 本地配置

```powershell
Copy-Item .env.release.example .env.release.local
```

至少填写：

```dotenv
TARO_APP_ID=wx0b7d4bcc943343c6
TARO_APP_API_BASE_URL=https://api.example-production-domain.com
```

提审材料字段（`pnpm sop:packet` 生成 `review-packet.md`
时自动填充，缺失标记为待填写；也可用同名环境变量在 CI 中覆盖）：

```dotenv
RELEASE_REVIEW_CATEGORY_L1=
RELEASE_REVIEW_CATEGORY_L2=
RELEASE_REVIEW_CATEGORY_L3=
RELEASE_REVIEW_PAGE_PATH=
RELEASE_REVIEW_PAGE_TITLE=
RELEASE_REVIEW_VERSION_DESC=
RELEASE_REVIEW_UGC_SCENE=
RELEASE_REVIEW_UGC_SAFETY=
RELEASE_REVIEW_PRIVACY_VERSION=
RELEASE_REVIEW_EVIDENCE_PATHS=
RELEASE_REVIEW_TEST_ACCOUNT=
```

预检会拒绝 HTTP、localhost、私网 IP、非 443 端口、带路径或查询参数的 URL，以及
`.local`、`.example.com`、`.your-domain.com` 等占位域名。

私钥通过当前 PowerShell 会话提供：

```powershell
$env:WECHAT_CI_PRIVATE_KEY_PATH = 'C:\secure\private.wx0b7d4bcc943343c6.key'
```

CI 使用 GitHub Environment Secret：

- Environment：`wechat-release`
- Secret：`WECHAT_CI_PRIVATE_KEY`
- Variable：`WECHAT_APP_ID`
- Variable：`TARO_APP_API_BASE_URL`
- Variables：`WECHAT_CI_ROBOT`、`WECHAT_CI_THREADS`、`WECHAT_CI_FETCH_SOURCE_MAP`

## 4. 命令

入口分两层，日常发版只使用第一层：

- **canonical（本地发版唯一入口）**：`release:all` 与 `sop:*`，统一走
  `scripts/release/sop.mjs`——含 doctor 环境体检、质量门禁和 `.release/weapp/release-stage.json`
  状态机。
- **底层/CI 入口**：`release:preview`、`release:upload`（`scripts/release/run.mjs`）、
  `release:preflight`、`build:weapp:release`、`release:verify`。它们不写状态机、不跑 doctor，仅供
  `.github/workflows/ci.yml` 的 `workflow_dispatch` 与排障使用；本地不要用它们代替
  `sop:*`，否则会绕过体检与阶段记录。

一键发版（质量门禁 → doctor → 构建 → 上传开发版 → 提审材料）：

```powershell
pnpm release:all
pnpm release:all -- --dry-run   # 本地演练，不联网上传
```

`--allow-dirty` 只用于本地预览或诊断。正式上传必须从干净提交执行。

分步（同一状态机）：

```powershell
pnpm sop:doctor         # 环境体检
pnpm sop:preview        # 预览二维码
pnpm sop:upload         # 上传开发版 + 生成提审材料
pnpm sop:status         # 状态机与下一步
pnpm sop:stage -- <stage> --note "..."   # 人工节点打卡
pnpm sop:packet         # 重新生成提审材料
```

## 5. 发布状态机

```text
prepared
  → built
  → preview-generated
  → uploaded
  → experience-verified
  → submitted
  → approved | rejected
  → released | rolled-back
```

以下信息必须进入发布记录：

- Git commit、分支和 release version；
- 生产 API origin；
- `release-manifest.json` 中的产物 SHA256；
- `upload-result.json` 和分包大小；
- 上传 robot；
- 体验验收人与时间；
- 审核单号、审核状态和驳回原因；
- 正式发布或回滚时间。

`.release/weapp/` 是本地和 CI 发布证据目录，不进入 Git。

## 6. 公众平台人工步骤

1. 在「版本管理 → 开发版本」中找到 robot、版本号和备注匹配的开发版。
2. 选择该版本设为体验版。
3. 使用体验成员完成登录、消息发送、历史回读、SSE、tabbar 和安全区验收。
4. 提交审核，填写类目、页面路径、截图/录屏、版本说明、隐私与 UGC 声明； `sop:upload`/`release:all`
   已生成 `.release/weapp/review-packet.md`，其中提审字段由 `.env.release.local` 的
   `RELEASE_REVIEW_*` 自动填充。
5. 审核通过后选择全量发布或分阶段发布。
6. 发布后执行线上冒烟，并持续观察接口错误、登录失败、审核反馈和用户反馈。

## 7. 回退

发布前必须确认上一线上版本可回退。出现以下情况立即停止或回退：

- 登录或消息主链路不可用；
- HTTPS、合法域名或证书异常；
- 小程序启动失败或页面白屏；
- 审核类目、隐私声明或 UGC 内容安全不符合要求；
- 包体、性能或安全问题阻断核心体验。

标准小程序在公众平台执行回退。第三方平台模式可使用
`revertCodeRelease`，但仍需保留人工审批和事故记录。

## 8. 常见错误

- `TARO_APP_API_BASE_URL is required`：没有 `.env.release.local` 或变量名为空。
- `API URL must not use a placeholder hostname`：仍在使用示例域名。
- `Release requires a clean Git worktree`：有未提交修改。
- `miniprogram-ci is not installed`：执行 `pnpm install`。
- `ip not in whitelist`：runner 出口 IP 与公众平台白名单不一致。
- `invalid ip`：上传密钥需要重新配置白名单或密钥已重置。
- `compile error`：先运行普通构建和完整质量门禁，不要反复重试上传。
