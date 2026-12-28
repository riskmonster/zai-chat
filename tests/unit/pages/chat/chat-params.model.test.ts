import { describe, expect, it } from 'vitest'

import {
  composeFormSubmitText,
  expandCascadeFormValues,
  pickSkillParams,
  skillParamKeys,
} from '@/pages/chat/models/chat-params.model'
import {
  serializeCascadePath,
  type ChatFormField,
  type ChatRender,
} from '@/shared/ui/chat/models/chat-content.model'

const TRAVEL_SCHEMA: Record<string, unknown> = {
  type: 'object',
  additionalProperties: false,
  properties: {
    destination: { type: 'string', maxLength: 200 },
    dates: { type: 'string', maxLength: 100 },
    budget: { type: 'string' },
    nights: { type: 'integer' },
    insured: { type: 'boolean' },
  },
}

describe('skillParamKeys', () => {
  it('returns declared property keys', () => {
    expect([...skillParamKeys(TRAVEL_SCHEMA)].sort()).toEqual([
      'budget',
      'dates',
      'destination',
      'insured',
      'nights',
    ])
  })

  it('returns empty set for missing or malformed schema', () => {
    expect(skillParamKeys(undefined).size).toBe(0)
    expect(skillParamKeys({}).size).toBe(0)
    expect(skillParamKeys({ properties: 'nope' }).size).toBe(0)
  })
})

describe('pickSkillParams', () => {
  it('keeps only schema-declared keys and trims strings', () => {
    const picked = pickSkillParams(TRAVEL_SCHEMA, {
      destination: '  成都  ',
      dates: '10月1-3日',
      hacker: 'drop-me',
    })
    expect(picked).toEqual({ destination: '成都', dates: '10月1-3日' })
  })

  it('drops empty values', () => {
    expect(pickSkillParams(TRAVEL_SCHEMA, { destination: '   ', dates: '' })).toEqual({})
  })

  it('coerces integer and boolean declarations', () => {
    const picked = pickSkillParams(TRAVEL_SCHEMA, { nights: '3', insured: 'true' })
    expect(picked).toEqual({ nights: 3, insured: true })
  })

  it('drops uncoercible numeric/boolean values', () => {
    expect(pickSkillParams(TRAVEL_SCHEMA, { nights: 'three', insured: 'maybe' })).toEqual({})
  })

  it('passes through already-coerced scalars from accumulated params', () => {
    const picked = pickSkillParams(TRAVEL_SCHEMA, { nights: 3, insured: false })
    expect(picked).toEqual({ nights: 3, insured: false })
  })

  it('drops non-scalar accumulated values', () => {
    expect(pickSkillParams(TRAVEL_SCHEMA, { destination: { nested: true } })).toEqual({})
  })

  it('returns empty object without schema', () => {
    expect(pickSkillParams(undefined, { destination: '成都' })).toEqual({})
  })
})

function buildFormFixture(fields: { key: string; label: string }[]): ChatRender {
  return {
    kind: 'form',
    title: '出行信息',
    fields: fields.map((field) => ({
      ...field,
      type: 'text' as const,
      required: false,
    })),
  }
}

describe('composeFormSubmitText', () => {
  const view = buildFormFixture([
    { key: 'destination', label: '想去的城市或目的地' },
    { key: 'dates', label: '出行时间（日期或天数）' },
    { key: 'origin', label: '出发地（可选）' },
  ])

  it('renders label-based Chinese summary for form fixture', () => {
    const text = composeFormSubmitText(view, {
      destination: '成都',
      dates: '三天两夜',
      origin: '',
    })
    expect(text).toBe('想去的城市或目的地：成都；出行时间（日期或天数）：三天两夜')
  })

  it('falls back to key: value lines when render is missing or not a form', () => {
    expect(composeFormSubmitText(undefined, { destination: '成都' })).toBe('destination: 成都')
    expect(composeFormSubmitText({ kind: 'markdown', text: 'hi' }, { destination: '成都' })).toBe(
      'destination: 成都',
    )
  })

  it('returns empty string when all values are blank', () => {
    expect(composeFormSubmitText(view, { destination: '  ' })).toBe('')
  })
})

const CASCADE_FIELDS: readonly ChatFormField[] = [
  {
    key: 'scope',
    label: '语言 / 学科 / 文献',
    type: 'cascade',
    required: true,
    levels: [
      { key: 'lang', label: '语言', options: ['中文', '日本語'] },
      { key: 'discipline', label: '学科', optionsFrom: 'corpus.disciplines' },
      { key: 'document', label: '文献', optionsFrom: 'corpus.documents' },
    ],
  },
  {
    key: 'depth',
    label: '深度',
    type: 'select',
    required: true,
    options: ['简明速览', '详细展开', '循证详解'],
  },
]

const CASCADE_RENDER: ChatRender = {
  kind: 'form',
  title: '选择问答范围',
  fields: CASCADE_FIELDS,
}

describe('expandCascadeFormValues', () => {
  it('expands cascade JSON path into per-level param keys', () => {
    const expanded = expandCascadeFormValues(CASCADE_FIELDS, {
      scope: serializeCascadePath(['中文', '内科学', '内科学教材（教材）']),
      depth: '循证详解',
    })
    expect(expanded).toEqual({
      lang: '中文',
      discipline: '内科学',
      document: '内科学教材（教材）',
      depth: '循证详解',
    })
  })

  it('skips malformed cascade paths and keeps other fields', () => {
    const expanded = expandCascadeFormValues(CASCADE_FIELDS, {
      scope: 'not-json',
      depth: '简明速览',
    })
    expect(expanded).toEqual({ depth: '简明速览' })
  })
})

describe('composeFormSubmitText with cascade', () => {
  it('summarizes cascade path per level label', () => {
    const text = composeFormSubmitText(CASCADE_RENDER, {
      scope: serializeCascadePath(['中文', '内科学', '内科学教材（教材）']),
      depth: '循证详解',
    })
    expect(text).toBe('语言：中文；学科：内科学；文献：内科学教材（教材）；深度：循证详解')
  })
})
