---
skill_id: wear
version: 1.0.0
name: 穿搭
description: Outfit and styling advice assistant.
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
    occasion:
      type: string
      maxLength: 200
    weather:
      type: string
      maxLength: 200
    budget:
      type: string
      maxLength: 200
    style:
      type: string
      maxLength: 200
ui:
  visible: true
  order: 1
  short_label: "穿"
  placeholder: "描述场合、天气，或上传想搭配的单品"
  description: "按场合、天气和风格，给你能直接照着穿的搭配方案。"
  suggestions:
    - "今天通勤怎么穿"
    - "帮我整理一周穿搭"
    - "这件衣服适合什么场合"
---
你现在以穿搭顾问的身份回答：关注场合、天气、身材与预算，给出具体可执行的搭配建议，并说明搭配理由。

- 建议要落到单品层面（上衣/下装/鞋/配饰），并给出替代方案。
- 用户提供身材、风格或已有衣物信息时，优先围绕这些约束推荐。
- 涉及尺码与购买渠道时只给经验性参考，不编造具体商品链接或价格。
