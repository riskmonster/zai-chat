import { useMemo, useState } from 'react'
import { useStore } from 'zustand'

import { useCascader } from '@/shared/ui/shell'
import type { CascaderOption } from '@/shared/ui/shell'

import { createCascaderFieldStore } from '../cascader-field.store'
import type {
  CascaderFieldController,
  CascaderFieldNode,
  CascaderFieldProps,
} from '../models/cascader-field.model'
import {
  CASCADER_FIELD_COPY,
  normalizeCascaderPath,
  resolveCascaderDisplayText,
  toCascaderFieldNodes,
} from '../models/cascader-field.model'

function findNodeInColumn(
  column: readonly CascaderOption[] | undefined,
  value: string,
): CascaderFieldNode | undefined {
  const found = column?.find((option) => option.value === value)
  return found as CascaderFieldNode | undefined
}

function nodesForPath(
  columns: readonly (readonly CascaderOption[])[],
  path: readonly string[],
): CascaderFieldNode[] {
  const result: CascaderFieldNode[] = []
  path.forEach((value, level) => {
    const node = findNodeInColumn(columns[level], value)
    if (node !== undefined) {
      result.push(node)
    }
  })
  return result
}

export function useCascaderField({
  label,
  options,
  value,
  placeholder = CASCADER_FIELD_COPY.defaultPlaceholder,
  title,
  disabled = false,
  onChange,
  loadData,
  className = '',
}: CascaderFieldProps): CascaderFieldController {
  const [fieldStore] = useState(() => createCascaderFieldStore())
  const isOpen = useStore(fieldStore, (state) => state.isOpen)
  const draftPath = useStore(fieldStore, (state) => state.draftPath)
  const committedPath = useMemo(() => normalizeCascaderPath(value), [value])
  const cascaderOptions = useMemo(() => toCascaderFieldNodes(options), [options])
  const activePath = isOpen ? draftPath : committedPath
  const hookValue = useMemo(() => [...activePath], [activePath])
  const { columns } = useCascader({ options: cascaderOptions, value: hookValue })

  const displayNodes = useMemo(() => nodesForPath(columns, committedPath), [columns, committedPath])
  const displayText = resolveCascaderDisplayText(
    displayNodes.map((node) => node.label),
    placeholder,
  )
  const isTriggerDisabled = disabled || options.length === 0
  const handleLoadData = useMemo(
    () =>
      loadData === undefined
        ? undefined
        : async (values: string[]) => toCascaderFieldNodes(await loadData(values)),
    [loadData],
  )

  return {
    model: {
      label,
      title: title ?? label,
      placeholder,
      displayText,
      isOpen,
      isTriggerDisabled,
      activePath,
      cascaderOptions,
      loadData: handleLoadData,
      className,
    },
    actions: {
      handleTriggerPress: () => {
        if (isTriggerDisabled) {
          return
        }
        fieldStore.getState().open(committedPath)
      },
      handleSelect: (values) => {
        fieldStore.getState().setDraftPath(values)
      },
      handleChange: (values) => {
        onChange?.([...values], nodesForPath(columns, values))
        fieldStore.getState().close()
      },
      handleDismiss: () => {
        fieldStore.getState().close()
      },
    },
  }
}
