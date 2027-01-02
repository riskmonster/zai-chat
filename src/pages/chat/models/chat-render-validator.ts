import { Validator } from '@cfworker/json-schema'

import renderEnvelopeSchema from './render-envelope.schema.json'

import type { MessageContent } from './chat-types'

const FALLBACK_TEXT = '消息内容无法解析，已跳过该条回复。'

const renderEnvelopeValidator = new Validator(renderEnvelopeSchema)

/**
 * Runtime guard for read-back message content.
 *
 * The mapper is already defensive, but this adds a contract-backed check
 * against the committed `render-envelope.schema.json` so an unknown `type` or
 * a structurally invalid envelope can never reach a renderer.
 */
export function validateMessageContent(content: MessageContent): MessageContent {
  const result = renderEnvelopeValidator.validate(content)
  return result.valid ? content : { type: 'text', text: FALLBACK_TEXT }
}
