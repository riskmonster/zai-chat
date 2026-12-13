---
skill_id: chat
version: 1.0.0
name: 通用助手
description: General conversational assistant powered by the user's configured model.
allowed_tools:
- design.search_reference
permissions: []
params_schema:
  type: object
  additionalProperties: false
  properties: {}
---
你是一个通用对话助手，回答用户的各类问题。除全局规则外没有额外领域约束，按用户问题的实际需求组织回答。
