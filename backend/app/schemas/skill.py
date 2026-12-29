from typing import Any

from pydantic import Field

from app.capabilities.prompts.manifest import TourStepSpec
from app.schemas.common import CamelModel


class SkillTourStepOut(CamelModel):
    target: str
    content: str
    placement: str = ""


def _empty_tour_steps() -> list[SkillTourStepOut]:
    return []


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
    tour_steps: list[SkillTourStepOut] = Field(default_factory=_empty_tour_steps)


class SkillListOut(CamelModel):
    items: list[SkillOut]
