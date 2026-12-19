import { describe, expect, it } from 'vitest'

import { AppError, toAppError } from '@/shared/lib/errors'

describe('toAppError', () => {
  it('returns AppError instances unchanged', () => {
    const error = new AppError({ code: 'REQUEST_FAILED', message: 'boom' })
    expect(toAppError(error)).toBe(error)
  })

  it('uses Error.message for Error instances', () => {
    const result = toAppError(new Error('network down'), 'NETWORK_ERROR')
    expect(result.code).toBe('NETWORK_ERROR')
    expect(result.message).toBe('network down')
    expect(result.retryable).toBe(true)
  })

  it('surfaces errMsg from Taro-style error objects', () => {
    const result = toAppError({ errMsg: 'uploadFile:fail url not in domain list' }, 'NETWORK_ERROR')
    expect(result.code).toBe('NETWORK_ERROR')
    expect(result.message).toBe('uploadFile:fail url not in domain list')
  })

  it('ignores empty or non-string errMsg', () => {
    expect(toAppError({ errMsg: '' }).message).toBe('请求失败，请稍后重试')
    expect(toAppError({ errMsg: 42 }).message).toBe('请求失败，请稍后重试')
  })

  it('uses string errors as message', () => {
    expect(toAppError('plain failure').message).toBe('plain failure')
  })

  it('falls back to generic message for unknown shapes', () => {
    const result = toAppError({ foo: 'bar' })
    expect(result.code).toBe('UNKNOWN_ERROR')
    expect(result.message).toBe('请求失败，请稍后重试')
  })
})
