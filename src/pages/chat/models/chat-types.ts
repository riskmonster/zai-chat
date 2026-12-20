import type {
  ChatBlock,
  ChatFormField,
  ChatRender,
} from '@/shared/ui/chat/models/chat-content.model'
import type { AppError } from '@/shared/lib/errors'

type LoadPhase = 'idle' | 'loading' | 'ready' | 'empty' | 'error'

export type ChatRunPhase =
  'idle' | 'submitting' | 'queued' | 'streaming' | 'stopping' | 'completed' | 'failed' | 'cancelled'

export interface Conversation {
  id: string
  title: string
  lastMessagePreview?: string
  /** 会话绑定的技能 id；缺省表示默认通用助手 */
  skillId?: string
  /** 会话绑定的二级技能 id */
  subSkillId?: string
  /** 会话已收敛的技能参数（表单/绑定持久化），用于附件分流等前置判断 */
  skillParams?: Record<string, unknown>
  lastMessageAt?: string
  createdAt: string
  updatedAt: string
}

export interface ConversationPage {
  items: Conversation[]
  nextCursor?: string
}

/** 随消息持久化的附件引用（files 表行），仅元数据不含内容 */
export interface MessageAttachmentRef {
  fileId: string
  fileName: string
  kind: string
}

/** 翻译任务卡片引用：消息 content 与发送回执共用 */
export interface ChatTranslationJobRef {
  jobId: string
  fileId?: string | null
  fileName: string
  status: string
  artifactFileId?: string | null
}

/** 消息内容领域契约：block/form 字段类型复用 shared/ui/chat 渲染协议，避免双轨定义 */
export type MessageContent =
  | {
      type: 'text'
      text: string
      attachments?: MessageAttachmentRef[]
    }
  | {
      type: 'markdown'
      result: { text: string }
    }
  | {
      type: 'table'
      result: { columns: string[]; rows: string[][] }
    }
  | {
      type: 'form'
      result: {
        title?: string
        submitLabel?: string
        fields: ChatFormField[]
      }
    }
  | {
      type: 'blocks'
      result: { blocks: ChatBlock[] }
    }
  | {
      /** Legacy multi-block document content from historical rows. */
      type: 'doc'
      blocks: ChatBlock[]
    }
  | {
      /** 文档翻译任务卡片：jobs 由 worker 回写 status/artifactFileId */
      type: 'translation_jobs'
      result: { jobs: ChatTranslationJobRef[] }
    }

export function toMessageRender(content: MessageContent): ChatRender {
  if (content.type === 'markdown') {
    return { kind: 'markdown', text: content.result.text }
  }
  if (content.type === 'table') {
    return { kind: 'table', columns: content.result.columns, rows: content.result.rows }
  }
  if (content.type === 'form') {
    const { title, submitLabel, fields } = content.result
    return {
      kind: 'form',
      ...(title !== undefined ? { title } : {}),
      ...(submitLabel !== undefined ? { submitLabel } : {}),
      fields,
    }
  }
  if (content.type === 'blocks') {
    return { kind: 'blocks', blocks: content.result.blocks }
  }
  if (content.type === 'doc') {
    return { kind: 'doc', blocks: content.blocks }
  }
  if (content.type === 'translation_jobs') {
    return { kind: 'markdown', text: translationJobsToText(content.result.jobs) }
  }
  return { kind: 'markdown', text: content.text }
}

/** 翻译任务卡片的纯文本投影：会话列表预览、复制、兜底渲染共用 */
export function translationJobsToText(jobs: readonly ChatTranslationJobRef[]): string {
  const names = jobs.map((job) => job.fileName).filter((name) => name.length > 0)
  return names.length > 0 ? `翻译任务：${names.join('、')}` : '翻译任务'
}

function chatBlockToText(block: ChatBlock): string {
  if (block.type === 'markdown') {
    return block.text
  }
  if (block.type === 'card') {
    return `## ${block.title}\n${block.body}`
  }
  if (block.type === 'list') {
    return block.items.map((item) => `- ${item}`).join('\n')
  }
  if (block.type === 'source') {
    const snippet = block.snippet.length > 0 ? `：${block.snippet}` : ''
    return `- [${block.title}](${block.url})${snippet}`
  }
  const header = `| ${block.columns.join(' | ')} |`
  const divider = `|${block.columns.map(() => '---').join('|')}|`
  const body = block.rows.map((row) => `| ${row.join(' | ')} |`).join('\n')
  return [header, divider, body].join('\n')
}

