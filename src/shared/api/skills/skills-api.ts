import { skillsUsingGet } from '@/generated/openapi'

/**
 * 技能目录传输层：只封装 OpenAPI 端点调用，返回生成 DTO，不做领域映射。
 */
export const skillsApi = {
  listSkills(): ReturnType<typeof skillsUsingGet> {
    return skillsUsingGet({})
  },
}
