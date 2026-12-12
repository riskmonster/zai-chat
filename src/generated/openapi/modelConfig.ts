/* eslint-disable */
// @ts-ignore
import request from '@/shared/api/openapi-request';
import type { CustomRequestOptions } from '@/shared/api/openapi-request';

import * as API from './types';

/** List the supported model provider catalog Read-only catalog of providers the client may offer in the modelsettings page. The catalog is owned by the backend so new providerscan ship without a client release. GET /api/v1/llm/providers */
export function llmProvidersUsingGet({
  options,
}: {
  options?: CustomRequestOptions;
}) {
  return request<API.LlmProviderListResponse>('/api/v1/llm/providers', {
    method: 'GET',
    ...(options || {}),
  });
}

/** Get the current user's model configuration Returns the stored provider/model selection and a masked key hint.The API key itself is write-only and is never returned. GET /api/v1/me/model-config */
export function meModelConfigUsingGet({
  options,
}: {
  options?: CustomRequestOptions;
}) {
  return request<API.ModelConfigResponse>('/api/v1/me/model-config', {
    method: 'GET',
    ...(options || {}),
  });
}

/** Create or update the current user's model configuration Upserts the provider/model selection. When `apiKey` is omitted on anexisting configuration the previously stored key is kept, so changingonly the model does not require re-entering the key. PUT /api/v1/me/model-config */
export function meModelConfigUsingPut({
  body,
  options,
}: {
  body: API.UpsertModelConfigRequest;
  options?: CustomRequestOptions;
}) {
  return request<API.ModelConfigResponse>('/api/v1/me/model-config', {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
    },
    data: body,
    ...(options || {}),
  });
}

/** Remove the current user's model configuration DELETE /api/v1/me/model-config */
export function meModelConfigUsingDelete({
  options,
}: {
  options?: CustomRequestOptions;
}) {
  return request<unknown>('/api/v1/me/model-config', {
    method: 'DELETE',
    ...(options || {}),
  });
}

/** Verify the stored model configuration with a minimal upstream call Performs a minimal provider call to validate the stored credentials.Rate limited to prevent credential probing. POST /api/v1/me/model-config/verify */
export function meModelConfigVerifyUsingPost({
  options,
}: {
  options?: CustomRequestOptions;
}) {
  return request<API.VerifyModelConfigResponse>(
    '/api/v1/me/model-config/verify',
    {
      method: 'POST',
      ...(options || {}),
    }
  );
}
