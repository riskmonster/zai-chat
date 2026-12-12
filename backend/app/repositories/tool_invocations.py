import hashlib
import json
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.tool_invocation import ToolInvocation


def redact_arguments(arguments: dict[str, object]) -> dict[str, object]:
    redacted = dict(arguments)
    for key in ("apiKey", "authorization", "password", "secret", "token"):
        if key in redacted:
            redacted[key] = "[redacted]"
    return redacted


def hash_arguments(arguments: dict[str, object]) -> str:
    encoded = json.dumps(arguments, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


async def start_tool_invocation(
    session: AsyncSession,
    *,
    run_id: UUID,
    tool_name: str,
    arguments: dict[str, object],
    attempt: int = 1,
    tool_version: str = "1.0.0",
    now: datetime | None = None,
) -> ToolInvocation:
    timestamp = now if now is not None else datetime.now(UTC)
    invocation = ToolInvocation(
        run_id=run_id,
        tool_call_id=str(uuid4()),
        tool_name=tool_name,
        tool_version=tool_version,
        attempt=attempt,
        status="running",
        args_hash=hash_arguments(arguments),
        args_redacted=redact_arguments(arguments),
        result_summary={},
        started_at=timestamp,
        created_at=timestamp,
    )
    session.add(invocation)
    await session.flush()
    return invocation


async def finish_tool_invocation(
    invocation: ToolInvocation,
    *,
    status: str,
    result_summary: dict[str, object],
    duration_ms: int,
    provider_status: int | None = None,
    error_code: str | None = None,
    now: datetime | None = None,
) -> None:
    timestamp = now if now is not None else datetime.now(UTC)
    invocation.status = status
    invocation.result_summary = result_summary
    invocation.duration_ms = max(0, duration_ms)
    invocation.provider_status = provider_status
    invocation.error_code = error_code
    invocation.finished_at = timestamp
