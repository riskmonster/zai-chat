import {
  llmProvidersUsingGet,
  meModelConfigUsingDelete,
  meModelConfigUsingGet,
  meModelConfigUsingPut,
  meModelConfigVerifyUsingPost,
} from '@/generated/openapi'
import type { UpsertModelConfigRequest } from '@/generated/openapi/types'

/**
 * 模型配置传输层：只封装 OpenAPI 端点调用，返回生成 DTO，不做领域映射。
 * 领域类型（ModelProviderInfo/ModelConfigView）与 camelCase 映射由
 * pages/me 的领域模型负责。
 */
export const modelConfigApi = {
  listProviders(): ReturnType<typeof llmProvidersUsingGet> {
    return llmProvidersUsingGet({})
  },
  getConfig(): ReturnType<typeof meModelConfigUsingGet> {
    return meModelConfigUsingGet({})
  },
  saveConfig(body: UpsertModelConfigRequest): ReturnType<typeof meModelConfigUsingPut> {
    return meModelConfigUsingPut({ body })
  },
  removeConfig(): ReturnType<typeof meModelConfigUsingDelete> {
    return meModelConfigUsingDelete({})
  },
  verifyConfig(): ReturnType<typeof meModelConfigVerifyUsingPost> {
    return meModelConfigVerifyUsingPost({})
  },
}
