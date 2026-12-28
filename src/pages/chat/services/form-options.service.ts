import { formOptionsApi } from '@/shared/api/form-options'

/**
 * cascade 表单字段的懒解析选项：source（如 corpus.disciplines）+
 * 已选上级参数 → 选项字符串列表。供 ChatRenderContext.resolveFormOptions 注入。
 */
export const formOptionsService = {
  async resolveOptions(
    source: string,
    selections: Record<string, string>,
  ): Promise<readonly string[]> {
    const result = await formOptionsApi.resolveOptions(source, { ...selections })
    return result.options
  },
}
