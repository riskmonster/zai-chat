import {
  usersMeUsingGet,
  usersMeUsingPatch,
  type UserProfileUpdateRequest,
} from '@/generated/openapi'

/**
 * 用户资料传输层：只封装 OpenAPI 端点调用，返回生成 DTO，不做领域映射。
 */
export const usersApi = {
  getMe(): ReturnType<typeof usersMeUsingGet> {
    return usersMeUsingGet({})
  },
  updateProfile(body: UserProfileUpdateRequest): ReturnType<typeof usersMeUsingPatch> {
    return usersMeUsingPatch({ body })
  },
}
