/* eslint-disable */
// @ts-ignore
import request from '@/shared/api/openapi-request';
import type { CustomRequestOptions } from '@/shared/api/openapi-request';

import * as API from './types';

/** Download a stored file or generated artifact Returns the raw bytes of an attachment or artifact (e.g. a translateddocx registered by a finished translation job) with `Content-Disposition`attachment headers. Only the owning user can download. GET /api/v1/files/${param0}/download */
export function filesFileIdDownloadUsingGet({
  params,
  options,
}: {
  // 叠加生成的Param类型 (非body参数openapi默认没有生成对象)
  params: API.FilesFileIdDownloadUsingGetParams;
  options?: CustomRequestOptions;
}) {
  const { fileId: param0, ...queryParams } = params;

  return request<Blob>(`/api/v1/files/${param0}/download`, {
    method: 'GET',
    responseType: 'blob',
    params: { ...queryParams },
    ...(options || {}),
  });
}

/** Export markdown content as a downloadable file Renders markdown text into a docx or markdown file and returns it as anattachment (`Content-Disposition`). Intended for exporting assistanttranslations; clients download via `Taro.downloadFile`-style transport. POST /api/v1/files/exports */
export function filesExportsUsingPost({
  body,
  options,
}: {
  body: API.FileExportRequest;
  options?: CustomRequestOptions;
}) {
  return request<Blob>('/api/v1/files/exports', {
    method: 'POST',
    responseType: 'blob',
    headers: {
      'Content-Type': 'application/json',
    },
    data: body,
    ...(options || {}),
  });
}

/** Parse an uploaded document into plain text Deprecated: chat attachments now persist via `POST /files/upload` andsend `attachmentIds` on the message; the backend extracts text intorun context (with OCR/vision fallbacks) and translation intent isdispatched to job pipelines. This endpoint is kept for compatibilityonly. Accepts a multipart document (txt/md/docx/pdf, size limited byserver configuration) and returns the extracted plain text plus filemetadata. Parsing happens in memory; the file is not persisted.Clients should upload via `Taro.uploadFile`-style multipart transportrather than the JSON request adapter. POST /api/v1/files/parse */
export function filesParseUsingPost({
  body,
  file,
  options,
}: {
  body: API.FilesParseUsingPostBody;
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

  return request<API.ParsedFileResponse>('/api/v1/files/parse', {
    method: 'POST',
    headers: {
      'Content-Type': 'multipart/form-data',
    },
    data: formData,
    ...(options || {}),
  });
}

/** Upload a file as a persistent chat attachment Accepts a multipart document or image (txt/md/docx/pdf/jpg/jpeg/png/webp,size limited by server configuration), stores it server-side and returnsa durable `fileId`. Attachments are referenced from message sends via`attachmentIds`; they are never parsed here — parsing stays on`parseUploadedFile` and translation on the job pipeline. POST /api/v1/files/upload */
export function filesUploadUsingPost({
  body,
  file,
  options,
}: {
  body: API.FilesUploadUsingPostBody;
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

  return request<API.UploadedFileResponse>('/api/v1/files/upload', {
    method: 'POST',
    headers: {
      'Content-Type': 'multipart/form-data',
    },
    data: formData,
    ...(options || {}),
  });
}
