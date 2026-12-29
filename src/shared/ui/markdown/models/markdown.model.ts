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

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

function blockToMarkdown(block: unknown): string {
  if (!isRecord(block)) {
    return ''
  }
  if (block.type === 'markdown' && typeof block.text === 'string') {
    return block.text
  }
  if (block.type === 'card') {
    const title = typeof block.title === 'string' ? block.title : ''
    const body = typeof block.body === 'string' ? block.body : ''
    return title ? `## ${title}\n\n${body}` : body
  }
  if (block.type === 'list' && Array.isArray(block.items)) {
    return block.items
      .filter((item): item is string => typeof item === 'string')
      .map((item) => `- ${item}`)
      .join('\n')
  }
  if (block.type === 'source' && typeof block.title === 'string') {
    const url = typeof block.url === 'string' ? block.url : ''
    return `[${block.title}](${url})`
  }
  return ''
}

function envelopeResultToMarkdown(result: unknown): string | undefined {
  if (!isRecord(result)) {
    return undefined
  }
  if (typeof result.text === 'string' && result.text.trim().length > 0) {
    return result.text
  }
  if (Array.isArray(result.blocks)) {
    const markdown = result.blocks.map(blockToMarkdown).filter(Boolean).join('\n\n')
    return markdown.length > 0 ? markdown : undefined
  }
  return undefined
}

/**
 * 历史消息兜底：content 持久化异常时 result.text 可能是整段原始 envelope
 * JSON（如模型把 response_format 的 json_object 当成 type 输出）。整体或
 * 首尾大括号切片可解析为 envelope 时还原展示文本，否则原样返回。
 */
function extractEnvelopeMarkdown(text: string): string | undefined {
  const trimmed = text.trim()
  if (!trimmed.startsWith('{')) {
    return undefined
  }
  const firstBrace = trimmed.indexOf('{')
  const lastBrace = trimmed.lastIndexOf('}')
  const candidates =
    firstBrace === 0 && lastBrace === trimmed.length - 1
      ? [trimmed]
      : [trimmed.slice(firstBrace, lastBrace + 1)]
  for (const candidate of candidates) {
    try {
      const parsed: unknown = JSON.parse(candidate)
      if (isRecord(parsed)) {
        const markdown = envelopeResultToMarkdown(parsed.result)
        if (markdown !== undefined) {
          return markdown
        }
      }
    } catch {
      continue
    }
  }
  return undefined
}

const FENCE_SEGMENT_RE = /(```[\s\S]*?(?:```|$))/g
const ESCAPE_CHARS: Record<string, string> = {
  n: '\n',
  r: '\r',
  t: '\t',
  '"': '"',
  "'": "'",
  '\\': '\\',
  '/': '/',
  b: '\b',
  f: '\f',
}

function decodeEscapedSegment(segment: string): string {
  let decoded = ''
  for (let index = 0; index < segment.length; index += 1) {
    const char = segment.charAt(index)
    const escaped = char === '\\' ? ESCAPE_CHARS[segment.charAt(index + 1)] : undefined
    if (escaped !== undefined) {
      decoded += escaped
      index += 1
      continue
    }
    decoded += char
  }
  return decoded
}

/**
 * 模型偶发把换行双重转义（JSON 源中的 \\n 落到文本里成为字面量 \n）。
 * 仅当字面量 \n 出现 2 次及以上时才解码，避免误伤 "C:\new" 这类单次
 * 反斜杠文本；围栏代码块内的内容不解码。
 */
function decodeLiteralEscapes(text: string): string {
  const literalNewlines = text.match(/\\n/g)
  if (literalNewlines === null || literalNewlines.length < 2) {
    return text
  }
  return text
    .split(FENCE_SEGMENT_RE)
    .map((segment, index) => (index % 2 === 1 ? segment : decodeEscapedSegment(segment)))
    .join('')
}

function normalizeMarkdownText(raw: string): string {
  const extracted = extractEnvelopeMarkdown(raw)
  return decodeLiteralEscapes(extracted ?? raw)
}

export function toMarkdownModel(props: MarkdownProps): MarkdownModel {
  return {
    text: normalizeMarkdownText(props.text),
    isStreaming: props.isStreaming === true,
    className: props.className ?? '',
  }
}
