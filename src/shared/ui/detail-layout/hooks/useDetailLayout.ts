import { Router } from 'tarojs-router-next'

import type { DetailLayoutController, DetailLayoutProps } from '../models/detail-layout.model'

export function useDetailLayout(props: DetailLayoutProps): DetailLayoutController {
  const {
    mark = '',
    icon,
    title,
    summary = '',
    tone = 'primary',
    description = '',
    children,
    actionLabel,
    actionUrl,
    actionParams = {},
    actionLoading: isActionLoading = false,
    actionDisabled: isActionDisabled = false,
    className = '',
  } = props

  const hasMark = mark.length > 0
  const hasDescription = description.trim().length > 0
  const hasBody = children !== undefined || hasDescription

  return {
    model: {
      mark,
      icon,
      title,
      summary,
      tone,
      description,
      children,
      actionLabel,
      actionUrl,
      actionParams,
      isActionLoading,
      isActionDisabled,
      className,
      hasMark: hasMark || icon !== undefined,
      hasSummary: summary.length > 0,
      hasBody,
      showDescriptionCard: children === undefined && hasDescription,
    },
    actions: {
      handleAction: () => {
        void Router.navigate({ url: actionUrl }, { params: actionParams })
      },
    },
  }
}
