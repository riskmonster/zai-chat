import { audioApi as transport } from '@/shared/api/audio'

/** 语音消息薄路由：上传录音并返回转写文本，不做领域映射以外的加工 */
export const voiceService = {
  async transcribe(tempFilePath: string): Promise<string> {
    return transport.transcribe(tempFilePath)
  },
}
