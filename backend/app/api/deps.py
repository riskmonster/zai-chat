from typing import Annotated, cast

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.capabilities.tools import ToolHost
from app.core.events import RunEventBroker
from app.core.job_events import JobEventBroker
from app.db.session import get_session
from app.domains.chat.run_dispatch import RunDispatcher

SessionDep = Annotated[AsyncSession, Depends(get_session)]


def get_tool_host(request: Request) -> ToolHost:
    return cast("ToolHost", request.app.state.tool_host)


ToolHostDep = Annotated[ToolHost, Depends(get_tool_host)]


def get_run_event_broker(request: Request) -> RunEventBroker:
    return cast("RunEventBroker", request.app.state.run_event_broker)


RunEventBrokerDep = Annotated[RunEventBroker, Depends(get_run_event_broker)]


def get_job_event_broker(request: Request) -> JobEventBroker:
    return cast("JobEventBroker", request.app.state.job_event_broker)


JobEventBrokerDep = Annotated[JobEventBroker, Depends(get_job_event_broker)]


def get_run_dispatcher(request: Request) -> RunDispatcher:
    return cast("RunDispatcher", request.app.state.run_dispatcher)


RunDispatcherDep = Annotated[RunDispatcher, Depends(get_run_dispatcher)]
