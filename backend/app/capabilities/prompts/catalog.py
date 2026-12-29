"""File-backed prompt catalog: loading, digesting and hot-reload caching.

Fixed pre-LLM rules live in ``backend/config/rules/global.md``; per-skill
configuration lives in ``backend/config/prompts/skills/<skill_id>/skill.yaml``
(the orchestration AST: identity, UI metadata, params schema and per-prompt
tool bindings) while prompt bodies stay in ``main.md`` and
``subs/<sub_skill_id>.md`` as pure markdown without front-matter.
"""

import hashlib
import logging
import threading
from pathlib import Path
from typing import cast

import yaml
from pydantic import ValidationError

from app.capabilities.prompts.manifest import (
    DEFAULT_SKILL_ID,
    MAIN_PROMPT_KEY,
    PromptCatalogSnapshot,
    PromptFileError,
    SkillManifest,
    SkillSpec,
    SkillSubSkill,
    SopStep,
    SubSkillNode,
    split_front_matter,
)
from app.domains.chat.schemas.message import OUTPUT_TYPES

logger = logging.getLogger(__name__)

PROMPTS_DIR = Path(__file__).resolve().parents[3] / "config" / "prompts"
RULES_DIR = PROMPTS_DIR / "rules"
GLOBAL_RULES_FILE = "global.md"
SKILLS_DIR_NAME = "skills"
SKILL_SPEC_FILE = "skill.yaml"

SUB_SKILLS_DIR_NAME = "subs"
MAIN_PROMPT_FILE = "main.md"

MAX_SUB_SKILLS = 50


def _read_prompt_body(path: Path) -> tuple[str, str]:
    """Return ``(raw_text, body)`` for a pure prompt file.

    Prompt bodies must not carry YAML front-matter; all attributes live in
    ``skill.yaml`` so the two concerns stay in separate files.
    """
    text = path.read_text(encoding="utf-8")
    if text.startswith("---"):
        raise PromptFileError(
            f"{path}: prompt files must not contain YAML front-matter; "
            f"move attributes into {SKILL_SPEC_FILE}"
        )
    body = text.strip()
    if not body:
        raise PromptFileError(f"{path}: empty prompt body")
    return text, body


def _load_skill_spec(skill_dir: Path) -> tuple[SkillSpec, str]:
    spec_path = skill_dir / SKILL_SPEC_FILE
    if not spec_path.is_file():
        raise PromptFileError(f"{skill_dir}: missing {SKILL_SPEC_FILE}")
    raw = spec_path.read_text(encoding="utf-8")
    try:
        data = yaml.safe_load(raw)
    except yaml.YAMLError as error:
        raise PromptFileError(f"{spec_path}: invalid YAML: {error}") from error
    if not isinstance(data, dict):
        raise PromptFileError(f"{spec_path}: spec must be a mapping")
    try:
        return SkillSpec.model_validate(data), raw
    except ValidationError as error:
        raise PromptFileError(f"{spec_path}: invalid skill spec: {error}") from error


def _build_sub_skill(
    sub_id: str,
    node: SubSkillNode,
    body: str,
) -> SkillSubSkill:
    return SkillSubSkill(
        sub_skill_id=sub_id,
        name=node.name,
        description=node.description,
        params=node.params,
        prompt_body=body,
        ui=node.ui,
    )


def _params_schema_keys(params_schema: dict[str, object]) -> set[str]:
    properties = params_schema.get("properties")
    if not isinstance(properties, dict):
        return set()
    return {str(key) for key in cast("dict[str, object]", properties)}


