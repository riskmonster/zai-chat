from typing import Any

from app.schemas.common import CamelModel


class SkillSubSkillOut(CamelModel):
    id: str
    name: str
    description: str


class SkillOut(CamelModel):
    id: str
    name: str
    description: str
    params_schema: dict[str, Any]
    sub_skills: list[SkillSubSkillOut]


class SkillListOut(CamelModel):
    items: list[SkillOut]
