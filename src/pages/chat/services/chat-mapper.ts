import type {
  ConversationDto,
  ConversationPageDto,
  MessageDto,
  MessagePageDto,
  RunDto,
  SendMessageAcceptedDto,
} from '@/shared/api/chat'

import type {
  ChatBlock,
  ChatCascadeLevel,
  ChatFormField,
  ChatFormFieldType,
} from '@/shared/ui/chat/models/chat-content.model'

import type {
  ChatTranslationJobRef,
  Conversation,
  ConversationPage,
  Message,
  MessageContent,
  MessagePage,
  Run,
  SendMessageAccepted,
} from '../models/chat-types'

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

/** Contract: backend serializes absent optionals as explicit JSON null. */
function orUndefined<T>(value: T | null | undefined): T | undefined {
  return value ?? undefined
}

function toStringList(value: unknown): string[] | undefined {
  if (!Array.isArray(value)) {
    return undefined
  }
  const items = value.filter((item): item is string => typeof item === 'string')
  return items.length === value.length ? items : undefined
}

function toContentBlock(raw: unknown): ChatBlock | undefined {
  if (!isRecord(raw)) {
    return undefined
  }
  if (raw.type === 'markdown' && typeof raw.text === 'string') {
    return { type: 'markdown', text: raw.text }
  }
  if (raw.type === 'card' && typeof raw.title === 'string' && typeof raw.body === 'string') {
    return { type: 'card', title: raw.title, body: raw.body }
  }
  if (raw.type === 'list') {
    const items = toStringList(raw.items)
    return items === undefined ? undefined : { type: 'list', items }
  }
  if (raw.type === 'source' && typeof raw.title === 'string' && typeof raw.url === 'string') {
    return {
      type: 'source',
      title: raw.title,
      url: raw.url,
      snippet: typeof raw.snippet === 'string' ? raw.snippet : '',
    }
  }
  if (raw.type === 'table') {
    const columns = toStringList(raw.columns)
    const rows = Array.isArray(raw.rows) ? raw.rows.map(toStringList) : undefined
    if (columns === undefined || rows === undefined || rows.some((row) => row === undefined)) {
      return undefined
    }
    return {
      type: 'table',
      columns,
      rows: rows.filter((row): row is string[] => row !== undefined),
    }
  }
  return undefined
}

const FORM_FIELD_TYPES: readonly ChatFormFieldType[] = [
  'text',
  'textarea',
  'select',
  'number',
  'cascade',
]

function toCascadeLevel(raw: unknown): ChatCascadeLevel | undefined {
  if (!isRecord(raw) || typeof raw.key !== 'string' || typeof raw.label !== 'string') {
    return undefined
  }
  const rawOptions = orUndefined(raw.options)
  const options = rawOptions === undefined ? undefined : toStringList(rawOptions)
  if (rawOptions !== undefined && options === undefined) {
    return undefined
  }
  const optionsFrom = orUndefined(raw.optionsFrom)
  return {
    key: raw.key,
    label: raw.label,
    ...(options !== undefined ? { options } : {}),
    ...(typeof optionsFrom === 'string' && optionsFrom.length > 0 ? { optionsFrom } : {}),
  }
}

function toFormField(raw: unknown): ChatFormField | undefined {
  if (!isRecord(raw)) {
    return undefined
  }
  if (typeof raw.key !== 'string' || typeof raw.label !== 'string') {
    return undefined
  }
  const type = FORM_FIELD_TYPES.find((item) => item === raw.type) ?? 'text'
  const rawOptions = orUndefined(raw.options)
  const options = rawOptions === undefined ? undefined : toStringList(rawOptions)
  if (rawOptions !== undefined && options === undefined) {
    return undefined
  }
  const rawLevels = orUndefined(raw.levels)
  let levels: ChatCascadeLevel[] | undefined
  if (rawLevels !== undefined) {
    if (!Array.isArray(rawLevels)) {
      return undefined
    }
    const parsed = rawLevels.map(toCascadeLevel)
    if (parsed.some((level) => level === undefined)) {
      return undefined
    }
    levels = parsed.filter((level): level is ChatCascadeLevel => level !== undefined)
  }
  return {
    key: raw.key,
    label: raw.label,
    type,
    required: raw.required === true,
    ...(options !== undefined ? { options } : {}),
    ...(levels !== undefined ? { levels } : {}),
  }
}

/** FormResult（消息信封 result / entry-form data）→ ChatFormSchema 归一化 */
export function toChatFormResult(
  raw: unknown,
): { title?: string; submitLabel?: string; fields: ChatFormField[] } | undefined {
  if (!isRecord(raw) || !Array.isArray(raw.fields)) {
    return undefined
  }
  const fields = raw.fields.map(toFormField)
  if (!fields.every((field): field is ChatFormField => field !== undefined)) {
    return undefined
  }
  const title = typeof raw.title === 'string' ? raw.title : undefined
  const submitLabel = typeof raw.submitLabel === 'string' ? raw.submitLabel : undefined
  return {
    ...(title !== undefined ? { title } : {}),
    ...(submitLabel !== undefined ? { submitLabel } : {}),
    fields,
  }
}

