"""File-backed skill prompt registry.

Fixed pre-LLM rules live in ``backend/config/rules/global.md``; per-skill
prompts live in ``backend/config/prompts/skills/<skill_id>/main.md`` with
optional second-level presets in ``subs/<sub_skill_id>.md``. Markdown files
carry a YAML front-matter block::

    ---
    skill_id: wear
    version: 1.0.0
    name: 穿搭
    description: ...
    allowed_tools: []
    permissions: []
    params_schema: {type: object, additionalProperties: false, properties: {...}}
    ---
    <prompt template body, may use {{param}} placeholders>

Sub-skill files (``subs/<sub_id>.md``) declare ``sub_skill_id``/``name``/
``description``/``params`` presets and an optional prompt fragment appended
when that sub-skill is active.

The catalog hot-reloads on file mtime changes and keeps the last good
snapshot when a reload fails, mirroring ``services/llm/providers.py``.
"""

import hashlib
import json
import logging
import re
import threading
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from app.schemas.message import OUTPUT_TYPES

logger = logging.getLogger(__name__)

PROMPTS_DIR = Path(__file__).resolve().parents[2] / "config" / "prompts"
RULES_DIR = PROMPTS_DIR / "rules"
GLOBAL_RULES_FILE = "global.md"
SKILLS_DIR_NAME = "skills"

DEFAULT_SKILL_ID = "chat"
CONTEXT7_SKILL_ID = "context7-docs"

FRONT_MATTER_PATTERN = re.compile(r"\A---\n(?P<meta>.*?)\n---\n(?P<body>.*)\Z", re.DOTALL)
PLACEHOLDER_PATTERN = re.compile(r"\{\{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\}\}")

MAX_PARAM_STRING_LENGTH = 500
MAX_PARAMS_COUNT = 20
MAX_SUB_SKILLS = 50


class SkillParamsError(ValueError):
    """Raised when request params violate a skill's declared params_schema."""


class PromptFileError(ValueError):
    """Raised when a prompt file is malformed."""


class UiFrontMatter(BaseModel):
    """UI-facing presentation metadata declared under the ``ui:`` key.

    Only skills with ``visible: true`` are exposed through ``GET /skills``;
    internal skills (default chat, tool-bound skills) simply omit the block.
    """

    model_config = ConfigDict(extra="forbid")

    visible: bool = False
    order: int = Field(default=0, ge=0, le=1000)
    short_label: str = Field(default="", max_length=8)
    placeholder: str = Field(default="", max_length=200)
    description: str = Field(default="", max_length=500)
    suggestions: list[str] = Field(default_factory=list, max_length=10)

    @field_validator("suggestions")
    @classmethod
    def _limit_suggestion_length(cls, value: list[str]) -> list[str]:
        for item in value:
            if len(item) > 100:
                raise ValueError("suggestion exceeds 100 chars")
        return value


class SkillSubSkill:
    __slots__ = (
        "description",
        "name",
        "params",
        "prompt_body",
        "sub_skill_id",
        "ui",
    )

    def __init__(
        self,
        *,
        sub_skill_id: str,
        name: str,
        description: str,
        params: dict[str, object],
        prompt_body: str = "",
        ui: UiFrontMatter | None = None,
    ) -> None:
        self.sub_skill_id = sub_skill_id
        self.name = name
        self.description = description
        self.params = params
        self.prompt_body = prompt_body
        self.ui = ui


@dataclass(frozen=True, slots=True)
class SkillManifest:
    skill_id: str
    version: str
    name: str
    description: str
    manifest_digest: str
    allowed_tools: tuple[str, ...]
    permissions: tuple[str, ...]
    output_types: tuple[str, ...]
    params_schema: Mapping[str, object]
    sub_skills: Mapping[str, SkillSubSkill]
    prompt_body: str = field(repr=False)
    ui: UiFrontMatter = field(default_factory=UiFrontMatter)


@dataclass(frozen=True, slots=True)
class PromptCatalogSnapshot:
    global_prompt: str
    skills: Mapping[str, SkillManifest]


