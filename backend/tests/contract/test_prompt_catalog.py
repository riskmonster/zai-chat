"""Contract tests: prompt catalog file integrity.

Verifies the file-backed prompt registry invariants that the loader relies on
but does not fully check: directory/file name ↔ id matching, non-empty prompt
bodies, and visible skills carrying complete UI metadata.
"""

from pathlib import Path
from typing import cast

import pytest
import yaml

from app.capabilities.prompts import (
    PROMPTS_DIR,
    RULES_DIR,
    SKILLS_DIR_NAME,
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


def test_every_prompt_file_has_non_empty_body() -> None:
    skills_dir = PROMPTS_DIR / SKILLS_DIR_NAME
    for main_path in sorted(skills_dir.glob("*/main.md")):
        text = main_path.read_text(encoding="utf-8")
        body = text.split("---", 2)[-1].strip()
        assert body, f"{main_path} has an empty prompt body"
    for sub_path in sorted(skills_dir.glob("*/subs/*.md")):
        text = sub_path.read_text(encoding="utf-8")
        body = text.split("---", 2)[-1].strip()
        assert body, f"{sub_path} has an empty prompt body"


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


def test_sub_skill_files_match_front_matter_ids() -> None:
    skills_dir = PROMPTS_DIR / SKILLS_DIR_NAME
    for sub_path in sorted(Path(skills_dir).glob("*/subs/*.md")):
        text = sub_path.read_text(encoding="utf-8")
        meta_block = text.split("---", 2)[1]
        meta_raw = yaml.safe_load(meta_block)
        assert isinstance(meta_raw, dict)
        meta = cast(dict[str, object], meta_raw)
        assert meta.get("sub_skill_id") == sub_path.stem, (
            f"{sub_path}: sub_skill_id {meta.get('sub_skill_id')!r} != {sub_path.stem!r}"
        )