def _merge_sop_steps(
    main_steps: list[SopStep],
    extra_steps: list[SopStep],
) -> tuple[SopStep, ...]:
    """Insert sub-node steps before ``main``'s first ``answer`` step.

    Sub nodes extend the domain-general procedure with their own collect
    steps (参属: they never repeat main's steps); an omitted or empty ``sop``
    inherits ``main`` unchanged. ``answer`` stays terminal.
    """
    insert_at = next(
        (index for index, step in enumerate(main_steps) if step.kind == "answer"),
        len(main_steps),
    )
    merged = [*main_steps[:insert_at], *extra_steps, *main_steps[insert_at:]]
    ids = [step.id for step in merged]
    if len(set(ids)) != len(ids):
        raise PromptFileError("duplicate sop step id across merged main/sub steps")
    return tuple(merged)


def _resolve_prompt_sops(
    spec: SkillSpec,
    skill_dir: Path,
) -> dict[str, tuple[SopStep, ...]]:
    """Resolve effective SOP steps per prompt node.

    Every ``collect`` form field key must be declared in
    ``params_schema.properties`` so submitted values always pass
    ``validate_skill_params``.
    """
    main_steps = list(spec.prompts.main.sop or [])
    resolved: dict[str, tuple[SopStep, ...]] = {
        MAIN_PROMPT_KEY: tuple(main_steps)
    }
    for sub_id in sorted(spec.prompts.subs):
        node = spec.prompts.subs[sub_id]
        resolved[sub_id] = _merge_sop_steps(main_steps, list(node.sop or []))
    param_keys = _params_schema_keys(spec.params_schema)
    for node_key, steps in resolved.items():
        for step in steps:
            if step.form is None:
                continue
            for form_field in step.form.fields:
                if form_field.type == "cascade":
                    # Cascade level keys are the params the picked path
                    # expands into; the field key itself is UI-only.
                    for level in form_field.levels or []:
                        if level.key not in param_keys:
                            raise PromptFileError(
                                f"{skill_dir / SKILL_SPEC_FILE}: prompts.{node_key}.sop."
                                f"{step.id} cascade level key {level.key!r} is not "
                                f"declared in params_schema.properties"
                            )
                    continue
                if form_field.key not in param_keys:
                    raise PromptFileError(
                        f"{skill_dir / SKILL_SPEC_FILE}: prompts.{node_key}.sop."
                        f"{step.id} form field key {form_field.key!r} is not "
                        f"declared in params_schema.properties"
                    )
    return resolved


def _resolve_prompt_entry_steps(
    spec: SkillSpec,
    prompt_sops: dict[str, tuple[SopStep, ...]],
    skill_dir: Path,
) -> dict[str, str]:
    """Resolve declared ``entry_step`` ids against each node's effective SOP.

    An entry step must reference a ``collect`` step carrying a ``form`` inside
    the node's resolved step list (sub nodes see ``main``'s steps merged in),
    so the entry surface can never point at a step that cannot emit a form.
    """
    declarations: dict[str, str | None] = {
        MAIN_PROMPT_KEY: spec.prompts.main.entry_step,
        **{sub_id: node.entry_step for sub_id, node in spec.prompts.subs.items()},
    }
    resolved: dict[str, str] = {}
    for node_key, step_id in declarations.items():
        if step_id is None:
            continue
        step = next(
            (item for item in prompt_sops.get(node_key, ()) if item.id == step_id),
            None,
        )
        if step is None or step.kind != "collect" or step.form is None:
            raise PromptFileError(
                f"{skill_dir / SKILL_SPEC_FILE}: prompts.{node_key}.entry_step "
                f"{step_id!r} must reference a collect sop step with a form"
            )
        resolved[node_key] = step_id
    return resolved


