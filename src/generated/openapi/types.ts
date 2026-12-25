/* eslint-disable */
// @ts-ignore

export type About = {
  name: string;
  version: string;
  description: string;
  /** Plain-text about copy sourced from the about skill manifest */
  content: string;
};

export type AboutResponse =
  // #/components/schemas/ApiResponseBase
  ApiResponseBase & {
    data: About;
  };

export type AboutUsingGetResponses = {
  /**
   * About information sourced from the about skill manifest
   */
  200: AboutResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
};

export type ApiResponseBase = {
  /** Business result code, 0 means success */
  code: number;
  message: string;
  requestId: string;
};

export type AudioTranscriptionsUsingPostBody = {
  /** Audio clip recorded on the device */
  file: string;
  /** Optional logical filename used to detect the audio format;
clients whose upload transport cannot set the multipart
filename should pass it here (e.g. `voice.mp3`).
 */
  filename?: string;
};

export type AudioTranscriptionsUsingPostResponses = {
  /**
   * Transcript text
   */
  200: TranscriptionResponse;
  /**
   * Invalid request
   */
  400: ErrorResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Uploaded file exceeds the server size limit
   */
  413: ErrorResponse;
  /**
   * Rate limit or token quota exceeded
   */
  429: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
  /**
   * Upstream transcription provider is temporarily unavailable
   */
  503: ErrorResponse;
};

export type AuthLogoutUsingPostResponses = {
  /**
   * Session revoked
   */
  204: unknown;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
};

export type AuthRefreshUsingPostResponses = {
  /**
   * Refreshed session
   */
  200: AuthSessionResponse;
  /**
   * Invalid request
   */
  400: ErrorResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Rate limit or token quota exceeded
   */
  429: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
};

export type AuthSession = {
  accessToken: string;
  /** Lifetime in seconds */
  accessTokenExpiresIn: number;
  refreshToken: string;
  /** Lifetime in seconds */
  refreshTokenExpiresIn: number;
  user: User;
};

export type AuthSessionResponse =
  // #/components/schemas/ApiResponseBase
  ApiResponseBase & {
    data: AuthSession;
  };

export type AuthWxLoginUsingPostResponses = {
  /**
   * Authenticated session
   */
  200: AuthSessionResponse;
  /**
   * Invalid request
   */
  400: ErrorResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Rate limit or token quota exceeded
   */
  429: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
};

export type BlocksMessageContent = {
  type: 'blocks';
  result: BlocksResult;
};

export type BlocksResult = {
  /** Ordered heterogeneous blocks rendered by the client. */
  blocks: ChatBlock[];
};

export type CardBlock = {
  type: 'card';
  title: string;
  /** Markdown body rendered inside the card. */
  body: string;
};

export type ChatBlock = Record<string, unknown>;

export type Conversation = {
  id: string;
  title: string;
  lastMessagePreview?: string | null;
  /** Skill bound to the conversation by its latest run; null for default chat. */
  skillId?: string | null;
  /** Second-level skill bound to the conversation, if any. */
  subSkillId?: string | null;
  /** Skill params accumulated on the conversation; reset when the bound skill changes. */
  skillParams?: Record<string, unknown> | null;
  lastMessageAt?: string | null;
  createdAt: string;
  updatedAt: string;
};

export type ConversationPage = {
  items: Conversation[];
  /** Omitted or null when there are no more items */
  nextCursor?: string | null;
};

export type ConversationPageResponse =
  // #/components/schemas/ApiResponseBase
  ApiResponseBase & {
    data: ConversationPage;
  };

export type ConversationResponse =
  // #/components/schemas/ApiResponseBase
  ApiResponseBase & {
    data: Conversation;
  };

export type ConversationsConversationIdMessagesUsingGetParams = {
  /** Opaque cursor returned by a previous page */
  cursor?: string;
  limit?: number;
  conversationId: string;
};

export type ConversationsConversationIdMessagesUsingGetResponses = {
  /**
   * Message page
   */
  200: MessagePageResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Resource does not exist or is not owned by the current user
   */
  404: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
};

