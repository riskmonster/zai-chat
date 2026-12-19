"""语音转写上传校验的纯逻辑单测。"""

import pytest

from app.core.config import get_settings
from app.core.errors import ApiError
from app.domains.audio.transcription import validate_audio_upload

pytestmark = pytest.mark.unit


def test_validate_audio_upload_accepts_supported_formats() -> None:
    for filename, expected_type in [
        ("voice.mp3", "audio/mpeg"),
        ("voice.wav", "audio/wav"),
        ("voice.m4a", "audio/mp4"),
        ("voice.aac", "audio/aac"),
        ("voice.amr", "audio/amr"),
        ("voice.ogg", "audio/ogg"),
    ]:
        name, content_type = validate_audio_upload(filename=filename, audio=b"fake-audio")
        assert name == filename
        assert content_type == expected_type


def test_validate_audio_upload_normalizes_name_and_case() -> None:
    name, content_type = validate_audio_upload(
        filename="tmp/VOICE.MP3",
        audio=b"fake-audio",
    )
    assert name == "VOICE.MP3"
    assert content_type == "audio/mpeg"


def test_validate_audio_upload_rejects_empty_audio() -> None:
    with pytest.raises(ApiError) as exc_info:
        validate_audio_upload(filename="voice.mp3", audio=b"")
    assert exc_info.value.status_code == 400
    assert exc_info.value.code == "AUDIO_EMPTY"


def test_validate_audio_upload_rejects_unsupported_extension() -> None:
    with pytest.raises(ApiError) as exc_info:
        validate_audio_upload(filename="voice.txt", audio=b"fake-audio")
    assert exc_info.value.status_code == 400
    assert exc_info.value.code == "AUDIO_FORMAT_UNSUPPORTED"


def test_validate_audio_upload_rejects_oversized_audio() -> None:
    max_bytes = get_settings().transcription_max_bytes
    with pytest.raises(ApiError) as exc_info:
        validate_audio_upload(filename="voice.mp3", audio=b"x" * (max_bytes + 1))
    assert exc_info.value.status_code == 413
    assert exc_info.value.code == "AUDIO_TOO_LARGE"
