from typing import Any

from pydantic import Field

from app.capabilities.prompts.manifest import GreetingSpec, TourStepSpec
from app.schemas.common import CamelModel


class SkillGuideStepOut(CamelModel):
    title: str
    hint: str = ""
    prompt: str


class SkillCapabilityOut(CamelModel):
    label: str
    description: str = ""


def _empty_guide_steps() -> list[SkillGuideStepOut]:
    return []


class SkillTourStepOut(CamelModel):
    target: str
    content: str
    placement: str = ""


def _empty_tour_steps() -> list[SkillTourStepOut]:
    return []


def _empty_capabilities() -> list[SkillCapabilityOut]:
    return []


class SkillGreetingOut(CamelModel):
    title: str
    subtitle: str = ""
    steps: list[SkillGuideStepOut] = Field(default_factory=_empty_guide_steps)
    capabilities: list[SkillCapabilityOut] = Field(default_factory=_empty_capabilities)


def greeting_to_out(spec: GreetingSpec | None) -> SkillGreetingOut | None:
    if spec is None:
        return None
    return SkillGreetingOut(
        title=spec.title,
        subtitle=spec.subtitle,
        steps=[
            SkillGuideStepOut(title=step.title, hint=step.hint, prompt=step.prompt)
            for step in spec.steps
        ],
        capabilities=[
            SkillCapabilityOut(label=item.label, description=item.description)
            for item in spec.capabilities
        ],
    )


def tour_steps_to_out(steps: list[TourStepSpec]) -> list[SkillTourStepOut]:
    return [
        SkillTourStepOut(target=step.target, content=step.content, placement=step.placement)
        for step in steps
    ]


class SkillSubSkillOut(CamelModel):
    id: str
    name: str
    description: str
    placeholder: str = ""
    suggestions: list[str] = Field(default_factory=list)
    follow_up_suggestions: list[str] = Field(default_factory=list)
    greeting: SkillGreetingOut | None = None
    tour_steps: list[SkillTourStepOut] = Field(default_factory=_empty_tour_steps)


class SkillOut(CamelModel):
    id: str
    name: str
    description: str
    short_label: str = ""
    placeholder: str = ""
    suggestions: list[str] = Field(default_factory=list)
    follow_up_suggestions: list[str] = Field(default_factory=list)
    params_schema: dict[str, Any]
    sub_skills: list[SkillSubSkillOut]
    greeting: SkillGreetingOut | None = None
    tour_steps: list[SkillTourStepOut] = Field(default_factory=_empty_tour_steps)


class SkillListOut(CamelModel):
    items: list[SkillOut]
