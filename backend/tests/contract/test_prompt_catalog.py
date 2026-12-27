"""Contract tests: prompt catalog file integrity.

Verifies the file-backed prompt registry invariants that the loader relies on
but does not fully check: ``skill.yaml`` spec presence, pure prompt bodies
without front-matter, directory/file name ↔ id matching, and the bijection
between ``subs/*.md`` files and ``prompts.subs`` orchestration entries.
"""

from typing import Any, cast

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


def test_literature_skill_disciplines_match_mirror_registry() -> None:
    """The literature skill's ``discipline`` enum must mirror the corpus
    registry disciplines (``mirror.yaml``), excluding the ``其他`` bucket."""
    from app.domains.rag_document.mirror import load_mirror

    spec_path = PROMPTS_DIR / SKILLS_DIR_NAME / "literature" / "skill.yaml"
    data = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    spec = SkillSpec.model_validate(data)
    properties = cast("dict[str, Any]", spec.params_schema["properties"])
    discipline = cast("dict[str, Any]", properties["discipline"])
    enum = cast("list[str]", discipline["enum"])
    registry = {d.name for d in load_mirror().disciplines} - {"其他"}
    assert set(enum) == registry, (
        f"literature discipline enum {sorted(enum)} != registry {sorted(registry)}"
    )


def test_literature_skill_tools_whitelist_corpus_module() -> None:
    """The literature skill must declare exactly the corpus MCP tools so the
    ``literature-corpus`` route rule passes the ``tool_allowed`` gate."""
    snapshot = load_prompt_catalog(PROMPTS_DIR, RULES_DIR)
    manifest = snapshot.skills["literature"]
    tools = manifest.tools_for_prompt(None)
    assert {
        "corpus.list_discipline_documents",
        "corpus.read_corpus_document",
        "corpus.read_discipline_documents",
    } <= tools
    # Sub-skill inherits the main prompt tools (union semantics).
    assert "corpus.read_discipline_documents" in manifest.tools_for_prompt(
        "translate-clinical"
    )


def test_literature_prompt_keeps_deterministic_orchestration_contract() -> None:
    """Prompt slim-down invariants: orchestration lives in the corpus tool,
    the prompt only carries behavior contracts."""
    skill_dir = PROMPTS_DIR / SKILLS_DIR_NAME / "literature"
    main = (skill_dir / "main.md").read_text(encoding="utf-8")
    sub = (skill_dir / "subs" / "translate-clinical.md").read_text(encoding="utf-8")
    # Output budgets and disclaimer are hard contracts in main.
    for token in ("≤200字", "≤600字", "≤1200字", "不构成医疗建议"):
        assert token in main, f"main.md missing output contract token: {token}"
    # Deterministic-source contract: corpus excerpts are the sole fact
    # source and the no-hit reply is a fixed receipt, not free-form.
    for token in ("唯一事实源", "语料库未收录相关文献"):
        assert token in main, f"main.md missing deterministic-source token: {token}"
    # Discipline enumeration is delegated to the corpus tool listing.
    assert "学科清单" in main
    # Sub-skill must not redefine gates owned by main (dedup invariant).
    assert "## 语言边界" not in sub
    assert "## 输出契约" not in sub


def test_declared_greetings_have_complete_contract() -> None:
    """Any ``ui.greeting`` block must be render-complete: title, steps with
    composer-injectable prompts, and capability chips — the frontend renders
    it verbatim with no hardcoded fallbacks."""
    snapshot = load_prompt_catalog(PROMPTS_DIR, RULES_DIR)
    for manifest in snapshot.skills.values():
        candidates = [manifest.ui]
        candidates.extend(sub.ui for sub in manifest.sub_skills.values() if sub.ui)
        for ui in candidates:
            greeting = ui.greeting
            if greeting is None:
                continue
            assert greeting.title, f"{manifest.skill_id}: greeting missing title"
            for step in greeting.steps:
                assert step.title and step.prompt, (
                    f"{manifest.skill_id}: greeting step missing title/prompt"
                )
            for capability in greeting.capabilities:
                assert capability.label, (
                    f"{manifest.skill_id}: capability missing label"
                )


def test_literature_greeting_covers_entry_sop() -> None:
    """The literature greeting mirrors its guided-enum params: discipline,
    question and depth steps plus corpus capability chips."""
    snapshot = load_prompt_catalog(PROMPTS_DIR, RULES_DIR)
    manifest = snapshot.skills["literature"]
    greeting = manifest.ui.greeting
    assert greeting is not None
    step_titles = [step.title for step in greeting.steps]
    assert step_titles == ["选学科", "描述问题", "选深度"]
    sub = manifest.sub_skills["translate-clinical"]
    assert sub.ui is not None and sub.ui.greeting is not None
    assert sub.ui.greeting.title


def test_literature_params_are_guided_enum_selections() -> None:
    """User-facing params must be guided selections: every param except the
    internal ``sub_skill`` marker declares a closed ``enum`` so downstream
    orchestration stays deterministic (no free-text inputs)."""
    spec_path = PROMPTS_DIR / SKILLS_DIR_NAME / "literature" / "skill.yaml"
    data = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    spec = SkillSpec.model_validate(data)
    properties = cast("dict[str, Any]", spec.params_schema["properties"])
    assert properties, "literature params_schema must declare properties"
    for name, raw_schema in properties.items():
        if name == "sub_skill":
            continue
        schema = cast("dict[str, Any]", raw_schema)
        enum = schema.get("enum")
        assert isinstance(enum, list) and enum, (
            f"param {name!r} must be a guided enum selection, got {schema!r}"
        )
