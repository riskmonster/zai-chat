import type { ChatRenderer, ChatRenderKind } from '../models/chat-content.model'
import { BlocksRender } from './renderers/BlocksRender'
import { FormRender } from './renderers/FormRender'
import { MarkdownRender } from './renderers/MarkdownRender'
import { TableRender } from './renderers/TableRender'

/** 榛樿娓叉煋鍣ㄦ敞鍐岃〃锛歬ind 鈫?缁勪欢锛沝oc 涓?blocks 鍏辩敤鑱氬悎娓叉煋鍣?*/
export const CHAT_RENDERERS: Record<ChatRenderKind, ChatRenderer> = {
  markdown: MarkdownRender as ChatRenderer,
  table: TableRender as ChatRenderer,
  form: FormRender as ChatRenderer,
  blocks: BlocksRender as ChatRenderer,
  doc: BlocksRender as ChatRenderer,
}
