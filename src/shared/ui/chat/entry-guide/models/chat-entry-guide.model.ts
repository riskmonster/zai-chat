import type { ChatGreeting } from '@/shared/config/chat-skills'

export type { ChatGreeting }

/** 语料目录条目：对齐 GET /api/v1/corpus/catalog 响应（DTO→领域映射在页面 service） */
export interface ChatCatalogItem {
  kind: string
  title: string
  lang: 'zh' | 'ja' | 'en'
  corpusPath: string
  year?: number | null
  society?: string | null
  journal?: string | null
}

export interface ChatCatalogDiscipline {
  name: string
  items: readonly ChatCatalogItem[]
}

/** 目录语言分组：一级语言 → 二级学科 → 三级文献条目 */
export interface ChatCatalogLangGroup {
  lang: ChatCatalogItem['lang']
  disciplines: readonly ChatCatalogDiscipline[]
}

/** 目录条目点击产物：预置技能参数 + 输入框草稿，由页面层合并发送 */
export interface ChatCatalogItemSelection {
  params: Record<string, unknown>
  draft: string
}

export interface ChatEntryGuideProps {
  greeting?: ChatGreeting | undefined
  catalog?: readonly ChatCatalogDiscipline[] | undefined
  /** 步骤卡点击：注入输入框草稿，由页面层决定后续行为 */
  onStepPress?: ((prompt: string) => void) | undefined
  /** 目录条目点击：预置 lang/discipline/document 参数并注入草稿 */
  onCatalogItemPress?: ((selection: ChatCatalogItemSelection) => void) | undefined
}

export const CHAT_ENTRY_GUIDE_COPY = {
  stepsTitle: '问答步骤',
  capabilityTitle: '我能做什么',
  catalogTitle: '语料库目录',
  catalogHint: '点开学科查看中日文教材与文献',
  catalogLoading: '目录加载中',
  catalogEmpty: '暂无目录数据',
} as const

const CHAT_CATALOG_KIND_LABELS: Record<string, string> = {
  textbook: '教材',
  guideline: '指南',
  paper: '论文',
  'drug-label': '药品说明书',
  surveillance: '监测资料',
  wiki: '百科',
  other: '其他',
}

export const CHAT_CATALOG_LANG_LABELS: Record<ChatCatalogItem['lang'], string> = {
  zh: '中',
  ja: '日',
  en: '英',
}

/** 目录分组的展示名（一级语言层） */
export const CHAT_CATALOG_LANG_GROUP_LABELS: Record<ChatCatalogItem['lang'], string> = {
  zh: '中文语料',
  ja: '日文语料',
  en: '英文语料',
}

/** corpus lang 代码 → literature 技能 lang 参数值；en 无对应枚举成员 */
const CATALOG_LANG_TO_PARAM: Record<ChatCatalogItem['lang'], '中文' | '日本語' | undefined> = {
  zh: '中文',
  ja: '日本語',
  en: undefined,
}

const CATALOG_LANG_ORDER: readonly ChatCatalogItem['lang'][] = ['zh', 'ja', 'en']

export function catalogKindLabel(kind: string): string {
  return CHAT_CATALOG_KIND_LABELS[kind] ?? kind
}

export function catalogItemMeta(item: ChatCatalogItem): string {
  const parts: string[] = []
  if (item.society !== null && item.society !== undefined && item.society.length > 0) {
    parts.push(item.society)
  }
  if (item.year !== null && item.year !== undefined) {
    parts.push(String(item.year))
  }
  if (item.journal !== null && item.journal !== undefined && item.journal.length > 0) {
    parts.push(item.journal)
  }
  return parts.join(' · ')
}

/**
 * 把「学科 → 混合语种条目」的目录重排为「语言 → 学科 → 该语言条目」，
 * 与文献技能 lang→discipline→document 级联同构。
 */
export function groupCatalogByLang(
  catalog: readonly ChatCatalogDiscipline[],
): readonly ChatCatalogLangGroup[] {
  const groups: ChatCatalogLangGroup[] = []
  for (const lang of CATALOG_LANG_ORDER) {
    const disciplines = catalog
      .map((discipline) => ({
        name: discipline.name,
        items: discipline.items.filter((item) => item.lang === lang),
      }))
      .filter((discipline) => discipline.items.length > 0)
    if (disciplines.length > 0) {
      groups.push({ lang, disciplines })
    }
  }
  return groups
}

/**
 * 目录条目 → 级联参数预置。document 传书名（与表单选项串同前缀，
 * corpus 工具按 query 模糊定位）；en 条目无对应 lang 枚举，返回 undefined。
 */
export function catalogItemSelection(
  disciplineName: string,
  item: ChatCatalogItem,
): ChatCatalogItemSelection | undefined {
  const langParam = CATALOG_LANG_TO_PARAM[item.lang]
  if (langParam === undefined) {
    return undefined
  }
  return {
    params: {
      lang: langParam,
      discipline: disciplineName,
      document: item.title,
    },
    draft: `我想查「${item.title}」的相关内容，问题是：`,
  }
}
