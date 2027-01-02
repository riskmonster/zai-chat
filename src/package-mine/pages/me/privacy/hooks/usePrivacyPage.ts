import { APP_PRIVACY } from '@/shared/config/app-legal'

import type { PrivacyPageController } from '../models/privacy-page.model'

export function usePrivacyPage(): PrivacyPageController {
  return {
    model: {
      title: APP_PRIVACY.title,
      content: APP_PRIVACY.content,
    },
  }
}