export type ConversationsConversationIdMessagesUsingPostParams = {
  conversationId: string;
};

export type ConversationsConversationIdMessagesUsingPostResponses = {
  /**
   * Existing idempotent message and generation run
   */
  200: SendMessageResponse;
  /**
   * Message and run created
   */
  201: SendMessageResponse;
  /**
   * Invalid request
   */
  400: ErrorResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Resource does not exist or is not owned by the current user
   */
  404: ErrorResponse;
  /**
   * Resource state conflict or duplicate idempotent request
   */
  409: ErrorResponse;
  /**
   * Rate limit or token quota exceeded
   */
  429: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
};

export type ConversationsConversationIdUsingDeleteParams = {
  conversationId: string;
};

export type ConversationsConversationIdUsingDeleteResponses = {
  /**
   * Conversation deleted
   */
  204: unknown;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Resource does not exist or is not owned by the current user
   */
  404: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
};

export type ConversationsConversationIdUsingGetParams = {
  conversationId: string;
};

export type ConversationsConversationIdUsingGetResponses = {
  /**
   * Conversation
   */
  200: ConversationResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Resource does not exist or is not owned by the current user
   */
  404: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
};

export type ConversationsConversationIdUsingPutParams = {
  conversationId: string;
};

export type ConversationsConversationIdUsingPutResponses = {
  /**
   * Updated conversation
   */
  200: ConversationResponse;
  /**
   * Invalid request
   */
  400: ErrorResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Resource does not exist or is not owned by the current user
   */
  404: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
};

export type ConversationsUsingGetParams = {
  /** Opaque cursor returned by a previous page */
  cursor?: string;
  limit?: number;
};

export type ConversationsUsingGetResponses = {
  /**
   * Conversation page
   */
  200: ConversationPageResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Rate limit or token quota exceeded
   */
  429: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
};

export type ConversationsUsingPostResponses = {
  /**
   * Created conversation
   */
  201: ConversationResponse;
  /**
   * Invalid request
   */
  400: ErrorResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Rate limit or token quota exceeded
   */
  429: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
};

export type CreateConversationRequest = {
  title?: string;
};

export type CreatePersistedMessageRequest = {
  clientMessageId: string;
  content: UserMessageContent;
};

export type DocMessageContent = {
  type: 'doc';
  /** Ordered structured blocks rendered by the client. */
  blocks: ChatBlock[];
};

export enum DocTypeEnum {
  paper = 'paper',
  guideline = 'guideline',
  textbook = 'textbook',
  other = 'other',
}

export type IDocTypeEnum = keyof typeof DocTypeEnum;

export type ErrorResponse = {
  /** Stable machine-readable error code */
  code: string;
  message: string;
  requestId: string;
};

export type FileExportRequest = {
  /** Base filename for the exported attachment */
  title: string;
  format?: 'markdown' | 'docx';
  /** Markdown source to render into the exported file */
  content: string;
};

export type FilesExportsUsingPostResponses = {
  /**
   * Generated file attachment
   */
  200: Blob;
  /**
   * Invalid request
   */
  400: ErrorResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Uploaded file exceeds the server size limit
   */
  413: ErrorResponse;
  /**
   * File content cannot be parsed or violates content constraints
   */
  422: ErrorResponse;
  /**
   * Rate limit or token quota exceeded
   */
  429: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
  /**
   * Upstream transcription provider is temporarily unavailable
   */
  503: ErrorResponse;
};

export type FilesFileIdDownloadUsingGetParams = {
  fileId: string;
};

export type FilesFileIdDownloadUsingGetResponses = {
  /**
   * File attachment
   */
  200: Blob;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Resource does not exist or is not owned by the current user
   */
  404: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
  /**
   * Upstream transcription provider is temporarily unavailable
   */
  503: ErrorResponse;
};

export type FilesUploadUsingPostBody = {
  /** File to store as an attachment */
  file: string;
};

