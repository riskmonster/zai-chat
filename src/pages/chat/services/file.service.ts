import { filesApi } from '@/shared/api/files'

import type { DocumentExportFormat, UploadedFile } from '@/shared/api/files'

export type { DocumentExportFormat, UploadedFile } from '@/shared/api/files'

/** 文档薄路由：附件上传下载与译文导出，不做领域映射以外的加工 */
export const fileService = {
  async uploadAttachment(filePath: string, filename?: string): Promise<UploadedFile> {
    return filesApi.uploadFile(filePath, filename)
  },
  async downloadFile(fileId: string): Promise<string> {
    return filesApi.downloadFile(fileId)
  },
  async exportDocument(input: {
    title: string
    format: DocumentExportFormat
    content: string
  }): Promise<string> {
    return filesApi.exportDocument(input)
  },
}
