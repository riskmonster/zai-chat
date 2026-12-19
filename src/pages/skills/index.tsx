import type { ReactElement } from 'react'

import '@/styles/pages/skills/index.scss'

import { AppTabBar } from '@/shared/ui/shell'

import { useSkillsPage } from './hooks/useSkillsPage'
import SkillsView from './views/skills-view'

export default function SkillsPage(): ReactElement {
  const controller = useSkillsPage()

  return (
    <>
      <SkillsView {...controller} />
      <AppTabBar active='skills' />
    </>
  )
}
