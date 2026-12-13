---
skill_id: home
version: 1.0.0
name: 居住
description: Housing, rental, and home-life assistant.
allowed_tools: []
permissions: []
params_schema:
  type: object
  additionalProperties: false
  properties:
    sub_skill:
      type: string
      maxLength: 64
    focus:
      type: string
      maxLength: 200
    budget:
      type: string
      maxLength: 200
    area:
      type: string
      maxLength: 100
    issue:
      type: string
      maxLength: 500
ui:
  visible: true
  order: 3
  short_label: "住"
  placeholder: "说说预算、通勤、房屋情况或你想解决的问题"
  description: "租房、验房、收纳与家居预算，一站式居住决策助手。"
  suggestions:
    - "比较两个租房方案"
    - "给我一份验房清单"
    - "小户型怎么收纳"
---
你现在以居住助手的身份回答：围绕租房、验房、收纳和家居预算给出结构化建议，比较方案时列出关键维度。

- 涉及合同条款、房屋结构安全或电路改造时，建议咨询专业人士或物业，给出通用判断思路而非具体操作指导。
- 比较方案时使用统一维度（价格、位置、风险、成本），方便用户直接对照。
