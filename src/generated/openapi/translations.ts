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

/** Stream translation job progress events (SSE) Server-Sent Events feed mirroring `streamRunEvents`: durable`job_events` rows are replayed by `sequence` cursor, `Last-Event-ID`or `?after=` resumes an interrupted stream, and heartbeat events keepthe connection alive during long stages. Event types are `job`(stage/status transitions, payload carries `status`, `pageCount`) and `page` (per-page transitions, payload carries`pageNo`, `status`, `errorCode`). The stream closes after the jobreaches a terminal status (`completed`/`partial`/`failed`/`cancelled`).See `docs/api/sse-events.md` for the wire format. GET /api/v1/translations/${param0}/events */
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

/** Upload a document and create a translation job Accepts a multipart PDF or single image (size limited by serverconfiguration), stages it server-side and creates a translation job.Progress streams via `streamTranslationJobEvents`; the rendered docx isdownloaded via `downloadTranslationArtifact`. POST /api/v1/translations/upload */
export function translationsUploadUsingPost({
  body,
  file,
  options,
}: {
  body: API.TranslationsUploadUsingPostBody;
  file?: globalThis.File;
  options?: CustomRequestOptions;
}) {
  const formData = new FormData();

  if (file) {
    formData.append('file', file);
  }

  Object.keys(body).forEach((ele) => {
    const item = (body as { [key: string]: any })[ele];

    if (item !== undefined && item !== null) {
      if (typeof item === 'object' && !(item instanceof globalThis.File)) {
        if (item instanceof Array) {
          item.forEach((f) => formData.append(ele, f || ''));
        } else {
          formData.append(ele, JSON.stringify(item));
        }
      } else {
        formData.append(ele, item);
      }
    }
  });

  return request<API.TranslationJobResponse>('/api/v1/translations/upload', {
    method: 'POST',
    headers: {
      'Content-Type': 'multipart/form-data',
    },
    data: formData,
    ...(options || {}),
  });
}
