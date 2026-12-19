export type ErrorCode =
  | 'AUTH_EXPIRED'
  | 'NETWORK_ERROR'
  | 'RATE_LIMITED'
  | 'REQUEST_FAILED'
  | 'SERVER_ERROR'
  | 'UNKNOWN_ERROR'

export interface AppErrorOptions {
  code: string
  message: string
  requestId?: string | undefined
  statusCode?: number | undefined
  retryAfterSeconds?: number | undefined
  retryable?: boolean | undefined
}

export class AppError extends Error {
  readonly code: string
  readonly requestId: string | undefined
  readonly statusCode: number | undefined
  readonly retryAfterSeconds: number | undefined
  readonly retryable: boolean

  constructor({
    code,
    message,
    requestId,
    statusCode,
    retryAfterSeconds,
    retryable = false,
  }: AppErrorOptions) {
    super(message)
    this.name = 'AppError'
    this.code = code
    this.requestId = requestId
    this.statusCode = statusCode
    this.retryAfterSeconds = retryAfterSeconds
    this.retryable = retryable
  }
}

function extractErrMsg(error: unknown): string | undefined {
  if (typeof error === 'object' && error !== null && 'errMsg' in error) {
    const errMsg = (error as { errMsg?: unknown }).errMsg
    if (typeof errMsg === 'string' && errMsg.length > 0) {
      return errMsg
    }
  }
  return undefined
}

export function toAppError(error: unknown, fallbackCode: ErrorCode = 'UNKNOWN_ERROR'): AppError {
  if (error instanceof AppError) {
    return error
  }

  if (error instanceof Error) {
    return new AppError({
      code: fallbackCode,
      message: error.message,
      retryable: fallbackCode === 'NETWORK_ERROR',
    })
  }

  const errMsg = extractErrMsg(error)
  if (errMsg !== undefined) {
    return new AppError({ code: fallbackCode, message: errMsg })
  }

  return new AppError({
    code: fallbackCode,
    message: typeof error === 'string' ? error : '请求失败，请稍后重试',
  })
}
