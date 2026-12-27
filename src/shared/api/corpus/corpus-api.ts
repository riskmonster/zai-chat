import { corpusCatalogUsingGet } from '@/generated/openapi'

/**
 * 语料目录传输层：只封装 OpenAPI 端点调用，返回生成 DTO，不做领域映射。
 */
export const corpusApi = {
  getCatalog(): ReturnType<typeof corpusCatalogUsingGet> {
    return corpusCatalogUsingGet({})
  },
}
