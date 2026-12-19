/* eslint-disable */
// @ts-ignore
import request from '@/shared/api/openapi-request';
import type { CustomRequestOptions } from '@/shared/api/openapi-request';

import * as API from './types';

/** Get product about information GET /api/v1/about */
export function aboutUsingGet({ options }: { options?: CustomRequestOptions }) {
  return request<API.AboutResponse>('/api/v1/about', {
    method: 'GET',
    ...(options || {}),
  });
}
