export interface CascaderFieldOption {
  /** 选项值；同级内唯一，完整选中路径由各级 value 串联 */
  value: string
  /** 选项展示文案 */
  label: string
  /** 选项补充说明，渲染在 label 下方 */
  description?: string
  /** 禁用态：不可被选中 */
  disabled?: boolean
  /** 下一级选项；缺省或空数组表示叶子节点 */
  children?: readonly CascaderFieldOption[]
}

/** 级联数据节点：children 可变，供懒加载结果注入的内部形态 */
export interface CascaderFieldNode {
  value: string
  label: string
  description?: string
  disabled?: boolean
  children?: CascaderFieldNode[]
}

export interface CascaderFieldProps {
  /** 触发器左侧标签 */
  label: string
  /**
   * 弹层形态：`sheet` 为贴视口底部的抽屉；`inline` 为表单内联展开，
   * 面板随表单向上展开，避免覆盖聊天输入区。
   */
  variant?: 'sheet' | 'inline'
  /** 级联选项数据源 */
  options: readonly CascaderFieldOption[]
  /** 受控选中路径（各级 value 组成的数组）；未选中传空数组或不传 */
  value?: readonly string[]
  /** 未选中时的占位文案 */
  placeholder?: string
  /** 弹层标题，缺省用 label */
  title?: string
  /** 各级名称（语言/学科/文献…），用于抽屉 Tab 展示；缺省按层级序号 */
  levelLabels?: readonly string[]
  /** 禁用态：触发器不可点开 */
  disabled?: boolean
  /** 选到叶子节点时回调；path 为完整值路径，selected 为路径上各级领域选项 */
  onChange?: (path: string[], selected: readonly CascaderFieldOption[]) => void
  /**
   * 懒加载下一级选项：每次选中即以当前已选路径调用，返回空数组视为叶子。
   * 未提供时按 options 树静态 children 渲染。
   */
  loadData?: ((path: readonly string[]) => Promise<readonly CascaderFieldOption[]>) | undefined
  className?: string
}

interface CascaderFieldModel {
  label: string
  variant: 'sheet' | 'inline'
  title: string
  placeholder: string
  displayText: string
  isOpen: boolean
  isTriggerDisabled: boolean
  isLoading: boolean
  activePath: readonly string[]
  /** 每级一个选项列；第 i 列对应第 i 级待选/已选层级 */
  columns: readonly (readonly CascaderFieldNode[])[]
  levelLabels: readonly string[]
  className: string
}

interface CascaderFieldActions {
  handleTriggerPress: () => void
  /** 点击某级某个选项；levelIndex 为该选项所在列下标 */
  handleOptionPress: (levelIndex: number, option: CascaderFieldNode) => void
  /** 点击已完成层级的 Tab，截断到该级重新选择 */
  handleTabPress: (levelIndex: number) => void
  handleDismiss: () => void
}

export interface CascaderFieldController {
  model: CascaderFieldModel
  actions: CascaderFieldActions
}

export const CASCADER_FIELD_COPY = {
  defaultPlaceholder: '请选择',
  pathSeparator: ' / ',
  levelFallback: '第{index}级',
  loadingText: '加载中…',
  emptyText: '暂无可选项',
} as const

/** 层级 Tab 文案：优先 levelLabels 声明，缺省回退「第N级」 */
export function resolveCascaderLevelLabel(
  levelLabels: readonly string[],
  levelIndex: number,
): string {
  return (
    levelLabels[levelIndex] ??
    CASCADER_FIELD_COPY.levelFallback.replace('{index}', String(levelIndex + 1))
  )
}

/** 领域选项 → 可变数据节点，递归映射 children */
export function toCascaderFieldNodes(options: readonly CascaderFieldOption[]): CascaderFieldNode[] {
  return options.map((option) => {
    const node: CascaderFieldNode = {
      value: option.value,
      label: option.label,
      ...(option.description !== undefined ? { description: option.description } : {}),
      ...(option.disabled !== undefined ? { disabled: option.disabled } : {}),
      ...(option.children !== undefined ? { children: toCascaderFieldNodes(option.children) } : {}),
    }
    return node
  })
}

/** 归一化受控值路径：undefined → 空数组，元素统一为字符串 */
export function normalizeCascaderPath(path: readonly string[] | undefined): string[] {
  return path === undefined ? [] : [...path]
}

/** 触发器文案：已选标签按分隔符拼接；无选中时返回占位文案 */
export function resolveCascaderDisplayText(labels: readonly string[], placeholder: string): string {
  if (labels.length === 0) {
    return placeholder
  }
  return labels.join(CASCADER_FIELD_COPY.pathSeparator)
}

/** 按选中路径从选项树推导各级列；遇到无 children 的节点即止 */
export function deriveCascaderColumns(
  roots: readonly CascaderFieldNode[],
  path: readonly string[],
): CascaderFieldNode[][] {
  const columns: CascaderFieldNode[][] = [[...roots]]
  for (const value of path) {
    const column = columns[columns.length - 1]
    const node = column?.find((option) => option.value === value)
    if (node?.children === undefined || node.children.length === 0) {
      break
    }
    columns.push(node.children)
  }
  return columns
}

/** 在选项树中按路径定位节点（用于懒加载结果注入 children） */
export function findCascaderNode(
  roots: readonly CascaderFieldNode[],
  path: readonly string[],
): CascaderFieldNode | undefined {
  let column: readonly CascaderFieldNode[] | undefined = roots
  let found: CascaderFieldNode | undefined
  for (const value of path) {
    found = column?.find((option) => option.value === value)
    if (found === undefined) {
      return undefined
    }
    column = found.children
  }
  return found
}
