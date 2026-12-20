import Taro from '@tarojs/taro'

import { AppError, toAppError } from '@/shared/lib/errors'

import {
  createResponseError,
  ensureApiAccessToken,
  getConfiguredBaseUrl,
  getResponseHeader,
  notifyUnauthorized,
  type ApiErrorResponse,
} from '../openapi-request'

interface ApiEnvelope {
  code?: unknown
  message?: unknown
  requestId?: unknown
  data?: unknown
}

const UPLOAD_TIMEOUT_MS = 300_000
const EXPORT_TIMEOUT_MS = 120_000
const DEFAULT_DOCUMENT_FILENAME = 'document'

export type DocumentExportFormat = 'markdown' | 'docx'

export interface DocumentExportInput {
  title: string
  format: DocumentExportFormat
  content: string
}

export type UploadedFileKind = 'pdf' | 'image' | 'document' | 'artifact'

export interface UploadedFile {
  id: string
  fileName: string
  mimeType: string
  sizeBytes: number
  kind: UploadedFileKind
  pageCount: number | null
}

function parseJsonBody(raw: string): unknown {
  try {
    return JSON.parse(raw) as unknown
  } catch {
    return undefined
  }
}

function authHeader(token: string | null): Record<string, string> {
  return {
    Accept: 'application/json',
    ...(token !== null && token.length > 0 ? { Authorization: `Bearer ${token}` } : {}),
  }
}

function toEnvelopeError(
  statusCode: number,
  body: unknown,
  header: Record<string, string> | undefined,
): AppError {
  if (statusCode === 401) {
    notifyUnauthorized()
  }
  const errorBody = (
    typeof body === 'object' && body !== null ? body : {}
  ) as Partial<ApiErrorResponse>
  return createResponseError(
    statusCode,
    {
      code: typeof errorBody.code === 'string' ? errorBody.code : '',
      message: typeof errorBody.message === 'string' ? errorBody.message : '',
      requestId: typeof errorBody.requestId === 'string' ? errorBody.requestId : '',
    },
    getResponseHeader(header, 'retry-after'),
  )
}

function toDownloadError(statusCode: number): AppError {
  if (statusCode === 401) {
    notifyUnauthorized()
    return new AppError({ code: 'AUTH_EXPIRED', message: '登录已过期', statusCode })
  }
  return new AppError({
    code: statusCode === 413 ? 'EXPORT_TOO_LARGE' : 'REQUEST_FAILED',
    message: statusCode === 413 ? '导出内容过大，请分段导出' : '导出失败，请稍后重试',
    statusCode,
    retryable: statusCode >= 500,
  })
}

function sanitizeFileStem(name: string): string {
  const cleaned = name.replace(/[^\w\-.一-鿿]+/g, '_').replace(/^[._\s]+|[._\s]+$/g, '')
  return cleaned.length > 0 ? cleaned : 'document'
}

function toUploadedFile(raw: unknown): UploadedFile {
  const data = typeof raw === 'object' && raw !== null ? (raw as Record<string, unknown>) : {}
  const kind = data.kind
  return {
    id: typeof data.id === 'string' ? data.id : '',
    fileName: typeof data.fileName === 'string' ? data.fileName : DEFAULT_DOCUMENT_FILENAME,
    mimeType: typeof data.mimeType === 'string' ? data.mimeType : '',
    sizeBytes: typeof data.sizeBytes === 'number' ? data.sizeBytes : 0,
    kind:
      kind === 'pdf' || kind === 'image' || kind === 'document' || kind === 'artifact'
        ? kind
        : 'document',
    pageCount: typeof data.pageCount === 'number' ? data.pageCount : null,
  }
}

/**
 * 文件传输层：multipart 上传走 Taro.uploadFile；附件持久化、下载与导出
 * 分别对应 /files/upload、/files/{id}/download、/files/exports。
 */
export const filesApi = {
  async uploadFile(filePath: string, filename?: string): Promise<UploadedFile> {
    const token = await ensureApiAccessToken()
    let response: Awaited<ReturnType<typeof Taro.uploadFile>>
    try {
      response = await Taro.uploadFile({
        url: `${getConfiguredBaseUrl()}/api/v1/files/upload`,
        filePath,
        name: 'file',
        timeout: UPLOAD_TIMEOUT_MS,
        formData: { filename: filename ?? DEFAULT_DOCUMENT_FILENAME },
        header: authHeader(token),
      })
    } catch (error) {
      throw toAppError(error, 'NETWORK_ERROR')
    }
    const body = parseJsonBody(response.data) as ApiEnvelope | undefined
    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw toEnvelopeError(response.statusCode, body, response.header)
    }
    return toUploadedFile(body?.data)
  },

  async downloadFile(fileId: string): Promise<string> {
    const token = await ensureApiAccessToken()
    let response: Awaited<ReturnType<typeof Taro.downloadFile>>
    try {
      response = await Taro.downloadFile({
        url: `${getConfiguredBaseUrl()}/api/v1/files/${encodeURIComponent(fileId)}/download`,
        header: authHeader(token),
        timeout: UPLOAD_TIMEOUT_MS,
      })
    } catch (error) {
      throw toAppError(error, 'NETWORK_ERROR')
    }
    if (response.statusCode === 401) {
      notifyUnauthorized()
      throw new AppError({ code: 'AUTH_EXPIRED', message: '登录已过期', statusCode: 401 })
    }
    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw new AppError({
        code: 'REQUEST_FAILED',
        message: '文件下载失败',
        statusCode: response.statusCode,
        retryable: response.statusCode >= 500,
      })
    }
    return response.tempFilePath
  },

  async exportDocument(input: DocumentExportInput): Promise<string> {
    const token = await ensureApiAccessToken()
    const userDataPath = Taro.env.USER_DATA_PATH
    if (userDataPath === undefined || userDataPath.length === 0) {
      throw new AppError({ code: 'REQUEST_FAILED', message: '当前环境不支持文件导出' })
    }
    const extension = input.format === 'docx' ? 'docx' : 'md'
    const fileName = `${sanitizeFileStem(input.title)}.${extension}`
    const targetPath = `${userDataPath}/exports/${fileName}`
    let response: Awaited<ReturnType<typeof Taro.request>>
    try {
      response = await Taro.request({
        url: `${getConfiguredBaseUrl()}/api/v1/files/exports`,
        method: 'POST',
        header: {
          ...authHeader(token),
          'Content-Type': 'application/json',
        },
        data: JSON.stringify({
          title: input.title,
          format: input.format,
          content: input.content,
        }),
        responseType: 'arraybuffer',
        timeout: EXPORT_TIMEOUT_MS,
      })
    } catch (error) {
      throw toAppError(error, 'NETWORK_ERROR')
    }

    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw toDownloadError(response.statusCode)
    }
    const data = response.data
    if (!(data instanceof ArrayBuffer) && !ArrayBuffer.isView(data)) {
      throw new AppError({ code: 'REQUEST_FAILED', message: '导出响应格式异常' })
    }
    const bytes =
      data instanceof ArrayBuffer
        ? new Uint8Array(data)
        : new Uint8Array(data.buffer, data.byteOffset, data.byteLength)
    try {
      const fs = Taro.getFileSystemManager()
      fs.mkdirSync(`${userDataPath}/exports`, true)
      fs.writeFileSync(targetPath, bytes.buffer as ArrayBuffer)
    } catch {
      throw new AppError({ code: 'REQUEST_FAILED', message: '导出文件写入失败' })
    }
    return targetPath
  },
}
