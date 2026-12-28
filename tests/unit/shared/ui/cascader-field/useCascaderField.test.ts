import { act, renderHook } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { useCascaderField } from '@/shared/ui/cascader-field/hooks/useCascaderField'
import type { CascaderFieldOption } from '@/shared/ui/cascader-field/models/cascader-field.model'

// shell 桶文件会拖入 @tarojs/components 运行时（依赖 Taro 编译期常量），
// 单测仅需要 useCascader 的列推导，这里以等价简化实现替代。
vi.mock('@/shared/ui/shell', () => {
  interface MockNode {
    value?: string
    children?: MockNode[]
  }
  return {
    useCascader: ({ options = [], value = [] }: { options?: MockNode[]; value?: string[] }) => {
      const columns: MockNode[][] = [options]
      let cursor = options
      for (const val of value) {
        const next = cursor.find((node) => node.value === val)
        if (next === undefined) {
          break
        }
        const { children: nextChildren } = next
        if (nextChildren === undefined || nextChildren.length === 0) {
          break
        }
        columns.push(nextChildren)
        cursor = nextChildren
      }
      return { columns }
    },
  }
})

const OPTIONS: readonly CascaderFieldOption[] = [
  {
    value: 'tech',
    label: '技术',
    children: [
      { value: 'fe', label: '前端', description: 'React 方向' },
      { value: 'be', label: '后端' },
    ],
  },
  { value: 'design', label: '设计' },
]

function setup(overrides: Partial<Parameters<typeof useCascaderField>[0]> = {}) {
  return renderHook(() =>
    useCascaderField({
      label: '分类',
      options: OPTIONS,
      ...overrides,
    }),
  )
}

describe('useCascaderField', () => {
  it('shows placeholder and stays closed initially', () => {
    const { result } = setup()

    expect(result.current.model.isOpen).toBe(false)
    expect(result.current.model.displayText).toBe('请选择')
    expect(result.current.model.activePath).toEqual([])
  })

  it('opens popup seeded with committed path on trigger press', () => {
    const { result } = setup({ value: ['tech'] })

    act(() => {
      result.current.actions.handleTriggerPress()
    })

    expect(result.current.model.isOpen).toBe(true)
    expect(result.current.model.activePath).toEqual(['tech'])
  })

  it('updates draft path on select without committing', () => {
    const onChange = vi.fn()
    const { result } = setup({ onChange })

    act(() => {
      result.current.actions.handleTriggerPress()
    })
    act(() => {
      result.current.actions.handleSelect(['tech'])
    })

    expect(result.current.model.activePath).toEqual(['tech'])
    expect(onChange).not.toHaveBeenCalled()
  })

  it('commits leaf selection with domain options and closes', () => {
    const onChange = vi.fn()
    const { result } = setup({ onChange })

    act(() => {
      result.current.actions.handleTriggerPress()
    })
    act(() => {
      result.current.actions.handleSelect(['tech', 'fe'])
    })
    act(() => {
      result.current.actions.handleChange(['tech', 'fe'])
    })

    expect(onChange).toHaveBeenCalledTimes(1)
    const [path, selected] = onChange.mock.calls[0] as [string[], { label: string }[]]
    expect(path).toEqual(['tech', 'fe'])
    expect(selected.map((item) => item.label)).toEqual(['技术', '前端'])
    expect(result.current.model.isOpen).toBe(false)
  })

  it('discards draft path on dismiss', () => {
    const { result } = setup({ value: ['design'] })

    act(() => {
      result.current.actions.handleTriggerPress()
    })
    act(() => {
      result.current.actions.handleSelect(['tech'])
    })
    act(() => {
      result.current.actions.handleDismiss()
    })

    expect(result.current.model.isOpen).toBe(false)
    expect(result.current.model.activePath).toEqual(['design'])
  })

  it('reflects controlled value in display text', () => {
    const { result, rerender } = renderHook(
      ({ path }: { path: readonly string[] }) =>
        useCascaderField({ label: '分类', options: OPTIONS, value: path }),
      { initialProps: { path: [] as readonly string[] } },
    )

    expect(result.current.model.displayText).toBe('请选择')

    rerender({ path: ['tech', 'fe'] })

    expect(result.current.model.displayText).toBe('技术 / 前端')
  })

  it('does not open when disabled or options are empty', () => {
    const { result: disabledResult } = setup({ disabled: true })
    act(() => {
      disabledResult.current.actions.handleTriggerPress()
    })
    expect(disabledResult.current.model.isOpen).toBe(false)

    const { result: emptyResult } = setup({ options: [] })
    act(() => {
      emptyResult.current.actions.handleTriggerPress()
    })
    expect(emptyResult.current.model.isOpen).toBe(false)
  })
})