def _load_skill_dir(skill_dir: Path, global_raw: str) -> SkillManifest:
    spec, spec_raw = _load_skill_spec(skill_dir)
    if spec.skill_id != skill_dir.name:
        raise PromptFileError(
            f"{skill_dir / SKILL_SPEC_FILE}: skill_id {spec.skill_id!r} "
            f"does not match directory {skill_dir.name!r}"
        )

    main_path = skill_dir / MAIN_PROMPT_FILE
    if not main_path.is_file():
        raise PromptFileError(f"{skill_dir}: missing {MAIN_PROMPT_FILE}")
    main_text, main_body = _read_prompt_body(main_path)

    sub_skills: dict[str, SkillSubSkill] = {}
    prompt_tools: dict[str, frozenset[str]] = {
        MAIN_PROMPT_KEY: frozenset(spec.prompts.main.tools)
    }
    digest_parts = [global_raw, spec_raw, main_text]

    subs_dir = skill_dir / SUB_SKILLS_DIR_NAME
    sub_files: dict[str, Path] = {}
    if subs_dir.is_dir():
        for sub_path in sorted(subs_dir.glob("*.md")):
            sub_files[sub_path.stem] = sub_path

    declared_subs = spec.prompts.subs
    for sub_id in sorted(set(sub_files) | set(declared_subs)):
        if sub_id not in sub_files:
            raise PromptFileError(
                f"{skill_dir / SKILL_SPEC_FILE}: prompts.subs.{sub_id} "
                f"has no matching {SUB_SKILLS_DIR_NAME}/{sub_id}.md"
            )
        if sub_id not in declared_subs:
            raise PromptFileError(
                f"{subs_dir / (sub_id + '.md')}: missing prompts.subs.{sub_id} "
                f"entry in {SKILL_SPEC_FILE}"
            )
    if len(sub_files) > MAX_SUB_SKILLS:
        raise PromptFileError(f"{skill_dir}: too many sub_skills")

    for sub_id in sorted(sub_files):
        node = declared_subs[sub_id]
        sub_text, sub_body = _read_prompt_body(sub_files[sub_id])
        sub_skills[sub_id] = _build_sub_skill(sub_id, node, sub_body)
        prompt_tools[sub_id] = frozenset(node.tools)
        digest_parts.append(sub_text)

    allowed_output_types = set(OUTPUT_TYPES)
    unknown_types = [name for name in spec.output_types if name not in allowed_output_types]
    if unknown_types:
        raise PromptFileError(
            f"{skill_dir / SKILL_SPEC_FILE}: unknown output_types {unknown_types}; "
            f"allowed: {sorted(allowed_output_types)}"
        )

    all_tools = sorted(
        {tool_id for tools in prompt_tools.values() for tool_id in tools}
    )
    prompt_sops = _resolve_prompt_sops(spec, skill_dir)
    prompt_entry_steps = _resolve_prompt_entry_steps(spec, prompt_sops, skill_dir)
    digest = hashlib.sha256("\n\x00\n".join(digest_parts).encode()).hexdigest()
    return SkillManifest(
        skill_id=spec.skill_id,
        version=spec.version,
        name=spec.name,
        description=spec.description,
        manifest_digest=digest,
        allowed_tools=tuple(all_tools),
        permissions=tuple(spec.permissions),
        output_types=tuple(spec.output_types),
        params_schema=spec.params_schema,
        sub_skills=sub_skills,
        ui=spec.ui,
        prompt_body=main_body,
        prompt_tools=prompt_tools,
        prompt_sops=prompt_sops,
        prompt_entry_steps=prompt_entry_steps,
    )


def load_prompt_catalog(
    root: Path,
    rules_root: Path | None = None,
) -> PromptCatalogSnapshot:
    resolved_rules_root = rules_root if rules_root is not None else root.parent / "rules"
    global_path = resolved_rules_root / GLOBAL_RULES_FILE
    skills_dir = root / SKILLS_DIR_NAME
    global_raw = global_path.read_text(encoding="utf-8")
    _, global_body = split_front_matter(global_raw, source=str(global_path))

    skills: dict[str, SkillManifest] = {}
    for entry in sorted(skills_dir.iterdir()):
        if entry.is_file():
            raise PromptFileError(
                f"{entry}: skills must be organized as <skill_id>/{MAIN_PROMPT_FILE}"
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
        paths.extend(sorted(skills_dir.rglob("*.yaml")))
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
