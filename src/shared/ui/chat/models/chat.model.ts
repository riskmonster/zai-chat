import type { ReactNode } from 'react'

import type { ChatFormSubmitHandler, ChatRunState, ChatVoiceMessage } from './chat-composer.model'
import type { ChatRenderers } from './chat-content.model'
import type { ChatMessage, ChatMessageAction } from './chat-message.model'

export interface ChatProps {
  messages: readonly ChatMessage[]
  runState?: ChatRunState | undefined
  isLoading?: boolean | undefined
  placeholder?: string | undefined
  initialDraft?: string | undefined
  /** 消息区顶部的提示条（错误/通知），业务方注入 */
  notice?: ReactNode
  /** 消息列表末尾的附加内容（如失败重试条），业务方注入 */
  listFooter?: ReactNode
  /** 无消息时的欢迎区，业务方注入 */
  emptyContent?: ReactNode
  /** 输入栏下方的错误/提示文案 */
  composerNotice?: string | undefined
  /** 极简模式：隐藏语音切换等辅助入口，仅保留文本输入与发送/停止 */
  isMinimal?: boolean | undefined
  /** 结构化渲染器覆盖表：按 kind 替换/扩展默认渲染 */
  renderers?: ChatRenderers | undefined
  /** 表单提交回调；form 类型消息的字段值经此回传业务层 */
  onFormSubmit?: ChatFormSubmitHandler | undefined
  /** 语音消息回调：按住说话松开且时长达标时触发，携带录音文件与时长 */
  onVoiceSubmit?: ((voice: ChatVoiceMessage) => void) | undefined
  /** 附件入口回调：提供时输入栏展示附件按钮，文件选择/解析由业务层实现 */
  onAttachFile?: (() => void) | undefined
  /** 长按消息返回的操作项；缺省返回空数组 */
  resolveMessageActions?: ((message: ChatMessage) => readonly ChatMessageAction[]) | undefined
  onSubmit: (text: string) => boolean | undefined | Promise<boolean | undefined>
  onStop?: (() => void) | undefined
  onMessageAction?: ((messageId: string, actionId: string) => void) | undefined
  className?: string | undefined
}
