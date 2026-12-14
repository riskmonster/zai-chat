/**
 * OpenAPI contract helpers: load `docs/api/openapi.yaml`, dereference local
 * `$ref`s, normalize OpenAPI-3.0-style `nullable` for ajv, and validate
 * payloads against request/response schemas.
 *
 * This is the frontend half of the contract pyramid: the backend proves the
 * server emits schema-conformant payloads; these tests prove the client
 * fixtures and transport chain understand the same contract.
 */

import { readFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

import $RefParser from '@apidevtools/json-schema-ref-parser'
import Ajv from 'ajv'
import addFormats from 'ajv-formats'
import { parse } from 'yaml'

const testsDir = path.dirname(fileURLToPath(import.meta.url))
const openApiPath = path.resolve(testsDir, '..', '..', 'docs', 'api', 'openapi.yaml')

type JsonObject = Record<string, unknown>

interface OpenApiDocument extends JsonObject {
  paths: Record<string, JsonObject>
}

export interface PayloadLocation {
  /** OpenAPI path template, e.g. `/api/v1/conversations/{conversationId}`. */
  path: string
  method: 'get' | 'post' | 'put' | 'delete'
  /** Response status for `direction: 'response'`; ignored for requests. */
  status?: string
  direction: 'request' | 'response'
}

export interface ValidationResult {
  valid: boolean
  errors: string[]
}

let documentPromise: Promise<OpenApiDocument> | undefined

function isJsonObject(node: unknown): node is JsonObject {
  return typeof node === 'object' && node !== null && !Array.isArray(node)
}

/**
 * Merge `allOf` object branches into a single schema.
 *
 * OpenAPI envelopes are declared as `allOf: [ApiResponseBase, {data...}]` with
 * `additionalProperties: false` per branch; strict JSON Schema would reject the
 * sibling fields each branch does not declare, so properties/required are
 * unioned and `additionalProperties: false` applied once — the standard
 * interpretation for this spec style.
 */
function flattenAllOf(schema: JsonObject): JsonObject {
  const allOf = schema.allOf
  if (!Array.isArray(allOf)) {
    return schema
  }
  const { allOf: _ignored, ...rest } = schema
  const merged: JsonObject = {}
  const mergeInto = (node: unknown): void => {
    if (!isJsonObject(node)) {
      return
    }
    const flat = flattenAllOf(node)
    const { properties, required, ...others } = flat
    for (const [key, value] of Object.entries(others)) {
      if (key === 'allOf') {
        continue
      }
      merged[key] = value
    }
    if (isJsonObject(properties)) {
      const existing = isJsonObject(merged.properties) ? merged.properties : {}
      const combined: JsonObject = { ...existing }
      for (const [propKey, propSchema] of Object.entries(properties)) {
        combined[propKey] =
          propKey in combined
            ? flattenAllOf({ allOf: [combined[propKey], propSchema] })
            : propSchema
      }
      merged.properties = combined
    }
    if (Array.isArray(required)) {
      const existing = Array.isArray(merged.required) ? merged.required : []
      merged.required = [...new Set([...(existing as unknown[]), ...(required as unknown[])])]
    }
  }
  for (const branch of allOf) {
    mergeInto(branch)
  }
  mergeInto(rest)
  return merged
}

function normalizeSchema(node: unknown): unknown {
  if (Array.isArray(node)) {
    return node.map(normalizeSchema)
  }
  if (!isJsonObject(node)) {
    return node
  }
  const normalized: JsonObject = {}
  for (const [key, value] of Object.entries(node)) {
    normalized[key] = normalizeSchema(value)
  }
  if (normalized.nullable === true) {
    if (typeof normalized.type !== 'string') {
      throw new Error(
        `nullable schema without string type: ${JSON.stringify(normalized).slice(0, 200)}`,
      )
    }
    normalized.type = [normalized.type, 'null']
    delete normalized.nullable
  }
  if (Array.isArray(normalized.allOf)) {
    return flattenAllOf(normalized)
  }
  return normalized
}

async function loadDocument(): Promise<OpenApiDocument> {
  const raw = parse(readFileSync(openApiPath, 'utf8')) as OpenApiDocument
  const dereferenced = await $RefParser.dereference<OpenApiDocument>(raw)
  return normalizeSchema(dereferenced) as OpenApiDocument
}

function getDocument(): Promise<OpenApiDocument> {
  documentPromise ??= loadDocument()
  return documentPromise
}

const ajv = new Ajv({ allErrors: true, strict: false })
addFormats(ajv)

const compiledValidators = new Map<string, ReturnType<Ajv['compile']>>()

async function resolveSchema(location: PayloadLocation): Promise<Record<string, unknown>> {
  const doc = await getDocument()
  const pathItem = doc.paths[location.path]
  if (pathItem === undefined) {
    throw new Error(`OpenAPI path not found: ${location.path}`)
  }
  const operation = pathItem[location.method] as JsonObject | undefined
  if (operation === undefined) {
    throw new Error(
      `OpenAPI operation not found: ${location.method.toUpperCase()} ${location.path}`,
    )
  }
  if (location.direction === 'request') {
    const requestBody = operation.requestBody as JsonObject | undefined
    const content = requestBody?.content as JsonObject | undefined
    const media = content?.['application/json'] as JsonObject | undefined
    const schema = media?.schema
    if (typeof schema !== 'object' || schema === null) {
      throw new Error(
        `No JSON request body schema: ${location.method.toUpperCase()} ${location.path}`,
      )
    }
    return schema as Record<string, unknown>
  }
  const responses = operation.responses as JsonObject
  const status = location.status ?? '200'
  const response = responses[status] as JsonObject | undefined
  if (response === undefined) {
    throw new Error(
      `OpenAPI response not found: ${status} ${location.method.toUpperCase()} ${location.path}`,
    )
  }
  const content = response.content as JsonObject | undefined
  const media = content?.['application/json'] as JsonObject | undefined
  const schema = media?.schema
  if (typeof schema !== 'object' || schema === null) {
    throw new Error(
      `No JSON response schema: ${status} ${location.method.toUpperCase()} ${location.path}`,
    )
  }
  return schema as Record<string, unknown>
}

/** Validate `instance` against the OpenAPI schema for `location`. */
export async function validatePayload(
  instance: unknown,
  location: PayloadLocation,
): Promise<ValidationResult> {
  const key = `${location.direction}:${location.method}:${location.path}:${location.status ?? '200'}`
  let validate = compiledValidators.get(key)
  if (validate === undefined) {
    const schema = await resolveSchema(location)
    validate = ajv.compile(schema)
    compiledValidators.set(key, validate)
  }
  const isValid = validate(instance) === true
  const errors = (validate.errors ?? []).map(
    (error) => `${error.instancePath || '/'} ${error.message ?? 'invalid'}`,
  )
  return { valid: isValid, errors }
}
