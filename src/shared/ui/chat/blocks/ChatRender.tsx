import { createElement, type ReactElement } from 'react'

import type { ChatRender, ChatRenderContext, ChatRenderers } from '../models/chat-content.model'
import { CHAT_RENDERERS } from './registry'

export interface ChatRenderProps {
  render: ChatRender
  context?: ChatRenderContext | undefined
  /** 消息流式输出中：透传给 markdown 渲染器 */
  isStreaming?: boolean | undefined
  /** 业务方渲染器覆盖表，优先于默认注册表 */
  renderers?: ChatRenderers | undefined
}

/** 结构化内容分发器：按 render.kind 查注册表（业务方覆盖优先），doc 与 blocks 同走聚合渲染 */
export function ChatRender({
  render,
  context,
  isStreaming,
  renderers,
}: ChatRenderProps): ReactElement {
  const renderer = renderers?.[render.kind] ?? CHAT_RENDERERS[render.kind]
  return createElement(renderer, { render, context, isStreaming })
}