class SkillFrontMatter(BaseModel):
    model_config = ConfigDict(extra="forbid")

    skill_id: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9][a-z0-9-]*$")
    version: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=64)
    description: str = Field(default="", max_length=500)
    allowed_tools: list[str] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)
    output_types: list[str] = Field(default_factory=list)
    params_schema: dict[str, object] = Field(default_factory=dict)
    ui: UiFrontMatter = Field(default_factory=UiFrontMatter)


class SubSkillFrontMatter(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sub_skill_id: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9][a-z0-9-]*$")
    name: str = Field(min_length=1, max_length=64)
    description: str = Field(default="", max_length=500)
    params: dict[str, object] = Field(default_factory=dict)
    ui: UiFrontMatter = Field(default_factory=UiFrontMatter)


def _split_front_matter(text: str, *, source: str) -> tuple[dict[str, object], str]:
    match = FRONT_MATTER_PATTERN.match(text)
    if match is None:
        raise PromptFileError(f"{source}: missing YAML front-matter block")
    raw_meta = cast("object", yaml.safe_load(match.group("meta")) or {})
    if not isinstance(raw_meta, dict):
        raise PromptFileError(f"{source}: front-matter must be a mapping")
    return cast("dict[str, object]", raw_meta), match.group("body").strip()


SUB_SKILLS_DIR_NAME = "subs"
MAIN_PROMPT_FILE = "main.md"


def _load_sub_skill_file(path: Path) -> tuple[str, SkillSubSkill, str]:
    text = path.read_text(encoding="utf-8")
    raw_meta, body = _split_front_matter(text, source=str(path))
    try:
        meta = SubSkillFrontMatter.model_validate(raw_meta)
    except ValidationError as error:
        raise PromptFileError(f"{path}: invalid front-matter: {error}") from error
    if meta.sub_skill_id != path.stem:
        raise PromptFileError(
            f"{path}: sub_skill_id {meta.sub_skill_id!r} does not match file name {path.stem!r}"
        )
    return (
        meta.sub_skill_id,
        SkillSubSkill(
            sub_skill_id=meta.sub_skill_id,
            name=meta.name,
            description=meta.description,
            params=meta.params,
            prompt_body=body,
            ui=meta.ui,
        ),
        text,
    )


def _load_skill_dir(skill_dir: Path, global_raw: str) -> SkillManifest:
    main_path = skill_dir / MAIN_PROMPT_FILE
    if not main_path.is_file():
        raise PromptFileError(f"{skill_dir}: missing {MAIN_PROMPT_FILE}")
    main_text = main_path.read_text(encoding="utf-8")
    raw_meta, body = _split_front_matter(main_text, source=str(main_path))
    try:
        meta = SkillFrontMatter.model_validate(raw_meta)
    except ValidationError as error:
        raise PromptFileError(f"{main_path}: invalid front-matter: {error}") from error
    if meta.skill_id != skill_dir.name:
        raise PromptFileError(
            f"{main_path}: skill_id {meta.skill_id!r} does not match directory {skill_dir.name!r}"
        )

    sub_skills: dict[str, SkillSubSkill] = {}
    digest_parts = [global_raw, main_text]
    subs_dir = skill_dir / SUB_SKILLS_DIR_NAME
    if subs_dir.is_dir():
        for sub_path in sorted(subs_dir.glob("*.md")):
            sub_id, sub_skill, sub_text = _load_sub_skill_file(sub_path)
            if sub_id in sub_skills:
                raise PromptFileError(f"duplicate sub_skill_id: {sub_id}")
            sub_skills[sub_id] = sub_skill
            digest_parts.append(sub_text)
    if len(sub_skills) > MAX_SUB_SKILLS:
        raise PromptFileError(f"{skill_dir}: too many sub_skills")

    allowed_output_types = set(OUTPUT_TYPES)
    unknown_types = [name for name in meta.output_types if name not in allowed_output_types]
    if unknown_types:
        raise PromptFileError(
            f"{main_path}: unknown output_types {unknown_types}; "
            f"allowed: {sorted(allowed_output_types)}"
        )

    digest = hashlib.sha256("\n\x00\n".join(digest_parts).encode()).hexdigest()
    return SkillManifest(
        skill_id=meta.skill_id,
        version=meta.version,
        name=meta.name,
        description=meta.description,
        manifest_digest=digest,
        allowed_tools=tuple(meta.allowed_tools),
        permissions=tuple(meta.permissions),
        output_types=tuple(meta.output_types),
        params_schema=meta.params_schema,
        sub_skills=sub_skills,
        ui=meta.ui,
        prompt_body=body,
    )


