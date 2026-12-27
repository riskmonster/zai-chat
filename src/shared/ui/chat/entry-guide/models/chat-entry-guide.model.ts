import type { ChatGreeting } from '@/shared/config/chat-skills'

export type { ChatGreeting }

/** 语料目录条目：对齐 GET /api/v1/corpus/catalog 响应（DTO→领域映射在页面 service） */
export interface ChatCatalogItem {
  kind: string
  title: string
  lang: 'zh' | 'ja' | 'en'
  year?: number | null
  society?: string | null
  journal?: string | null
}

export interface ChatCatalogDiscipline {
  name: string
  items: readonly ChatCatalogItem[]
}

export interface ChatEntryGuideProps {
  greeting?: ChatGreeting | undefined
  catalog?: readonly ChatCatalogDiscipline[] | undefined
  /** 步骤卡点击：注入输入框草稿，由页面层决定后续行为 */
  onStepPress?: ((prompt: string) => void) | undefined
}

export const CHAT_ENTRY_GUIDE_COPY = {
  stepsTitle: '问答步骤',
  capabilityTitle: '我能做什么',
  catalogTitle: '语料库目录',
  catalogHint: '点开学科查看中日文教材与文献',
  catalogLoading: '目录加载中',
  catalogEmpty: '暂无目录数据',
} as const

export const CHAT_CATALOG_KIND_LABELS: Record<string, string> = {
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
