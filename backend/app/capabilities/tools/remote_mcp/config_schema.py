"""Schema validation for ``kind: remote_mcp`` tool declarations.

A remote MCP tool is declared entirely in ``config/tools/<domain>/<name>.yaml``: the
generic :class:`RemoteMcpTool` adapter connects to any MCP server exposing
the streamable-HTTP transport and maps one of its tools onto the generic
:class:`Tool` contract consumed by ``tools/runtime.py``.
"""

import ipaddress
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator

REMOTE_MCP_KIND = "remote_mcp"

# Compose-internal service names that may be reached over plain http.
_PRIVATE_HOSTNAMES = frozenset({"api", "worker", "postgres", "redis", "localhost"})


class RemoteMcpConfigError(ValueError):
    """Raised when a ``kind: remote_mcp`` tool declaration is invalid."""


class RemoteMcpAuth(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["none", "bearer", "header"] = "none"
    token: str | None = Field(default=None, max_length=512)
    header_name: str | None = Field(default=None, max_length=64)
    header_value: str | None = Field(default=None, max_length=512)

    def headers(self) -> dict[str, str]:
        if self.type == "bearer" and self.token:
            return {"Authorization": f"Bearer {self.token}"}
        if self.type == "header" and self.header_name and self.header_value is not None:
            return {self.header_name: self.header_value}
        return {}


class RemoteMcpResultSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: Literal["auto", "text", "structured"] = "auto"
    # Dotted path into the structured payload, e.g. "data.items.0.summary".
    text_path: str | None = Field(default=None, max_length=256)
    max_chars: int = Field(default=4000, ge=100, le=20000)


class RemoteMcpSettings(BaseModel):
    """Validated view of ``ToolConfig.values`` for ``kind: remote_mcp``."""

    model_config = ConfigDict(extra="allow")

    kind: Literal["remote_mcp"] = REMOTE_MCP_KIND
    endpoint: str = Field(min_length=1, max_length=512)
    remote_tool: str = Field(min_length=1, max_length=128)
    args_map: dict[str, str] = Field(default_factory=dict)
    auth: RemoteMcpAuth = Field(default_factory=RemoteMcpAuth)
    result: RemoteMcpResultSpec = Field(default_factory=RemoteMcpResultSpec)
    transport_security: Literal["private_only", "public_https"] = "private_only"
    timeout_seconds: float = Field(default=45.0, gt=0, le=300)
    connect_timeout: float = Field(default=10.0, gt=0, le=60)
    read_timeout: float = Field(default=30.0, gt=0, le=120)
    max_retries: int = Field(default=1, ge=0, le=3)
    retry_base_delay: float = Field(default=0.2, ge=0, le=10)

    @field_validator("endpoint")
    @classmethod
    def _validate_endpoint(cls, value: str) -> str:
        parts = urlsplit(value)
        if parts.scheme not in {"http", "https"} or not parts.hostname:
            raise ValueError("endpoint must be an http(s) URL with a host")
        if parts.username or parts.password:
            raise ValueError("endpoint must not embed credentials")
        return value

    def validate_transport_security(self) -> None:
        parts = urlsplit(self.endpoint)
        scheme = parts.scheme
        host = (parts.hostname or "").lower()
        if self.transport_security == "public_https":
            if scheme != "https":
                raise RemoteMcpConfigError(
                    "remote_mcp endpoint must use https under "
                    f"transport_security=public_https: {self.endpoint}"
                )
            return
        if scheme == "https":
            return
        if _is_private_host(host):
            return
        raise RemoteMcpConfigError(
            f"remote_mcp endpoint {self.endpoint} uses plain http to a non-private host; "
            "use https or set transport_security appropriately"
        )


def _is_private_host(host: str) -> bool:
    if host in _PRIVATE_HOSTNAMES:
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return "." not in host  # single-label compose service names
    return address.is_loopback or address.is_private


def parse_remote_mcp_settings(values: dict[str, object], *, source: str) -> RemoteMcpSettings:
    try:
        settings = RemoteMcpSettings.model_validate(values)
    except Exception as error:
        raise RemoteMcpConfigError(f"{source}: invalid remote_mcp config: {error}") from error
    try:
        settings.validate_transport_security()
    except RemoteMcpConfigError as error:
        raise RemoteMcpConfigError(f"{source}: {error}") from error
    return settings
