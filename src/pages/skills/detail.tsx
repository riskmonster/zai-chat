import type { ReactElement } from 'react'

import '@/styles/pages/skills/detail.scss'

import { useSkillDetailPage } from './hooks/useSkillDetailPage'
import SkillDetailView from './views/skill-detail-view'

export default function SkillDetailPage(): ReactElement {
  const controller = useSkillDetailPage()

  return <SkillDetailView {...controller} />
}
