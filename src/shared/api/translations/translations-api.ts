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

export type TranslationDocType = 'paper' | 'guideline' | 'textbook' | 'other'

export interface TranslationJob {
  id: string
  filename: string
  pageCount: number
  status: string
  docType: string
  sourceLang: string
  targetLang: string
  hasTextLayer: boolean | null
  counters: Record<string, unknown> | null
  errorCode: string | null
  errorMessage: string | null
  cancelRequested: boolean
  createdAt: string
  updatedAt: string
  completedAt: string | null
}

interface TranslationPageStatus {
  pageNo: number
  status: string
  attempts: number
}

export interface TranslationJobDetail extends TranslationJob {
  pages: TranslationPageStatus[]
}

interface TranslationBlock {
  type: string
  text: string
}

export interface TranslationPageDetail {
  pageNo: number
  status: string
  attempts: number
  sourceBlocks: TranslationBlock[] | null
  translatedBlocks: TranslationBlock[] | null
  verifyReport: Record<string, unknown> | null
  errorCode: string | null
  errorMessage: string | null
}

interface ApiEnvelope {
  code?: unknown
  message?: unknown
  requestId?: unknown
  data?: unknown
}

const UPLOAD_TIMEOUT_MS = 600_000
const DOWNLOAD_TIMEOUT_MS = 120_000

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

function envelopeData(body: unknown): Record<string, unknown> {
  return typeof body === 'object' && body !== null ? (body as Record<string, unknown>) : {}
}

function toTranslationJob(raw: unknown): TranslationJob {
  const data = envelopeData(raw)
  return {
    id: typeof data.id === 'string' ? data.id : '',
    filename: typeof data.filename === 'string' ? data.filename : '',
    pageCount: typeof data.pageCount === 'number' ? data.pageCount : 0,
    status: typeof data.status === 'string' ? data.status : 'queued',
    docType: typeof data.docType === 'string' ? data.docType : 'other',
    sourceLang: typeof data.sourceLang === 'string' ? data.sourceLang : 'zh',
    targetLang: typeof data.targetLang === 'string' ? data.targetLang : 'ja',
    hasTextLayer: typeof data.hasTextLayer === 'boolean' ? data.hasTextLayer : null,
    counters:
      typeof data.counters === 'object' && data.counters !== null
        ? (data.counters as Record<string, unknown>)
        : null,
    errorCode: typeof data.errorCode === 'string' ? data.errorCode : null,
    errorMessage: typeof data.errorMessage === 'string' ? data.errorMessage : null,
    cancelRequested: data.cancelRequested === true,
    createdAt: typeof data.createdAt === 'string' ? data.createdAt : '',
    updatedAt: typeof data.updatedAt === 'string' ? data.updatedAt : '',
    completedAt: typeof data.completedAt === 'string' ? data.completedAt : null,
  }
}

function toPageStatus(raw: unknown): TranslationPageStatus {
  const data = envelopeData(raw)
  return {
    pageNo: typeof data.pageNo === 'number' ? data.pageNo : 0,
    status: typeof data.status === 'string' ? data.status : 'pending',
    attempts: typeof data.attempts === 'number' ? data.attempts : 0,
  }
}

function toTranslationPage(raw: unknown): TranslationPageDetail {
  const data = envelopeData(raw)
  const blocks = (value: unknown): TranslationBlock[] | null =>
    Array.isArray(value)
      ? value.map((item) => {
          const block = envelopeData(item)
          return {
            type: typeof block.type === 'string' ? block.type : 'para',
            text: typeof block.text === 'string' ? block.text : '',
          }
        })
      : null
  return {
    pageNo: typeof data.pageNo === 'number' ? data.pageNo : 0,
    status: typeof data.status === 'string' ? data.status : 'pending',
    attempts: typeof data.attempts === 'number' ? data.attempts : 0,
    sourceBlocks: blocks(data.sourceBlocks),
    translatedBlocks: blocks(data.translatedBlocks),
    verifyReport:
      typeof data.verifyReport === 'object' && data.verifyReport !== null
        ? (data.verifyReport as Record<string, unknown>)
        : null,
    errorCode: typeof data.errorCode === 'string' ? data.errorCode : null,
    errorMessage: typeof data.errorMessage === 'string' ? data.errorMessage : null,
  }
}

