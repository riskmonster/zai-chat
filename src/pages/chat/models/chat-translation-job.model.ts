/** 聊天附件 PDF 分流到翻译 job pipeline 的领域模型（与传输层 DTO 解耦） */

export type ChatTranslationDocType = 'paper' | 'guideline' | 'textbook' | 'other'

export interface ChatTranslationJob {
  id: string
  filename: string
  pageCount: number
  status: string
  docType: string
  errorCode: string | null
  errorMessage: string | null
  cancelRequested: boolean
}

interface ChatTranslationPageStatus {
  pageNo: number
  status: string
  attempts: number
}

export interface ChatTranslationJobDetail extends ChatTranslationJob {
  pages: ChatTranslationPageStatus[]
}

export interface ChatTranslationBlock {
  type: string
  text: string
}

export interface ChatTranslationPageDetail {
  pageNo: number
  status: string
  attempts: number
  translatedBlocks: ChatTranslationBlock[] | null
  errorCode: string | null
  errorMessage: string | null
}

export type TranslationStatusTone = 'default' | 'primary' | 'success' | 'warning' | 'danger'

export interface ChatTranslationJobPageRow {
  pageNo: number
  status: string
  statusLabel: string
  tone: TranslationStatusTone
  attempts: number
  charCount: number | null
  isExpanded: boolean
  markdown: string | null
  errorMessage: string | null
}

export interface ChatTranslationJobPanelModel {
  filename: string
  statusLabel: string
  progressPercent: number
  pageCount: number
  succeededCount: number
  stageSummary: string
  pageRows: ChatTranslationJobPageRow[]
  canDownload: boolean
  canCancel: boolean
  isCancelling: boolean
  isDownloading: boolean
  errorMessage: string | null
}

export const CHAT_TRANSLATION_JOB_COPY = {
  title: '文献翻译任务',
  download: '下载译文',
  downloading: '下载中',
  cancel: '取消任务',
  cancelling: '取消中',
  dismiss: '关闭',
  emptyPages: '暂无页面内容',
  panelLoading: '任务加载中…',
  pageInProgress: '翻译进行中，完成后可查看译文',
  pageLabel: (pageNo: number) => `第 ${String(pageNo)} 页`,
  attemptsLabel: (attempts: number) => `校对 ${String(attempts)} 次`,
  charCountLabel: (charCount: number) => `已产出 ${charCount.toLocaleString('zh-CN')} 字`,
} as const

export const TERMINAL_TRANSLATION_JOB_STATUSES: ReadonlySet<string> = new Set([
  'completed',
  'partial',
  'failed',
  'cancelled',
])

const JOB_TERMINAL_STATUSES: ReadonlySet<string> = TERMINAL_TRANSLATION_JOB_STATUSES

/** job_events SSE 事件：job 携带任务状态，page 携带单页状态迁移 */
export type ChatTranslationJobEvent =
  | {
      sequence: number
      type: 'job'
      jobId: string
      data: { status: string; errorCode?: string | null; artifactFileId?: string | null }
    }
  | {
      sequence: number
      type: 'page'
      jobId: string
      data: {
        pageNo: number
        status: string
        errorCode?: string | null
        /** 页原子内容快照：translated_blocks 非空时随事件内联，最新 sequence 生效 */
        translatedBlocks?: ChatTranslationBlock[] | null
        charCount?: number | null
      }
    }

export function isTranslationJobTerminal(status: string): boolean {
  return JOB_TERMINAL_STATUSES.has(status)
}

function translationStatusLabel(status: string): string {
  switch (status) {
    case 'queued':
      return '排队中'
    case 'scanning':
      return '扫描中'
    case 'transcribing':
      return '转录中'
    case 'glossaring':
      return '术语表'
    case 'translating':
      return '翻译中'
    case 'verifying':
      return '校验中'
    case 'rendering':
      return '生成文档'
    case 'completed':
    case 'succeeded':
      return '已完成'
    case 'partial':
      return '部分完成'
    case 'failed':
      return '失败'
    case 'cancelled':
      return '已取消'
    case 'pending':
      return '等待中'
    case 'needs_review':
      return '待复核'
    default:
      return status
  }
}

export function translationStatusTone(status: string): TranslationStatusTone {
  if (status === 'succeeded' || status === 'completed') {
    return 'success'
  }
  if (status === 'needs_review' || status === 'partial') {
    return 'warning'
  }
  if (status === 'failed' || status === 'cancelled') {
    return 'danger'
  }
  if (status === 'pending' || status === 'queued') {
    return 'default'
  }
  return 'primary'
}

