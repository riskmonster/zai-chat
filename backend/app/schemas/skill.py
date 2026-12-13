from typing import Any

from pydantic import Field

from app.schemas.common import CamelModel


class SkillSubSkillOut(CamelModel):
    id: str
    name: str
    description: str
    placeholder: str = ""
    suggestions: list[str] = Field(default_factory=list)


class SkillOut(CamelModel):
    id: str
    name: str
    description: str
    short_label: str = ""
    placeholder: str = ""
    suggestions: list[str] = Field(default_factory=list)
    params_schema: dict[str, Any]
    sub_skills: list[SkillSubSkillOut]


class SkillListOut(CamelModel):
    items: list[SkillOut]