function toJobDetail(raw: unknown): TranslationJobDetail {
  const data = envelopeData(raw)
  const pages = Array.isArray(data.pages) ? data.pages.map(toPageStatus) : []
  return { ...toTranslationJob(data), pages }
}

async function requestJson(path: string) {
  const token = await ensureApiAccessToken()
  let response: Awaited<ReturnType<typeof Taro.request>>
  try {
    response = await Taro.request({
      url: `${getConfiguredBaseUrl()}${path}`,
      method: 'GET',
      header: authHeader(token),
      timeout: UPLOAD_TIMEOUT_MS,
    })
  } catch (error) {
    throw toAppError(error, 'NETWORK_ERROR')
  }
  const body = parseJsonBody(typeof response.data === 'string' ? response.data : '')
  if (response.statusCode < 200 || response.statusCode >= 300) {
    throw toEnvelopeError(response.statusCode, body, response.header)
  }
  return body
}

/** 翻译任务传输层：PDF 走 multipart 上传建 job，状态/页详情 JSON 轮询，artifact 走 downloadFile */
export const translationsApi = {
  async createJob(
    filePath: string,
    filename: string,
    docType: TranslationDocType = 'other',
  ): Promise<TranslationJob> {
    const token = await ensureApiAccessToken()
    let response: Awaited<ReturnType<typeof Taro.uploadFile>>
    try {
      response = await Taro.uploadFile({
        url: `${getConfiguredBaseUrl()}/api/v1/translations`,
        filePath,
        name: 'file',
        timeout: UPLOAD_TIMEOUT_MS,
        formData: { docType, filename },
        header: authHeader(token),
      })
    } catch (error) {
      throw toAppError(error, 'NETWORK_ERROR')
    }
    const body = parseJsonBody(response.data) as ApiEnvelope | undefined
    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw toEnvelopeError(response.statusCode, body, response.header)
    }
    return toTranslationJob(body?.data)
  },

  async getJob(jobId: string): Promise<TranslationJobDetail> {
    const body = await requestJson(`/api/v1/translations/${jobId}`)
    return toJobDetail(envelopeData(body).data)
  },

  async cancelJob(jobId: string): Promise<TranslationJob> {
    const token = await ensureApiAccessToken()
    let response: Awaited<ReturnType<typeof Taro.request>>
    try {
      response = await Taro.request({
        url: `${getConfiguredBaseUrl()}/api/v1/translations/${jobId}/cancel`,
        method: 'POST',
        header: authHeader(token),
        timeout: UPLOAD_TIMEOUT_MS,
      })
    } catch (error) {
      throw toAppError(error, 'NETWORK_ERROR')
    }
    const body = parseJsonBody(typeof response.data === 'string' ? response.data : '')
    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw toEnvelopeError(response.statusCode, body, response.header)
    }
    return toTranslationJob(envelopeData(body).data)
  },

  async getPage(jobId: string, pageNo: number): Promise<TranslationPageDetail> {
    const body = await requestJson(`/api/v1/translations/${jobId}/pages/${String(pageNo)}`)
    return toTranslationPage(envelopeData(body).data)
  },

  async downloadArtifact(jobId: string): Promise<string> {
    const token = await ensureApiAccessToken()
    let response: Awaited<ReturnType<typeof Taro.downloadFile>>
    try {
      response = await Taro.downloadFile({
        url: `${getConfiguredBaseUrl()}/api/v1/translations/${jobId}/artifact`,
        header: authHeader(token),
        timeout: DOWNLOAD_TIMEOUT_MS,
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
        message: '译文文件下载失败',
        statusCode: response.statusCode,
        retryable: response.statusCode >= 500,
      })
    }
    return response.tempFilePath
  },
}
