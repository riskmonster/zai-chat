from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.user_model_config import UserModelConfig


async def get_model_config(
    session: AsyncSession,
    *,
    user_id: UUID,
) -> UserModelConfig | None:
    return await session.scalar(
        select(UserModelConfig).where(UserModelConfig.user_id == user_id),
    )


async def upsert_model_config(
    session: AsyncSession,
    *,
    user_id: UUID,
    provider: str,
    model: str,
    api_base: str | None,
    encrypted_key: str,
    key_hint: str,
    key_source: str = "user",
    is_enabled: bool = True,
    now: datetime | None = None,
) -> UserModelConfig:
    timestamp = now if now is not None else datetime.now(UTC)
    statement = (
        insert(UserModelConfig)
        .values(
            user_id=user_id,
            provider=provider,
            model=model,
            api_base=api_base,
            encrypted_key=encrypted_key,
            key_hint=key_hint,
            key_source=key_source,
            is_enabled=is_enabled,
            created_at=timestamp,
            updated_at=timestamp,
        )
        .on_conflict_do_update(
            index_elements=[UserModelConfig.user_id],
            set_={
                "provider": provider,
                "model": model,
                "api_base": api_base,
                "encrypted_key": encrypted_key,
                "key_hint": key_hint,
                "key_source": key_source,
                "is_enabled": is_enabled,
                "updated_at": timestamp,
            },
        )
        .returning(UserModelConfig)
    )
    result = await session.execute(statement)
    config = result.scalar_one()
    await session.refresh(config)
    return config


async def update_model_config_fields(
    session: AsyncSession,
    *,
    config: UserModelConfig,
    provider: str | None = None,
    model: str | None = None,
    api_base: str | None = None,
    clear_api_base: bool = False,
    encrypted_key: str | None = None,
    key_hint: str | None = None,
    key_source: str | None = None,
    is_enabled: bool | None = None,
    now: datetime | None = None,
) -> UserModelConfig:
    timestamp = now if now is not None else datetime.now(UTC)
    if provider is not None:
        config.provider = provider
    if model is not None:
        config.model = model
    if clear_api_base:
        config.api_base = None
    elif api_base is not None:
        config.api_base = api_base
    if encrypted_key is not None:
        config.encrypted_key = encrypted_key
    if key_hint is not None:
        config.key_hint = key_hint
    if key_source is not None:
        config.key_source = key_source
    if is_enabled is not None:
        config.is_enabled = is_enabled
    config.updated_at = timestamp
    await session.flush()
    return config


async def delete_model_config(
    session: AsyncSession,
    *,
    config: UserModelConfig,
) -> None:
    await session.delete(config)
    await session.flush()