export type FilesUploadUsingPostResponses = {
  /**
   * Stored attachment metadata
   */
  201: UploadedFileResponse;
  /**
   * Invalid request
   */
  400: ErrorResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Uploaded file exceeds the server size limit
   */
  413: ErrorResponse;
  /**
   * Rate limit or token quota exceeded
   */
  429: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
  /**
   * Upstream transcription provider is temporarily unavailable
   */
  503: ErrorResponse;
};

export enum FormatEnum {
  markdown = 'markdown',
  docx = 'docx',
}

export type IFormatEnum = keyof typeof FormatEnum;

export type FormField = {
  key: string;
  label: string;
  type?: 'text' | 'textarea' | 'select' | 'number';
  required?: boolean;
  /** Required when type is select. */
  options?: string[] | null;
};

export type FormMessageContent = {
  type: 'form';
  result: FormResult;
};

export type FormResult = {
  title?: string | null;
  submitLabel?: string | null;
  fields: FormField[];
};

export type HealthToolsUsingGetResponses = {
  /**
   * Aggregated health state of every configured tool
   */
  200: ToolsHealth;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
};

export type HealthUsingGetResponse = {
  status: string;
};

export type HealthUsingGetResponses = {
  /**
   * Service is alive
   */
  200: HealthUsingGetResponse;
  /**
   * Internal error without provider or secret details
   */
  500: HealthUsingGetResponse;
};

export enum KindEnum {
  pdf = 'pdf',
  image = 'image',
  document = 'document',
  artifact = 'artifact',
}

export type IKindEnum = keyof typeof KindEnum;

export enum KindEnum2 {
  pdf = 'pdf',
  image = 'image',
  document = 'document',
  artifact = 'artifact',
}

export type IKindEnum2 = keyof typeof KindEnum2;

export enum KindEnum3 {
  textbook = 'textbook',
  guideline = 'guideline',
  paper = 'paper',
  'drug-label' = 'drug-label',
  surveillance = 'surveillance',
  wiki = 'wiki',
  other = 'other',
}

export type IKindEnum3 = keyof typeof KindEnum3;

export enum KindEnum4 {
  textbook = 'textbook',
  guideline = 'guideline',
  paper = 'paper',
  'drug-label' = 'drug-label',
  surveillance = 'surveillance',
  wiki = 'wiki',
  other = 'other',
}

export type IKindEnum4 = keyof typeof KindEnum4;

export enum LangEnum {
  zh = 'zh',
  ja = 'ja',
  en = 'en',
}

export type ILangEnum = keyof typeof LangEnum;

export enum LangEnum2 {
  zh = 'zh',
  ja = 'ja',
  en = 'en',
}

export type ILangEnum2 = keyof typeof LangEnum2;

export type ListBlock = {
  type: 'list';
  items: string[];
};

export type MarkdownBlock = {
  type: 'markdown';
  text: string;
};

export type MarkdownMessageContent = {
  type: 'markdown';
  result: MarkdownResult;
};

export type MarkdownResult = {
  /** Markdown source rendered by the client. */
  text: string;
};

export type MedragDocument = {
  id: string;
  corpusPath: string;
  discipline: string;
  lang: 'zh' | 'ja' | 'en';
  kind:
    | 'textbook'
    | 'guideline'
    | 'paper'
    | 'drug-label'
    | 'surveillance'
    | 'wiki'
    | 'other';
  bookTitle: string;
  edition?: string;
  semester?: number;
  course?: string;
  sourceUrl?: string;
  license?: string;
  pageCount?: number;
  charCount?: number;
  status: 'pending' | 'parsed' | 'embedded' | 'failed' | 'stale';
  error?: string;
  parsedAt?: string;
  embeddedAt?: string;
};

export type MedragDocumentListResponse =
  // #/components/schemas/ApiResponseBase
  ApiResponseBase & {
    data: MedragDocument[];
  };

export type MedragDocumentsUsingGetParams = {
  discipline?: string;
  status?: 'pending' | 'parsed' | 'embedded' | 'failed' | 'stale';
  kind?:
    | 'textbook'
    | 'guideline'
    | 'paper'
    | 'drug-label'
    | 'surveillance'
    | 'wiki'
    | 'other';
  limit?: number;
  offset?: number;
};

