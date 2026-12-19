/* eslint-disable */
// @ts-ignore
import request from '@/shared/api/openapi-request';
import type { CustomRequestOptions } from '@/shared/api/openapi-request';

import * as API from './types';

/** Transcribe an uploaded audio clip into text Accepts a multipart audio file (mp3/wav/m4a/aac/amr/ogg, size limitedby server configuration) and returns the transcript text. The upstreamspeech-to-text call reuses the caller's configured model credential;clients should upload via `Taro.uploadFile`-style multipart transportrather than the JSON request adapter. POST /api/v1/audio/transcriptions */
export function audioTranscriptionsUsingPost({
  body,
  file,
  options,
}: {
  body: API.AudioTranscriptionsUsingPostBody;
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

  return request<API.TranscriptionResponse>('/api/v1/audio/transcriptions', {
    method: 'POST',
    headers: {
      'Content-Type': 'multipart/form-data',
    },
    data: formData,
    ...(options || {}),
  });
}
