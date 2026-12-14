/* eslint-disable */
// @ts-ignore

export type ApiResponseBase = {
  /** Business result code, 0 means success */
  code: number;
  message: string;
  requestId: string;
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

export type ErrorResponse = {
  /** Stable machine-readable error code */
  code: string;
  message: string;
  requestId: string;
};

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

export enum KeySourceEnum {
  user = 'user',
  platform = 'platform',
}

export type IKeySourceEnum = keyof typeof KeySourceEnum;

export type ListBlock = {
  type: 'list';
  items: string[];
};

export type LlmProvider = {
  /** Stable provider identifier used in model-config writes */
  provider: string;
  /** Display name */
  name: string;
  /** Pre-filled base URL; null for providers that require a custom one */
  defaultBaseUrl?: string | null;
  /** Suggested model name; clients should allow free-text override */
  defaultModel?: string | null;
  requiresBaseUrl: boolean;
  /** Whether the backend can serve this provider with a platform-managedcredential (useManagedKey). False when no managed key is configured. */
  managedKeyAvailable: boolean;
  docsUrl: string;
};

export type LlmProviderList = {
  items: LlmProvider[];
};

export type LlmProviderListResponse =
  // #/components/schemas/ApiResponseBase
  ApiResponseBase & {
    data: LlmProviderList;
  };

export type LlmProvidersUsingGetResponses = {
  /**
   * Provider catalog
   */
  200: LlmProviderListResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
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

export type MeModelConfigUsingDeleteResponses = {
  /**
   * Configuration removed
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

export type MeModelConfigUsingGetResponses = {
  /**
   * Model configuration, or null when not configured
   */
  200: ModelConfigResponse;
  /**
   * Missing, invalid, or expired authentication
   */
  401: ErrorResponse;
  /**
   * Internal error without provider or secret details
   */
  500: ErrorResponse;
};

export type MeModelConfigUsingPutResponses = {
  /**
   * Saved model configuration
   */
  200: ModelConfigResponse;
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

export type MeModelConfigVerifyUsingPostResponses = {
  /**
   * Verification result
   */
  200: VerifyModelConfigResponse;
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
   * Rate limit or token quota exceeded
   */
  429: ErrorResponse;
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

export type ModelConfig = {
  provider: string;
  model: string;
  apiBase?: string | null;
  /** Masked suffix of the stored API key for display only */
  keyHint: string;
  /** `user` = caller-provided API key (BYOK); `platform` = backend-managedcredential selected via `useManagedKey`. Platform rows never storea user key. */
  keySource: 'user' | 'platform';
  hasApiKey: boolean;
  isEnabled: boolean;
};

export type ModelConfigResponse =
  // #/components/schemas/ApiResponseBase
  ApiResponseBase & {
    data: ModelConfig | null;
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
  runId: string;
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
  doc = 'doc',
}

export type ITypeEnum7 = keyof typeof TypeEnum7;

export enum TypeEnum8 {
  markdown = 'markdown',
}

export type ITypeEnum8 = keyof typeof TypeEnum8;

export enum TypeEnum9 {
  card = 'card',
}

export type ITypeEnum9 = keyof typeof TypeEnum9;

export enum TypeEnum10 {
  list = 'list',
}

export type ITypeEnum10 = keyof typeof TypeEnum10;

export enum TypeEnum11 {
  table = 'table',
}

export type ITypeEnum11 = keyof typeof TypeEnum11;

export enum TypeEnum12 {
  source = 'source',
}

export type ITypeEnum12 = keyof typeof TypeEnum12;

export enum TypeEnum13 {
  text = 'text',
}

export type ITypeEnum13 = keyof typeof TypeEnum13;

export type UpdateConversationRequest = {
  title: string;
};

export type UpsertModelConfigRequest = {
  provider: string;
  model: string;
  apiBase?: string | null;
  /** Write-only credential; never echoed back by any endpoint */
  apiKey?: string;
  /** When true, the backend-managed platform credential is used and nouser API key is required or stored. Mutually exclusive with`apiKey`; only valid for providers reporting managedKeyAvailable. */
  useManagedKey?: boolean;
};

export type User = {
  id: string;
  nickname: string;
  avatarUrl?: string;
  status: 'active' | 'disabled';
  createdAt: string;
};

export type UserMessageContent = {
  type: 'text';
  text: string;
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

export type VerifyModelConfigResponse =
  // #/components/schemas/ApiResponseBase
  ApiResponseBase & {
    data: VerifyModelConfigResult;
  };

export type VerifyModelConfigResult = {
  ok: boolean;
  /** Stable error code when verification fails */
  code?: string | null;
};

export type WxLoginRequest = {
  /** One-time code from Taro.login or wx.login */
  code: string;
  /** Privacy agreement version accepted before login */
  privacyVersion: string;
};
