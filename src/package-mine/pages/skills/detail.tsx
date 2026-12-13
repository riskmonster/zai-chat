import type { ReactElement } from 'react'

import '@/styles/package-mine/pages/skills/detail.scss'

import { useSkillDetailPage } from '@/pages/skills/hooks/useSkillDetailPage'
import SkillDetailView from '@/pages/skills/views/skill-detail-view'

export default function SkillDetailPage(): ReactElement {
  const controller = useSkillDetailPage()

  return <SkillDetailView {...controller} />
}
