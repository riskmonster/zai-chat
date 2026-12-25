/* eslint-disable */
// @ts-ignore
import * as API from './types';

export function displayDocTypeEnum(field: API.DocTypeEnum) {
  return {
    paper: 'paper',
    guideline: 'guideline',
    textbook: 'textbook',
    other: 'other',
  }[field];
}

export function displayFormatEnum(field: API.FormatEnum) {
  return { markdown: 'markdown', docx: 'docx' }[field];
}

export function displayKindEnum(field: API.KindEnum) {
  return {
    pdf: 'pdf',
    image: 'image',
    document: 'document',
    artifact: 'artifact',
  }[field];
}

export function displayKindEnum2(field: API.KindEnum2) {
  return {
    pdf: 'pdf',
    image: 'image',
    document: 'document',
    artifact: 'artifact',
  }[field];
}

export function displayKindEnum3(field: API.KindEnum3) {
  return {
    textbook: 'textbook',
    guideline: 'guideline',
    paper: 'paper',
    'drug-label': 'drug-label',
    surveillance: 'surveillance',
    wiki: 'wiki',
    other: 'other',
  }[field];
}

export function displayKindEnum4(field: API.KindEnum4) {
  return {
    textbook: 'textbook',
    guideline: 'guideline',
    paper: 'paper',
    'drug-label': 'drug-label',
    surveillance: 'surveillance',
    wiki: 'wiki',
    other: 'other',
  }[field];
}

export function displayLangEnum(field: API.LangEnum) {
  return { zh: 'zh', ja: 'ja', en: 'en' }[field];
}

export function displayLangEnum2(field: API.LangEnum2) {
  return { zh: 'zh', ja: 'ja', en: 'en' }[field];
}

export function displayRoleEnum(field: API.RoleEnum) {
  return {
    user: 'user',
    assistant: 'assistant',
    system: 'system',
    tool: 'tool',
  }[field];
}

export function displayRoleEnum2(field: API.RoleEnum2) {
  return {
    user: 'user',
    assistant: 'assistant',
    system: 'system',
    tool: 'tool',
  }[field];
}

export function displayStatusEnum(field: API.StatusEnum) {
  return { active: 'active', disabled: 'disabled' }[field];
}

export function displayStatusEnum2(field: API.StatusEnum2) {
  return {
    ok: 'ok',
    degraded: 'degraded',
    failed: 'failed',
    disabled: 'disabled',
    unconfigured: 'unconfigured',
    unknown: 'unknown',
  }[field];
}

export function displayStatusEnum3(field: API.StatusEnum3) {
  return {
    pending: 'pending',
    streaming: 'streaming',
    completed: 'completed',
    cancelled: 'cancelled',
    failed: 'failed',
  }[field];
}

export function displayStatusEnum4(field: API.StatusEnum4) {
  return {
    pending: 'pending',
    streaming: 'streaming',
    completed: 'completed',
    cancelled: 'cancelled',
    failed: 'failed',
  }[field];
}

export function displayStatusEnum5(field: API.StatusEnum5) {
  return {
    queued: 'queued',
    streaming: 'streaming',
    completed: 'completed',
    cancelled: 'cancelled',
    failed: 'failed',
  }[field];
}

export function displayStatusEnum6(field: API.StatusEnum6) {
  return {
    pending: 'pending',
    parsed: 'parsed',
    embedded: 'embedded',
    failed: 'failed',
    stale: 'stale',
  }[field];
}

export function displayTranslationJobStatusEnum(
  field: API.TranslationJobStatus
) {
  return {
    queued: 'queued',
    scanning: 'scanning',
    glossaring: 'glossaring',
    transcribing: 'transcribing',
    translating: 'translating',
    verifying: 'verifying',
    rendering: 'rendering',
    completed: 'completed',
    partial: 'partial',
    failed: 'failed',
    cancelled: 'cancelled',
  }[field];
}

export function displayTranslationPageStatusEnum(
  field: API.TranslationPageStatus
) {
  return {
    pending: 'pending',
    transcribing: 'transcribing',
    translating: 'translating',
    verifying: 'verifying',
    succeeded: 'succeeded',
    failed: 'failed',
    needs_review: 'needs_review',
    cancelled: 'cancelled',
  }[field];
}

export function displayTypeEnum(field: API.TypeEnum) {
  return { text: 'text' }[field];
}

export function displayTypeEnum2(field: API.TypeEnum2) {
  return { markdown: 'markdown' }[field];
}

export function displayTypeEnum3(field: API.TypeEnum3) {
  return { table: 'table' }[field];
}

export function displayTypeEnum4(field: API.TypeEnum4) {
  return { form: 'form' }[field];
}

export function displayTypeEnum5(field: API.TypeEnum5) {
  return {
    text: 'text',
    textarea: 'textarea',
    select: 'select',
    number: 'number',
  }[field];
}

export function displayTypeEnum6(field: API.TypeEnum6) {
  return { blocks: 'blocks' }[field];
}

export function displayTypeEnum7(field: API.TypeEnum7) {
  return { translation_jobs: 'translation_jobs' }[field];
}

export function displayTypeEnum8(field: API.TypeEnum8) {
  return { doc: 'doc' }[field];
}

export function displayTypeEnum9(field: API.TypeEnum9) {
  return { markdown: 'markdown' }[field];
}

export function displayTypeEnum10(field: API.TypeEnum10) {
  return { card: 'card' }[field];
}

export function displayTypeEnum11(field: API.TypeEnum11) {
  return { list: 'list' }[field];
}

export function displayTypeEnum12(field: API.TypeEnum12) {
  return { table: 'table' }[field];
}

export function displayTypeEnum13(field: API.TypeEnum13) {
  return { source: 'source' }[field];
}

export function displayTypeEnum14(field: API.TypeEnum14) {
  return { text: 'text' }[field];
}