function chatBlocksToText(blocks: readonly ChatBlock[]): string {
  return blocks
    .map(chatBlockToText)
    .filter((part) => part.length > 0)
    .join('\n\n')
}

/** Plain-text projection used for previews, copy actions and prompt history. */
export function messageContentToText(content: MessageContent): string {
  if (content.type === 'text') {
    return content.text
  }
  if (content.type === 'markdown') {
    return content.result.text
  }
  if (content.type === 'table') {
    const { columns, rows } = content.result
    const header = `| ${columns.join(' | ')} |`
    const divider = `|${columns.map(() => '---').join('|')}|`
    const body = rows.map((row) => `| ${row.join(' | ')} |`).join('\n')
    return [header, divider, body].join('\n')
  }
  if (content.type === 'form') {
    const { title, fields } = content.result
    const lines = fields.map((field) => {
      const required = field.required ? '（必填）' : ''
      const options = field.options !== undefined ? `（选项：${field.options.join(' / ')}）` : ''
      const hint = field.type !== 'text' ? field.type : ''
      return `- ${field.label}${required}${options}${hint}`
    })
    return [...(title !== undefined ? [`## ${title}`] : []), ...lines].join('\n')
  }
  if (content.type === 'blocks') {
    return chatBlocksToText(content.result.blocks)
  }
  if (content.type === 'translation_jobs') {
    return translationJobsToText(content.result.jobs)
  }
  return chatBlocksToText(content.blocks)
}

export interface Message {
  id: string
  conversationId: string
  role: 'user' | 'assistant' | 'system' | 'tool'
  content: MessageContent
  status: 'pending' | 'streaming' | 'completed' | 'cancelled' | 'failed'
  errorCode?: string
  createdAt: string
  completedAt?: string
}

export interface MessagePage {
  items: Message[]
  nextCursor?: string
}

export interface Run {
  id: string
  conversationId: string
  userMessageId: string
  assistantMessageId: string
  status: 'queued' | 'streaming' | 'completed' | 'cancelled' | 'failed'
  modelAlias: string
  errorCode?: string
  createdAt: string
  completedAt?: string
}

export interface SendMessageAccepted {
  userMessage: Message
  assistantMessageId: string
  /** 翻译任务派发时为 null（无 generation run） */
  runId: string | null
  /** 发送即创建翻译任务时返回的任务引用 */
  translationJobs?: ChatTranslationJobRef[]
}

export interface RunToolActivity {
  tool: string
  status: 'started' | 'succeeded' | 'failed'
  code?: string | undefined
}

export interface ConversationRunState {
  phase: ChatRunPhase
  runId?: string
  userMessageId?: string
  assistantMessageId?: string
  lastSequence: number
  error: AppError | null
  /** 最近一次工具调用活动；仅 started 状态用于「正在检索」提示 */
  toolActivity?: RunToolActivity | undefined
}

export interface ChatDomainState {
  conversations: Conversation[]
  conversationCursor: string | undefined
  conversationPhase: LoadPhase
  conversationError: AppError | null
  messagesByConversation: Record<string, Message[]>
  messagePhaseByConversation: Record<string, LoadPhase>
  messageErrorByConversation: Record<string, AppError | null>
  messageCursorByConversation: Record<string, string | undefined>
  runsByConversation: Record<string, ConversationRunState>
  activeConversationId: string | null
}

export const createIdleRunState = (): ConversationRunState => ({
  phase: 'idle',
  lastSequence: -1,
  error: null,
})

export function createInitialChatDomainState(): ChatDomainState {
  return {
    conversations: [],
    conversationCursor: undefined,
    conversationPhase: 'idle',
    conversationError: null,
    messagesByConversation: {},
    messagePhaseByConversation: {},
    messageErrorByConversation: {},
    messageCursorByConversation: {},
    runsByConversation: {},
    activeConversationId: null,
  }
}

export function mapRunStatusToPhase(run: Run): ChatRunPhase {
  return run.status
}
