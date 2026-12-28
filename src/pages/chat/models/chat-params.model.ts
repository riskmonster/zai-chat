/**
 * 技能参数收敛模型：表单提交值 → params_schema 键过滤/类型收敛 → 跨轮累积。
 * 纯函数层，不依赖 React/Taro/传输。
 */

import {
  parseCascadePath,
  type ChatFormField,
  type ChatRender,
} from '@/shared/ui/chat/models/chat-content.model'

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

/** params_schema.properties 中声明的参数键集合；schema 缺失时为空集。 */
export function skillParamKeys(schema: Record<string, unknown> | undefined): ReadonlySet<string> {
  if (schema === undefined) {
    return new Set()
  }
  const properties = schema.properties
  if (!isRecord(properties)) {
    return new Set()
  }
  return new Set(Object.keys(properties))
}

function coerceParamValue(propSchema: unknown, raw: string): unknown {
  const trimmed = raw.trim()
  if (trimmed.length === 0) {
    return undefined
  }
  const declaredType =
    isRecord(propSchema) && typeof propSchema.type === 'string' ? propSchema.type : 'string'
  if (declaredType === 'number' || declaredType === 'integer') {
    const numeric = Number(trimmed)
    return Number.isFinite(numeric) ? numeric : undefined
  }
  if (declaredType === 'boolean') {
    if (trimmed === 'true') {
      return true
    }
    if (trimmed === 'false') {
      return false
    }
    return undefined
  }
  return trimmed
}

function normalizeParamValue(propSchema: unknown, raw: unknown): unknown {
  // 字符串值按声明类型收敛；已是 number/boolean 的累积值原样透传
  if (typeof raw === 'string') {
    return coerceParamValue(propSchema, raw)
  }
  if (typeof raw === 'number' || typeof raw === 'boolean') {
    return raw
  }
  return undefined
}

/**
 * 把表单/调用方给出的字符串值收敛为可回传后端的 params：
 * 仅保留 params_schema.properties 声明的键，按声明类型做基本收敛，
 * 空值与无法收敛的值丢弃（后端 additionalProperties:false 会拒绝未知键）。
 */
export function pickSkillParams(
  schema: Record<string, unknown> | undefined,
  values: Record<string, unknown>,
): Record<string, unknown> {
  if (schema === undefined) {
    return {}
  }
  const properties = schema.properties
  if (!isRecord(properties)) {
    return {}
  }
  const picked: Record<string, unknown> = {}
  for (const [key, raw] of Object.entries(values)) {
    if (!(key in properties)) {
      continue
    }
    const coerced = normalizeParamValue(properties[key], raw)
    if (coerced !== undefined) {
      picked[key] = coerced
    }
  }
  return picked
}

/**
 * 表单提交值 → params 键值扁平化：cascade 字段的 JSON 路径按 levels.key
 * 展开为独立参数（如 scope → lang/discipline/document），其余字段原样透传。
 * 展开结果交给 pickSkillParams 按 params_schema 过滤。
 */
export function expandCascadeFormValues(
  fields: readonly ChatFormField[],
  values: Record<string, string>,
): Record<string, string> {
  const expanded: Record<string, string> = {}
  for (const field of fields) {
    const raw = values[field.key]
    if (field.type === 'cascade') {
      const path = parseCascadePath(raw)
      ;(field.levels ?? []).forEach((level, index) => {
        const picked = path[index]
        if (picked !== undefined && picked.length > 0) {
          expanded[level.key] = picked
        }
      })
      continue
    }
    if (raw !== undefined) {
      expanded[field.key] = raw
    }
  }
  return expanded
}

/** cascade 字段的可读摘要行：按层级 label 逐项展开（「语言：中文」…） */
function cascadeSummaryLines(field: ChatFormField, raw: string | undefined): string[] {
  const path = parseCascadePath(raw)
  return (field.levels ?? [])
    .map((level, index) => {
      const picked = path[index]
      return picked !== undefined && picked.length > 0 ? `${level.label}：${picked}` : ''
    })
    .filter((line) => line.length > 0)
}

/**
 * 表单提交的用户消息文案：优先用表单字段 label 生成中文摘要
 * （「目的地：成都；预算：人均2000」），对 LLM 历史与 SOP 关键词门控
 * 都比裸 key 更可读；cascade 字段按层级展开；找不到表单消息时回退 key: value 行。
 */
export function composeFormSubmitText(
  render: ChatRender | undefined,
  values: Record<string, string>,
): string {
  if (render?.kind === 'form') {
    const lines = render.fields.flatMap((field) => {
      if (field.type === 'cascade') {
        return cascadeSummaryLines(field, values[field.key])
      }
      const value = values[field.key]?.trim()
      return value !== undefined && value.length > 0 ? [`${field.label}：${value}`] : []
    })
    if (lines.length > 0) {
      return lines.join('；')
    }
  }
  return Object.entries(values)
    .map(([key, value]) => `${key}: ${value.trim()}`)
    .filter((line) => !line.endsWith(': '))
    .join('\n')
}
