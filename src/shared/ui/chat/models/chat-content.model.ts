import type { ComponentType } from 'react'

/** 聊天结构化渲染协议：对齐后端 MessageContent union（docs/api/openapi.yaml） */

export interface ChatMarkdownBlock {
  type: 'markdown'
  text: string
}

export interface ChatCardBlock {
  type: 'card'
  title: string
  body: string
}

export interface ChatListBlock {
  type: 'list'
  items: string[]
}

export interface ChatTableBlock {
  type: 'table'
  columns: string[]
  rows: string[][]
}

export interface ChatSourceBlock {
  type: 'source'
  title: string
  url: string
  snippet: string
}

export type ChatBlock =
  ChatMarkdownBlock | ChatCardBlock | ChatListBlock | ChatTableBlock | ChatSourceBlock

export type ChatFormFieldType = 'text' | 'textarea' | 'select' | 'number' | 'cascade'

/** cascade 字段的一级层级：key 即提交后展开的 params_schema 键 */
export interface ChatCascadeLevel {
  key: string
  label: string
  /** 静态选项；与 optionsFrom 动态结果合并时静态项在前 */
  options?: readonly string[]
  /** 动态选项源（如 corpus.disciplines），由 resolveFormOptions 懒解析 */
  optionsFrom?: string
}

export interface ChatFormField {
  key: string
  label: string
  type: ChatFormFieldType
  required: boolean
  options?: string[]
  /** cascade 字段的层级定义；非 cascade 字段为空 */
  levels?: readonly ChatCascadeLevel[]
}

/** cascade 字段值编解码：表单值层存 JSON 路径数组，提交时按 levels 展开为 params */
export function serializeCascadePath(path: readonly string[]): string {
  return JSON.stringify(path)
}

export function parseCascadePath(raw: string | undefined): string[] {
  if (raw === undefined || raw.trim().length === 0) {
    return []
  }
  try {
    const parsed: unknown = JSON.parse(raw)
    if (!Array.isArray(parsed)) {
      return []
    }
    return parsed.filter((item): item is string => typeof item === 'string')
  } catch {
    return []
  }
}

/** kind 与后端 content.type 一一对应；doc 为历史数据兼容，按 blocks 渲染 */
export type ChatRender =
  | { kind: 'markdown'; text: string }
  | { kind: 'table'; columns: string[]; rows: string[][] }
  | {
      kind: 'form'
      title?: string
      submitLabel?: string
      fields: readonly ChatFormField[]
    }
  | { kind: 'blocks'; blocks: readonly ChatBlock[] }
  | { kind: 'doc'; blocks: readonly ChatBlock[] }

export type ChatRenderKind = ChatRender['kind']

/** cascade 字段懒解析选项：source + 已选上级参数 → 选项字符串列表 */
export type ChatFormOptionsResolver = (
  source: string,
  selections: Record<string, string>,
) => Promise<readonly string[]>

/** 渲染器上下文：由消息项按 messageId 绑定，表单提交值回传业务层 */
export interface ChatRenderContext {
  onFormSubmit?: ((values: Record<string, string>) => void | Promise<void>) | undefined
  resolveFormOptions?: ChatFormOptionsResolver | undefined
}

export interface ChatRendererProps {
  render: ChatRender
  context?: ChatRenderContext | undefined
  /** 消息流式输出中：markdown 渲染开启语法修复与平滑 */
  isStreaming?: boolean | undefined
}

/** kind → 渲染组件；未知 kind 由分发器回退 markdown */
export type ChatRenderer = ComponentType<ChatRendererProps>

/** 业务方可覆盖的渲染器注册表 */
export type ChatRenderers = Partial<Record<ChatRenderKind, ChatRenderer>>
