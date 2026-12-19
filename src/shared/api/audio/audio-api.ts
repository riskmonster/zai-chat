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

const UPLOAD_TIMEOUT_MS = 120_000
const DEFAULT_AUDIO_FILENAME = 'voice.mp3'

function parseJsonBody(raw: string): unknown {
  try {
    return JSON.parse(raw) as unknown
  } catch {
    return undefined
  }
}

/**
 * 音频上传传输层：multipart 不走 OpenAPI JSON 客户端，直接使用 Taro.uploadFile，
 * 但复用同一套 envelope/错误映射约定。
 */
export const audioApi = {
  async transcribe(tempFilePath: string): Promise<string> {
    const token = await ensureApiAccessToken()
    let response: Awaited<ReturnType<typeof Taro.uploadFile>>
    try {
      response = await Taro.uploadFile({
        url: `${getConfiguredBaseUrl()}/api/v1/audio/transcriptions`,
        filePath: tempFilePath,
        name: 'file',
        timeout: UPLOAD_TIMEOUT_MS,
        formData: { filename: DEFAULT_AUDIO_FILENAME },
        header: {
          Accept: 'application/json',
          ...(token !== null && token.length > 0 ? { Authorization: `Bearer ${token}` } : {}),
        },
      })
    } catch (error) {
      throw toAppError(error, 'NETWORK_ERROR')
    }

    const body = parseJsonBody(response.data)
    if (response.statusCode < 200 || response.statusCode >= 300) {
      if (response.statusCode === 401) {
        notifyUnauthorized()
      }
      const errorBody = (
        typeof body === 'object' && body !== null ? body : {}
      ) as Partial<ApiErrorResponse>
      throw createResponseError(
        response.statusCode,
        {
          code: typeof errorBody.code === 'string' ? errorBody.code : '',
          message: typeof errorBody.message === 'string' ? errorBody.message : '',
          requestId: typeof errorBody.requestId === 'string' ? errorBody.requestId : '',
        },
        getResponseHeader(response.header, 'retry-after'),
      )
    }

    const envelope = typeof body === 'object' && body !== null ? (body as ApiEnvelope) : undefined
    if (envelope?.code !== 0) {
      throw new AppError({
        code: 'REQUEST_FAILED',
        message: typeof envelope?.message === 'string' ? envelope.message : '语音识别失败，请重试',
        requestId: typeof envelope?.requestId === 'string' ? envelope.requestId : undefined,
        statusCode: response.statusCode,
      })
    }
    const data = envelope.data
    const text =
      typeof data === 'object' && data !== null ? (data as Record<string, unknown>).text : undefined
    return typeof text === 'string' ? text : ''
  },
}
