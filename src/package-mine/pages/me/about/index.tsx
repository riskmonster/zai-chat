import type { ReactElement } from 'react'

import '@/styles/package-mine/pages/me/about/index.scss'

import { useAboutPage } from './hooks/useAboutPage'
import AboutView from './views/about-view'

export default function AboutPage(): ReactElement {
  const controller = useAboutPage()

  return <AboutView {...controller} />
}
