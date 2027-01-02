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
    # Discipline enumeration is delegated to the SOP collect form (options
    # materialized from the corpus catalog), never hardcoded in the prompt.
    assert "学科清单" not in main
    assert "SOP 表单收敛" in main
    # Sub-skill must not redefine gates owned by main (dedup invariant).
    assert "## 语言边界" not in sub
    assert "## 输出契约" not in sub


def test_declared_entry_steps_have_complete_contract() -> None:
    """Any ``entry_step`` declaration must resolve to a collect step carrying
    a render-complete form — the frontend renders it verbatim as the skill
    entry surface with no hardcoded fallbacks."""
    snapshot = load_prompt_catalog(PROMPTS_DIR, RULES_DIR)
    for manifest in snapshot.skills.values():
        for node_key, step_id in manifest.prompt_entry_steps.items():
            step = next(
                (s for s in manifest.sop_for_prompt(node_key) if s.id == step_id),
                None,
            )
            assert step is not None and step.form is not None, (
                f"{manifest.skill_id}: prompts.{node_key}.entry_step {step_id!r} "
                "did not resolve to a collect form step"
            )
            assert step.form.fields, (
                f"{manifest.skill_id}: entry form has no fields"
            )


def test_literature_entry_step_is_scope_collect() -> None:
    """The literature entry form is the four-level scope cascade plus depth —
    the same collect step the run-time SOP emits as a fallback."""
    snapshot = load_prompt_catalog(PROMPTS_DIR, RULES_DIR)
    manifest = snapshot.skills["literature"]
    assert manifest.entry_step_for_prompt(None) == "collect-scope"
    assert manifest.entry_step_for_prompt("translate-clinical") == "collect-scope"
    step = next(
        s for s in manifest.sop_for_prompt(None) if s.id == "collect-scope"
    )
    assert step.form is not None
    field_types = {field.key: field.type for field in step.form.fields}
    assert field_types == {"scope": "cascade", "depth": "select"}
    cascade = step.form.fields[0]
    assert [level.key for level in cascade.levels or []] == [
        "lang",
        "discipline",
        "document",
    ]


def test_visible_skill_guides_have_ordered_steps() -> None:
    """Any declared ``ui.guide`` must carry at least one titled step so the
    entry guide renders a complete greeting -> steps -> CTA loop."""
    snapshot = load_prompt_catalog(PROMPTS_DIR, RULES_DIR)
    for manifest in snapshot.skills.values():
        if not manifest.ui.visible or manifest.ui.guide is None:
            continue
        guide = manifest.ui.guide
        assert guide.steps, f"{manifest.skill_id}: guide has no steps"
        assert len(guide.steps) <= 6
        for index, step in enumerate(guide.steps, start=1):
            assert step.title.strip(), (
                f"{manifest.skill_id}: guide step {index} has empty title"
            )


def test_literature_guide_covers_entry_flow() -> None:
    """The literature guide mirrors the real entry flow: pick the cascade
    scope in the entry form, then ask in the composer."""
    snapshot = load_prompt_catalog(PROMPTS_DIR, RULES_DIR)
    guide = snapshot.skills["literature"].ui.guide
    assert guide is not None
    assert guide.title
    assert guide.cta_label
    assert len(guide.steps) == 3
    titles = [step.title for step in guide.steps]
    assert all(title.strip() for title in titles)


def test_literature_params_are_guided_selections() -> None:
    """User-facing params must be guided selections: enum-backed params stay
    closed enums; ``document`` is a dynamic select materialized from the
    corpus catalog via ``options_from`` at form-emit time."""
    spec_path = PROMPTS_DIR / SKILLS_DIR_NAME / "literature" / "skill.yaml"
    data = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    spec = SkillSpec.model_validate(data)
    properties = cast("dict[str, Any]", spec.params_schema["properties"])
    assert properties, "literature params_schema must declare properties"
    for name, raw_schema in properties.items():
        if name in {"sub_skill", "document"}:
            continue
        schema = cast("dict[str, Any]", raw_schema)
        enum = schema.get("enum")
        assert isinstance(enum, list) and enum, (
            f"param {name!r} must be a guided enum selection, got {schema!r}"
        )
    document = cast("dict[str, Any]", properties["document"])
    assert document.get("type") == "string"


def test_literature_sop_cascade_collects_four_levels() -> None:
    """The literature SOP is a single deterministic cascade collect: one
    ``cascade`` field converges lang → discipline → document (levels lazily
    resolved via ``options_from``) plus a depth select, then the answer step."""
    spec_path = PROMPTS_DIR / SKILLS_DIR_NAME / "literature" / "skill.yaml"
    data = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    spec = SkillSpec.model_validate(data)
    steps = spec.prompts.main.sop or []
    kinds = [(step.id, step.kind) for step in steps]
    assert kinds == [("collect-scope", "collect"), ("answer", "answer")]
    form = steps[0].form
    assert form is not None
    cascade = next(field for field in form.fields if field.type == "cascade")
    assert cascade.key == "scope"
    levels = cascade.levels or []
    assert [level.key for level in levels] == ["lang", "discipline", "document"]
    assert levels[0].options == ["中文", "日本語"]
    assert levels[1].options_from == "corpus.disciplines"
    assert levels[2].options_from == "corpus.documents"
    assert "综合检索" in " ".join(levels[2].options or [])
    depth = next(field for field in form.fields if field.key == "depth")
    assert depth.type == "select"
    assert depth.options == ["简明速览", "详细展开", "循证详解", "查看原文"]
    # cascade gating: the form fires while any of the four params is missing
    assert steps[0].when is not None and "any" in str(steps[0].when)
