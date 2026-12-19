"""File-backed skill prompt registry.

Fixed pre-LLM rules live in ``backend/config/rules/global.md``. Each skill is a
directory ``backend/config/prompts/skills/<skill_id>/`` that separates prompt
bodies from declarative configuration:

- ``skill.yaml`` — the orchestration AST: skill identity, UI metadata,
  ``params_schema`` and a ``prompts:`` section mapping every prompt node
  (``main`` plus each ``subs`` entry) to the tool ids it may invoke.
- ``main.md`` / ``subs/<sub_id>.md`` — pure prompt template bodies (may use
  ``{{param}}`` placeholders) with no front-matter.

The catalog validates the AST, enforces a strict bijection between
``subs/*.md`` files and ``prompts.subs`` entries, hot-reloads on file mtime
changes and keeps the last good snapshot when a reload fails.

Package layout: ``manifest.py`` holds manifest types and the AST models,
``catalog.py`` the file loading/cache, ``params.py`` param
merge/validation/rendering. This module re-exports the full public surface.
"""

from app.capabilities.prompts.catalog import (
    GLOBAL_RULES_FILE,
    MAIN_PROMPT_FILE,
    PROMPTS_DIR,
    RULES_DIR,
    SKILL_SPEC_FILE,
    SKILLS_DIR_NAME,
    SUB_SKILLS_DIR_NAME,
    PromptCatalogCache,
    find_sub_skill,
    get_global_prompt,
    get_prompt_snapshot,
    get_skill_manifest,
    list_skill_manifests,
    load_prompt_catalog,
)
from app.capabilities.prompts.manifest import (
    CONTEXT7_SKILL_ID,
    DEFAULT_SKILL_ID,
    FRONT_MATTER_PATTERN,
    MAIN_PROMPT_KEY,
    TOOL_ID_PATTERN,
    PromptCatalogSnapshot,
    PromptFileError,
    PromptToolsNode,
    SkillManifest,
    SkillPromptsSpec,
    SkillSpec,
    SkillSubSkill,
    SopStep,
    SubSkillNode,
    UiFrontMatter,
    split_front_matter,
)
from app.capabilities.prompts.params import (
    MAX_PARAM_STRING_LENGTH,
    MAX_PARAMS_COUNT,
    PLACEHOLDER_PATTERN,
    SkillParamsError,
    merge_skill_params,
    render_skill_prompt,
    validate_skill_params,
)

__all__ = [
    "CONTEXT7_SKILL_ID",
    "DEFAULT_SKILL_ID",
    "FRONT_MATTER_PATTERN",
    "GLOBAL_RULES_FILE",
    "MAIN_PROMPT_FILE",
    "MAIN_PROMPT_KEY",
    "MAX_PARAMS_COUNT",
    "MAX_PARAM_STRING_LENGTH",
    "PLACEHOLDER_PATTERN",
    "PROMPTS_DIR",
    "RULES_DIR",
    "SKILLS_DIR_NAME",
    "SKILL_SPEC_FILE",
    "SUB_SKILLS_DIR_NAME",
    "TOOL_ID_PATTERN",
    "PromptCatalogCache",
    "PromptCatalogSnapshot",
    "PromptFileError",
    "PromptToolsNode",
    "SkillManifest",
    "SkillParamsError",
    "SkillPromptsSpec",
    "SkillSpec",
    "SkillSubSkill",
    "SopStep",
    "SubSkillNode",
    "UiFrontMatter",
    "find_sub_skill",
    "get_global_prompt",
    "get_prompt_snapshot",
    "get_skill_manifest",
    "list_skill_manifests",
    "load_prompt_catalog",
    "merge_skill_params",
    "render_skill_prompt",
    "split_front_matter",
    "validate_skill_params",
]
