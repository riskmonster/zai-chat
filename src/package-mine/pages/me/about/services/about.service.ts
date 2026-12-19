import { aboutApi } from '@/shared/api/about'

/**
 * 关于页传输层：调用 OpenAPI 端点并做 DTO→领域映射。
 */
export interface AboutInfo {
  name: string
  version: string
  description: string
  content: string
}

export async function fetchAboutInfo(): Promise<AboutInfo> {
  const data = await aboutApi.getAbout()
  return {
    name: data.name,
    version: data.version,
    description: data.description,
    content: data.content,
  }
}
