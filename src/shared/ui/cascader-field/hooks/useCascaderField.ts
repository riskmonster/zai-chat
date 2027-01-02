import { useMemo, useState } from 'react'
import { useStore } from 'zustand'

import { createCascaderFieldStore } from '../cascader-field.store'
import type {
  CascaderFieldController,
  CascaderFieldNode,
  CascaderFieldProps,
} from '../models/cascader-field.model'
import {
  CASCADER_FIELD_COPY,
  deriveCascaderColumns,
  findCascaderNode,
  normalizeCascaderPath,
  resolveCascaderDisplayText,
  toCascaderFieldNodes,
} from '../models/cascader-field.model'

function findNodeInColumn(
  column: readonly CascaderFieldNode[] | undefined,
  value: string,
): CascaderFieldNode | undefined {
  return column?.find((option) => option.value === value)
}

function nodesForPath(
  columns: readonly (readonly CascaderFieldNode[])[],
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
  variant = 'sheet',
  options,
  value,
  placeholder = CASCADER_FIELD_COPY.defaultPlaceholder,
  title,
  levelLabels = [],
  disabled = false,
  onChange,
  loadData,
  className = '',
}: CascaderFieldProps): CascaderFieldController {
  const [fieldStore] = useState(() => createCascaderFieldStore())
  const [isLoading, setIsLoading] = useState(false)
  const isOpen = useStore(fieldStore, (state) => state.isOpen)
  const draftPath = useStore(fieldStore, (state) => state.draftPath)
  const committedPath = useMemo(() => normalizeCascaderPath(value), [value])
  const cascaderOptions = useMemo(() => toCascaderFieldNodes(options), [options])
  const activePath = isOpen ? draftPath : committedPath
  // 每次渲染直算：懒加载结果会原地注入 node.children，useMemo 无法感知该突变
  const columns = deriveCascaderColumns(cascaderOptions, activePath)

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

  const commitPath = (nextPath: string[]): void => {
    const nextColumns = deriveCascaderColumns(cascaderOptions, nextPath)
    onChange?.(nextPath, nodesForPath(nextColumns, nextPath))
    fieldStore.getState().close()
  }

  const handleOptionPress = (levelIndex: number, option: CascaderFieldNode): void => {
    if (option.disabled === true) {
      return
    }
    const nextPath = [...activePath.slice(0, levelIndex), option.value]
    fieldStore.getState().setDraftPath(nextPath)
    const hasChildren = option.children !== undefined && option.children.length > 0
    if (hasChildren) {
      return
    }
    if (handleLoadData === undefined) {
      commitPath(nextPath)
      return
    }
    setIsLoading(true)
    void handleLoadData(nextPath)
      .then((loaded) => {
        if (loaded.length === 0) {
          commitPath(nextPath)
          return
        }
        const target = findCascaderNode(cascaderOptions, nextPath)
        if (target !== undefined) {
          target.children = loaded
        }
      })
      .catch(() => {
        fieldStore.getState().setDraftPath(activePath.slice(0, levelIndex))
      })
      .finally(() => {
        setIsLoading(false)
      })
  }

  return {
    model: {
      label,
      variant,
      title: title ?? label,
      placeholder,
      displayText,
      isOpen,
      isTriggerDisabled,
      isLoading,
      activePath,
      columns,
      levelLabels,
      className,
    },
    actions: {
      handleTriggerPress: () => {
        if (isTriggerDisabled) {
          return
        }
        fieldStore.getState().open(committedPath)
      },
      handleOptionPress,
      handleTabPress: (levelIndex) => {
        if (levelIndex >= activePath.length) {
          return
        }
        fieldStore.getState().setDraftPath([...activePath.slice(0, levelIndex)])
      },
      handleDismiss: () => {
        fieldStore.getState().close()
      },
    },
  }
}
