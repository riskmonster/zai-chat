import { beforeEach, describe, expect, it, vi } from 'vitest'

import { corpusCatalogService } from '@/pages/chat/services/corpus-catalog.service'

const { getCatalogMock } = vi.hoisted(() => ({
  getCatalogMock: vi.fn(),
}))

vi.mock('@/shared/api/corpus/corpus-api', () => ({
  corpusApi: { getCatalog: getCatalogMock },
}))

describe('corpusCatalogService', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('maps the DTO catalog into domain disciplines', async () => {
    getCatalogMock.mockResolvedValue({
      disciplines: [
        {
          name: '内科学',
          items: [
            {
              kind: 'guideline',
              title: '高血圧治療ガイドライン2024',
              lang: 'ja',
              corpusPath: 'jp/内科学/guideline/高血圧治療ガイドライン2024.pdf',
              year: 2024,
              society: '日本高血圧学会',
              journal: null,
            },
            {
              kind: 'textbook',
              title: '内科学',
              lang: 'zh',
              corpusPath: 'zh/内科学/textbook/内科学.pdf',
            },
          ],
        },
      ],
    })

    const catalog = await corpusCatalogService.getCatalog()

    expect(catalog).toHaveLength(1)
    expect(catalog[0]?.name).toBe('内科学')
    expect(catalog[0]?.items[0]).toEqual({
      kind: 'guideline',
      title: '高血圧治療ガイドライン2024',
      lang: 'ja',
      corpusPath: 'jp/内科学/guideline/高血圧治療ガイドライン2024.pdf',
      year: 2024,
      society: '日本高血圧学会',
      journal: null,
    })
    expect(catalog[0]?.items[1]).toEqual({
      kind: 'textbook',
      title: '内科学',
      lang: 'zh',
      corpusPath: 'zh/内科学/textbook/内科学.pdf',
      year: null,
      society: null,
      journal: null,
    })
  })
})