def load_prompt_catalog(
    root: Path,
    rules_root: Path | None = None,
) -> PromptCatalogSnapshot:
    resolved_rules_root = rules_root if rules_root is not None else root.parent / "rules"
    global_path = resolved_rules_root / GLOBAL_RULES_FILE
    skills_dir = root / SKILLS_DIR_NAME
    global_raw = global_path.read_text(encoding="utf-8")
    _, global_body = _split_front_matter(global_raw, source=str(global_path))

    skills: dict[str, SkillManifest] = {}
    for entry in sorted(skills_dir.iterdir()):
        if entry.is_file():
            raise PromptFileError(
                f"{entry}: prompts must be organized as <skill_id>/{MAIN_PROMPT_FILE}"
            )
        if not entry.is_dir():
            continue
        manifest = _load_skill_dir(entry, global_raw)
        if manifest.skill_id in skills:
            raise PromptFileError(f"duplicate skill_id: {manifest.skill_id}")
        skills[manifest.skill_id] = manifest
    if DEFAULT_SKILL_ID not in skills:
        raise PromptFileError(f"missing default skill file: {DEFAULT_SKILL_ID}")
    return PromptCatalogSnapshot(global_prompt=global_body, skills=skills)


def _catalog_stamp(
    root: Path,
    rules_root: Path | None = None,
) -> tuple[tuple[str, int, int], ...]:
    resolved_rules_root = rules_root if rules_root is not None else root.parent / "rules"
    paths = [resolved_rules_root / GLOBAL_RULES_FILE]
    skills_dir = root / SKILLS_DIR_NAME
    if skills_dir.is_dir():
        paths.extend(sorted(skills_dir.rglob("*.md")))
    stamp: list[tuple[str, int, int]] = []
    for path in paths:
        stat = path.stat()
        stamp.append((str(path), stat.st_mtime_ns, stat.st_size))
    return tuple(stamp)


class PromptCatalogCache:
    """Catalog cache with mtime hot reload; keeps the last good catalog."""

    def __init__(self, root: Path, rules_root: Path | None = None) -> None:
        self._root = root
        self._rules_root = rules_root
        self._lock = threading.Lock()
        self._stamp: tuple[tuple[str, int, int], ...] | None = None
        self._snapshot: PromptCatalogSnapshot | None = None

    def snapshot(self) -> PromptCatalogSnapshot:
        with self._lock:
            try:
                stamp = _catalog_stamp(self._root, self._rules_root)
            except OSError:
                if self._snapshot is None:
                    raise
                logger.exception("prompt catalog unreadable, keeping previous: %s", self._root)
                return self._snapshot
            if self._snapshot is not None and self._stamp == stamp:
                return self._snapshot
            try:
                snapshot = load_prompt_catalog(self._root, self._rules_root)
            except Exception:
                if self._snapshot is None:
                    raise
                logger.exception(
                    "prompt catalog reload failed, keeping previous catalog: %s",
                    self._root,
                )
                return self._snapshot
            self._snapshot = snapshot
            self._stamp = stamp
            logger.info("prompt catalog loaded: %d skills", len(snapshot.skills))
            return snapshot


_catalog = PromptCatalogCache(PROMPTS_DIR, RULES_DIR)


def get_prompt_snapshot() -> PromptCatalogSnapshot:
    return _catalog.snapshot()


def get_global_prompt() -> str:
    return get_prompt_snapshot().global_prompt


def get_skill_manifest(skill_id: str | None) -> SkillManifest | None:
    if skill_id is None:
        skill_id = DEFAULT_SKILL_ID
    return get_prompt_snapshot().skills.get(skill_id)


def list_skill_manifests() -> tuple[SkillManifest, ...]:
    skills = get_prompt_snapshot().skills
    return tuple(skills[key] for key in sorted(skills))


def find_sub_skill(
    manifest: SkillManifest,
    sub_skill_id: str | None,
) -> SkillSubSkill | None:
    if sub_skill_id is None:
        return None
    return manifest.sub_skills.get(sub_skill_id)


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
