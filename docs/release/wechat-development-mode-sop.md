# 微信小程序开发模式全流程 SOP

## 1. 适用范围

本文所指“开发模式”是普通小程序管理员自行开发、自行上传、自行提审和发布的模式，不是第三方平台代开发模式。

该模式无法通过官方 API 完成 100% 无人值守提审和发布：

- `miniprogram-ci` 可以预览和上传代码。
- 微信开发者工具 CLI 可以预览和上传代码。
- 公众平台的体验版设置、提交审核、审核确认和正式发布是人工操作。
- 官方 `submitAudit`、`release`、`grayRelease`、`revertCodeRelease`
  等接口只支持第三方平台代商家调用。

因此本项目的“全自动 SOP”定义为：

```text
自动完成准备、检查、构建、预览、上传、证据和提审材料
→ 人工完成体验验收
→ 人工提交审核
→ 人工确认审核结果
→ 人工发布或回退
```

每一步都通过本地状态机记录，避免无记录的口头发布。

## 2. 官方能力矩阵

| 能力         | 标准开发模式   | 官方工具或 API                            | 本项目处理              |
| ------------ | -------------- | ----------------------------------------- | ----------------------- |
| 本地构建     | 支持           | Taro CLI                                  | 自动                    |
| 预览二维码   | 支持           | `miniprogram-ci.preview`                  | 自动                    |
| 上传开发版   | 支持           | `miniprogram-ci.upload`                   | 自动                    |
| 构建 npm     | 支持           | `miniprogram-ci.packNpm`                  | Taro 已打包，不重复执行 |
| 获取编译结果 | 支持           | `miniprogram-ci.getCompiledResult`        | 自动                    |
| 代码质量报告 | 支持           | `miniprogram-ci.checkCodeQuality`         | 自动                    |
| SourceMap    | 支持           | `miniprogram-ci.getDevSourceMap`          | 可选自动                |
| 设置体验版   | 人工           | 微信公众平台                              | 人工                    |
| 提交审核     | 人工           | 微信公众平台                              | 人工                    |
| 查询审核状态 | 第三方平台 API | `getLatestAuditStatus` / `getAuditStatus` | 标准模式人工查看        |
| 全量发布     | 人工           | 微信公众平台                              | 人工                    |
| 分阶段发布   | 人工           | 微信公众平台                              | 人工                    |
| 版本回退     | 人工           | 微信公众平台                              | 人工                    |
| 上传密钥管理 | 人工           | 公众平台开发设置                          | 一次性配置              |

第三方平台模式可用但当前不采用的 API：

- `commit`：上传代开发代码并生成体验版；
- `submitAudit`：提交代码审核；
- `getAuditStatus` / `getLatestAuditStatus`：查询审核状态；
- `release`：全量发布；
- `grayRelease`：分阶段发布；
- `revertGrayRelease`：取消分阶段发布；
- `revertCodeRelease`：版本回退；
- `getVersionInfo`：查询体验版和线上版；
- `getCodePrivacyInfo`：查询隐私接口检测；
- `getCodePage`：查询已上传页面；
- `getCategory`：查询提审类目；
- `uploadMediaToCodeAudit`：上传截图或录屏；
- `undoAudit`：撤回审核；
- `speedupCodeAudit`：加急审核。

以上接口的共同前提是服务商持有已授权小程序的 `authorizer_access_token`，普通小程序的 `access_token`
不能满足其适用范围。

## 3. 本地自动 SOP

环境体检：

```powershell
pnpm sop:doctor
```

生成并预览：

```powershell
pnpm sop:preview
```

上传并生成提审材料：

```powershell
pnpm sop:upload
```

查看当前阶段：

```powershell
pnpm sop:status
```

人工阶段确认：

```powershell
pnpm sop:stage -- experience-verified --note "体验成员已完成真机验收"
pnpm sop:stage -- submitted --note "审核单号 1234567"
pnpm sop:stage -- approved --note "审核通过"
pnpm sop:stage -- released --note "已全量发布"
```

审核驳回或回退：

```powershell
pnpm sop:stage -- rejected --note "驳回原因摘要"
pnpm sop:stage -- rolled-back --note "回退原因和版本"
```

重新生成提审材料：

```powershell
pnpm sop:packet
```

自动证据位于 `.release/weapp/`：

- `release-manifest.json`：版本、Git、API origin、文件数量和 SHA256；
- `quality-report.json`：微信代码质量报告；
- `compiled-result.zip`：最终上传包；
- `preview.png`：预览二维码；
- `upload-result.json`：上传结果和分包信息；
- `review-packet.md`：提审材料；
- `release-stage.json`：当前人工/自动阶段。

## 4. 必须准备的资料清单

账号与权限：

- [ ] 小程序管理员或运营者权限。
- [ ] 代码上传密钥已在公众平台生成。
- [ ] 代码上传 IP 白名单已配置。
- [ ] 发布 runner 固定公网出口 IP。
- [ ] 体验成员微信号列表。
- [ ] 审核人和发布人。

服务端和域名：

- [ ] 生产 API HTTPS origin。
- [ ] `GET /api/v1/health` 可从公网访问并返回 200。
- [ ] PostgreSQL、后端进程和环境变量已部署。
- [ ] 微信后台已配置 request、socket、uploadFile、downloadFile 合法域名。
- [ ] HTTPS 证书、DNS 和备案有效。
- [ ] `WX_APP_ID`、`WX_APP_SECRET`、`JWT_SECRET` 已写入后端安全环境。
- [ ] Context7 服务密钥只存在于后端。

审核材料：

- [ ] 一级、二级和可选三级服务类目。
- [ ] 提审页面路径和页面标题。
- [ ] 版本功能说明。
- [ ] 用户隐私保护指引。
- [ ] UGC 场景类型和内容安全机制。
- [ ] 页面截图和必要录屏。
- [ ] 如需登录，准备审核测试账号或可复现测试路径。

人工操作：

- [ ] 微信扫码登录。
- [ ] 手机号、验证码、MFA 或管理员确认。
- [ ] 公众平台体验版设置。
- [ ] 提交审核。
- [ ] 处理审核驳回。
- [ ] 全量或分阶段发布。
- [ ] 必要时执行版本回退。

## 5. 安全约束

- 不要在聊天中发送微信密码、公众平台密码、验证码或 AppSecret。
- 登录阶段优先使用扫码或浏览器人工接管。
- 如果必须输入账号信息，由用户在受控浏览器窗口内自行输入。
- 代码上传密钥只保存在仓库外的受控目录和 GitHub Environment Secret。
- AppSecret、JWT 密钥和模型供应商密钥只保存在后端部署环境。
- 不得在日志、截图、发布记录和制品中输出 token、cookie、私钥或用户消息正文。

## 6. 如果要求真正无人值守

当前标准开发模式无法做到。需要评估第三方平台模式，并额外准备：

- 第三方平台账号和权限集 18；
- 小程序授权关系；
- 授权方 AppID；
- 第三方平台消息与事件接收 URL；
- `component_verify_ticket`、`component_access_token`、`authorizer_access_token`；
- 代码模板库或 `directCommit` 模式；
- 审核任务持久化、回调验签、重试和幂等；
- 发布审批、灰度和回退策略。

在完成上述架构升级前，不应实现基于浏览器密码登录或屏幕抓取的“伪全自动发布”作为正式生产方案。
