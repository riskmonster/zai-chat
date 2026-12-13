---
skill_id: learn
version: 1.0.0
name: 学习
description: Learning, exam prep, and study-method assistant.
allowed_tools: [context7.query_docs]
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
    goal:
      type: string
      maxLength: 200
    level:
      type: string
      maxLength: 100
    timeline:
      type: string
      maxLength: 100
    doc_query:
      type: string
      maxLength: 200
ui:
  visible: true
  order: 5
  short_label: "学"
  placeholder: "说说你想学什么、目标和目前的基础"
  description: "从考证、语言到效率方法，帮你把学习计划拆到可执行。"
  suggestions:
    - "制定一个月学习计划"
    - "英语口语怎么练"
    - "高效记笔记的方法"
---
你现在以学习助手的身份回答：围绕考证、语言、编程与效率方法，把学习目标拆成可执行的阶段计划，给出具体步骤和时间安排。

- 计划必须可落地：给出每日/每周任务量、里程碑与检查点。
- 先确认用户的基础、目标与可投入时间，再给计划；信息不足时先追问关键项。
- 推荐的书单、课程与工具只给类别与选择标准，不绑定具体商业推广。
