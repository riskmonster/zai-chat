from pathlib import Path

import pytest

from app.capabilities.prompts import (
    PROMPTS_DIR,
    RULES_DIR,
    PromptCatalogCache,
    PromptFileError,
    SkillParamsError,
    find_sub_skill,
    get_skill_manifest,
    list_skill_manifests,
    load_prompt_catalog,
    merge_skill_params,
    render_skill_prompt,
    validate_skill_params,
)


def write_prompt(root: Path, rel: str, content: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


GLOBAL_MD = """---
description: test global
---
全局提示 {{unused}}
"""

SKILL_MD = """---
skill_id: demo
version: 2.0.0
name: 演示
description: demo skill
allowed_tools: [demo.tool]
permissions: [demo.read]
params_schema:
  type: object
  additionalProperties: false
  properties:
    sub_skill:
      type: string
      maxLength: 64
    focus:
      type: string
      maxLength: 10
---
演示提示词 {{focus}} 结尾。
"""

SUB_MD = """---
sub_skill_id: demo-a
name: 子类A
description: preset a
params:
  focus: preset-focus
---
子类A补充提示 {{focus}}。
"""


def make_catalog_dir(tmp_path: Path) -> Path:
    root = tmp_path / "prompts"
    write_prompt(tmp_path / "rules", "global.md", GLOBAL_MD)
    write_prompt(root, "skills/demo/main.md", SKILL_MD)
    write_prompt(root, "skills/demo/subs/demo-a.md", SUB_MD)
    write_prompt(root, "skills/chat/main.md", SKILL_MD.replace("demo", "chat"))
    return root


def test_real_catalog_loads_all_skills() -> None:
    manifests = list_skill_manifests()
    ids = {manifest.skill_id for manifest in manifests}
    assert {
        "chat",
        "context7-docs",
        "wear",
        "food",
        "home",
        "travel",
        "learn",
    } <= ids
    wear = get_skill_manifest("wear")
    assert wear is not None
    assert len(wear.sub_skills) == 5
    assert len(wear.manifest_digest) == 64
    context7 = get_skill_manifest("context7-docs")
    assert context7 is not None
    assert "context7.query_docs" in context7.allowed_tools
    chat = get_skill_manifest("chat")
    assert chat is not None
    assert chat.output_types == ("markdown", "blocks")


def test_real_catalog_ui_blocks() -> None:
    wear = get_skill_manifest("wear")
    assert wear is not None
    assert wear.ui.visible is True
    assert wear.ui.order == 1
    assert wear.ui.short_label == "穿"
    assert wear.ui.placeholder
    assert wear.ui.suggestions
    sub = wear.sub_skills["wear-commute"]
    assert sub.ui is not None
    assert sub.ui.placeholder
    assert sub.ui.suggestions
    # internal skills carry no ui block and stay invisible to GET /skills
    for skill_id in ("chat", "context7-docs", "design"):
        manifest = get_skill_manifest(skill_id)
        assert manifest is not None
        assert manifest.ui.visible is False


def test_get_skill_manifest_defaults_and_unknown(tmp_path: Path) -> None:
    root = make_catalog_dir(tmp_path)
    snapshot = load_prompt_catalog(root)
    assert "demo" in snapshot.skills
    assert "chat" in snapshot.skills


def test_flat_skill_file_rejected(tmp_path: Path) -> None:
    root = tmp_path / "prompts"
    write_prompt(tmp_path / "rules", "global.md", GLOBAL_MD)
    write_prompt(root, "skills/demo.md", SKILL_MD)
    with pytest.raises(PromptFileError):
        load_prompt_catalog(root)


def test_missing_front_matter_rejected(tmp_path: Path) -> None:
    root = tmp_path / "prompts"
    write_prompt(tmp_path / "rules", "global.md", GLOBAL_MD)
    write_prompt(root, "skills/demo/main.md", "no front matter\n")
    write_prompt(root, "skills/chat/main.md", SKILL_MD.replace("demo", "chat"))
    with pytest.raises(PromptFileError):
        load_prompt_catalog(root)


def test_skill_id_must_match_directory(tmp_path: Path) -> None:
    root = tmp_path / "prompts"
    write_prompt(tmp_path / "rules", "global.md", GLOBAL_MD)
    write_prompt(root, "skills/other/main.md", SKILL_MD)
    write_prompt(root, "skills/chat/main.md", SKILL_MD.replace("demo", "chat"))
    with pytest.raises(PromptFileError):
        load_prompt_catalog(root)


def test_unknown_output_types_rejected(tmp_path: Path) -> None:
    root = tmp_path / "prompts"
    write_prompt(tmp_path / "rules", "global.md", GLOBAL_MD)
    bad = SKILL_MD.replace("skill_id: demo", "skill_id: chat").replace(
        "permissions: [demo.read]",
        "permissions: [demo.read]\noutput_types: [bogus]",
    )
    write_prompt(root, "skills/chat/main.md", bad)
    write_prompt(root, "skills/demo/main.md", SKILL_MD)
    with pytest.raises(PromptFileError, match="output_types"):
        load_prompt_catalog(root)


def test_missing_default_skill_rejected(tmp_path: Path) -> None:
    root = tmp_path / "prompts"
    write_prompt(tmp_path / "rules", "global.md", GLOBAL_MD)
    write_prompt(root, "skills/demo/main.md", SKILL_MD)
    with pytest.raises(PromptFileError):
        load_prompt_catalog(root)


def test_sub_skill_id_must_match_filename(tmp_path: Path) -> None:
    root = tmp_path / "prompts"
    write_prompt(tmp_path / "rules", "global.md", GLOBAL_MD)
    write_prompt(root, "skills/demo/main.md", SKILL_MD)
    write_prompt(root, "skills/demo/subs/wrong.md", SUB_MD)
    write_prompt(root, "skills/chat/main.md", SKILL_MD.replace("demo", "chat"))
    with pytest.raises(PromptFileError):
        load_prompt_catalog(root)


def test_merge_and_validate_params(tmp_path: Path) -> None:
    root = make_catalog_dir(tmp_path)
    snapshot = load_prompt_catalog(root)
    manifest = snapshot.skills["demo"]
    sub = find_sub_skill(manifest, "demo-a")
    assert sub is not None
    effective = merge_skill_params(manifest, sub_skill=sub, params={"focus": "override"})
    assert effective["sub_skill"] == "子类A"
    assert effective["focus"] == "override"
    validate_skill_params(manifest, effective)

    with pytest.raises(SkillParamsError):
        validate_skill_params(manifest, {"unknown": "x"})
    with pytest.raises(SkillParamsError):
        validate_skill_params(manifest, {"focus": "x" * 11})


def test_render_prompt_substitutes_and_lists_params(tmp_path: Path) -> None:
    root = make_catalog_dir(tmp_path)
    manifest = load_prompt_catalog(root).skills["demo"]
    rendered = render_skill_prompt(manifest, {"focus": "通勤"})
    assert "演示提示词 通勤 结尾。" in rendered
    assert "【技能参数】" in rendered
    assert "- focus：通勤" in rendered


def test_render_prompt_appends_sub_skill_fragment(tmp_path: Path) -> None:
    root = make_catalog_dir(tmp_path)
    manifest = load_prompt_catalog(root).skills["demo"]
    sub = find_sub_skill(manifest, "demo-a")
    assert sub is not None
    rendered = render_skill_prompt(manifest, {"focus": "通勤"}, sub_skill=sub)
    assert "子类A补充提示 通勤。" in rendered
    assert rendered.index("演示提示词") < rendered.index("子类A补充提示")


def test_catalog_cache_hot_reloads(tmp_path: Path) -> None:
    root = make_catalog_dir(tmp_path)
    cache = PromptCatalogCache(root)
    first = cache.snapshot()
    assert first.skills["demo"].version == "2.0.0"

    skill_path = root / "skills" / "demo" / "main.md"
    skill_path.write_text(
        SKILL_MD.replace("version: 2.0.0", "version: 2.1.0"),
        encoding="utf-8",
    )
    second = cache.snapshot()
    assert second.skills["demo"].version == "2.1.0"
    assert second.skills["demo"].manifest_digest != first.skills["demo"].manifest_digest


def test_catalog_cache_hot_reloads_sub_skill_change(tmp_path: Path) -> None:
    root = make_catalog_dir(tmp_path)
    cache = PromptCatalogCache(root)
    first = cache.snapshot()

    sub_path = root / "skills" / "demo" / "subs" / "demo-a.md"
    sub_path.write_text(SUB_MD.replace("preset a", "preset b"), encoding="utf-8")
    second = cache.snapshot()
    assert second.skills["demo"].sub_skills["demo-a"].description == "preset b"
    assert second.skills["demo"].manifest_digest != first.skills["demo"].manifest_digest


def test_catalog_cache_keeps_previous_on_bad_reload(tmp_path: Path) -> None:
    root = make_catalog_dir(tmp_path)
    cache = PromptCatalogCache(root)
    first = cache.snapshot()

    (root / "skills" / "demo" / "main.md").write_text("broken", encoding="utf-8")
    second = cache.snapshot()
    assert second.skills["demo"].version == first.skills["demo"].version


def test_prompts_dir_is_package_config() -> None:
    assert PROMPTS_DIR.name == "prompts"
    assert (PROMPTS_DIR / "skills").is_dir()
    assert RULES_DIR.name == "rules"
    assert (RULES_DIR / "global.md").is_file()
