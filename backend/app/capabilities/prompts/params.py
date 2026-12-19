"""Skill param merge, JSON-Schema validation and ``{{param}}`` rendering."""

import json
import re
from collections.abc import Mapping
from typing import cast

from app.capabilities.prompts.manifest import SkillManifest, SkillSubSkill

PLACEHOLDER_PATTERN = re.compile(r"\{\{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\}\}")

MAX_PARAM_STRING_LENGTH = 500
MAX_PARAMS_COUNT = 20


class SkillParamsError(ValueError):
    """Raised when request params violate a skill's declared params_schema."""


def merge_skill_params(
    manifest: SkillManifest,
    *,
    sub_skill: SkillSubSkill | None,
    params: Mapping[str, object] | None,
) -> dict[str, object]:
    """Merge preset params with request params; request values win."""
    effective: dict[str, object] = {}
    if sub_skill is not None:
        effective["sub_skill"] = sub_skill.name
        effective.update(sub_skill.params)
    if params:
        effective.update(params)
    return effective


def _validate_value(
    schema: Mapping[str, object],
    value: object,
    *,
    path: str,
) -> None:
    expected = schema.get("type")
    type_names: set[str] = set()
    if isinstance(expected, str):
        type_names.add(expected)
    elif isinstance(expected, list):
        type_names = {item for item in cast("list[object]", expected) if isinstance(item, str)}
    if type_names:
        matched = False
        for type_name in type_names:
            if _matches_json_type(type_name, value):
                matched = True
                break
        if not matched:
            raise SkillParamsError(f"{path}: expected type {sorted(type_names)}")

    enum = schema.get("enum")
    if isinstance(enum, list) and value not in cast("list[object]", enum):
        raise SkillParamsError(f"{path}: value not in allowed enum")

    if isinstance(value, str):
        min_length = schema.get("minLength")
        max_length = schema.get("maxLength")
        if isinstance(min_length, int) and len(value) < min_length:
            raise SkillParamsError(f"{path}: shorter than {min_length}")
        if isinstance(max_length, int) and len(value) > max_length:
            raise SkillParamsError(f"{path}: longer than {max_length}")
        if len(value) > MAX_PARAM_STRING_LENGTH:
            raise SkillParamsError(f"{path}: string too long")

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        minimum = schema.get("minimum")
        maximum = schema.get("maximum")
        if isinstance(minimum, (int, float)) and value < minimum:
            raise SkillParamsError(f"{path}: below minimum {minimum}")
        if isinstance(maximum, (int, float)) and value > maximum:
            raise SkillParamsError(f"{path}: above maximum {maximum}")

    if isinstance(value, dict):
        value_map = cast("dict[str, object]", value)
        properties = schema.get("properties")
        prop_map = cast("dict[str, object]", properties) if isinstance(properties, dict) else {}
        required = schema.get("required")
        required_keys = (
            [item for item in cast("list[object]", required) if isinstance(item, str)]
            if isinstance(required, list)
            else []
        )
        additional = schema.get("additionalProperties", True)
        for key in required_keys:
            if key not in value_map:
                raise SkillParamsError(f"{path}: missing required '{key}'")
        for key, item in value_map.items():
            child_schema = prop_map.get(key)
            if isinstance(child_schema, dict):
                _validate_value(cast("dict[str, object]", child_schema), item, path=f"{path}.{key}")
            elif additional is False:
                raise SkillParamsError(f"{path}: unexpected param '{key}'")
            elif isinstance(additional, dict):
                _validate_value(cast("dict[str, object]", additional), item, path=f"{path}.{key}")

    if isinstance(value, list):
        value_list = cast("list[object]", value)
        min_items = schema.get("minItems")
        max_items = schema.get("maxItems")
        if isinstance(min_items, int) and len(value_list) < min_items:
            raise SkillParamsError(f"{path}: fewer than {min_items} items")
        if isinstance(max_items, int) and len(value_list) > max_items:
            raise SkillParamsError(f"{path}: more than {max_items} items")
        items_schema = schema.get("items")
        if isinstance(items_schema, dict):
            item_schema = cast("dict[str, object]", items_schema)
            for index, item in enumerate(value_list):
                _validate_value(item_schema, item, path=f"{path}[{index}]")


def _matches_json_type(type_name: str, value: object) -> bool:
    if type_name == "string":
        return isinstance(value, str)
    if type_name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if type_name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if type_name == "boolean":
        return isinstance(value, bool)
    if type_name == "object":
        return isinstance(value, dict)
    if type_name == "array":
        return isinstance(value, list)
    if type_name == "null":
        return value is None
    return False


def validate_skill_params(
    manifest: SkillManifest,
    params: Mapping[str, object],
) -> None:
    if len(params) > MAX_PARAMS_COUNT:
        raise SkillParamsError("too many params")
    schema = manifest.params_schema
    if not schema:
        if params:
            raise SkillParamsError("skill accepts no params")
        return
    _validate_value(schema, dict(params), path="params")


def _format_param_value(value: object) -> str:
    if value is None:
        return "无"
    if isinstance(value, bool):
        return "是" if value else "否"
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)):
        return str(value)
    return json.dumps(value, ensure_ascii=False)


def _render_body(body: str, params: Mapping[str, object]) -> str:
    def _replace(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in params:
            return match.group(0)
        return _format_param_value(params[key])

    return PLACEHOLDER_PATTERN.sub(_replace, body)


def render_skill_prompt(
    manifest: SkillManifest,
    params: Mapping[str, object],
    *,
    sub_skill: SkillSubSkill | None = None,
) -> str:
    """Render the skill prompt body with ``{{param}}`` substitution.

    Unknown placeholders are left intact; scalar params are also appended as a
    readable 【技能参数】 section so the model sees them even without markers.
    When ``sub_skill`` is given, its optional prompt fragment is appended after
    the main skill body.
    """
    body = _render_body(manifest.prompt_body, params)
    if sub_skill is not None and sub_skill.prompt_body:
        body = f"{body}\n\n{_render_body(sub_skill.prompt_body, params)}"

    if params:
        lines = ["【技能参数】"]
        for key in sorted(params):
            lines.append(f"- {key}：{_format_param_value(params[key])}")
        body = f"{body}\n\n" + "\n".join(lines)
    return body
