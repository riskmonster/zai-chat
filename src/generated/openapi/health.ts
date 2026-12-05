/* eslint-disable */
// @ts-ignore
import request from '@/shared/api/openapi-request';
import type { CustomRequestOptions } from '@/shared/api/openapi-request';

import * as API from './types';

/** Probe Context7 configuration and upstream availability GET /api/v1/health/context7 */
export function healthContext7UsingGet({
  options,
}: {
  options?: CustomRequestOptions;
}) {
  return request<API.Context7Health>('/api/v1/health/context7', {
    method: 'GET',
    ...(options || {}),
  });
}
