/* eslint-disable */
// @ts-ignore
import request from '@/shared/api/openapi-request';
import type { CustomRequestOptions } from '@/shared/api/openapi-request';

import * as API from './types';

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

/** Parse an uploaded document into plain text Accepts a multipart document (txt/md/docx/pdf, size limited by serverconfiguration) and returns the extracted plain text plus file metadata.Parsing happens in memory; the file is not persisted. Clients shouldupload via `Taro.uploadFile`-style multipart transport rather than theJSON request adapter. POST /api/v1/files/parse */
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
