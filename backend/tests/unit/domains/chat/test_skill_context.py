import pytest

from app.domains.chat.skill_context import normalize_skill_context


@pytest.mark.parametrize(
    ("skill_id", "sub_skill_id", "expected_skill_id", "expected_sub_skill_id"),
    [
        ("literature", "translate-clinical", "literature", "translate-clinical"),
        ("chat", "chat-write", "chat", "chat-write"),
        (None, None, None, None),
        ("translate", "translate-medical", "literature", "translate-clinical"),
        ("translate", "translate-clinical", "literature", "translate-clinical"),
        ("translate", "translate-general", "chat", "chat-write"),
        ("translate", None, "chat", "chat-write"),
    ],
)
def test_normalize_skill_context(
    skill_id: str | None,
    sub_skill_id: str | None,
    expected_skill_id: str | None,
    expected_sub_skill_id: str | None,
) -> None:
    normalized = normalize_skill_context(skill_id, sub_skill_id)

    assert normalized.skill_id == expected_skill_id
    assert normalized.sub_skill_id == expected_sub_skill_id
    assert normalized.is_migrated is (skill_id == "translate")
