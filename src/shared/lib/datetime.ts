import dayjs from 'dayjs'
import 'dayjs/locale/zh-cn'

/** 解析 ISO 时间字符串；无效输入返回 null */
function parseDateTime(value: string): dayjs.Dayjs | null {
  const date = dayjs(value)
  return date.isValid() ? date : null
}

/**
 * 会话列表/消息气泡的简短时间标签：
 * 当天显示 HH:mm，其他日期显示 M/D。
 */
export function formatConversationTime(value: string): string {
  const date = parseDateTime(value)
  if (date === null) {
    return ''
  }
  if (date.isSame(dayjs(), 'day')) {
    return date.format('HH:mm')
  }
  return date.format('M/D')
}

/**
 * 聊天日期分隔标签：今天 / M月D日 星期X / 跨年带年份前缀。
 */
export function formatChatDayLabel(date: Date): string {
  const target = dayjs(date)
  const now = dayjs()
  if (target.isSame(now, 'day')) {
    return '今天'
  }
  const base = `${target.format('M月D日')} ${target.locale('zh-cn').format('dddd')}`
  if (target.isSame(now, 'year')) {
    return base
  }
  return `${target.format('YYYY年')}${base}`
}
