import { useRequireAuth } from '@/shared/auth/auth-hooks'

import { ABOUT_PAGE_COPY, type AboutPageController } from '../models/about-page.model'

export function useAboutPage(): AboutPageController {
  useRequireAuth()

  return {
    model: {
      title: ABOUT_PAGE_COPY.title,
      description: ABOUT_PAGE_COPY.description,
      version: ABOUT_PAGE_COPY.version,
      versionNote: ABOUT_PAGE_COPY.versionNote,
    },
  }
}
