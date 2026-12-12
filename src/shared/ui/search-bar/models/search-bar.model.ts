export interface SearchBarInputEvent {
  detail: {
    value: string
  }
}

export interface SearchBarProps {
  value: string
  placeholder?: string
  /** 输入变化（含清除）时回调，参数为最新文本 */
  onQueryChange: (query: string) => void
  /** 键盘搜索/回车时回调 */
  onSubmit?: () => void
}

interface SearchBarModel {
  value: string
  placeholder: string
}

interface SearchBarActions {
  handleChange: (event: SearchBarInputEvent) => void
  handleSearch: () => void
}

export interface SearchBarController {
  model: SearchBarModel
  actions: SearchBarActions
}
