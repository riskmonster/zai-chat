"""Minimal JSON-Schema-subset validator for OpenAPI conformance checks.

Resolves local ``$ref`` pointers (``#/components/schemas/...``) and validates
``type``/``required``/``properties``/``items``/``enum``/``additionalProperties``.
Unknown keywords are ignored on purpose: the goal is drift detection on the
fields the contract actually promises, not full spec compliance.
"""

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, cast

import yaml

OPENAPI_PATH = Path(__file__).resolve().parents[3] / "docs" / "api" / "openapi.yaml"


@lru_cache(maxsize=1)
def load_spec() -> dict[str, Any]:
    return cast(dict[str, Any], yaml.safe_load(OPENAPI_PATH.read_text(encoding="utf-8")))


def _resolve(ref: str, spec: dict[str, Any]) -> dict[str, Any]:
    node: Any = spec
    for part in ref.removeprefix("#/").split("/"):
        node = node[part.replace("~1", "/").replace("~0", "~")]
    assert isinstance(node, dict)
    return cast(dict[str, Any], node)


def _type_matches(expected: str, value: object) -> bool:
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "null":
        return value is None
    return True


def validate(instance: object, schema: dict[str, Any], spec: dict[str, Any]) -> list[str]:
    """Return a list of violation messages; empty means conformant."""
    errors: list[str] = []
    if "$ref" in schema:
        return validate(instance, _resolve(str(schema["$ref"]), spec), spec)
    any_of = schema.get("anyOf")
    if any_of is not None:
        branches = cast(list[dict[str, Any]], any_of)
        if not any(not validate(instance, branch, spec) for branch in branches):
            errors.append(f"value matches no anyOf branch: {json.dumps(instance)[:120]}")
        return errors

    expected = schema.get("type")
    if isinstance(expected, str) and not _type_matches(expected, instance):
        return [f"expected type {expected}, got {type(instance).__name__}: {instance!r:.120}"]
    if isinstance(expected, list):
        names = [name for name in cast(list[Any], expected) if isinstance(name, str)]
        if names and not any(_type_matches(name, instance) for name in names):
            return [f"expected type one of {names}, got {type(instance).__name__}"]

    enum = schema.get("enum")
    if isinstance(enum, list):
        enum_values = cast(list[Any], enum)
        if instance not in enum_values:
            errors.append(f"value {instance!r:.80} not in enum {enum_values!r:.120}")

    if isinstance(instance, dict):
        required = schema.get("required")
        if isinstance(required, list):
            for key in cast(list[Any], required):
                if isinstance(key, str) and key not in instance:
                    errors.append(f"missing required property {key!r}")
        properties = schema.get("properties")
        prop_map = cast(dict[str, Any], properties) if isinstance(properties, dict) else {}
        additional = schema.get("additionalProperties", True)
        for key, value in cast(dict[Any, Any], instance).items():
            child = prop_map.get(key)
            if isinstance(child, dict):
                errors.extend(
                    f"{key}: {message}"
                    for message in validate(value, cast(dict[str, Any], child), spec)
                )
            elif additional is False:
                errors.append(f"unexpected property {key!r}")

    if isinstance(instance, list):
        items = schema.get("items")
        if isinstance(items, dict):
            item_schema = cast(dict[str, Any], items)
            for index, item in enumerate(cast(list[Any], instance)):
                errors.extend(
                    f"[{index}]: {message}" for message in validate(item, item_schema, spec)
                )
    return errors


def response_schema(spec: dict[str, Any], path: str, method: str, status: str) -> dict[str, Any]:
    """Extract the JSON response schema for ``path``/``method``/``status``."""
    operation = spec["paths"][path][method.lower()]
    response = operation["responses"][status]
    content = response.get("content", {})
    media = content.get("application/json")
    assert media is not None and isinstance(media.get("schema"), dict), (
        f"no JSON schema for {method.upper()} {path} -> {status}"
    )
    return media["schema"]
