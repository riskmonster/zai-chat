import { filesApi } from '@/shared/api/files'

import type { DocumentExportFormat, ParsedDocument } from '@/shared/api/files'

export type { DocumentExportFormat, ParsedDocument } from '@/shared/api/files'

/** 文档薄路由：文件选择后的解析上传与译文导出下载，不做领域映射以外的加工 */
export const fileService = {
  async parseDocument(filePath: string, filename?: string): Promise<ParsedDocument> {
    return filesApi.parseDocument(filePath, filename)
  },
  async exportDocument(input: {
    title: string
    format: DocumentExportFormat
    content: string
  }): Promise<string> {
    return filesApi.exportDocument(input)
  },
}
