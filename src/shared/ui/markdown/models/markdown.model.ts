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
        accentHover: 'var(--app-primary-pressed)',
        surfaceMuted: 'var(--app-surface-code)',
        surfaceSubtle: 'var(--app-surface-subtle)',
        borderEmphasis: 'var(--app-text-secondary)',
      },
      typography: {
        fontSans: 'var(--app-font-sans)',
        fontMono: 'var(--app-font-mono)',
        fontSmoothing: 'antialiased',
        fontSize: {
          xs: 'var(--app-font-size-xs)',
          sm: 'var(--app-font-size-sm)',
          md: 'var(--app-font-size-lg)',
        },
        lineHeight: {
          sm: 'var(--app-line-height-normal)',
          md: 'var(--app-line-height-relaxed)',
          lg: 'var(--app-line-height-loose)',
        },
        fontWeight: {
          normal: 'var(--app-font-weight-normal)',
          medium: 'var(--app-font-weight-semibold)',
          bold: 'var(--app-font-weight-bold)',
        },
      },
      heading: {
        h1: {
          fontSize: 'var(--app-font-size-2xl)',
          fontWeight: 700,
          lineHeight: 'var(--app-line-height-tight)',
          marginTop: 'var(--app-space-6)',
          marginBottom: 'var(--app-space-4)',
        },
        h2: {
          fontSize: 'var(--app-font-size-xl)',
          fontWeight: 700,
          lineHeight: 'var(--app-line-height-tight)',
          marginTop: 'var(--app-space-6)',
          marginBottom: 'var(--app-space-3)',
        },
        h3: {
          fontSize: 'var(--app-font-size-lg)',
          fontWeight: 600,
          lineHeight: 'var(--app-line-height-normal)',
          marginTop: 'var(--app-space-5)',
          marginBottom: 'var(--app-space-3)',
        },
        h4: {
          fontSize: 'var(--app-font-size-md)',
          fontWeight: 600,
          lineHeight: 'var(--app-line-height-normal)',
          marginTop: 'var(--app-space-5)',
          marginBottom: 'var(--app-space-2)',
        },
        h5: {
          fontSize: 'var(--app-font-size-md)',
          fontWeight: 600,
          lineHeight: 'var(--app-line-height-normal)',
          marginTop: 'var(--app-space-4)',
          marginBottom: 'var(--app-space-2)',
        },
        h6: {
          fontSize: 'var(--app-font-size-sm)',
          fontWeight: 600,
          lineHeight: 'var(--app-line-height-normal)',
          marginTop: 'var(--app-space-4)',
          marginBottom: 'var(--app-space-2)',
        },
      },
      paragraph: {
        marginTop: '0',
        marginBottom: 'var(--app-space-4)',
      },
      code: {
        fontSize: 'var(--app-font-size-sm)',
        lineHeight: 'var(--app-line-height-relaxed)',
      },
      inlineCode: {
        paddingBlock: '0.16em',
        paddingInline: '0.36em',
        border: '1px solid var(--app-border)',
        borderRadius: 'var(--app-radius-sm)',
        background: 'var(--app-surface-code)',
        fontFamily: 'var(--app-font-mono)',
        fontSize: '0.9em',
        whiteSpace: 'break-spaces',
      },
      divider: {
        height: '1px',
        marginBlock: 'var(--app-space-5)',
        marginInline: '0',
        border: '0',
        borderBlockEnd: '1px solid var(--app-border)',
        background: 'var(--app-border)',
      },
      footnotes: {
        marginTop: 'var(--app-space-5)',
        paddingTop: 'var(--app-space-4)',
        borderTop: '1px solid var(--app-border)',
        color: 'var(--app-muted)',
        fontSize: 'var(--app-font-size-sm)',
      },
      syntax: {
        comment: 'var(--md-syntax-comment)',
        keyword: 'var(--md-syntax-keyword)',
        string: 'var(--md-syntax-string)',
        number: 'var(--md-syntax-number)',
        function: 'var(--md-syntax-function)',
        variable: 'var(--md-syntax-variable)',
        punctuation: 'var(--md-syntax-punctuation)',
        inserted: 'var(--md-syntax-inserted)',
        deleted: 'var(--md-syntax-deleted)',
      },
      radius: {
        sm: 'var(--app-radius-sm)',
        md: 'var(--app-radius-md)',
        lg: 'var(--app-radius-lg)',
      },
      spacing: {
        xs: 'var(--app-space-1)',
        sm: 'var(--app-space-2)',
        md: 'var(--app-space-3)',
        lg: 'var(--app-space-4)',
        xl: 'var(--app-space-5)',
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
