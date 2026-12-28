import { corpusApi } from '@/shared/api/corpus/corpus-api'
import type {
  ChatCatalogDiscipline,
  ChatCatalogItem,
} from '@/shared/ui/chat/entry-guide/models/chat-entry-guide.model'

type CatalogDisciplineDto = Awaited<ReturnType<typeof corpusApi.getCatalog>>['disciplines'][number]

function toCatalogItem(dto: CatalogDisciplineDto['items'][number]): ChatCatalogItem {
  return {
    kind: dto.kind,
    title: dto.title,
    lang: dto.lang,
    corpusPath: dto.corpusPath,
    year: dto.year ?? null,
    society: dto.society ?? null,
    journal: dto.journal ?? null,
  }
}

function toCatalogDiscipline(dto: CatalogDisciplineDto): ChatCatalogDiscipline {
  return {
    name: dto.name,
    items: dto.items.map(toCatalogItem),
  }
}

/** 语料目录领域薄路由层：transport 调用 + DTO→领域映射 */
export const corpusCatalogService = {
  async getCatalog(): Promise<readonly ChatCatalogDiscipline[]> {
    const catalog = await corpusApi.getCatalog()
    return catalog.disciplines.map(toCatalogDiscipline)
  },
}
