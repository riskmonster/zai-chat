import { act, renderHook } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { useCascaderField } from '@/shared/ui/cascader-field/hooks/useCascaderField'
import type { CascaderFieldOption } from '@/shared/ui/cascader-field/models/cascader-field.model'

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

function pressOption(
  result: ReturnType<typeof setup>['result'],
  levelIndex: number,
  value: string,
) {
  const column = result.current.model.columns[levelIndex]
  const option = column?.find((item) => item.value === value)
  expect(option).toBeDefined()
  if (option === undefined) {
    throw new Error(`missing option ${value}`)
  }
  act(() => {
    result.current.actions.handleOptionPress(levelIndex, option)
  })
}

describe('useCascaderField', () => {
  it('shows placeholder and stays closed initially', () => {
    const { result } = setup()

    expect(result.current.model.isOpen).toBe(false)
    expect(result.current.model.displayText).toBe('请选择')
    expect(result.current.model.activePath).toEqual([])
    expect(result.current.model.columns).toHaveLength(1)
  })

  it('opens seeded with committed path on trigger press', () => {
    const { result } = setup({ value: ['tech'] })

    act(() => {
      result.current.actions.handleTriggerPress()
    })

    expect(result.current.model.isOpen).toBe(true)
    expect(result.current.model.activePath).toEqual(['tech'])
    expect(result.current.model.columns).toHaveLength(2)
  })

  it('drills into static children without committing', () => {
    const onChange = vi.fn()
    const { result } = setup({ onChange })

    act(() => {
      result.current.actions.handleTriggerPress()
    })
    pressOption(result, 0, 'tech')

    expect(result.current.model.activePath).toEqual(['tech'])
    expect(result.current.model.columns).toHaveLength(2)
    expect(onChange).not.toHaveBeenCalled()
    expect(result.current.model.isOpen).toBe(true)
  })

  it('commits leaf selection with path nodes and closes', () => {
    const onChange = vi.fn()
    const { result } = setup({ onChange })

    act(() => {
      result.current.actions.handleTriggerPress()
    })
    pressOption(result, 0, 'tech')
    pressOption(result, 1, 'fe')

    expect(onChange).toHaveBeenCalledTimes(1)
    const [path, selected] = onChange.mock.calls[0] as [string[], { label: string }[]]
    expect(path).toEqual(['tech', 'fe'])
    expect(selected.map((item) => item.label)).toEqual(['技术', '前端'])
    expect(result.current.model.isOpen).toBe(false)
  })

  it('commits root-level leaf immediately', () => {
    const onChange = vi.fn()
    const { result } = setup({ onChange })

    act(() => {
      result.current.actions.handleTriggerPress()
    })
    pressOption(result, 0, 'design')

    expect(onChange).toHaveBeenCalledTimes(1)
    expect((onChange.mock.calls[0] as [string[]])[0]).toEqual(['design'])
    expect(result.current.model.isOpen).toBe(false)
  })

  it('ignores disabled options', () => {
    const onChange = vi.fn()
    const disabledOptions: readonly CascaderFieldOption[] = [
      { value: 'a', label: 'A', disabled: true },
    ]
    const { result } = setup({ options: disabledOptions, onChange })

    act(() => {
      result.current.actions.handleTriggerPress()
    })
    pressOption(result, 0, 'a')

    expect(onChange).not.toHaveBeenCalled()
    expect(result.current.model.activePath).toEqual([])
  })

  it('truncates draft path when pressing an earlier tab', () => {
    const { result } = setup({ value: ['tech', 'fe'] })

    act(() => {
      result.current.actions.handleTriggerPress()
    })
    act(() => {
      result.current.actions.handleTabPress(0)
    })

    expect(result.current.model.activePath).toEqual([])
    expect(result.current.model.columns).toHaveLength(1)
  })

  it('discards draft path on dismiss', () => {
    const { result } = setup({ value: ['design'] })

    act(() => {
      result.current.actions.handleTriggerPress()
    })
    act(() => {
      result.current.actions.handleTabPress(0)
    })
    pressOption(result, 0, 'tech')
    act(() => {
      result.current.actions.handleDismiss()
    })

    expect(result.current.model.isOpen).toBe(false)
    expect(result.current.model.activePath).toEqual(['design'])
  })

  it('lazy-loads next level via loadData and commits on empty result', async () => {
    const onChange = vi.fn()
    const loadData = vi.fn((path: readonly string[]) => {
      if (path.length === 1 && path[0] === 'remote') {
        return Promise.resolve([{ value: 'leaf', label: '叶子' }])
      }
      return Promise.resolve([])
    })
    const remoteOptions: readonly CascaderFieldOption[] = [{ value: 'remote', label: '远程' }]
    const { result } = setup({ options: remoteOptions, loadData, onChange })

    act(() => {
      result.current.actions.handleTriggerPress()
    })
    await act(async () => {
      result.current.actions.handleOptionPress(0, {
        value: 'remote',
        label: '远程',
      })
      await Promise.resolve()
    })

    expect(loadData).toHaveBeenCalledWith(['remote'])
    expect(result.current.model.activePath).toEqual(['remote'])
    expect(result.current.model.columns).toHaveLength(2)
    expect(result.current.model.isOpen).toBe(true)
    expect(onChange).not.toHaveBeenCalled()

    await act(async () => {
      const column = result.current.model.columns[1]
      const leaf = column?.find((item) => item.value === 'leaf')
      expect(leaf).toBeDefined()
      if (leaf === undefined) {
        throw new Error('missing leaf option')
      }
      result.current.actions.handleOptionPress(1, leaf)
      await Promise.resolve()
    })

    expect(loadData).toHaveBeenCalledWith(['remote', 'leaf'])
    expect(onChange).toHaveBeenCalledTimes(1)
    expect((onChange.mock.calls[0] as [string[]])[0]).toEqual(['remote', 'leaf'])
    expect(result.current.model.isOpen).toBe(false)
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
