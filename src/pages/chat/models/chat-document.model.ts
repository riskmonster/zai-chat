/** 文档翻译直传入口的领域常量与纯函数（与传输层 DTO 解耦） */

/** 微信文件选择器可选的文档扩展名：后端翻译管线仅接受 PDF */
export const TRANSLATION_PICK_EXTENSIONS = ['pdf'] as const

/** 相册/拍摄图片在上传时使用的兜底文件名（chooseMedia 不返回原始文件名） */
export function imageFileNameFromPath(path: string): string {
  const match = /\.([a-zA-Z0-9]+)(?:[?#].*)?$/.exec(path)
  const ext = match?.[1]?.toLowerCase() ?? 'jpg'
  return `photo.${ext}`
}