export type MedragDocumentsUsingGetResponses = {
  /**
   * Document list
   */
  200: MedragDocumentListResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
};

export type MedragIngestResponse =
  // #/components/schemas/ApiResponseBase
  ApiResponseBase & {
    data: {
      enqueued: boolean;
    };
  };

export type MedragIngestUsingPostResponses = {
  /**
   * Ingest job enqueued
   */
  200: MedragIngestResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
};

export type MedragSearchHit = {
  chunkId: string;
  documentId: string;
  bookTitle: string;
  discipline: string;
  lang: 'zh' | 'ja' | 'en';
  kind:
    | 'textbook'
    | 'guideline'
    | 'paper'
    | 'drug-label'
    | 'surveillance'
    | 'wiki'
    | 'other';
  parentPath: string;
  pageNo?: number;
  citation: string;
  score: number;
  content: string;
};

export type MedragSearchResponse =
  // #/components/schemas/ApiResponseBase
  ApiResponseBase & {
    data: MedragSearchHit[];
  };

export type MedragSearchUsingGetParams = {
  q: string;
  discipline?: string;
  lang?: 'zh' | 'ja' | 'en';
  kind?:
    | 'textbook'
    | 'guideline'
    | 'paper'
    | 'drug-label'
    | 'surveillance'
    | 'wiki'
    | 'other';
  top_k?: number;
};

export type MedragSearchUsingGetResponses = {
  /**
   * Ranked chunks with citations
   */
  200: MedragSearchResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
};

export type MedragStats = {
  documents: number;
  chunks: number;
  documentsByStatus: Record<string, number>;
  chunksByKind: Record<string, number>;
  chunksByLang: Record<string, number>;
  chunksByDiscipline: Record<string, number>;
};

export type MedragStatsResponse =
  // #/components/schemas/ApiResponseBase
  ApiResponseBase & {
    data: MedragStats;
  };

export type MedragStatsUsingGetResponses = {
  /**
   * Corpus stats
   */
  200: MedragStatsResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
};

export type Message = {
  id: string;
  conversationId: string;
  role: 'user' | 'assistant' | 'system' | 'tool';
  content: MessageContent;
  status: 'pending' | 'streaming' | 'completed' | 'cancelled' | 'failed';
  errorCode?: string | null;
  createdAt: string;
  completedAt?: string;
};

export type MessageAttachment = {
  fileId: string;
  fileName: string;
  kind: 'pdf' | 'image' | 'document' | 'artifact';
  /** True when the attachment was inherited from the previous user message (one-hop carry-forward for follow-up messages); inherited attachments never propagate further. */
  carried?: boolean;
};

export type MessageContent = Record<string, unknown>;

export type MessagePage = {
  items: Message[];
  /** Omitted or null when there are no more items */
  nextCursor?: string | null;
};

export type MessagePageResponse =
  // #/components/schemas/ApiResponseBase
  ApiResponseBase & {
    data: MessagePage;
  };

export type MessagesUsingGetParams = {
  /** Opaque cursor returned by a previous page */
  cursor?: string;
  limit?: number;
};

export type MessagesUsingGetResponses = {
  /**
   * Persisted message page
   */
  200: PersistedMessagePageResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
};

export type MessagesUsingPostResponses = {
  /**
   * Existing idempotent message exchange
   */
  200: PersistedMessageResponse;
  /**
   * User and assistant messages persisted
   */
  201: PersistedMessageResponse;
  /**
   * Invalid request
   */
  400: ErrorResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Resource state conflict or duplicate idempotent request
   */
  409: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
};

export type PersistedMessage = {
  id: string;
  clientMessageId: string;
  conversationId: string;
  role: 'user' | 'assistant' | 'system' | 'tool';
  content: MessageContent;
  status: 'pending' | 'streaming' | 'completed' | 'cancelled' | 'failed';
  createdAt: string;
  completedAt: string;
};

