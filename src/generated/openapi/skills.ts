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

/** Resolve the skill entry collect form Returns the `FormResult` declared by the skill's `entry_step` SOPreference — the same schema as a run-time `form` message envelope.The entry form is a UI surface only: it is not persisted as a messageand the collect step's `when` clause is not evaluated. Submitted valuestravel through the message `params` channel on the first send.`data` is null when the skill declares no entry step or the resolvedform is unreachable (e.g. a required dynamic select has no options). GET /api/v1/skills/${param0}/entry-form */
export function skillsSkillIdEntryFormUsingGet({
  params,
  options,
}: {
  // 叠加生成的Param类型 (非body参数openapi默认没有生成对象)
  params: API.SkillsSkillIdEntryFormUsingGetParams;
  options?: CustomRequestOptions;
}) {
  const { skillId: param0, ...queryParams } = params;

  return request<API.SkillEntryFormResponse>(
    `/api/v1/skills/${param0}/entry-form`,
    {
      method: 'GET',
      params: {
        ...queryParams,
      },
      ...(options || {}),
    }
  );
}
