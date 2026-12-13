type ChatSkillId = 'wear' | 'food' | 'home' | 'travel' | 'learn'

interface ChatSubSkill {
  id: string
  name: string
  description: string
  placeholder?: string
  suggestions?: readonly string[]
}

export interface ChatSkill {
  id: ChatSkillId
  shortLabel: string
  name: string
  /** 详情页顶部描述文案 */
  description: string
  /** 一级兜底输入框占位；二级可通过 placeholder 覆盖 */
  placeholder: string
  suggestions: readonly string[]
  /** 二级分类；详情页级联选择的数据源 */
  subSkills: readonly ChatSubSkill[]
}

export const CHAT_SKILLS = [
  {
    id: 'wear',
    shortLabel: '衣',
    name: '穿搭',
    description: '按场合、天气和风格，给你能直接照着穿的搭配方案。',
    placeholder: '描述场合、天气，或上传想搭配的单品',
    suggestions: ['今天通勤怎么穿', '帮我整理一周穿搭', '这件衣服适合什么场合'],
    subSkills: [
      {
        id: 'wear-commute',
        name: '通勤穿搭',
        description: '写字楼、通勤路上与差旅场合的得体搭配。',
        placeholder: '说说通勤场景、公司着装要求和天气',
        suggestions: ['通勤一周穿搭计划', '写字楼冬季怎么穿', '通勤鞋怎么选'],
      },
      {
        id: 'wear-casual',
        name: '休闲穿搭',
        description: '周末、逛街与日常出门的轻松穿搭。',
        placeholder: '说说出行目的地、天气和你的风格偏好',
        suggestions: ['周末出游怎么穿', '小个子显高穿搭', '基础款怎么搭出彩'],
      },
      {
        id: 'wear-date',
        name: '约会穿搭',
        description: '餐厅、影院与户外约会的得体造型建议。',
        placeholder: '说说约会类型、场合和你的体型特点',
        suggestions: ['第一次约会穿什么', '餐厅约会穿搭', '显瘦又温柔的穿搭'],
      },
      {
        id: 'wear-sport',
        name: '运动穿搭',
        description: '健身、瑜伽与户外运动的功能性搭配。',
        placeholder: '说说运动类型、场地和天气',
        suggestions: ['健身房穿搭推荐', '瑜伽服怎么选', '户外徒步穿搭'],
      },
      {
        id: 'wear-formal',
        name: '正式场合',
        description: '面试、典礼与商务场合的正式着装。',
        placeholder: '说说活动类型、场合规格和着装预算',
        suggestions: ['面试穿搭指南', '商务会议穿搭', '参加婚礼穿什么'],
      },
    ],
  },
  {
    id: 'food',
    shortLabel: '食',
    name: '饮食',
    description: '围绕家常菜、聚餐与饮食习惯，给出可落地的菜单方案。',
    placeholder: '说说人数、口味、忌口或现有食材',
    suggestions: ['用现有食材做晚餐', '推荐附近清淡餐厅', '制定一周减脂餐'],
    subSkills: [
      {
        id: 'food-home',
        name: '家常菜谱',
        description: '按现有食材与口味推荐家常做法。',
        placeholder: '说说家里现有的食材和想做的菜系',
        suggestions: ['冰箱剩菜能做什么', '30分钟快手家常菜', '下饭红烧肉做法'],
      },
      {
        id: 'food-light',
        name: '健康轻食',
        description: '低卡、均衡的日常餐与轻食搭配。',
        placeholder: '说说你的热量目标、忌口和饮食偏好',
        suggestions: ['一周减脂餐计划', '高蛋白低脂食谱', '外卖怎么吃才健康'],
      },
      {
        id: 'food-gather',
        name: '聚餐点菜',
        description: '按人数与场合推荐点菜与菜单组合。',
        placeholder: '说说聚餐人数、预算和有没有忌口的人',
        suggestions: ['6人火锅点菜清单', '朋友聚餐点什么', '长辈聚餐菜单推荐'],
      },
      {
        id: 'food-kids',
        name: '宝宝辅食',
        description: '按月龄推荐辅食添加顺序与食谱。',
        placeholder: '说说宝宝月龄、已添加的食物和过敏史',
        suggestions: ['8个月辅食食谱', '宝宝不爱吃饭怎么办', '辅食添加顺序表'],
      },
      {
        id: 'food-drink',
        name: '饮品咖啡',
        description: '咖啡、茶饮与日常饮品的搭配建议。',
        placeholder: '说说口味偏好、咖啡器具或想学的饮品',
        suggestions: ['手冲咖啡入门', '低卡饮品推荐', '奶茶自己怎么做'],
      },
    ],
  },
  {
    id: 'home',
    shortLabel: '住',
    name: '居住',
    description: '租房、验房、收纳与家居预算，一站式居住决策助手。',
    placeholder: '说说预算、通勤、房屋情况或你想解决的问题',
    suggestions: ['比较两个租房方案', '给我一份验房清单', '小户型怎么收纳'],
    subSkills: [
      {
        id: 'home-rent',
        name: '租房选择',
        description: '按预算与通勤对比房源，避开租房坑。',
        placeholder: '说说预算、通勤距离和对房子的要求',
        suggestions: ['两居室怎么选', '租房合同注意事项', '押一付三划算吗'],
      },
      {
        id: 'home-check',
        name: '验房指南',
        description: '新房收房与二手房验看的检查清单。',
        placeholder: '说说房屋类型、面积和你担心的问题',
        suggestions: ['新房验房清单', '二手房验房重点', '墙面裂缝要紧吗'],
      },
      {
        id: 'home-storage',
        name: '收纳整理',
        description: '按户型给出收纳动线与空间利用方案。',
        placeholder: '说说户型、面积和你最头疼的杂物',
        suggestions: ['小户型收纳技巧', '衣柜怎么整理', '厨房收纳方案'],
      },
      {
        id: 'home-decor',
        name: '家居布置',
        description: '按风格与预算规划家具与软装搭配。',
        placeholder: '说说喜欢的风格、预算和房间户型',
        suggestions: ['北欧风客厅怎么搭', '出租屋改造建议', '预算1万怎么布置'],
      },
      {
        id: 'home-repair',
        name: '水电维修',
        description: '常见家居故障的判断与维修思路。',
        placeholder: '描述故障现象、发生位置和房屋情况',
        suggestions: ['水管漏水怎么办', '跳闸怎么排查', '马桶堵了怎么通'],
      },
    ],
  },
  {
    id: 'travel',
    shortLabel: '行',
    name: '出行',
    description: '按日期、预算和同行人规划行程，给出可执行的出行方案。',
    placeholder: '说说出发地、日期、预算和同行人数',
    suggestions: ['规划周末两天一夜行程', '比较高铁和飞机方案', '安排一条城市散步路线'],
    subSkills: [
      {
        id: 'travel-short',
        name: '周边短途',
        description: '高铁与自驾可达的周末短途游规划。',
        placeholder: '说说出发城市、可用天数和偏好类型',
        suggestions: ['周末高铁游推荐', '两天一夜行程规划', '近郊露营怎么安排'],
      },
      {
        id: 'travel-city',
        name: '城市深度游',
        description: '按天数与兴趣点规划城市漫步路线。',
        placeholder: '说说城市、天数和你喜欢的玩法',
        suggestions: ['成都三天两夜攻略', '城市散步路线推荐', '小众城市怎么选'],
      },
      {
        id: 'travel-drive',
        name: '自驾路线',
        description: '长途自驾的路线、休息点与注意事项。',
        placeholder: '说说出发地、目的地和自驾天数',
        suggestions: ['川西自驾路线', '高速服务区怎么选', '自驾注意事项清单'],
      },
      {
        id: 'travel-family',
        name: '亲子出行',
        description: '带娃出行的交通、住宿与节奏安排。',
        placeholder: '说说孩子年龄、出行天数和预算',
        suggestions: ['带娃高铁出行攻略', '亲子酒店怎么选', '孩子多大的行程安排'],
      },
      {
        id: 'travel-business',
        name: '商务差旅',
        description: '差旅行程的时间与成本最优方案。',
        placeholder: '说说出差城市、日期和预算上限',
        suggestions: ['高铁还是飞机划算', '出差两天一夜安排', '差旅报销注意事项'],
      },
    ],
  },
  {
    id: 'learn',
    shortLabel: '学',
    name: '学习',
    description: '从考证、语言到效率方法，帮你把学习计划拆到可执行。',
    placeholder: '说说你想学什么、目标和目前的基础',
    suggestions: ['制定一个月学习计划', '英语口语怎么练', '高效记笔记的方法'],
    subSkills: [
      {
        id: 'learn-exam',
        name: '考证学习',
        description: '教师资格证、四六级等考试的备考规划。',
        placeholder: '说说目标证书、考试时间和每天可用时长',
        suggestions: ['教师资格证怎么备考', '四六级备考计划', '考研时间规划'],
      },
      {
        id: 'learn-language',
        name: '语言学习',
        description: '英语、日语等外语的学习路径与练习方法。',
        placeholder: '说说目标语种、当前水平和学习目标',
        suggestions: ['英语口语练习方法', '零基础学日语', '背单词怎么记牢'],
      },
      {
        id: 'learn-code',
        name: '编程入门',
        description: '编程语言选择、学习路径与项目练习。',
        placeholder: '说说你的目标、可投入时间和基础',
        suggestions: ['零基础学什么语言', 'Python 入门路线', '怎么做第一个项目'],
      },
      {
        id: 'learn-reading',
        name: '阅读方法',
        description: '速读、精读与输出结合的阅读方法。',
        placeholder: '说说阅读目标、书单方向和卡点',
        suggestions: ['如何高效读完一本书', '读书笔记怎么做', '书单推荐方法'],
      },
      {
        id: 'learn-habit',
        name: '效率习惯',
        description: '时间管理、专注力与习惯养成方法。',
        placeholder: '说说你想改变的习惯和目前的作息',
        suggestions: ['早起怎么坚持', '番茄工作法怎么用', '戒手机小技巧'],
      },
    ],
  },
] as const satisfies readonly ChatSkill[]

export interface ChatSkillPreset {
  /** 一级 skill_id，用于 API 与会话归属 */
  id: ChatSkillId
  /** 展示名：选中二级时为「一级 · 二级」 */
  name: string
  placeholder: string
  suggestions: readonly string[]
}

/**
 * 解析路由入口的技能预设：skillId 为一级分类，subSkillId 为可选二级分类。
 * 二级命中时覆盖 placeholder/suggestions，否则回退一级默认值。
 */
export function resolveChatSkillPreset(
  skills: readonly ChatSkill[],
  skillId: string | null,
  subSkillId: string | null,
): ChatSkillPreset | undefined {
  if (skillId === null) {
    return undefined
  }
  const category = skills.find((skill) => skill.id === skillId)
  if (category === undefined) {
    return undefined
  }
  const subSkill =
    subSkillId === null ? undefined : category.subSkills.find((item) => item.id === subSkillId)
  return {
    id: category.id,
    name: subSkill === undefined ? category.name : `${category.name} · ${subSkill.name}`,
    placeholder: subSkill?.placeholder ?? category.placeholder,
    suggestions: subSkill?.suggestions ?? category.suggestions,
  }
}