export type PersistedMessageData = {
  userMessage: PersistedMessage;
  assistantMessage: PersistedMessage;
};

export type PersistedMessagePage = {
  items: PersistedMessage[];
  /** Omitted or null when there are no more items */
  nextCursor?: string | null;
};

export type PersistedMessagePageResponse =
  // #/components/schemas/ApiResponseBase
  ApiResponseBase & {
    data: PersistedMessagePage;
  };

export type PersistedMessageResponse =
  // #/components/schemas/ApiResponseBase
  ApiResponseBase & {
    data: PersistedMessageData;
  };

export type RefreshTokenRequest = {
  refreshToken: string;
};

export type RetryRunRequest = {
  modelAlias?: string;
};

export enum RoleEnum {
  user = 'user',
  assistant = 'assistant',
  system = 'system',
  tool = 'tool',
}

export type IRoleEnum = keyof typeof RoleEnum;

export enum RoleEnum2 {
  user = 'user',
  assistant = 'assistant',
  system = 'system',
  tool = 'tool',
}

export type IRoleEnum2 = keyof typeof RoleEnum2;

export type Run = {
  id: string;
  conversationId: string;
  userMessageId: string;
  assistantMessageId: string;
  status: 'queued' | 'streaming' | 'completed' | 'cancelled' | 'failed';
  modelAlias: string;
  errorCode?: string | null;
  createdAt: string;
  completedAt?: string | null;
};

export type RunResponse =
  // #/components/schemas/ApiResponseBase
  ApiResponseBase & {
    data: Run;
  };

export type RunsRunIdCancelUsingPostParams = {
  runId: string;
};

export type RunsRunIdCancelUsingPostResponses = {
  /**
   * Updated run state
   */
  200: RunResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Resource does not exist or is not owned by the current user
   */
  404: ErrorResponse;
  /**
   * Resource state conflict or duplicate idempotent request
   */
  409: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
};

export type RunsRunIdRetryUsingPostParams = {
  runId: string;
};

export type RunsRunIdRetryUsingPostResponses = {
  /**
   * New run created
   */
  201: RunResponse;
  /**
   * Invalid request
   */
  400: ErrorResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Resource does not exist or is not owned by the current user
   */
  404: ErrorResponse;
  /**
   * Resource state conflict or duplicate idempotent request
   */
  409: ErrorResponse;
  /**
   * Rate limit or token quota exceeded
   */
  429: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
};

export type RunsRunIdUsingGetParams = {
  runId: string;
};

export type RunsRunIdUsingGetResponses = {
  /**
   * Run state
   */
  200: RunResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Resource does not exist or is not owned by the current user
   */
  404: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
};

export type SendMessageAccepted = {
  userMessage: Message;
  assistantMessageId: string;
  /** Generation run id; null when the send dispatched translation jobs instead */
  runId?: string | null;
  /** Present when the send created document translation jobs */
  translationJobs?: TranslationJobAcceptedRef[];
};

export type SendMessageRequest = {
  clientMessageId: string;
  content: UserMessageContent;
  stream: boolean;
  /** Optional capability/skill identifier routed by the backend */
  skillId?: string;
  /** Optional sub-skill preset id declared by the skill. The preset'sparams are merged with `params` (explicit params win) before theprompt is rendered. */
  subSkillId?: string;
  /** Optional skill parameters validated against the skill's declaredparamsSchema. Scalar values only in the MVP contract. */
  params?: Record<string, unknown>;
  /** `fileId`s returned by `uploadFile`, attached to this message inorder. When the message requests a Chinese→Japanese documenttranslation (explicit keyword or translate skill bound to`target_lang=日本語`), each PDF/image attachment spawns atranslation job instead of a generation run; progress streams via`streamTranslationJobEvents` and the assistant message carries a`translation_jobs` content card. */
  attachmentIds?: string[];
};

export type SendMessageResponse =
  // #/components/schemas/ApiResponseBase
  ApiResponseBase & {
    data: SendMessageAccepted;
  };

