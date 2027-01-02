"""Skill param merge, JSON-Schema validation and ``{{param}}`` rendering."""

import json
import re
from collections.abc import Mapping
from typing import Any, cast

from jsonschema import FormatChecker, SchemaError, ValidationError
from jsonschema import validate as validate_json_schema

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


def _enforce_string_length_guard(value: object) -> None:
    """Global safety cap on any string inside submitted skill params."""
    if isinstance(value, str):
        if len(value) > MAX_PARAM_STRING_LENGTH:
            raise SkillParamsError("string too long")
        return
    if isinstance(value, dict):
        for item in cast("dict[Any, Any]", value).values():
            _enforce_string_length_guard(item)
    elif isinstance(value, list):
        for item in cast("list[Any]", value):
            _enforce_string_length_guard(item)


def validate_skill_params(
    manifest: SkillManifest,
    params: Mapping[str, object],
) -> None:
    if len(params) > MAX_PARAMS_COUNT:
        raise SkillParamsError("too many params")
    _enforce_string_length_guard(params)
    schema = manifest.params_schema
    if not schema:
        if params:
            raise SkillParamsError("skill accepts no params")
        return
    try:
        validate_json_schema(
            instance=dict(params),
            schema=schema,
            format_checker=FormatChecker(),
        )
    except ValidationError as error:
        path = error.json_path or "$"
        raise SkillParamsError(f"{path}: {error.message}") from error
    except SchemaError as error:
        raise SkillParamsError(f"invalid params_schema: {error.message}") from error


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
