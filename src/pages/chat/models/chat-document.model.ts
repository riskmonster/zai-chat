/** 支持文档附件入口的技能集合（一级 skill_id） */
export const FILE_ATTACH_SKILL_IDS: readonly string[] = ['translate']

/** 微信文件选择器可选的文档扩展名（与后端 ALLOWED_EXTENSIONS 的文本类一致） */
export const DOCUMENT_PICK_EXTENSIONS = ['txt', 'md', 'markdown', 'docx', 'pdf']

/** 相册/拍摄图片在上传时使用的兜底文件名（chooseMedia 不返回原始文件名） */
export function imageFileNameFromPath(path: string): string {
  const match = /\.([a-zA-Z0-9]+)(?:[?#].*)?$/.exec(path)
  const ext = match?.[1]?.toLowerCase() ?? 'jpg'
  return `photo.${ext}`
}

/** 单条用户消息携带的文档文本上限（需小于后端 16000 与前端输入上限） */
const DOCUMENT_CHUNK_CHARS = 14_000

/**
 * 把文档全文按段落边界切成 ≤ maxChars 的分片；
 * 超长自然段按硬切兜底，保证每段都能独立成消息。
 */
export function splitDocumentText(text: string, maxChars = DOCUMENT_CHUNK_CHARS): string[] {
  const normalized = text.replace(/\r\n/g, '\n').trim()
  if (normalized.length === 0) {
    return []
  }
  const chunks: string[] = []
  let current = ''
  const flush = () => {
    const trimmed = current.trim()
    if (trimmed.length > 0) {
      chunks.push(trimmed)
    }
    current = ''
  }
  for (const paragraph of normalized.split(/\n{2,}/)) {
    const piece = paragraph.trim()
    if (piece.length === 0) {
      continue
    }
    if (piece.length > maxChars) {
      flush()
      for (let offset = 0; offset < piece.length; offset += maxChars) {
        chunks.push(piece.slice(offset, offset + maxChars))
      }
      continue
    }
    if (current.length > 0 && current.length + piece.length + 2 > maxChars) {
      flush()
    }
    current = current.length > 0 ? `${current}\n\n${piece}` : piece
  }
  flush()
  return chunks
}

/** 组装文档分片的发送文本：保留「翻译」关键词触发技能 SOP 表单收敛 */
export function composeDocumentMessage(
  fileName: string,
  chunk: string,
  index: number,
  total: number,
): string {
  const partLabel = total > 1 ? `（第 ${String(index)}/${String(total)} 部分）` : ''
  return `请翻译文档《${fileName}》${partLabel}：\n\n${chunk}`
}
