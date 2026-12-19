"""语音转写: 复用平台模型凭据调用 OpenAI 兼容的音频转写端点。"""

from pathlib import Path

from app.capabilities.llm import (
    LlmError,
    platform_default_credential,
    transcribe_audio,
)
from app.core.config import get_settings
from app.core.errors import ApiError

ALLOWED_AUDIO_EXTENSIONS = frozenset({".mp3", ".wav", ".m4a", ".aac", ".amr", ".ogg"})

_CONTENT_TYPE_BY_EXTENSION = {
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
    ".aac": "audio/aac",
    ".amr": "audio/amr",
    ".ogg": "audio/ogg",
}


def validate_audio_upload(*, filename: str, audio: bytes) -> tuple[str, str]:
    """校验上传音频, 返回 (规范化文件名, content_type)。"""
    settings = get_settings()
    if len(audio) == 0:
        raise ApiError(400, "AUDIO_EMPTY", "语音内容为空")
    if len(audio) > settings.transcription_max_bytes:
        raise ApiError(413, "AUDIO_TOO_LARGE", "语音文件过大，请缩短录音时长")
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_AUDIO_EXTENSIONS:
        raise ApiError(400, "AUDIO_FORMAT_UNSUPPORTED", "不支持的语音格式")
    safe_name = Path(filename).name or f"audio{suffix}"
    return safe_name, _CONTENT_TYPE_BY_EXTENSION[suffix]


async def transcribe_user_audio(
    *,
    audio: bytes,
    filename: str,
) -> str:
    safe_name, content_type = validate_audio_upload(filename=filename, audio=audio)
    settings = get_settings()
    credential = platform_default_credential()
    if credential is None:
        raise ApiError(
            400,
            "MODEL_NOT_CONFIGURED",
            "平台模型暂不可用，请稍后再试",
        )
    try:
        return await transcribe_audio(
            credential,
            model=settings.transcription_model,
            audio=audio,
            filename=safe_name,
            content_type=content_type,
            timeout_seconds=settings.transcription_timeout_seconds,
        )
    except LlmError as error:
        if error.code == "MODEL_RATE_LIMITED":
            status_code = 429
        elif error.retryable:
            status_code = 503
        else:
            status_code = 400
        raise ApiError(status_code, error.code, error.message) from error
