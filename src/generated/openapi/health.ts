/* eslint-disable */
// @ts-ignore
import request from '@/shared/api/openapi-request';
import type { CustomRequestOptions } from '@/shared/api/openapi-request';

import * as API from './types';

/** Probe configured tool availability GET /api/v1/health/tools */
export function healthToolsUsingGet({
  options,
}: {
  options?: CustomRequestOptions;
}) {
  return request<API.ToolsHealth>('/api/v1/health/tools', {
    method: 'GET',
    ...(options || {}),
  });
}
