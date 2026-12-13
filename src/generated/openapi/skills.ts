/* eslint-disable */
// @ts-ignore
import request from '@/shared/api/openapi-request';
import type { CustomRequestOptions } from '@/shared/api/openapi-request';

import * as API from './types';

/** List the backend-owned skill catalog Read-only catalog of conversation skills. Each skill may declare aJSON Schema for `params` and named sub-skill presets; the catalog isowned by the backend so prompt changes ship without a client release. GET /api/v1/skills */
export function skillsUsingGet({
  options,
}: {
  options?: CustomRequestOptions;
}) {
  return request<API.SkillListResponse>('/api/v1/skills', {
    method: 'GET',
    ...(options || {}),
  });
}
