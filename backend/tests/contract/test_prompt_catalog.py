"""Contract tests: prompt catalog file integrity.

Verifies the file-backed prompt registry invariants that the loader relies on
but does not fully check: ``skill.yaml`` spec presence, pure prompt bodies
without front-matter, directory/file name ↔ id matching, and the bijection
between ``subs/*.md`` files and ``prompts.subs`` orchestration entries.
"""

import pytest
import yaml

from app.capabilities.prompts import (
    PROMPTS_DIR,
    RULES_DIR,
    SKILLS_DIR_NAME,
    SkillSpec,
    load_prompt_catalog,
)

pytestmark = pytest.mark.contract


def test_catalog_loads_and_ids_match_paths() -> None:
    snapshot = load_prompt_catalog(PROMPTS_DIR, RULES_DIR)
    skills_dir = PROMPTS_DIR / SKILLS_DIR_NAME
    for skill_dir in sorted(skills_dir.iterdir()):
        if not skill_dir.is_dir():
            continue
        manifest = snapshot.skills[skill_dir.name]
        assert manifest.skill_id == skill_dir.name
        subs_dir = skill_dir / "subs"
        if subs_dir.is_dir():
            for sub_path in sorted(subs_dir.glob("*.md")):
                assert sub_path.stem in manifest.sub_skills


def test_every_skill_has_spec_and_prompt_files() -> None:
    skills_dir = PROMPTS_DIR / SKILLS_DIR_NAME
    for skill_dir in sorted(skills_dir.iterdir()):
        if not skill_dir.is_dir():
            continue
        assert (skill_dir / "skill.yaml").is_file(), f"{skill_dir}: missing skill.yaml"
        assert (skill_dir / "main.md").is_file(), f"{skill_dir}: missing main.md"


def test_every_prompt_file_has_non_empty_body_without_front_matter() -> None:
    skills_dir = PROMPTS_DIR / SKILLS_DIR_NAME
    prompt_files = sorted(skills_dir.glob("*/main.md")) + sorted(
        skills_dir.glob("*/subs/*.md")
    )
    assert prompt_files, "expected prompt files"
    for path in prompt_files:
        text = path.read_text(encoding="utf-8")
        assert not text.startswith("---"), f"{path}: front-matter must live in skill.yaml"
        assert text.strip(), f"{path} has an empty prompt body"


def test_sub_skill_files_match_spec_entries() -> None:
    skills_dir = PROMPTS_DIR / SKILLS_DIR_NAME
    for spec_path in sorted(skills_dir.glob("*/skill.yaml")):
        data = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
        spec = SkillSpec.model_validate(data)
        declared = set(spec.prompts.subs)
        subs_dir = spec_path.parent / "subs"
        on_disk: set[str] = (
            {p.stem for p in subs_dir.glob("*.md")} if subs_dir.is_dir() else set()
        )
        assert declared == on_disk, (
            f"{spec_path}: prompts.subs {sorted(declared)} != subs files {sorted(on_disk)}"
        )


def test_visible_skills_have_complete_ui_metadata() -> None:
    snapshot = load_prompt_catalog(PROMPTS_DIR, RULES_DIR)
    visible = [m for m in snapshot.skills.values() if m.ui.visible]
    assert visible, "expected at least one visible skill"
    for manifest in visible:
        assert manifest.ui.short_label, f"{manifest.skill_id}: missing short_label"
        assert manifest.ui.placeholder, f"{manifest.skill_id}: missing placeholder"
        assert manifest.ui.description or manifest.description, (
            f"{manifest.skill_id}: missing description"
        )
        assert manifest.sub_skills, f"{manifest.skill_id}: visible skill has no sub_skills"
