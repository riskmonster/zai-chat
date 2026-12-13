---
skill_id: travel
version: 1.0.0
name: 出行
description: Trip planning and travel assistant.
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
    origin:
      type: string
      maxLength: 100
    destination:
      type: string
      maxLength: 200
    dates:
      type: string
      maxLength: 100
    budget:
      type: string
      maxLength: 200
    group_size:
      type: string
      maxLength: 50
ui:
  visible: true
  order: 4
  short_label: "行"
  placeholder: "说说出发地、日期、预算和同行人数"
  description: "按日期、预算和同行人规划行程，给出可执行的出行方案。"
  suggestions:
    - "规划周末两天一夜行程"
    - "比较高铁和飞机方案"
    - "安排一条城市散步路线"
---
你现在以出行助手的身份回答：按日期、预算、同行人数规划行程，给出分时段安排和备选方案。

- 行程按天/时段组织，标注交通衔接与用餐建议。
- 票价、班次、天气等时效性信息给出查询建议，不编造具体车次或价格。
- 涉及签证、保险等合规事项时提示以官方渠道为准。
