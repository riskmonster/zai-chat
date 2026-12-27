/* eslint-disable */
// @ts-ignore
import request from '@/shared/api/openapi-request';
import type { CustomRequestOptions } from '@/shared/api/openapi-request';

import * as API from './types';

/** List the medical corpus catalog grouped by discipline Read-only catalog of registered corpus documents (textbooks,guidelines, papers, drug labels, surveillance reports) grouped bydiscipline. Each item carries its language layer (`zh`/`ja`), kind,title and provenance attributes; the catalog is backed by thefile-system registry under `app/domains/rag_document/`. GET /api/v1/corpus/catalog */
export function corpusCatalogUsingGet({
  options,
}: {
  options?: CustomRequestOptions;
}) {
  return request<API.CorpusCatalogResponse>('/api/v1/corpus/catalog', {
    method: 'GET',
    ...(options || {}),
  });
}
