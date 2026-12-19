"""Auth domain DTOs."""

import re
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator

from app.schemas.common import CamelModel

AVATAR_DATA_PATTERN = re.compile(
    r"\Adata:image/(?:jpeg|png|webp);base64,[A-Za-z0-9+/]+={0,2}\Z"
)
MAX_AVATAR_DATA_LENGTH = 900_000


class UserOut(CamelModel):
    id: UUID
    nickname: str
    avatar_url: str | None = None
    status: Literal["active", "disabled"]
    created_at: datetime


class WxLoginRequest(CamelModel):
    code: str = Field(min_length=1, max_length=512)
    privacy_version: str = Field(min_length=1, max_length=32)


class RefreshTokenRequest(CamelModel):
    refresh_token: str = Field(min_length=1, max_length=512)


class UserProfileUpdateRequest(CamelModel):
    nickname: str | None = Field(default=None, max_length=64)
    avatar_data: str | None = Field(default=None, max_length=MAX_AVATAR_DATA_LENGTH)

    @field_validator("nickname")
    @classmethod
    def _normalize_nickname(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("nickname must not be blank")
        return normalized

    @field_validator("avatar_data")
    @classmethod
    def _validate_avatar_data(cls, value: str | None) -> str | None:
        if value is not None and not AVATAR_DATA_PATTERN.fullmatch(value):
            raise ValueError("avatarData must be a base64 image data URL")
        return value


class AuthSessionOut(CamelModel):
    access_token: str
    access_token_expires_in: int
    refresh_token: str
    refresh_token_expires_in: int
    user: UserOut


class IssuedSession(CamelModel):
    access_token: str
    access_token_expires_in: int
    refresh_token: str
    refresh_token_expires_at: datetime
    refresh_token_expires_in: int
    user_id: UUID
    user_nickname: str
    user_avatar_url: str | None
    user_status: Literal["active", "disabled"]
    user_created_at: datetime
