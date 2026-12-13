"""Tool capability contracts.

Each custom backend interface lives in its own module under
``app/capabilities/tools/<name>/`` and implements the :class:`Tool` protocol.
Routing rules in ``config/tools/rules.yaml`` decide which tools run for a
generation run; persistence, SSE events, timeouts and failure degradation are
handled by ``runtime.py`` so tool modules only contain business logic.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal, Protocol
from uuid import UUID


@dataclass(frozen=True, slots=True)
class ToolContext:
    run_id: UUID
    assistant_message_id: UUID
    user_id: UUID
    question: str
    skill_id: str
    sub_skill_id: str | None
    params: Mapping[str, object]
    request_id: str


@dataclass(frozen=True, slots=True)
class ToolResult:
    note: str | None
    summary: dict[str, object] = field(default_factory=lambda: {})
    status: Literal["succeeded", "failed"] = "succeeded"
    error_code: str | None = None


class Tool(Protocol):
    """A single callable backend interface.

    ``tool_id`` must match the ``allowed_tools`` entries declared by skill
    prompt files for the tool to be invocable within that skill's scope.
    """

    tool_id: str
    version: str
    timeout_seconds: float

    async def invoke(
        self,
        ctx: ToolContext,
        args: Mapping[str, object],
    ) -> ToolResult: ...

    async def aclose(self) -> None: ...