export type Skill = {
  id: string;
  name: string;
  /** UI-facing copy declared in the skill's `ui` block (falls back to the manifest description) */
  description: string;
  /** Compact label for skill cards and pickers */
  shortLabel: string;
  /** Default composer placeholder for this skill */
  placeholder: string;
  /** Suggested prompts shown on the skill entry */
  suggestions: string[];
  /** JSON Schema validating the `params` field of SendMessageRequest */
  paramsSchema: Record<string, unknown>;
  subSkills: SkillSubSkill[];
};

export type SkillList = {
  items: Skill[];
};

export type SkillListResponse =
  // #/components/schemas/ApiResponseBase
  ApiResponseBase & {
    data: SkillList;
  };

export type SkillSubSkill = {
  id: string;
  name: string;
  description: string;
  /** Composer placeholder override when this sub-skill is active */
  placeholder: string;
  /** Suggested prompts shown for this sub-skill */
  suggestions: string[];
};

export type SkillsUsingGetResponses = {
  /**
   * Skill catalog
   */
  200: SkillListResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
};

export type SourceBlock = {
  type: 'source';
  title: string;
  url: string;
  snippet?: string;
};

export enum StatusEnum {
  active = 'active',
  disabled = 'disabled',
}

export type IStatusEnum = keyof typeof StatusEnum;

export enum StatusEnum2 {
  ok = 'ok',
  degraded = 'degraded',
  failed = 'failed',
  disabled = 'disabled',
  unconfigured = 'unconfigured',
  unknown = 'unknown',
}

export type IStatusEnum2 = keyof typeof StatusEnum2;

export enum StatusEnum3 {
  pending = 'pending',
  streaming = 'streaming',
  completed = 'completed',
  cancelled = 'cancelled',
  failed = 'failed',
}

export type IStatusEnum3 = keyof typeof StatusEnum3;

export enum StatusEnum4 {
  pending = 'pending',
  streaming = 'streaming',
  completed = 'completed',
  cancelled = 'cancelled',
  failed = 'failed',
}

export type IStatusEnum4 = keyof typeof StatusEnum4;

export enum StatusEnum5 {
  queued = 'queued',
  streaming = 'streaming',
  completed = 'completed',
  cancelled = 'cancelled',
  failed = 'failed',
}

export type IStatusEnum5 = keyof typeof StatusEnum5;

export enum StatusEnum6 {
  pending = 'pending',
  parsed = 'parsed',
  embedded = 'embedded',
  failed = 'failed',
  stale = 'stale',
}

export type IStatusEnum6 = keyof typeof StatusEnum6;

export type TableBlock = {
  type: 'table';
  columns: string[];
  rows: string[][];
};

export type TableMessageContent = {
  type: 'table';
  result: TableResult;
};

export type TableResult = {
  columns: string[];
  rows: string[][];
};

export type TextMessageContent = {
  type: 'text';
  /** Message text. Responses are not length-capped because assistant output may exceed the user input limit. */
  text: string;
  /** Files uploaded via `uploadFile` and referenced by `attachmentIds`on send. Present on user messages only. */
  attachments?: MessageAttachment[];
};

export type ToolHealth = {
  status:
    'ok' | 'degraded' | 'failed' | 'disabled' | 'unconfigured' | 'unknown';
  configured?: boolean;
  code?: string;
  retryable?: boolean;
  durationMs?: number;
};

export type ToolsHealth = {
  requestId: string;
  tools: Record<string, ToolHealth>;
};

export type TranscriptionResponse =
  // #/components/schemas/ApiResponseBase
  ApiResponseBase & {
    data: TranscriptionResult;
  };

export type TranscriptionResult = {
  /** Recognized transcript text; may be empty when nothing was heard */
  text: string;
};

export type TranslationBlock = {
  /** Block kind such as title, para, table, ref, caption */
  type: string;
  text: string;
};