function blockToMarkdown(block: ChatTranslationBlock): string {
  const text = block.text.trim()
  if (text.length === 0) {
    return ''
  }
  if (block.type === 'title') {
    return `## ${text}`
  }
  if (block.type === 'caption') {
    return `*${text}*`
  }
  if (block.type === 'header' || block.type === 'footer') {
    return `_${text}_`
  }
  return text
}

export function translationBlocksToMarkdown(
  blocks: readonly ChatTranslationBlock[] | null,
): string {
  if (blocks === null || blocks.length === 0) {
    return ''
  }
  return blocks
    .map(blockToMarkdown)
    .filter((line) => line.length > 0)
    .join('\n\n')
}

/** 终态/待复核页需要拉取详情；进行中的页只看 job.pages 状态，避免逐页刷请求 */
const PAGE_CONTENT_READY_STATUSES: ReadonlySet<string> = new Set([
  'succeeded',
  'needs_review',
  'failed',
])

/** 进行中的页没有可展示内容；终态页才可能拉到译文/错误详情 */
export function isTranslationPageContentPending(status: string): boolean {
  return !PAGE_CONTENT_READY_STATUSES.has(status)
}

export function shouldFetchTranslationPageDetail(
  status: string,
  detailStatus: string | undefined,
): boolean {
  if (status !== 'succeeded' && status !== 'needs_review' && status !== 'failed') {
    return false
  }
  return detailStatus !== status
}

const PAGE_STAGE_ORDER: readonly (readonly [string, string])[] = [
  ['pending', '排队'],
  ['transcribing', '转录'],
  ['translating', '翻译'],
  ['verifying', '校验'],
  ['needs_review', '待复核'],
  ['failed', '失败'],
]

function buildStageSummary(pages: readonly { status: string }[]): string {
  const counts = new Map<string, number>()
  for (const page of pages) {
    counts.set(page.status, (counts.get(page.status) ?? 0) + 1)
  }
  return PAGE_STAGE_ORDER.filter(([status]) => (counts.get(status) ?? 0) > 0)
    .map(([status, label]) => `${label} ${String(counts.get(status) ?? 0)}`)
    .join(' · ')
}

function countChars(blocks: readonly ChatTranslationBlock[] | null): number | null {
  if (blocks === null || blocks.length === 0) {
    return null
  }
  return blocks.reduce((total, block) => total + block.text.length, 0)
}

export function buildTranslationJobPanelModel(input: {
  job: ChatTranslationJobDetail
  pageDetails: Readonly<Record<number, ChatTranslationPageDetail>>
  expandedPages: ReadonlySet<number>
  isCancelling: boolean
  isDownloading: boolean
}): ChatTranslationJobPanelModel {
  const { job, pageDetails, expandedPages, isCancelling, isDownloading } = input
  const succeededCount = job.pages.filter((page) => page.status === 'succeeded').length
  const progressPercent =
    job.pageCount > 0 ? Math.min(100, Math.round((succeededCount / job.pageCount) * 100)) : 0
  const pageRows = [...job.pages]
    .sort((left, right) => left.pageNo - right.pageNo)
    .map((page) => {
      const detail = pageDetails[page.pageNo]
      const isExpanded = expandedPages.has(page.pageNo)
      const translatedBlocks = detail?.translatedBlocks
      const markdown =
        isExpanded && translatedBlocks !== null && translatedBlocks !== undefined
          ? translationBlocksToMarkdown(translatedBlocks)
          : null
      return {
        pageNo: page.pageNo,
        status: page.status,
        statusLabel: translationStatusLabel(page.status),
        tone: translationStatusTone(page.status),
        attempts: page.attempts,
        charCount: countChars(translatedBlocks ?? null),
        isExpanded,
        markdown,
        errorMessage: detail?.errorMessage ?? null,
      }
    })
  return {
    filename: job.filename,
    statusLabel: translationStatusLabel(job.status),
    progressPercent,
    pageCount: job.pageCount,
    succeededCount,
    stageSummary: buildStageSummary(job.pages),
    pageRows,
    canDownload:
      isTranslationJobTerminal(job.status) && job.status !== 'failed' && job.status !== 'cancelled',
    canCancel: !isTranslationJobTerminal(job.status) && !job.cancelRequested && !isCancelling,
    isCancelling: isCancelling || job.cancelRequested,
    isDownloading,
    errorMessage: job.errorMessage,
  }
}
