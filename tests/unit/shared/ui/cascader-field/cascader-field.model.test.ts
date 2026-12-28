import { describe, expect, it } from 'vitest'

import {
  normalizeCascaderPath,
  resolveCascaderDisplayText,
  toCascaderFieldNodes,
} from '@/shared/ui/cascader-field/models/cascader-field.model'
import type { CascaderFieldOption } from '@/shared/ui/cascader-field/models/cascader-field.model'

const OPTIONS: readonly CascaderFieldOption[] = [
  {
    value: 'tech',
    label: '技术',
    children: [
      { value: 'fe', label: '前端', description: 'React 方向' },
      { value: 'be', label: '后端', disabled: true },
    ],
  },
  { value: 'design', label: '设计' },
]

describe('toCascaderFieldNodes', () => {
  it('maps domain options to mutable nodes recursively', () => {
    const nodes = toCascaderFieldNodes(OPTIONS)

    expect(nodes).toHaveLength(2)
    expect(nodes[0]?.value).toBe('tech')
    expect(nodes[0]?.children).toHaveLength(2)
    expect(nodes[0]?.children?.[0]?.description).toBe('React 方向')
    expect(nodes[1]?.children).toBeUndefined()
  })

  it('does not mutate the source options', () => {
    const source: CascaderFieldOption[] = [{ value: 'a', label: 'A' }]
    const nodes = toCascaderFieldNodes(source)

    const node = nodes[0]
    expect(node).toBeDefined()
    if (node === undefined) {
      return
    }
    node.children = [{ value: 'b', label: 'B' }]
    expect(source[0]?.children).toBeUndefined()
  })
})

describe('normalizeCascaderPath', () => {
  it('returns empty array for undefined', () => {
    expect(normalizeCascaderPath(undefined)).toEqual([])
  })

  it('copies the path array', () => {
    const path = ['a', 'b']
    const normalized = normalizeCascaderPath(path)

    expect(normalized).toEqual(['a', 'b'])
    expect(normalized).not.toBe(path)
  })
})

describe('resolveCascaderDisplayText', () => {
  it('returns placeholder when nothing selected', () => {
    expect(resolveCascaderDisplayText([], '请选择')).toBe('请选择')
  })

  it('joins selected labels with separator', () => {
    expect(resolveCascaderDisplayText(['技术', '前端'], '请选择')).toBe('技术 / 前端')
  })
})
