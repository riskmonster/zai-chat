import { aboutUsingGet } from '@/generated/openapi'

/**
 * 关于信息传输层：只封装 OpenAPI 端点调用，返回生成 DTO，不做领域映射。
 */
export const aboutApi = {
  getAbout(): ReturnType<typeof aboutUsingGet> {
    return aboutUsingGet({})
  },
}
