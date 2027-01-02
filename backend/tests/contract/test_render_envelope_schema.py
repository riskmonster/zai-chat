"""Contract test: render envelope schema stays in lockstep with Pydantic and OpenAPI."""

import json
from pathlib import Path
from typing import Any, cast

import pytest

from app.domains.chat.render_schema import render_envelope_schema
from tests.contract.openapi_spec import load_spec

pytestmark = pytest.mark.contract

SCHEMA_PATH = (
    Path(__file__).resolve().parents[3] / "docs" / "api" / "render-envelope.schema.json"
)
FRONTEND_SCHEMA_PATH = (
    Path(__file__).resolve().parents[3]
    / "src"
    / "pages"
    / "chat"
    / "models"
    / "render-envelope.schema.json"
)


def _load_committed() -> dict[str, Any]:
    return cast(dict[str, Any], json.loads(SCHEMA_PATH.read_text(encoding="utf-8")))


def _resolve_ref(schema: dict[str, Any], ref: str) -> dict[str, Any]:
    assert ref.startswith("#/")
    node: Any = schema
    for part in ref.removeprefix("#/").split("/"):
        node = cast(dict[str, Any], node)[part.replace("~1", "/").replace("~0", "~")]
    assert isinstance(node, dict)
    return cast(dict[str, Any], node)


def _branch_shapes(
    schema: dict[str, Any],
    *,
    one_of_key: str,
    const_lookup: str,
) -> dict[str, set[str]]:
    shapes: dict[str, set[str]] = {}
    for branch in cast(list[dict[str, Any]], schema[one_of_key]):
        ref = branch.get("$ref")
        assert isinstance(ref, str), f"branch without $ref: {branch}"
        node = _resolve_ref(schema, ref)
        assert node["type"] == "object"
        kind = node["properties"][const_lookup]["const"]
        required = set(node.get("required", [])) - {const_lookup}
        shapes[str(kind)] = required
    return shapes


def _openapi_branch_shapes(spec: dict[str, Any]) -> dict[str, set[str]]:
    message_content = spec["components"]["schemas"]["MessageContent"]
    shapes: dict[str, set[str]] = {}
    for branch in cast(list[dict[str, Any]], message_content["oneOf"]):
        ref = branch.get("$ref")
        assert isinstance(ref, str), f"openapi branch without $ref: {branch}"
        node = _resolve_ref(spec, ref)
        kind = node["properties"]["type"]["enum"][0]
        required = set(node.get("required", [])) - {"type"}
        shapes[str(kind)] = required
    return shapes


def test_committed_schema_matches_pydantic_model() -> None:
    assert render_envelope_schema() == _load_committed()


def test_frontend_mirror_matches_committed_schema() -> None:
    frontend_schema = json.loads(FRONTEND_SCHEMA_PATH.read_text(encoding="utf-8"))
    assert frontend_schema == _load_committed()


def test_committed_schema_covers_all_message_content_kinds() -> None:
    schema = _load_committed()
    kinds = _branch_shapes(
        schema,
        one_of_key="oneOf",
        const_lookup="type",
    )
    assert set(kinds) == {
        "text",
        "markdown",
        "table",
        "form",
        "blocks",
    }


def test_openapi_message_content_aligns_with_committed_schema() -> None:
    spec = load_spec()
    openapi_shapes = _openapi_branch_shapes(spec)
    pydantic_shapes = _branch_shapes(
        _load_committed(),
        one_of_key="oneOf",
        const_lookup="type",
    )
    assert openapi_shapes.keys() == pydantic_shapes.keys()
    for kind in openapi_shapes:
        assert openapi_shapes[kind] == pydantic_shapes[kind], (
            f"{kind}: openapi required {sorted(openapi_shapes[kind])} != "
            f"schema required {sorted(pydantic_shapes[kind])}"
        )
