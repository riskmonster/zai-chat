/* eslint-disable */
// @ts-ignore
import request from '@/shared/api/openapi-request';
import type { CustomRequestOptions } from '@/shared/api/openapi-request';

import * as API from './types';

/** List corpus documents with ingestion status GET /api/v1/medrag/documents */
export function medragDocumentsUsingGet({
  params,
  options,
}: {
  // 叠加生成的Param类型 (非body参数openapi默认没有生成对象)
  params: API.MedragDocumentsUsingGetParams;
  options?: CustomRequestOptions;
}) {
  return request<API.MedragDocumentListResponse>('/api/v1/medrag/documents', {
    method: 'GET',
    params: {
      // limit has a default value: 200
      limit: '200',
      ...params,
    },
    ...(options || {}),
  });
}

/** Trigger corpus catalog sync + ingestion (async worker) POST /api/v1/medrag/ingest */
export function medragIngestUsingPost({
  options,
}: {
  options?: CustomRequestOptions;
}) {
  return request<API.MedragIngestResponse>('/api/v1/medrag/ingest', {
    method: 'POST',
    ...(options || {}),
  });
}

/** BM25 search over the local medical knowledge base GET /api/v1/medrag/search */
export function medragSearchUsingGet({
  params,
  options,
}: {
  // 叠加生成的Param类型 (非body参数openapi默认没有生成对象)
  params: API.MedragSearchUsingGetParams;
  options?: CustomRequestOptions;
}) {
  return request<API.MedragSearchResponse>('/api/v1/medrag/search', {
    method: 'GET',
    params: {
      // top_k has a default value: 8
      top_k: '8',
      ...params,
    },
    ...(options || {}),
  });
}

/** Corpus statistics by status/kind/lang/discipline GET /api/v1/medrag/stats */
export function medragStatsUsingGet({
  options,
}: {
  options?: CustomRequestOptions;
}) {
  return request<API.MedragStatsResponse>('/api/v1/medrag/stats', {
    method: 'GET',
    ...(options || {}),
  });
}
