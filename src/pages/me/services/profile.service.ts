import { usersApi } from '@/shared/api/users'

/**
 * 个人资料领域输入：昵称必填，头像为微信 chooseAvatar 产出的 data URL。
 */
export interface ProfileUpdateInput {
  nickname: string
  avatarData?: string
}

/**
 * 个人资料服务：薄路由层，调用传输层并做领域→DTO 映射。
 */
export async function updateProfile(input: ProfileUpdateInput): Promise<void> {
  await usersApi.updateProfile({
    nickname: input.nickname,
    ...(input.avatarData !== undefined && input.avatarData.length > 0
      ? { avatarData: input.avatarData }
      : {}),
  })
}
