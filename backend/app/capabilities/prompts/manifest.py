"""Prompt manifest types and the ``skill.yaml`` orchestration AST.

Each skill directory separates prompt bodies from declarative configuration:

- ``main.md`` / ``subs/<sub_id>.md`` hold pure prompt template bodies and must
  not contain YAML front-matter.
- ``skill.yaml`` holds the skill identity, UI metadata, params schema and the
  orchestration graph: every prompt node (``main`` plus each ``subs`` entry)
  declares the tool ids it may invoke. The catalog loader validates the AST,
  enforces a strict bijection between ``subs/*.md`` files and ``prompts.subs``
  entries, and derives each manifest's effective per-prompt tool allowlist.

Global rules (``rules/global.md``) still use a small YAML front-matter block,
parsed by :func:`split_front_matter`.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal, cast

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.domains.chat.schemas.message import FormResult

DEFAULT_SKILL_ID = "chat"
CONTEXT7_SKILL_ID = "context7-docs"

FRONT_MATTER_PATTERN = re.compile(r"\A---\n(?P<meta>.*?)\n---\n(?P<body>.*)\Z", re.DOTALL)

TOOL_ID_PATTERN = r"^[a-z0-9][a-z0-9_-]*(\.[a-z0-9][a-z0-9_-]*)+$"
MAIN_PROMPT_KEY = "main"


class PromptFileError(ValueError):
    """Raised when a prompt file or skill spec is malformed."""


class GuideStepSpec(BaseModel):
    """One ordered greeting step shown on the skill entry empty state.

    ``prompt`` is the draft text injected into the composer when the user
    taps the step, so every step must be a valid standalone question seed.
    """

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=40)
    hint: str = Field(default="", max_length=120)
    prompt: str = Field(min_length=1, max_length=200)


class CapabilitySpec(BaseModel):
    """One user-facing capability chip declared for the greeting block."""

    model_config = ConfigDict(extra="forbid")

    label: str = Field(min_length=1, max_length=24)
    description: str = Field(default="", max_length=120)


class TourStepSpec(BaseModel):
    """One step of the first-entry guided tour rendered by the frontend."""

    model_config = ConfigDict(extra="forbid")

    target: str = Field(min_length=1, max_length=120)
    content: str = Field(min_length=1, max_length=200)
    placement: str = Field(default="", max_length=32)


def _empty_guide_steps() -> list["GuideStepSpec"]:
    return []


def _empty_capabilities() -> list["CapabilitySpec"]:
    return []


def _empty_tour_steps() -> list["TourStepSpec"]:
    return []


class GreetingSpec(BaseModel):
    """Skill entry greeting: salutation, SOP-style steps and capability chips.

    Declarative UI copy served through ``GET /skills``; the frontend renders
    it with native components (never markdown) and never persists it as a
    message.
    """

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=60)
    subtitle: str = Field(default="", max_length=120)
    steps: list[GuideStepSpec] = Field(default_factory=_empty_guide_steps, max_length=6)
    capabilities: list[CapabilitySpec] = Field(
        default_factory=_empty_capabilities, max_length=8
    )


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
    follow_up_suggestions: list[str] = Field(default_factory=list, max_length=10)
    greeting: GreetingSpec | None = None
    tour_steps: list[TourStepSpec] = Field(
        default_factory=_empty_tour_steps, max_length=6
    )

    @field_validator("suggestions", "follow_up_suggestions")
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
    prompt_tools: Mapping[str, frozenset[str]]
    prompt_sops: Mapping[str, tuple["SopStep", ...]]
    prompt_body: str = field(repr=False)
    ui: UiFrontMatter = field(default_factory=UiFrontMatter)

    def tools_for_prompt(self, sub_skill_id: str | None) -> frozenset[str]:
        """Effective tool allowlist for a run.

        The rendered prompt is ``main`` plus an optional sub-skill fragment, so
        the allowlist is the union of both prompt nodes' declared tools.
        """
        tools = set(self.prompt_tools.get(MAIN_PROMPT_KEY, frozenset()))
        if sub_skill_id is not None:
            tools.update(self.prompt_tools.get(sub_skill_id, frozenset()))
        return frozenset(tools)

    def sop_for_prompt(self, sub_skill_id: str | None) -> tuple["SopStep", ...]:
        """Effective SOP steps for a run.

        ``prompt_sops`` already has sub-skill composition resolved at load
        time: a sub node's ``sop`` steps are inserted before ``main``'s first
        ``answer`` step, so subs extend the domain-general procedure with
        their own collect steps (参属) instead of repeating or replacing it.
        Unlike tools, SOP steps form a single ordered procedure per node.
        """
        if sub_skill_id is not None:
            steps = self.prompt_sops.get(sub_skill_id)
            if steps is not None:
                return steps
        return self.prompt_sops.get(MAIN_PROMPT_KEY, ())


@dataclass(frozen=True, slots=True)
class PromptCatalogSnapshot:
    global_prompt: str
    skills: Mapping[str, SkillManifest]


# ---------------------------------------------------------------------------
# skill.yaml orchestration AST
# ---------------------------------------------------------------------------


SopStepKind = Literal["collect", "answer"]


class SopStep(BaseModel):
    """One declarative SOP step inside a prompt node's ``sop`` list.

    ``collect`` steps deterministically emit a form envelope when their
    ``when`` condition (same AST operators as ``config/tools/rules.yaml``,
    evaluated against the run's question and merged skill params) matches;
    ``answer`` steps mark the terminal LLM stage and carry no payload.
    """

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9][a-z0-9-]*$")
    kind: SopStepKind
    when: dict[str, object] | None = None
    form: FormResult | None = None

    @model_validator(mode="after")
    def _validate_kind_payload(self) -> "SopStep":
        if self.kind == "collect":
            if self.when is None:
                raise ValueError("collect step requires 'when'")
            if self.form is None:
                raise ValueError("collect step requires 'form'")
        elif self.when is not None or self.form is not None:
            raise ValueError("answer step must not declare 'when' or 'form'")
        return self


class PromptToolsNode(BaseModel):
    """Orchestration node shared by ``main`` and each sub-skill prompt."""

    model_config = ConfigDict(extra="forbid")

    tools: list[str] = Field(default_factory=list)
    # Sub-node steps are composed before ``main``'s first ``answer`` step at
    # load time (参属扩展); ``None``/``[]`` inherit ``main``'s procedure.
    sop: list[SopStep] | None = None

    @field_validator("tools")
    @classmethod
    def _validate_tool_ids(cls, value: list[str]) -> list[str]:
        for tool_id in value:
            if re.fullmatch(TOOL_ID_PATTERN, tool_id) is None:
                raise ValueError(f"invalid tool_id: {tool_id!r}")
        if len(set(value)) != len(value):
            raise ValueError("duplicate tool_id in tools")
        return value

    @field_validator("sop")
    @classmethod
    def _validate_sop_step_ids(
        cls, value: list[SopStep] | None
    ) -> list[SopStep] | None:
        if value is None:
            return value
        ids = [step.id for step in value]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate sop step id")
        return value


class SubSkillNode(PromptToolsNode):
    """AST node for a second-level prompt declared in ``prompts.subs``."""

    name: str = Field(min_length=1, max_length=64)
    description: str = Field(default="", max_length=500)
    params: dict[str, object] = Field(default_factory=dict)
    ui: UiFrontMatter = Field(default_factory=UiFrontMatter)


class SkillPromptsSpec(BaseModel):
    """``prompts:`` section: per-prompt orchestration declarations."""

    model_config = ConfigDict(extra="forbid")

    main: PromptToolsNode = Field(default_factory=PromptToolsNode)
    subs: dict[str, SubSkillNode] = Field(default_factory=dict)

    @field_validator("subs")
    @classmethod
    def _validate_sub_skill_keys(cls, value: dict[str, SubSkillNode]) -> dict[str, SubSkillNode]:
        for key in value:
            if re.fullmatch(r"^[a-z0-9][a-z0-9-]{0,63}$", key) is None:
                raise ValueError(f"invalid sub_skill_id key: {key!r}")
        return value


class SkillSpec(BaseModel):
    """Top-level ``skill.yaml`` document: attributes plus orchestration graph."""

    model_config = ConfigDict(extra="forbid")

    skill_id: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9][a-z0-9-]*$")
    version: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=64)
    description: str = Field(default="", max_length=500)
    permissions: list[str] = Field(default_factory=list)
    output_types: list[str] = Field(default_factory=list)
    params_schema: dict[str, object] = Field(default_factory=dict)
    ui: UiFrontMatter = Field(default_factory=UiFrontMatter)
    prompts: SkillPromptsSpec = Field(default_factory=SkillPromptsSpec)


def split_front_matter(text: str, *, source: str) -> tuple[dict[str, object], str]:
    match = FRONT_MATTER_PATTERN.match(text)
    if match is None:
        raise PromptFileError(f"{source}: missing YAML front-matter block")
    raw_meta = cast("object", yaml.safe_load(match.group("meta")) or {})
    if not isinstance(raw_meta, dict):
        raise PromptFileError(f"{source}: front-matter must be a mapping")
    return cast("dict[str, object]", raw_meta), match.group("body").strip()
