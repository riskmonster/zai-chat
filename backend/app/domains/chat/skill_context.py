"""Normalize persisted skill identifiers across prompt-catalog migrations."""

from dataclasses import dataclass

LEGACY_TRANSLATE_SKILL_ID = "translate"
LEGACY_MEDICAL_SUB_SKILL_IDS = frozenset({"translate-clinical", "translate-medical"})


@dataclass(frozen=True, slots=True)
class NormalizedSkillContext:
    skill_id: str | None
    sub_skill_id: str | None
    is_migrated: bool


def normalize_skill_context(
    skill_id: str | None,
    sub_skill_id: str | None,
) -> NormalizedSkillContext:
    """Map removed ``translate`` bindings to their current semantic owners.

    ``translate-medical`` was a clinical knowledge-base Q&A surface and now
    belongs to ``literature/translate-clinical``. ``translate-general`` and
    the legacy parent-only binding were text translation surfaces and now
    belong to ``chat/chat-write``.
    """
    if skill_id != LEGACY_TRANSLATE_SKILL_ID:
        return NormalizedSkillContext(
            skill_id=skill_id,
            sub_skill_id=sub_skill_id,
            is_migrated=False,
        )
    if sub_skill_id in LEGACY_MEDICAL_SUB_SKILL_IDS:
        return NormalizedSkillContext(
            skill_id="literature",
            sub_skill_id="translate-clinical",
            is_migrated=True,
        )
    return NormalizedSkillContext(
        skill_id="chat",
        sub_skill_id="chat-write",
        is_migrated=True,
    )
