const configuredBaseUrl = process.env.TARO_APP_API_BASE_URL

if (configuredBaseUrl === undefined || configuredBaseUrl.trim().length === 0) {
  throw new Error('TARO_APP_API_BASE_URL is required')
}

export const API_BASE_URL = configuredBaseUrl.replace(/\/$/, '')
