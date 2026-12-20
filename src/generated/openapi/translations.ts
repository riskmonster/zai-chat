/* eslint-disable */
// @ts-ignore
import request from '@/shared/api/openapi-request';
import type { CustomRequestOptions } from '@/shared/api/openapi-request';

import * as API from './types';

/** Get translation job status and per-page progress GET /api/v1/translations/${param0} */
export function translationsJobIdUsingGet({
  params,
  options,
}: {
  // 叠加生成的Param类型 (非body参数openapi默认没有生成对象)
  params: API.TranslationsJobIdUsingGetParams;
  options?: CustomRequestOptions;
}) {
  const { jobId: param0, ...queryParams } = params;

  return request<API.TranslationJobResponse>(`/api/v1/translations/${param0}`, {
    method: 'GET',
    params: { ...queryParams },
    ...(options || {}),
  });
}

/** Download the rendered translated docx artifact GET /api/v1/translations/${param0}/artifact */
export function translationsJobIdArtifactUsingGet({
  params,
  options,
}: {
  // 叠加生成的Param类型 (非body参数openapi默认没有生成对象)
  params: API.TranslationsJobIdArtifactUsingGetParams;
  options?: CustomRequestOptions;
}) {
  const { jobId: param0, ...queryParams } = params;

  return request<string>(`/api/v1/translations/${param0}/artifact`, {
    method: 'GET',
    params: { ...queryParams },
    ...(options || {}),
  });
}

/** Request cancellation of a translation job Sets the job's `cancelRequested` flag; the worker checks it at everypipeline stage boundary and finalizes the job as `cancelled`(emitting a `job` SSE event and syncing the bound message). The callis idempotent: terminal jobs are returned unchanged. POST /api/v1/translations/${param0}/cancel */
export function translationsJobIdCancelUsingPost({
  params,
  options,
}: {
  // 叠加生成的Param类型 (非body参数openapi默认没有生成对象)
  params: API.TranslationsJobIdCancelUsingPostParams;
  options?: CustomRequestOptions;
}) {
  const { jobId: param0, ...queryParams } = params;

  return request<API.TranslationJobResponse>(
    `/api/v1/translations/${param0}/cancel`,
    {
      method: 'POST',
      params: { ...queryParams },
      ...(options || {}),
    }
  );
}

/** Stream translation job progress events (SSE) Server-Sent Events feed mirroring `streamRunEvents`: durable`job_events` rows are replayed by `sequence` cursor, `Last-Event-ID`or `?after=` resumes an interrupted stream, and heartbeat events keepthe connection alive during long stages. Event types are `job`(stage/status transitions, payload carries `status`, `pageCount`,`artifactFileId`) and `page` (per-page transitions, payload carries`pageNo`, `status`, `errorCode`). The stream closes after the jobreaches a terminal status (`completed`/`partial`/`failed`/`cancelled`).See `docs/api/sse-events.md` for the wire format. GET /api/v1/translations/${param0}/events */
export function translationsJobIdEventsUsingGet({
  params,
  options,
}: {
  // 叠加生成的Param类型 (非body参数openapi默认没有生成对象)
  params: API.TranslationsJobIdEventsUsingGetParams;
  options?: CustomRequestOptions;
}) {
  const { jobId: param0, ...queryParams } = params;

  return request<string>(`/api/v1/translations/${param0}/events`, {
    method: 'GET',
    params: {
      ...queryParams,
    },
    ...(options || {}),
  });
}

/** Get one page's source blocks, translation and verify report GET /api/v1/translations/${param0}/pages/${param1} */
export function translationsJobIdPagesPageNoUsingGet({
  params,
  options,
}: {
  // 叠加生成的Param类型 (非body参数openapi默认没有生成对象)
  params: API.TranslationsJobIdPagesPageNoUsingGetParams;
  options?: CustomRequestOptions;
}) {
  const { jobId: param0, pageNo: param1, ...queryParams } = params;

  return request<API.TranslationPageResponse>(
    `/api/v1/translations/${param0}/pages/${param1}`,
    {
      method: 'GET',
      params: { ...queryParams },
      ...(options || {}),
    }
  );
}