export type TranslationJob = {
  id: string;
  filename: string;
  pageCount: number;
  status: TranslationJobStatus;
  docType: 'paper' | 'guideline' | 'textbook' | 'other';
  sourceLang: string;
  targetLang: string;
  /** Whether the source PDF carries extractable text (false means scanned) */
  hasTextLayer: boolean;
  /** Stage counters such as per-status page counts */
  counters: Record<string, unknown>;
  errorCode: string;
  errorMessage: string;
  /** Cancellation was requested; the worker finalizes at the next stage boundary */
  cancelRequested: boolean;
  createdAt: string;
  updatedAt: string;
  completedAt: string;
};

export type TranslationJobAcceptedRef = {
  jobId: string;
  fileId?: string | null;
  fileName: string;
  status: string;
};

export type TranslationJobDetail =
  // #/components/schemas/TranslationJob
  TranslationJob & {
    pages: TranslationPageStatusEntry[];
  };

export type TranslationJobRef = {
  jobId: string;
  fileId?: string | null;
  fileName: string;
  /** Current translation job status (same enum as TranslationJob) */
  status: string;
  /** Present once the translated docx is registered as a file artifact */
  artifactFileId?: string | null;
};

export type TranslationJobResponse =
  // #/components/schemas/ApiResponseBase
  ApiResponseBase & {
    data: TranslationJobDetail;
  };

export type TranslationJobsMessageContent = {
  type: 'translation_jobs';
  result: TranslationJobsResult;
};

export type TranslationJobsResult = {
  jobs: TranslationJobRef[];
};

export enum TranslationJobStatus {
  queued = 'queued',
  scanning = 'scanning',
  glossaring = 'glossaring',
  transcribing = 'transcribing',
  translating = 'translating',
  verifying = 'verifying',
  rendering = 'rendering',
  completed = 'completed',
  partial = 'partial',
  failed = 'failed',
  cancelled = 'cancelled',
}

export type ITranslationJobStatus = keyof typeof TranslationJobStatus;

export type TranslationPage = {
  pageNo: number;
  status: TranslationPageStatus;
  attempts: number;
  sourceBlocks: TranslationBlock[];
  translatedBlocks: TranslationBlock[];
  verifyReport: Record<string, unknown>;
  errorCode: string;
  errorMessage: string;
};

export type TranslationPageResponse =
  // #/components/schemas/ApiResponseBase
  ApiResponseBase & {
    data: TranslationPage;
  };

export enum TranslationPageStatus {
  pending = 'pending',
  transcribing = 'transcribing',
  translating = 'translating',
  verifying = 'verifying',
  succeeded = 'succeeded',
  failed = 'failed',
  needs_review = 'needs_review',
  cancelled = 'cancelled',
}

export type ITranslationPageStatus = keyof typeof TranslationPageStatus;

export type TranslationPageStatusEntry = {
  pageNo: number;
  status: TranslationPageStatus;
  attempts: number;
};

export type TranslationsJobIdArtifactUsingGetParams = {
  jobId: string;
};

export type TranslationsJobIdArtifactUsingGetResponses = {
  /**
   * Translated document attachment
   */
  200: string;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Resource does not exist or is not owned by the current user
   */
  404: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
  /**
   * Upstream transcription provider is temporarily unavailable
   */
  503: ErrorResponse;
};

export type TranslationsJobIdCancelUsingPostParams = {
  jobId: string;
};

export type TranslationsJobIdCancelUsingPostResponses = {
  /**
   * Translation job with cancel requested
   */
  200: TranslationJobResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Resource does not exist or is not owned by the current user
   */
  404: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
  /**
   * Upstream transcription provider is temporarily unavailable
   */
  503: ErrorResponse;
};

export type TranslationsJobIdEventsUsingGetParams = {
  after?: number;
  jobId: string;
};

export type TranslationsJobIdEventsUsingGetResponses = {
  /**
   * SSE event stream (`text/event-stream`)
   */
  200: string;
  /**
   * Invalid request
   */
  400: ErrorResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Resource does not exist or is not owned by the current user
   */
  404: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
  /**
   * Upstream transcription provider is temporarily unavailable
   */
  503: ErrorResponse;
};

export type TranslationsJobIdPagesPageNoUsingGetParams = {
  jobId: string;
  pageNo: number;
};

