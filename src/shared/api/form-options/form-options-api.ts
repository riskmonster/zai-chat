import { formOptionsUsingPost } from '@/generated/openapi'

/**
 * 表单动态选项传输层：只封装 OpenAPI 端点调用，返回生成 DTO，不做领域映射。
 */
export const formOptionsApi = {
  resolveOptions(
    source: string,
    selections: Record<string, unknown>,
  ): ReturnType<typeof formOptionsUsingPost> {
    return formOptionsUsingPost({ body: { source, selections } })
  },
}
