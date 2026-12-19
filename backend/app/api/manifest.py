"""Declarative API route manifest.

``config/api/routes.yaml`` is the orchestration source of truth for the
``/api/v1`` surface: every endpoint declares its method, path, operationId,
auth policy and response shape. :func:`compile_route_manifest` validates the
declaration itself; :func:`validate_app_routes` cross-checks it against the
routes actually registered on the FastAPI app (path+method, operationId,
bearer-auth dependency, response kind) so drift fails fast at startup and in
contract tests.
"""

import re
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any, Literal

import yaml
from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict, Field, ValidationError

MANIFEST_PATH = Path(__file__).resolve().parents[2] / "config" / "api" / "routes.yaml"

_AUTH_DEPENDENCY_NAMES = {"get_current_user"}
_PATH_PARAM = re.compile(r"\{[^}/]+\}")


class RouteManifestError(ValueError):
    """Raised when routes.yaml is malformed or drifts from the app."""


class RouteEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(min_length=1)
    method: Literal["GET", "POST", "PUT", "DELETE", "PATCH"]
    path: str = Field(min_length=1)
    operation_id: str = Field(min_length=1)
    tag: str = Field(min_length=1)
    auth: Literal["bearer", "none"]
    response: Literal["envelope", "sse", "raw", "empty"]


class RouteManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    version: Literal[1]
    routes: tuple[RouteEntry, ...]

    def by_key(self) -> dict[tuple[str, str], RouteEntry]:
        return {(route.method, _normalize_path(route.path)): route for route in self.routes}


def _normalize_path(path: str) -> str:
    return _PATH_PARAM.sub("{}", path)


def compile_route_manifest(path: Path = MANIFEST_PATH) -> RouteManifest:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        manifest = RouteManifest.model_validate(raw)
    except (OSError, yaml.YAMLError, ValidationError) as error:
        raise RouteManifestError(f"invalid route manifest {path}: {error}") from error

    seen_ids: set[str] = set()
    seen_keys: set[tuple[str, str]] = set()
    seen_operation_ids: set[str] = set()
    for route in manifest.routes:
        if route.id in seen_ids:
            raise RouteManifestError(f"duplicate route id: {route.id}")
        seen_ids.add(route.id)
        key = (route.method, _normalize_path(route.path))
        if key in seen_keys:
            raise RouteManifestError(f"duplicate route {route.method} {route.path}")
        seen_keys.add(key)
        if route.operation_id in seen_operation_ids:
            raise RouteManifestError(f"duplicate operationId: {route.operation_id}")
        seen_operation_ids.add(route.operation_id)
        if not route.path.startswith("/api/v1/"):
            raise RouteManifestError(f"route {route.id} outside /api/v1: {route.path}")
    return manifest


def _iter_effective_routes(routes: Iterable[Any]) -> Iterator[Any]:
    for route in routes:
        if type(route).__name__ == "_IncludedRouter":
            yield from _iter_effective_routes(list(route.effective_route_contexts()))
        else:
            yield route


def _route_requires_auth(route: Any) -> bool:
    dependant = getattr(route, "dependant", None)
    seen: set[int] = set()

    def visit(dep: Any) -> bool:
        if dep is None or id(dep) in seen:
            return False
        seen.add(id(dep))
        dependencies: list[Any] = list(getattr(dep, "dependencies", None) or [])
        for sub in dependencies:
            call = getattr(sub, "call", None)
            if call is not None and getattr(call, "__name__", "") in _AUTH_DEPENDENCY_NAMES:
                return True
            if visit(sub):
                return True
        return False

    return visit(dependant)


def _route_response_kind(route: Any) -> str:
    if getattr(route, "is_sse_stream", False):
        return "sse"
    status_code = getattr(route, "status_code", None)
    if status_code == 204:
        return "empty"
    response_model = getattr(route, "response_model", None)
    if response_model is not None and "ApiEnvelope" in str(response_model):
        return "envelope"
    endpoint = getattr(route, "endpoint", None)
    if endpoint is not None:
        import inspect

        annotation = inspect.signature(endpoint).return_annotation
        if annotation is not inspect.Signature.empty:
            text = str(annotation)
            if "StreamingResponse" in text:
                return "sse"
            if "ApiEnvelope" in text:
                return "envelope"
            if annotation in (dict,) or text.startswith(("dict", "Dict")):
                return "raw"
    return "raw"


def iter_api_routes(app: FastAPI) -> list[Any]:
    """Return effective API routes, expanding lazily-included routers."""
    return [
        route
        for route in _iter_effective_routes(app.router.routes)
        if str(getattr(route, "path", "")).startswith("/api/v1/")
        and getattr(route, "methods", None)
    ]


def validate_app_routes(app: FastAPI, manifest: RouteManifest) -> None:
    """Assert the registered routes match the manifest exactly."""
    errors: list[str] = []
    actual: dict[tuple[str, str], Any] = {}
    for route in iter_api_routes(app):
        for method in route.methods - {"HEAD", "OPTIONS"}:
            actual[(method, _normalize_path(route.path))] = route

    expected = manifest.by_key()
    for key, entry in expected.items():
        route = actual.get(key)
        if route is None:
            errors.append(f"manifest route missing in app: {entry.method} {entry.path}")
            continue
        operation_id = getattr(route, "operation_id", None)
        if operation_id != entry.operation_id:
            errors.append(
                f"{entry.method} {entry.path}: operationId "
                f"{operation_id!r} != {entry.operation_id!r}"
            )
        requires_auth = _route_requires_auth(route)
        expected_auth = entry.auth == "bearer"
        if requires_auth != expected_auth:
            errors.append(
                f"{entry.method} {entry.path}: auth {'bearer' if requires_auth else 'none'}"
                f" != manifest {entry.auth}"
            )
        response_kind = _route_response_kind(route)
        if response_kind != entry.response:
            errors.append(
                f"{entry.method} {entry.path}: response {response_kind!r} != {entry.response!r}"
            )
    for key in actual:
        if key not in expected:
            method, path = key
            errors.append(f"app route missing in manifest: {method} {path}")
    if errors:
        raise RouteManifestError("route manifest drift:\n" + "\n".join(errors))
