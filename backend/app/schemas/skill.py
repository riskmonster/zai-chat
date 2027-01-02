from typing import Any

from pydantic import Field

from app.capabilities.prompts.manifest import GuideSpec
from app.schemas.common import CamelModel


class SkillGuideStepOut(CamelModel):
    title: str
    description: str = ""


def _empty_guide_step_outs() -> list[SkillGuideStepOut]:
    return []


class SkillGuideOut(CamelModel):
    title: str = ""
    description: str = ""
    steps: list[SkillGuideStepOut] = Field(
        default_factory=_empty_guide_step_outs
    )
    cta_label: str = ""


def guide_to_out(spec: GuideSpec | None) -> SkillGuideOut | None:
    if spec is None:
        return None
    return SkillGuideOut(
        title=spec.title,
        description=spec.description,
        steps=[
            SkillGuideStepOut(title=step.title, description=step.description)
            for step in spec.steps
        ],
        cta_label=spec.cta_label,
    )


class SkillSubSkillOut(CamelModel):
    id: str
    name: str
    description: str
    placeholder: str = ""
    suggestions: list[str] = Field(default_factory=list)
    follow_up_suggestions: list[str] = Field(default_factory=list)
    guide: SkillGuideOut | None = None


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
    guide: SkillGuideOut | None = None


class SkillListOut(CamelModel):
    items: list[SkillOut]
