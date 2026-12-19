"""Contract test: FastAPI routes and docs/api/openapi.yaml must not drift.

``docs/api/openapi.yaml`` is the wire-contract source of truth consumed by the
frontend codegen. This test asserts a bijection between the YAML surface and
the routes registered on the FastAPI app: same method+path (path parameters
normalized), same ``operationId`` (a rename is a breaking change for the
generated client). The declarative orchestration manifest
(``config/api/routes.yaml``) is cross-checked by ``validate_app_routes`` at
app construction; this test covers the YAML side of the triangle.
"""

import re
from pathlib import Path

import pytest

from app.api.manifest import (
    RouteManifestError,
    compile_route_manifest,
    iter_api_routes,
    validate_app_routes,
)
from app.main import app
from tests.contract.openapi_spec import load_spec

_PATH_PARAM = re.compile(r"\{[^}/]+\}")


def _norm(path: str) -> str:
    return _PATH_PARAM.sub("{}", path)


def _yaml_surface() -> dict[tuple[str, str], str]:
    spec = load_spec()
    surface: dict[tuple[str, str], str] = {}
    for path, item in spec["paths"].items():
        if not path.startswith("/api/v1/"):
            continue
        for method, operation in item.items():
            if method.upper() not in {"GET", "POST", "PUT", "DELETE", "PATCH"}:
                continue
            operation_id = operation.get("operationId")
            assert isinstance(operation_id, str), f"missing operationId: {method} {path}"
            surface[(method.upper(), _norm(path))] = operation_id
    return surface


def _app_surface() -> dict[tuple[str, str], str]:
    surface: dict[tuple[str, str], str] = {}
    for route in iter_api_routes(app):
        operation_id = getattr(route, "operation_id", None)
        assert operation_id, f"route {route.path} missing operation_id"
        for method in route.methods - {"HEAD", "OPTIONS"}:  # type: ignore[attr-defined]
            surface[(method, _norm(route.path))] = operation_id  # type: ignore[attr-defined]
    return surface


def test_route_manifest_matches_app() -> None:
    validate_app_routes(app, compile_route_manifest())


def test_openapi_yaml_matches_app_routes() -> None:
    yaml_surface = _yaml_surface()
    app_surface = _app_surface()

    missing_in_app = sorted(set(yaml_surface) - set(app_surface))
    missing_in_yaml = sorted(set(app_surface) - set(yaml_surface))
    assert not missing_in_app, f"openapi.yaml paths missing in app: {missing_in_app}"
    assert not missing_in_yaml, f"app routes missing in openapi.yaml: {missing_in_yaml}"

    mismatched = {
        key: (yaml_surface[key], app_surface[key])
        for key in yaml_surface.keys() & app_surface.keys()
        if yaml_surface[key] != app_surface[key]
    }
    assert not mismatched, f"operationId drift (yaml, app): {mismatched}"


def test_route_manifest_rejects_duplicate_operation_id(tmp_path: Path) -> None:
    manifest_file = tmp_path / "routes.yaml"
    manifest_file.write_text(
        "version: 1\nroutes:\n"
        "  - {id: a, method: GET, path: /api/v1/health, operation_id: dup,"
        " tag: Health, auth: none, response: raw}\n"
        "  - {id: b, method: GET, path: /api/v1/skills, operation_id: dup,"
        " tag: Skills, auth: bearer, response: envelope}\n",
        encoding="utf-8",
    )
    with pytest.raises(RouteManifestError, match="duplicate operationId"):
        compile_route_manifest(manifest_file)
