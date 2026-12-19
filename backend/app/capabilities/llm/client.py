"""LiteLLM-backed streaming client for platform-managed model credentials."""

import base64
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from typing import Any, cast

from app.capabilities.llm.credentials import UserLlmCredential


class LlmError(Exception):
    def __init__(
        self,
        *,
        code: str,
        message: str,
        retryable: bool,
        provider_status: int | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable
        self.provider_status = provider_status


@dataclass(frozen=True, slots=True)
class LlmImageData:
    """Inline image payload for vision-capable models."""

    data: bytes
    media_type: str = "image/png"


@dataclass(frozen=True, slots=True)
class LlmChatMessage:
    role: str
    content: str
    images: tuple[LlmImageData, ...] = ()


@dataclass(frozen=True, slots=True)
class LlmStreamChunk:
    text: str | None = None
    usage: dict[str, int] | None = None
    finish_reason: str | None = None


def _litellm_message_content(message: LlmChatMessage) -> str | list[dict[str, Any]]:
    if not message.images:
        return message.content
    parts: list[dict[str, Any]] = []
    if message.content:
        parts.append({"type": "text", "text": message.content})
    for image in message.images:
        encoded = base64.b64encode(image.data).decode("ascii")
        parts.append(
            {
                "type": "image_url",
                "image_url": {"url": f"data:{image.media_type};base64,{encoded}"},
            }
        )
    return parts


def litellm_messages(
    messages: list[LlmChatMessage],
) -> list[dict[str, Any]]:
    return [
        {"role": message.role, "content": _litellm_message_content(message)}
        for message in messages
    ]


def _map_litellm_error(exc: Exception) -> LlmError:
    import litellm
    from litellm.exceptions import (
        APIConnectionError,
        APIError,
        AuthenticationError,
        BadRequestError,
        ContentPolicyViolationError,
        ContextWindowExceededError,
        NotFoundError,
        PermissionDeniedError,
        RateLimitError,
        Timeout,
    )

    status = getattr(exc, "status_code", None)
    if isinstance(status, str):
        try:
            status = int(status)
        except ValueError:
            status = None
    if not isinstance(status, int):
        status = None

    if isinstance(exc, (AuthenticationError, PermissionDeniedError)):
        return LlmError(
            code="MODEL_AUTH_FAILED",
            message="模型密钥无效或已过期，请到模型设置检查",
            retryable=False,
            provider_status=status,
        )
    if isinstance(exc, RateLimitError):
        return LlmError(
            code="MODEL_RATE_LIMITED",
            message="模型请求频率受限，请稍后重试",
            retryable=True,
            provider_status=status,
        )
    if isinstance(exc, ContextWindowExceededError):
        return LlmError(
            code="MODEL_CONTEXT_TOO_LARGE",
            message="对话内容超出模型上下文长度，请开启新会话",
            retryable=False,
            provider_status=status,
        )
    if isinstance(exc, ContentPolicyViolationError):
        return LlmError(
            code="MODEL_CONTENT_REJECTED",
            message="内容未通过模型安全审核，请调整后重试",
            retryable=False,
            provider_status=status,
        )
    if isinstance(exc, NotFoundError):
        return LlmError(
            code="MODEL_NOT_FOUND",
            message="模型不存在或服务地址无效，请检查模型设置",
            retryable=False,
            provider_status=status,
        )
    if isinstance(exc, BadRequestError):
        return LlmError(
            code="MODEL_REQUEST_INVALID",
            message="模型请求参数无效，请检查模型设置",
            retryable=False,
            provider_status=status,
        )
    if isinstance(exc, (Timeout, APIConnectionError)) or (
        isinstance(exc, APIError) and (status is None or status >= 500)
    ):
        return LlmError(
            code="MODEL_UNAVAILABLE",
            message="模型服务暂时不可用，请稍后重试",
            retryable=True,
            provider_status=status,
        )
    if isinstance(exc, APIError):
        return LlmError(
            code="MODEL_REQUEST_INVALID",
            message="模型请求被拒绝，请检查模型设置",
            retryable=False,
            provider_status=status,
        )
    if isinstance(exc, litellm.exceptions.OpenAIError):
        return LlmError(
            code="MODEL_UNAVAILABLE",
            message="模型服务暂时不可用，请稍后重试",
            retryable=True,
            provider_status=status,
        )
    return LlmError(
        code="MODEL_INTERNAL_ERROR",
        message="模型生成失败，请稍后重试",
        retryable=True,
        provider_status=status,
    )


def _completion_kwargs(
    credential: UserLlmCredential,
    messages: list[LlmChatMessage],
    *,
    max_tokens: int,
    timeout: float,
    stream: bool,
    response_format: dict[str, Any] | None = None,
) -> dict[str, Any]:
    kwargs: dict[str, Any] = {
        "model": credential.litellm_model,
        "api_base": credential.api_base,
        "api_key": credential.api_key,
        "messages": litellm_messages(messages),
        "max_tokens": max_tokens,
        "timeout": timeout,
        "num_retries": 0,
    }
    if response_format is not None:
        kwargs["response_format"] = response_format
    if stream:
        kwargs["stream"] = True
        kwargs["stream_options"] = {"include_usage": True}
    return kwargs


async def complete_chat(
    credential: UserLlmCredential,
    messages: list[LlmChatMessage],
    *,
    max_tokens: int,
    timeout_seconds: float,
    response_format: dict[str, Any] | None = None,
) -> str:
    """Non-streaming completion for batch workloads (document pipeline pages)."""
    import litellm

    try:
        response = await litellm.acompletion(
            **_completion_kwargs(
                credential,
                messages,
                max_tokens=max_tokens,
                timeout=timeout_seconds,
                stream=False,
                response_format=response_format,
            )
        )
    except LlmError:
        raise
    except Exception as exc:
        raise _map_litellm_error(exc) from exc
    choices: list[Any] = getattr(response, "choices", None) or []
    if not choices:
        raise LlmError(
            code="MODEL_RESPONSE_INVALID",
            message="模型返回了空响应",
            retryable=True,
        )
    message = getattr(choices[0], "message", None)
    content = getattr(message, "content", None) if message is not None else None
    if isinstance(content, str) and content.strip():
        return content
    if isinstance(content, list):
        texts: list[str] = []
        for raw_part in cast("list[Any]", content):
            if not isinstance(raw_part, dict):
                continue
            part = cast("dict[str, Any]", raw_part)
            if part.get("type") == "text":
                text = part.get("text")
                if isinstance(text, str):
                    texts.append(text)
        joined = "".join(texts)
        if joined.strip():
            return joined
    raise LlmError(
        code="MODEL_RESPONSE_INVALID",
        message="模型返回内容无效",
        retryable=True,
    )


async def stream_chat_completion(
    credential: UserLlmCredential,
    messages: list[LlmChatMessage],
    *,
    max_tokens: int,
    timeout_seconds: float,
    response_format: dict[str, Any] | None = None,
) -> AsyncIterator[LlmStreamChunk]:
    import litellm

    try:
        response = await litellm.acompletion(
            **_completion_kwargs(
                credential,
                messages,
                max_tokens=max_tokens,
                timeout=timeout_seconds,
                stream=True,
                response_format=response_format,
            )
        )
        async for chunk in cast("AsyncIterator[Any]", response):
            yield _chunk_from_response(chunk)
    except LlmError:
        raise
    except Exception as exc:
        raise _map_litellm_error(exc) from exc


def _chunk_from_response(chunk: Any) -> LlmStreamChunk:
    usage = getattr(chunk, "usage", None)
    usage_dict: dict[str, int] | None = None
    if usage is not None:
        usage_dict = {
            key: int(value)
            for key, value in {
                "promptTokens": getattr(usage, "prompt_tokens", None),
                "completionTokens": getattr(usage, "completion_tokens", None),
                "totalTokens": getattr(usage, "total_tokens", None),
            }.items()
            if value is not None
        }
        if not usage_dict:
            usage_dict = None
    choices: list[Any] = getattr(chunk, "choices", None) or []
    text: str | None = None
    finish_reason: str | None = None
    if choices:
        delta = getattr(choices[0], "delta", None)
        if delta is not None:
            content = getattr(delta, "content", None)
            if isinstance(content, str) and content:
                text = content
        finish = getattr(choices[0], "finish_reason", None)
        if isinstance(finish, str) and finish:
            finish_reason = finish
    return LlmStreamChunk(text=text, usage=usage_dict, finish_reason=finish_reason)


async def transcribe_audio(
    credential: UserLlmCredential,
    *,
    model: str,
    audio: bytes,
    filename: str,
    content_type: str,
    timeout_seconds: float,
) -> str:
    import litellm

    atranscription = cast(
        "Callable[..., Awaitable[Any]]",
        litellm.atranscription,  # pyright: ignore[reportUnknownMemberType]
    )
    try:
        response = await atranscription(
            model=f"openai/{model}",
            file=(filename, audio, content_type),
            api_base=credential.api_base,
            api_key=credential.api_key,
            timeout=timeout_seconds,
            num_retries=0,
        )
    except LlmError:
        raise
    except Exception as exc:
        raise _map_litellm_error(exc) from exc
    text = getattr(response, "text", None)
    if isinstance(text, str) and text.strip():
        return text.strip()
    if isinstance(response, dict):
        value = cast("dict[str, Any]", response).get("text")
        if isinstance(value, str) and value.strip():
            return value.strip()
    raise LlmError(
        code="MODEL_RESPONSE_INVALID",
        message="语音识别结果无效，请重试",
        retryable=True,
    )

