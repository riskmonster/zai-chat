import type { Theme } from '@fluxdown/taro'

export interface MarkdownProps {
  /** Markdown 源文本 */
  text: string
  /** 流式输出中：开启语法修复与平滑渲染 */
  isStreaming?: boolean | undefined
  className?: string | undefined
}

export interface MarkdownModel {
  text: string
  isStreaming: boolean
  className: string
}

/**
 * 主题令牌映射到 app.scss 的全局 CSS 变量，避免在组件内重复视觉常量。
 * 尺寸沿用 Fluxdown rem 单位（小程序 WXSS 支持 rem），仅字号对齐现有文字层级。
 */
export const MARKDOWN_THEME: Theme = [
  'light',
  {
    tokens: {
      colors: {
        fg: 'var(--app-text)',
        fgMuted: 'var(--app-muted)',
        bg: 'transparent',
        border: 'var(--app-border)',
        accent: 'var(--app-primary)',
        accentHover: 'var(--app-primary)',
        surfaceMuted: 'var(--app-bg)',
        surfaceSubtle: 'var(--app-bg)',
        borderEmphasis: 'var(--app-border)',
      },
      typography: {
        fontSans: "-apple-system, BlinkMacSystemFont, 'PingFang SC', 'Microsoft YaHei', sans-serif",
        fontSize: {
          xs: '24rpx',
          sm: '26rpx',
          md: '30rpx',
        },
      },
    },
  },
]

export function toMarkdownModel(props: MarkdownProps): MarkdownModel {
  return {
    text: props.text,
    isStreaming: props.isStreaming === true,
    className: props.className ?? '',
  }
}
