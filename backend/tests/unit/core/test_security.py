"""Unit tests for JWT access-token issuance and verification."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import jwt
import pytest

from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.security import create_access_token, decode_access_token


def _craft_token(**overrides: Any) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(uuid4()),
        "tokenVersion": 3,
        "type": "access",
        "jti": str(uuid4()),
        "iat": now,
        "exp": now + timedelta(seconds=900),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        **overrides,
    }
    return jwt.encode(payload, settings.jwt_secret.get_secret_value(), algorithm="HS256")


def test_access_token_roundtrip() -> None:
    user_id = uuid4()
    token, expires_in = create_access_token(user_id, token_version=7)
    assert expires_in == get_settings().access_token_ttl_seconds
    decoded_user_id, decoded_version = decode_access_token(token)
    assert decoded_user_id == user_id
    assert decoded_version == 7


def test_rejects_non_access_token_type() -> None:
    token = _craft_token(type="refresh")
    with pytest.raises(ApiError) as captured:
        decode_access_token(token)
    assert captured.value.code == "AUTH_EXPIRED"


def test_rejects_expired_token_beyond_leeway() -> None:
    token = _craft_token(exp=datetime.now(UTC) - timedelta(seconds=120))
    with pytest.raises(ApiError) as captured:
        decode_access_token(token)
    assert captured.value.code == "AUTH_EXPIRED"


def test_accepts_expired_token_within_leeway() -> None:
    token = _craft_token(exp=datetime.now(UTC) - timedelta(seconds=10))
    user_id, _ = decode_access_token(token)
    assert user_id is not None


def test_rejects_tampered_token() -> None:
    token = _craft_token()
    tampered = token[:-2] + ("AA" if not token.endswith("AA") else "BB")
    with pytest.raises(ApiError) as captured:
        decode_access_token(tampered)
    assert captured.value.code == "AUTH_EXPIRED"


def test_rejects_wrong_issuer() -> None:
    token = _craft_token(iss="other-issuer")
    with pytest.raises(ApiError) as captured:
        decode_access_token(token)
    assert captured.value.code == "AUTH_EXPIRED"


def test_rejects_missing_required_claim() -> None:
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(uuid4()),
        "type": "access",
        "jti": str(uuid4()),
        "iat": now,
        "exp": now + timedelta(seconds=900),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
    }
    token = jwt.encode(payload, settings.jwt_secret.get_secret_value(), algorithm="HS256")
    with pytest.raises(ApiError) as captured:
        decode_access_token(token)
    assert captured.value.code == "AUTH_EXPIRED"