function toTranslationJobRefs(raw: unknown): ChatTranslationJobRef[] {
  if (!isRecord(raw) || !Array.isArray(raw.jobs)) {
    return []
  }
  return raw.jobs.flatMap((item) => {
    if (!isRecord(item)) {
      return []
    }
    const jobId = item.jobId
    const fileName = item.fileName
    const status = item.status
    if (typeof jobId !== 'string' || typeof fileName !== 'string' || typeof status !== 'string') {
      return []
    }
    return [{ jobId, fileName, status }]
  })
}

function toMessageContent(raw: MessageDto['content']): MessageContent {
  if (raw.type === 'text' && typeof raw.text === 'string') {
    return { type: 'text', text: raw.text }
  }
  if (raw.type === 'translation_jobs' && isRecord(raw.result)) {
    return {
      type: 'translation_jobs',
      result: { jobs: toTranslationJobRefs(raw.result) },
    }
  }
  if (raw.type === 'markdown' && isRecord(raw.result) && typeof raw.result.text === 'string') {
    return { type: 'markdown', result: { text: raw.result.text } }
  }
  if (raw.type === 'table' && isRecord(raw.result)) {
    const columns = toStringList(raw.result.columns)
    const rows = Array.isArray(raw.result.rows) ? raw.result.rows.map(toStringList) : undefined
    if (
      columns !== undefined &&
      rows?.every((row): row is string[] => row !== undefined) === true
    ) {
      return { type: 'table', result: { columns, rows } }
    }
  }
  if (raw.type === 'form' && isRecord(raw.result)) {
    const form = toChatFormResult(raw.result)
    if (form !== undefined) {
      return { type: 'form', result: form }
    }
  }
  if (raw.type === 'blocks' && isRecord(raw.result) && Array.isArray(raw.result.blocks)) {
    return {
      type: 'blocks',
      result: {
        blocks: raw.result.blocks
          .map(toContentBlock)
          .filter((block): block is ChatBlock => block !== undefined),
      },
    }
  }
  if (raw.type === 'doc' && Array.isArray(raw.blocks)) {
    return {
      type: 'doc',
      blocks: raw.blocks
        .map(toContentBlock)
        .filter((block): block is ChatBlock => block !== undefined),
    }
  }
  return { type: 'text', text: '' }
}

export function toConversation(dto: ConversationDto): Conversation {
  const skillId = orUndefined(dto.skillId)
  const subSkillId = orUndefined(dto.subSkillId)
  const skillParams = orUndefined(dto.skillParams)
  const lastMessagePreview = orUndefined(dto.lastMessagePreview)
  const lastMessageAt = orUndefined(dto.lastMessageAt)
  return {
    id: dto.id,
    title: dto.title,
    ...(lastMessagePreview !== undefined ? { lastMessagePreview } : {}),
    ...(skillId !== undefined && skillId.length > 0 ? { skillId } : {}),
    ...(subSkillId !== undefined && subSkillId.length > 0 ? { subSkillId } : {}),
    ...(skillParams !== undefined ? { skillParams } : {}),
    ...(lastMessageAt !== undefined ? { lastMessageAt } : {}),
    createdAt: dto.createdAt,
    updatedAt: dto.updatedAt,
  }
}

export function toConversationPage(dto: ConversationPageDto): ConversationPage {
  const nextCursor = orUndefined(dto.nextCursor)
  return {
    items: dto.items.map(toConversation),
    ...(nextCursor !== undefined ? { nextCursor } : {}),
  }
}

export function toMessage(dto: MessageDto): Message {
  const errorCode = orUndefined(dto.errorCode)
  const suggestions = isRecord(dto.content) ? toStringList(dto.content.suggestions) : undefined
  return {
    id: dto.id,
    conversationId: dto.conversationId,
    role: dto.role,
    content: toMessageContent(dto.content),
    status: dto.status,
    ...(errorCode !== undefined ? { errorCode } : {}),
    ...(suggestions !== undefined && suggestions.length > 0 ? { suggestions } : {}),
    createdAt: dto.createdAt,
    ...(dto.completedAt !== undefined ? { completedAt: dto.completedAt } : {}),
  }
}

export function toMessagePage(dto: MessagePageDto): MessagePage {
  const nextCursor = orUndefined(dto.nextCursor)
  return {
    items: dto.items.map(toMessage),
    ...(nextCursor !== undefined ? { nextCursor } : {}),
  }
}

export function toRun(dto: RunDto): Run {
  const errorCode = orUndefined(dto.errorCode)
  const completedAt = orUndefined(dto.completedAt)
  return {
    id: dto.id,
    conversationId: dto.conversationId,
    userMessageId: dto.userMessageId,
    assistantMessageId: dto.assistantMessageId,
    status: dto.status,
    modelAlias: dto.modelAlias,
    ...(errorCode !== undefined ? { errorCode } : {}),
    createdAt: dto.createdAt,
    ...(completedAt !== undefined ? { completedAt } : {}),
  }
}

export function toSendMessageAccepted(dto: SendMessageAcceptedDto): SendMessageAccepted {
  return {
    userMessage: toMessage(dto.userMessage),
    assistantMessageId: dto.assistantMessageId,
    runId: dto.runId,
  }
}
