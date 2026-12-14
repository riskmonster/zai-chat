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
  lastMessageAt?: string
  createdAt: string
  updatedAt: string
}

export interface ConversationPage {
  items: Conversation[]
  nextCursor?: string
}

export interface MarkdownBlock {
  type: 'markdown'
  text: string
}

export interface CardBlock {
  type: 'card'
  title: string
  body: string
}

export interface ListBlock {
  type: 'list'
  items: string[]
}

export interface TableBlock {
  type: 'table'
  columns: string[]
  rows: string[][]
}

export interface SourceBlock {
  type: 'source'
  title: string
  url: string
  snippet: string
}

export type ChatContentBlock = MarkdownBlock | CardBlock | ListBlock | TableBlock | SourceBlock

export interface MarkdownMessageResult {
  text: string
}

export interface TableMessageResult {
  columns: string[]
  rows: string[][]
}

export type FormFieldType = 'text' | 'textarea' | 'select' | 'number'

export interface FormField {
  key: string
  label: string
  type: FormFieldType
  required: boolean
  options?: string[]
}

export interface FormMessageResult {
  title?: string
  submitLabel?: string
  fields: FormField[]
}

export interface BlocksMessageResult {
  blocks: ChatContentBlock[]
}

export type MessageContent =
  | {
      type: 'text'
      text: string
    }
  | {
      type: 'markdown'
      result: MarkdownMessageResult
    }
  | {
      type: 'table'
      result: TableMessageResult
    }
  | {
      type: 'form'
      result: FormMessageResult
    }
  | {
      type: 'blocks'
      result: BlocksMessageResult
    }
  | {
      /** Legacy multi-block document content from historical rows. */
      type: 'doc'
      blocks: ChatContentBlock[]
    }

export type MessageRender =
  | { kind: 'markdown'; text: string }
  | { kind: 'table'; columns: string[]; rows: string[][] }
  | {
      kind: 'form'
      title?: string
      submitLabel?: string
      fields: FormField[]
    }
  | { kind: 'blocks'; blocks: ChatContentBlock[] }
  | { kind: 'doc'; blocks: ChatContentBlock[] }

export function toMessageRender(content: MessageContent): MessageRender {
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
  return { kind: 'markdown', text: content.text }
}

function chatBlockToText(block: ChatContentBlock): string {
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

function chatBlocksToText(blocks: readonly ChatContentBlock[]): string {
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
  runId: string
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
