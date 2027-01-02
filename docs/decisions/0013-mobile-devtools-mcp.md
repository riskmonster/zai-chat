# ADR-0013：微信小程序开发 MCP 采用与边界

状态：已配置（官方能力为主，WaterTian 为项目级增强；Taroify MCP 与真机 E2E 暂缓）日期：2027-01-02

## 背景

项目以微信小程序为唯一第一目标，已有腾讯官方 `wechatide-skill`
v0.4.2、微信开发者工具 2.02.0、发版 SOP 和模拟器验收流程。调研对象需要能改善真实小程序运行时反馈，而不是仅提供 Web、React
Native 或原生 Android/iOS 的通用建议。

## 决策

### 1. 腾讯官方能力：主链路

- 保留并优先使用项目级 `.agents/skills/wechatide-skill`。
- 官方开发者工具内建 MCP 以全局 Codex server 名 `wechat-devtools` 配置，底层为
  `wechatide mcp --token=...`。独立 Token 仅保存在用户级 `~/.codex/config.toml`，不入库。
- 当前 `wechatide mcp` 已能连接本机 WechatIDE；首次以新 MCP 客户端身份初始化返回
  `Client authorization pending`，需用户在开发者工具界面允许一次。该问题属于设备授权，不是代码配置错误。

### 2. WaterTian `wechat-devtools-mcp`：项目级增强

- 全局 uv tool 安装 `wechat-devtools-mcp==0.9.40`；执行文件为
  `~/.local/bin/wechat-devtools-mcp.exe`。
- 项目本地文件 `.codex/config.toml` 配置 server 名 `wechat-devtools-mcp`，与官方 `wechat-devtools`
  区分；该文件含本机绝对路径，加入 `.git/info/exclude`，不提交 Git。
- 环境：官方 `cli.bat`、项目根目录、`WECHAT_CDP_PORT=9333`、显式
  `NODE_PATH=D:\DevTools\Runtimes\nodejs\node.exe`（以本机实际路径为准）。
- 将官方标签 `v0.9.40` 的 `.agents/skills/wechat-devtools` 原样复制到项目
  `.agents/skills/wechat-devtools`（`.agents/` 已由仓库忽略），用于任务级 SOP。
- 已验证初始化成功并暴露 7 个聚合工具：`wechat_ide`、`wechat_build`、
  `wechat_automator`、`wechat_inspector`、`wechat_screenshot`、`wechat_navigate`、
  `wechat_file`。状态检查确认 CLI、服务端口和项目有效；配置 Node 路径后可用。
- 仅补充官方能力不足的长图拼接、CDP 历史日志和任务级巡检，不并发驱动同一模拟器，不自动上传或部署。

### 3. Taroify MCP：不安装

- 实测 Context7 解析到 `/taroify/taroify`，来源信誉 High，约 2185 个代码片段，并成功返回精确
  `v1.0.6` 的 Button、Field、Form 官方文档与示例。
- `@taroify/mcp` 仅约 8 Stars、周下载约 224、无正式 Release、最后推送 2026-07-23，且只做文档检索。
- 现有 Context7 已覆盖需求，不增加重复 MCP。

### 4. 真机 E2E：暂缓

- Mobile Next `mobile-mcp`
  与 Maestro 面向 Android/iOS 容器黑盒自动化，不理解 WXML、Taro 页面栈或微信组件树，且需要额外 SDK/设备/测试账号。
- 当前没有必须引入的真实 Android
  E2E 需求；未来出现登录、消息、SSE、分享等关键链路真机回归目标时再评估。

## 安全与回退

- MCP Token、微信登录态、云环境信息不得出现在仓库、日志或聊天输出。
- 上传、发布、云函数部署、清缓存及其他破坏性操作必须显式确认并遵守发版 SOP。
- 回退官方 MCP：`codex mcp remove wechat-devtools`。
- 回退 WaterTian：移除项目 `.codex/config.toml` 配置与 `.agents/skills/wechat-devtools`，需要时执行
  `uv tool uninstall wechat-devtools-mcp`。
