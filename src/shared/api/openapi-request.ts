import Taro from '@tarojs/taro'

import { API_BASE_URL } from '@/shared/config/environment'
import { AppError, toAppError } from '@/shared/lib/errors'

interface ApiResponse<T> {
  code: number
  message: string
  requestId: string
  data: T
}

export interface ApiErrorResponse {
  code: string
  message: string
  requestId: string
}

export interface CustomRequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'
  params?: Record<string, unknown>
  headers?: Record<string, string>
  header?: Record<string, string>
  data?: unknown
  timeout?: number
  /**
   * 二进制/原始响应（文件下载等）：绕过 JSON 包络解包，直接返回响应体。
   * `'blob'` 在小程序端映射为 `'arraybuffer'`（Taro.request 不支持 blob）。
   */
  responseType?: 'text' | 'arraybuffer' | 'blob'
  /** 跳过 access token 主动续期（如刷新令牌请求自身，避免递归） */
  skipAuthRefresh?: boolean
}

export interface ApiClientConfiguration {
  baseUrl?: string
  getAccessToken?: () => string | null
  /**
   * 请求前异步获取 access token：实现方可在此完成到期续期。
   * 返回 null 表示无有效会话；未配置时回退 getAccessToken。
   */
  ensureAccessToken?: () => Promise<string | null>
  onUnauthorized?: () => void
}

type ResolvedApiClientConfiguration = Required<Omit<ApiClientConfiguration, 'ensureAccessToken'>> &
  Pick<ApiClientConfiguration, 'ensureAccessToken'>

const defaultConfiguration: ResolvedApiClientConfiguration = {
  baseUrl: API_BASE_URL,
  getAccessToken: () => null,
  onUnauthorized: () => undefined,
}

let configuration: ResolvedApiClientConfiguration = { ...defaultConfiguration }

export function configureApiClient(next: ApiClientConfiguration): void {
  configuration = {
    ...configuration,
    ...next,
  }
}

export function resetApiClientConfiguration(): void {
  configuration = { ...defaultConfiguration }
}

export function getConfiguredAccessToken(): string | null {
  return configuration.getAccessToken()
}

export function getConfiguredBaseUrl(): string {
  return configuration.baseUrl
}

/** 与 request() 相同的取 token 逻辑：优先 ensureAccessToken（可续期），回退静态 token */
export async function ensureApiAccessToken(): Promise<string | null> {
  return (await configuration.ensureAccessToken?.()) ?? configuration.getAccessToken()
}

/** 非 JSON 传输（如文件上传）复用同一 401 登出通知 */
export function notifyUnauthorized(): void {
  configuration.onUnauthorized()
}

function appendQuery(url: string, query?: Record<string, unknown>) {
  if (!query) {
    return url
  }

  const search = Object.entries(query)
    .filter(([, value]) => value !== undefined && value !== null)
    .map(([key, value]) => `${encodeURIComponent(key)}=${encodeURIComponent(String(value))}`)
    .join('&')

  if (!search) {
    return url
  }

  return `${url}${url.includes('?') ? '&' : '?'}${search}`
}

type UnwrapResponse<T> = T extends { data?: infer D } ? D : T

export default async function request<T>(
  url: string,
  options: CustomRequestOptions,
): Promise<UnwrapResponse<T>> {
  const method = options.method ?? 'GET'
  const params = options.params
  const requestUrl = appendQuery(`${configuration.baseUrl}${url}`, params)
  const token =
    options.skipAuthRefresh === true ? configuration.getAccessToken() : await ensureApiAccessToken()

  let response
  try {
    response = await Taro.request<ApiResponse<UnwrapResponse<T>> | ApiErrorResponse>({
      url: requestUrl,
      method,
      timeout: options.timeout ?? 60000,
      data: method === 'GET' ? undefined : options.data,
      ...(options.responseType !== undefined
        ? {
            responseType:
              options.responseType === 'blob' ? ('arraybuffer' as const) : options.responseType,
          }
        : {}),
      header: {
        Accept: 'application/json',
        ...(token !== null && token.length > 0 ? { Authorization: `Bearer ${token}` } : {}),
        ...options.header,
        ...options.headers,
      },
    })
  } catch (error) {
    throw toAppError(error, 'NETWORK_ERROR')
  }

  if (response.statusCode === 204) {
    return undefined as UnwrapResponse<T>
  }

  if (response.statusCode < 200 || response.statusCode >= 300) {
    if (response.statusCode === 401) {
      configuration.onUnauthorized()
    }
    const body = response.data as ApiErrorResponse
    throw createResponseError(
      response.statusCode,
      body,
      getResponseHeader(response.header, 'retry-after'),
    )
  }

  if (options.responseType !== undefined) {
    return response.data as unknown as UnwrapResponse<T>
  }

  const body = response.data as ApiResponse<UnwrapResponse<T>>
  if (body.code !== 0) {
    throw new AppError({
      code: 'REQUEST_FAILED',
      message: body.message || '请求失败',
      requestId: body.requestId,
      statusCode: response.statusCode,
    })
  }

  return body.data
}

export function createResponseError(
  statusCode: number,
  body: ApiErrorResponse,
  retryAfterHeader?: string,
): AppError {
  if (statusCode === 401) {
    return new AppError({
      code: body.code || 'AUTH_EXPIRED',
      message: body.message || '登录已过期',
      requestId: body.requestId,
      statusCode,
    })
  }

  if (statusCode === 429) {
    const retryAfterSeconds = Number.parseInt(retryAfterHeader ?? '', 10)
    return new AppError({
      code: body.code || 'RATE_LIMITED',
      message: body.message || '请求过于频繁，请稍后再试',
      requestId: body.requestId,
      statusCode,
      retryAfterSeconds: Number.isFinite(retryAfterSeconds) ? retryAfterSeconds : undefined,
      retryable: true,
    })
  }

  return new AppError({
    code: body.code || (statusCode >= 500 ? 'SERVER_ERROR' : 'REQUEST_FAILED'),
    message: body.message || `HTTP ${String(statusCode)}`,
    requestId: body.requestId,
    statusCode,
    retryable: statusCode >= 500,
  })
}

export function getResponseHeader(
  headers: Record<string, string> | undefined,
  name: string,
): string | undefined {
  if (!headers) {
    return undefined
  }
  const target = name.toLowerCase()
  const entry = Object.entries(headers).find(([key]) => key.toLowerCase() === target)
  return entry?.[1]
}
