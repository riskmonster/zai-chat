import { describe, expect, it } from 'vitest'

import { APP_TAB_ITEMS, getAppTabItem } from '@/shared/ui/app-tab-bar/models/app-tab-bar.model'

describe('app-tab-bar model', () => {
  it('exposes the three tab pages in order', () => {
    expect(APP_TAB_ITEMS.map((item) => item.key)).toEqual(['chat', 'skills', 'me'])
    expect(APP_TAB_ITEMS.map((item) => item.pagePath)).toEqual([
      '/pages/chat/index',
      '/pages/skills/index',
      '/pages/me/index',
    ])
  })

  it('resolves items by key', () => {
    expect(getAppTabItem('skills').label).toBe('技能')
  })
})
