from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.file import File


async def get_file_for_user(
    session: AsyncSession,
    *,
    file_id: UUID,
    user_id: UUID,
) -> File | None:
    result = await session.execute(
        select(File).where(File.id == file_id, File.user_id == user_id)
    )
    return result.scalar_one_or_none()


async def list_files_for_user(
    session: AsyncSession,
    *,
    user_id: UUID,
    file_ids: list[UUID],
) -> list[File]:
    if not file_ids:
        return []
    result = await session.execute(
        select(File).where(File.user_id == user_id, File.id.in_(file_ids))
    )
    return list(result.scalars().all())
