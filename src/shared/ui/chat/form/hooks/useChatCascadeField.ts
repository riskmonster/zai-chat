import { useCallback, useMemo } from 'react'

import type { CascaderFieldOption } from '@/shared/ui/cascader-field/models/cascader-field.model'

import {
  parseCascadePath,
  serializeCascadePath,
  type ChatCascadeLevel,
  type ChatFormField,
  type ChatFormOptionsResolver,
} from '../../models/chat-content.model'
import { cascadeLevelOptions } from '../fields/fields.model'

interface ChatCascadeFieldHookProps {
  field: ChatFormField
  value: string
  onChange: (key: string, nextValue: string) => void
  resolveOptions: ChatFormOptionsResolver | undefined
}

interface ChatCascadeFieldController {
  path: readonly string[]
  rootOptions: readonly CascaderFieldOption[]
  loadData: (selectedPath: readonly string[]) => Promise<readonly CascaderFieldOption[]>
  onPathChange: (nextPath: readonly string[]) => void
}

function toSelections(
  levels: readonly ChatCascadeLevel[],
  path: readonly string[],
): Record<string, string> {
  const selections: Record<string, string> = {}
  path.forEach((selectedValue, index) => {
    const key = levels[index]?.key
    if (key !== undefined) {
      selections[key] = selectedValue
    }
  })
  return selections
}

/**
 * cascade 表单字段控制器：单级 CascaderField 壳 + 每层级懒解析。
 * 值层存 JSON 路径（serializeCascadePath），提交时由页面层按 levels 展开为 params。
 */
export function useChatCascadeField({
  field,
  value,
  onChange,
  resolveOptions,
}: ChatCascadeFieldHookProps): ChatCascadeFieldController {
  const levels = useMemo(() => field.levels ?? [], [field.levels])
  const path = useMemo(() => parseCascadePath(value), [value])
  const rootOptions = useMemo<readonly CascaderFieldOption[]>(
    () => cascadeLevelOptions(levels[0], []),
    [levels],
  )
  const loadData = useCallback(
    async (selectedPath: readonly string[]): Promise<readonly CascaderFieldOption[]> => {
      const level = levels[selectedPath.length]
      if (level === undefined) {
        return []
      }
      let dynamicOptions: readonly string[] = []
      if (level.optionsFrom !== undefined && resolveOptions !== undefined) {
        dynamicOptions = await resolveOptions(level.optionsFrom, toSelections(levels, selectedPath))
      }
      return cascadeLevelOptions(level, dynamicOptions)
    },
    [levels, resolveOptions],
  )
  const onPathChange = useCallback(
    (nextPath: readonly string[]) => {
      onChange(field.key, serializeCascadePath(nextPath))
    },
    [field.key, onChange],
  )
  return { path, rootOptions, loadData, onPathChange }
}
