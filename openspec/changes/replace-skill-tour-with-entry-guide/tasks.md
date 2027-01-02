# Tasks

## 1. 后端引导契约

- [x] 1.1 用 `GuideSpec/GuideStepSpec` 替换 `TourStepSpec`，在 `/skills` 输出 `guide`
      并同步 literature `skill.yaml`；由 prompt catalog 单元/契约测试与 `pyright` 验证
- [x] 1.2 更新 `docs/api/openapi.yaml` 并重新生成前端类型，运行 `pnpm contract:check` 验证字段一致
- [x] 1.3 增加技能目录集成断言，验证 `literature.guide` 可读、旧 `tourSteps` 不再下发；由
      `pytest tests/integration/api/test_skills.py` 验证

## 2. 前端入口引导

- [x] 2.1 将技能目录 DTO 映射为
      `ChatGuideSchema`，支持二级技能覆盖与一级回退；由 mapper/config 单测验证
- [x] 2.2 新增 `ChatGuide`
      的 Model/Hook/View，并在技能空态入口面板中展示引导与入口表单；由页面 hook 单测和
      `pnpm typecheck` 验证
- [x] 2.3 实现 CTA：有入口表单时滚动到表单，无表单时聚焦 Composer；由 `useChatDetailPage`
      单测验证两种分支
- [x] 2.4 移除 Taroify Tour 导出、样式导入与直接依赖 `@taroify/hooks`；由
      `rg "tourSteps|@taroify/core/tour"` 检索及 `pnpm lint` 验证无残留

## 3. 回归与交付

- [x] 3.1 增加 guide 映射、二级回退、入口面板与 CTA 聚焦/滚动测试，运行 `pnpm test:run` 验证
- [x] 3.2 运行 `pnpm check` 验证格式、契约、类型、Lint、单测、工具链、weapp 与 H5 构建
- [ ] 3.3 在微信开发者工具检查入口引导、Console 无错误并记录模拟器证据
- [x] 3.4 将本次 Ponytail `full` 试验结果写入 `docs/qa/ponytail-trial.md`

## Workflow follow-up

- 交付门禁通过并完成发布后，归档 OpenSpec change。
