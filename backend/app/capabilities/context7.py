from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SkillManifest:
    skill_id: str
    version: str
    manifest_digest: str
    description: str
    allowed_tools: tuple[str, ...]
    permissions: tuple[str, ...]
    prompt_directive: str = ""


@dataclass(frozen=True, slots=True)
class LibraryResolution:
    library_id: str | None
    candidates: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Context7DocsResult:
    library_id: str
    text: str
    truncated: bool


CONTEXT7_SKILL = SkillManifest(
    skill_id="context7-docs",
    version="1.0.0",
    manifest_digest="context7-docs-v1",
    description="Use current library documentation to answer technical usage questions.",
    allowed_tools=("context7.resolve_library_id", "context7.query_docs"),
    permissions=("docs.read",),
)

CHAT_SKILL = SkillManifest(
    skill_id="chat",
    version="1.0.0",
    manifest_digest="chat-v1",
    description="General conversational assistant powered by the user's configured model.",
    allowed_tools=(),
    permissions=(),
)

DOMAIN_SKILLS: tuple[SkillManifest, ...] = (
    SkillManifest(
        skill_id="wear",
        version="1.0.0",
        manifest_digest="wear-v1",
        description="Outfit and styling advice assistant.",
        allowed_tools=(),
        permissions=(),
        prompt_directive=(
            "你现在以穿搭顾问的身份回答：关注场合、天气、身材与预算，"
            "给出具体可执行的搭配建议，并说明搭配理由。"
        ),
    ),
    SkillManifest(
        skill_id="food",
        version="1.0.0",
        manifest_digest="food-v1",
        description="Meal planning and dining recommendation assistant.",
        allowed_tools=(),
        permissions=(),
        prompt_directive=(
            "你现在以饮食助手的身份回答：结合人数、口味、忌口和现有食材，"
            "给出可落地的菜单或餐厅建议，并注意营养均衡。"
        ),
    ),
    SkillManifest(
        skill_id="home",
        version="1.0.0",
        manifest_digest="home-v1",
        description="Housing, rental, and home-life assistant.",
        allowed_tools=(),
        permissions=(),
        prompt_directive=(
            "你现在以居住助手的身份回答：围绕租房、验房、收纳和家居预算给出"
            "结构化建议，比较方案时列出关键维度。"
        ),
    ),
    SkillManifest(
        skill_id="travel",
        version="1.0.0",
        manifest_digest="travel-v1",
        description="Trip planning and travel assistant.",
        allowed_tools=(),
        permissions=(),
        prompt_directive=(
            "你现在以出行助手的身份回答：按日期、预算、同行人数规划行程，"
            "给出分时段安排和备选方案。"
        ),
    ),
)

DEFAULT_SKILL_ID = CHAT_SKILL.skill_id

SKILL_REGISTRY: dict[str, SkillManifest] = {
    CHAT_SKILL.skill_id: CHAT_SKILL,
    CONTEXT7_SKILL.skill_id: CONTEXT7_SKILL,
    **{skill.skill_id: skill for skill in DOMAIN_SKILLS},
}


def get_skill_manifest(skill_id: str | None) -> SkillManifest | None:
    if skill_id is None:
        return SKILL_REGISTRY[DEFAULT_SKILL_ID]
    return SKILL_REGISTRY.get(skill_id)
