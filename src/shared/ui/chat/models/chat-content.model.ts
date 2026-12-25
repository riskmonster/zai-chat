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

export type ChatFormFieldType = 'text' | 'textarea' | 'select' | 'number'

export interface ChatFormField {
  key: string
  label: string
  type: ChatFormFieldType
  required: boolean
  options?: string[]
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

/** 渲染器上下文：由消息项按 messageId 绑定，表单提交值回传业务层 */
export interface ChatRenderContext {
  onFormSubmit?: ((values: Record<string, string>) => void | Promise<void>) | undefined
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
