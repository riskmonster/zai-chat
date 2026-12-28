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

/** 级联数据节点：children 可变，供 Taroify Cascader / useCascader 消费的内部形态 */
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
  /** 级联选项数据源 */
  options: readonly CascaderFieldOption[]
  /** 受控选中路径（各级 value 组成的数组）；未选中传空数组或不传 */
  value?: readonly string[]
  /** 未选中时的占位文案 */
  placeholder?: string
  /** 弹层标题，缺省用 label */
  title?: string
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
  title: string
  placeholder: string
  displayText: string
  isOpen: boolean
  isTriggerDisabled: boolean
  activePath: readonly string[]
  cascaderOptions: CascaderFieldNode[]
  loadData: ((values: string[]) => Promise<CascaderFieldNode[]>) | undefined
  className: string
}

interface CascaderFieldActions {
  handleTriggerPress: () => void
  handleSelect: (values: string[]) => void
  handleChange: (values: string[]) => void
  handleDismiss: () => void
}

export interface CascaderFieldController {
  model: CascaderFieldModel
  actions: CascaderFieldActions
}

export const CASCADER_FIELD_COPY = {
  defaultPlaceholder: '请选择',
  pathSeparator: ' / ',
} as const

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
