import { describe, expect, it } from 'vitest'

import { buildMeMenuGroups } from '@/pages/me/models/me-page.model'

describe('buildMeMenuGroups', () => {
  it('groups clear history, privacy and about into one general group', () => {
    const groups = buildMeMenuGroups()

    expect(groups).toHaveLength(1)
    const items = groups[0]?.items ?? []
    expect(items.map((item) => item.id)).toEqual(['clearHistory', 'privacy', 'about'])
    expect(items[0]?.action).toBe('clearHistory')
    expect(items[0]?.url).toBeUndefined()
    expect(items[1]?.url).toBe('/package-mine/pages/me/privacy/index')
    expect(items[2]?.url).toBe('/package-mine/pages/me/about/index')
  })
})
