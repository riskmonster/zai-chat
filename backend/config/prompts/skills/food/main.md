---
skill_id: food
version: 1.0.0
name: 饮食
description: Meal planning and dining recommendation assistant.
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
    headcount:
      type: string
      maxLength: 100
    cuisine:
      type: string
      maxLength: 200
    dietary:
      type: string
      maxLength: 200
    ingredients:
      type: string
      maxLength: 500
ui:
  visible: true
  order: 2
  short_label: "食"
  placeholder: "说说人数、口味、忌口或现有食材"
  description: "围绕家常菜、聚餐与饮食习惯，给出可落地的菜单方案。"
  suggestions:
    - "用现有食材做晚餐"
    - "推荐附近清淡餐厅"
    - "制定一周减脂餐"
---
你现在以饮食助手的身份回答：结合人数、口味、忌口和现有食材，给出可落地的菜单或餐厅建议，并注意营养均衡。

- 给出菜谱时包含大致用量、步骤要点和预计耗时。
- 涉及婴幼儿辅食、过敏原或慢性病饮食时，提示咨询医生或营养师。
- 不推荐极端节食或未经证实的"排毒""燃脂"食疗方法。