export type TranslationsJobIdPagesPageNoUsingGetResponses = {
  /**
   * Page-level translation detail
   */
  200: TranslationPageResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Resource does not exist or is not owned by the current user
   */
  404: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
  /**
   * Upstream transcription provider is temporarily unavailable
   */
  503: ErrorResponse;
};

export type TranslationsJobIdUsingGetParams = {
  jobId: string;
};

export type TranslationsJobIdUsingGetResponses = {
  /**
   * Translation job detail
   */
  200: TranslationJobResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Resource does not exist or is not owned by the current user
   */
  404: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
  /**
   * Upstream transcription provider is temporarily unavailable
   */
  503: ErrorResponse;
};

export enum TypeEnum {
  text = 'text',
}

export type ITypeEnum = keyof typeof TypeEnum;

export enum TypeEnum2 {
  markdown = 'markdown',
}

export type ITypeEnum2 = keyof typeof TypeEnum2;

export enum TypeEnum3 {
  table = 'table',
}

export type ITypeEnum3 = keyof typeof TypeEnum3;

export enum TypeEnum4 {
  form = 'form',
}

export type ITypeEnum4 = keyof typeof TypeEnum4;

export enum TypeEnum5 {
  text = 'text',
  textarea = 'textarea',
  select = 'select',
  number = 'number',
}

export type ITypeEnum5 = keyof typeof TypeEnum5;

export enum TypeEnum6 {
  blocks = 'blocks',
}

export type ITypeEnum6 = keyof typeof TypeEnum6;

export enum TypeEnum7 {
  translation_jobs = 'translation_jobs',
}

export type ITypeEnum7 = keyof typeof TypeEnum7;

export enum TypeEnum8 {
  doc = 'doc',
}

export type ITypeEnum8 = keyof typeof TypeEnum8;

export enum TypeEnum9 {
  markdown = 'markdown',
}

export type ITypeEnum9 = keyof typeof TypeEnum9;

export enum TypeEnum10 {
  card = 'card',
}

export type ITypeEnum10 = keyof typeof TypeEnum10;

export enum TypeEnum11 {
  list = 'list',
}

export type ITypeEnum11 = keyof typeof TypeEnum11;

export enum TypeEnum12 {
  table = 'table',
}

export type ITypeEnum12 = keyof typeof TypeEnum12;

export enum TypeEnum13 {
  source = 'source',
}

export type ITypeEnum13 = keyof typeof TypeEnum13;

export enum TypeEnum14 {
  text = 'text',
}

export type ITypeEnum14 = keyof typeof TypeEnum14;

export type UpdateConversationRequest = {
  title: string;
};

export type UploadedFileResponse =
  // #/components/schemas/ApiResponseBase
  ApiResponseBase & {
    data: UploadedFileResult;
  };

export type UploadedFileResult = {
  id: string;
  fileName: string;
  mimeType: string;
  sizeBytes: number;
  kind: 'pdf' | 'image' | 'document' | 'artifact';
  pageCount?: number | null;
};

export type User = {
  id: string;
  nickname: string;
  avatarUrl?: string | null;
  status: 'active' | 'disabled';
  createdAt: string;
};

export type UserMessageContent = {
  type: 'text';
  text: string;
};

export type UserProfileUpdateRequest = {
  /** Display name; blank values are rejected */
  nickname?: string;
  /** Base64-encoded image data URL (data:image/jpeg|png|webp;base64,...) captured via the WeChat chooseAvatar flow */
  avatarData?: string;
};

export type UserResponse =
  // #/components/schemas/ApiResponseBase
  ApiResponseBase & {
    data: User;
  };

export type UsersMeUsingGetResponses = {
  /**
   * Current user
   */
  200: UserResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
};

export type UsersMeUsingPatchResponses = {
  /**
   * Updated user profile
   */
  200: UserResponse;
  /**
   * Invalid request
   */
  400: ErrorResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
};

export type WxLoginRequest = {
  /** One-time code from Taro.login or wx.login */
  code: string;
  /** Privacy agreement version accepted before login */
  privacyVersion: string;
};
