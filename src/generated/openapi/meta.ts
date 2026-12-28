/* eslint-disable */
// @ts-ignore
import request from '@/shared/api/openapi-request';
import type { CustomRequestOptions } from '@/shared/api/openapi-request';

import * as API from './types';

/** Resolve options for one dynamic form option source Lazy option resolution for collect-form `optionsFrom` sources andcascade-picker levels. `selections` carries the ancestor picks madeinside a cascade picker (level key → chosen option string); staticsources ignore it. Unknown sources return 400. POST /api/v1/form-options */
export function formOptionsUsingPost({
  body,
  options,
}: {
  body: API.FormOptionsRequest;
  options?: CustomRequestOptions;
}) {
  return request<API.FormOptionsResponse>('/api/v1/form-options', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    data: body,
    ...(options || {}),
  });
}
