const RUN_ERROR_MESSAGES = new Map<string, string>([
  ['MODEL_NOT_CONFIGURED', '尚未配置模型，请先在「我的-模型设置」中添加 API Key'],
  ['MODEL_AUTH_FAILED', '模型密钥无效或已过期，请到模型设置检查'],
  ['MODEL_UNAVAILABLE', '模型服务暂时不可用，请稍后重试'],
  ['MODEL_RATE_LIMITED', '模型请求频率受限，请稍后重试'],
  ['MODEL_CONTEXT_TOO_LARGE', '对话内容超出模型上下文长度，请开启新会话'],
  ['MODEL_CONTENT_REJECTED', '内容未通过模型安全审核，请调整后重试'],
  ['MODEL_NOT_FOUND', '模型不存在或服务地址无效，请检查模型设置'],
  ['MODEL_REQUEST_INVALID', '模型请求参数无效，请检查模型设置'],
  ['MODEL_CREDENTIALS_INVALID', '模型凭据不可用，请检查模型设置'],
  ['SKILL_UNKNOWN', '未知的技能，请重新选择'],
  ['SKILL_SUB_UNKNOWN', '未知的技能子类，请重新选择'],
  ['SKILL_PARAMS_INVALID', '技能参数不合法，请调整后重试'],
  ['SKILL_PROMPT_UNAVAILABLE', '技能提示词暂不可用，请稍后重试'],
  ['MODEL_MANAGED_KEY_UNAVAILABLE', '平台模型暂不可用，请配置自己的 API Key'],
  ['MODEL_QUOTA_EXCEEDED', '今日平台模型额度已用完，请配置自己的 API Key 或明天再试'],
])

const DEFAULT_RUN_ERROR_MESSAGE = '生成失败，请稍后重试'

export function describeRunErrorCode(code: string | undefined): string {
  if (code === undefined) {
    return DEFAULT_RUN_ERROR_MESSAGE
  }
  return RUN_ERROR_MESSAGES.get(code) ?? DEFAULT_RUN_ERROR_MESSAGE
}
