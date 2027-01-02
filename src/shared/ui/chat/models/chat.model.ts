import type { ReactNode } from 'react'

import type { ChatFormSubmitHandler, ChatRunState, ChatVoiceMessage } from './chat-composer.model'
import type { ChatFormOptionsResolver, ChatRenderers } from './chat-content.model'
import type { ChatMessage, ChatMessageAction } from './chat-message.model'

export interface ChatProps {
  messages: readonly ChatMessage[]
  runState?: ChatRunState | undefined
  isLoading?: boolean | undefined
  placeholder?: string | undefined
  /** 外部草稿注入：seq 变化时把 text 写入输入框（引导步骤点击、路由预填等场景） */
  draftSeed?: { text: string; seq: number } | undefined
  /** 外部聚焦请求：seq 变化时聚焦输入框（引导 CTA 等场景） */
  composerFocusSeed?: { seq: number } | undefined
  /** 空态入口面板：消息列表为空时接管消息区与输入栏之间的内容区（问候引导/入口表单等）；有消息时忽略 */
  entryContent?: ReactNode
  /** 消息区顶部的提示条（错误/通知），业务方注入 */
  notice?: ReactNode
  /** 消息列表顶部的工具条（如文档翻译入口），业务方注入 */
  listHeader?: ReactNode
  /** 消息列表末尾的附加内容（如失败重试条），业务方注入 */
  listFooter?: ReactNode
  /** 无消息时的欢迎区，业务方注入 */
  emptyContent?: ReactNode
  /** 输入栏下方的错误/提示文案 */
  composerNotice?: string | undefined
  /** 禁用语音切换：仅保留文本输入与发送/停止 */
  isVoiceDisabled?: boolean | undefined
  /** 结构化渲染器覆盖表：按 kind 替换/扩展默认渲染 */
  renderers?: ChatRenderers | undefined
  /** 表单提交回调；form 类型消息的字段值经此回传业务层 */
  onFormSubmit?: ChatFormSubmitHandler | undefined
  /** cascade 表单字段懒解析选项回调；缺省时仅渲染静态 options */
  resolveFormOptions?: ChatFormOptionsResolver | undefined
  /** 语音消息回调：按住说话松开且时长达标时触发，携带录音文件与时长 */
  onVoiceSubmit?: ((voice: ChatVoiceMessage) => void) | undefined
  /** 长按消息返回的操作项；缺省返回空数组 */
  resolveMessageActions?: ((message: ChatMessage) => readonly ChatMessageAction[]) | undefined
  /** 消息气泡下方的业务注入位（如附件卡片、任务卡片）；返回 null/undefined 不渲染 */
  renderMessageExtra?: ((message: ChatMessage) => ReactNode) | undefined
  onSubmit: (text: string) => boolean | undefined | Promise<boolean | undefined>
  onStop?: (() => void) | undefined
  onMessageAction?: ((messageId: string, actionId: string) => void) | undefined
  className?: string | undefined
}
