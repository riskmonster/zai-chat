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

SKILL_YAML = """skill_id: demo
version: 2.0.0
name: 演示
description: demo skill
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
prompts:
  main:
    tools: [demo.tool]
  subs:
    demo-a:
      name: 子类A
      description: preset a
      params:
        focus: preset-focus
      tools: [demo.tool]
"""

SKILL_MD = "演示提示词 {{focus}} 结尾。\n"

SUB_MD = "子类A补充提示 {{focus}}。\n"

CHAT_YAML = """skill_id: chat
version: 1.0.0
name: 通用助手
description: chat skill
prompts:
  main:
    tools: []
"""

CHAT_MD = "聊天提示词。\n"


def make_catalog_dir(tmp_path: Path) -> Path:
    root = tmp_path / "prompts"
    write_prompt(tmp_path / "rules", "global.md", GLOBAL_MD)
    write_prompt(root, "skills/demo/skill.yaml", SKILL_YAML)
    write_prompt(root, "skills/demo/main.md", SKILL_MD)
    write_prompt(root, "skills/demo/subs/demo-a.md", SUB_MD)
    write_prompt(root, "skills/chat/skill.yaml", CHAT_YAML)
    write_prompt(root, "skills/chat/main.md", CHAT_MD)
    return root


def test_real_catalog_loads_all_skills() -> None:
    manifests = list_skill_manifests()
    ids = {manifest.skill_id for manifest in manifests}
    assert {
        "about",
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


def test_real_catalog_per_prompt_tool_scope() -> None:
    learn = get_skill_manifest("learn")
    assert learn is not None
    assert learn.tools_for_prompt(None) == frozenset({"web.search"})
    assert learn.tools_for_prompt("learn-code") == frozenset(
        {"context7.query_docs", "web.search"}
    )
    assert learn.tools_for_prompt("learn-exam") == frozenset({"web.search"})
    about = get_skill_manifest("about")
    assert about is not None
    assert about.tools_for_prompt(None) == frozenset()
    assert about.allowed_tools == ()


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
    for skill_id in ("chat", "context7-docs", "design", "about"):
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


def test_missing_skill_yaml_rejected(tmp_path: Path) -> None:
    root = tmp_path / "prompts"
    write_prompt(tmp_path / "rules", "global.md", GLOBAL_MD)
    write_prompt(root, "skills/demo/main.md", SKILL_MD)
    write_prompt(root, "skills/chat/skill.yaml", CHAT_YAML)
    write_prompt(root, "skills/chat/main.md", CHAT_MD)
    with pytest.raises(PromptFileError, match=r"skill\.yaml"):
        load_prompt_catalog(root)


def test_prompt_file_front_matter_rejected(tmp_path: Path) -> None:
    root = tmp_path / "prompts"
    write_prompt(tmp_path / "rules", "global.md", GLOBAL_MD)
    write_prompt(root, "skills/demo/skill.yaml", SKILL_YAML)
    write_prompt(root, "skills/demo/main.md", "---\nname: x\n---\nbody\n")
    write_prompt(root, "skills/chat/skill.yaml", CHAT_YAML)
    write_prompt(root, "skills/chat/main.md", CHAT_MD)
    with pytest.raises(PromptFileError, match="front-matter"):
        load_prompt_catalog(root)


def test_empty_prompt_body_rejected(tmp_path: Path) -> None:
    root = tmp_path / "prompts"
    write_prompt(tmp_path / "rules", "global.md", GLOBAL_MD)
    write_prompt(root, "skills/demo/skill.yaml", SKILL_YAML)
    write_prompt(root, "skills/demo/main.md", "   \n")
    write_prompt(root, "skills/chat/skill.yaml", CHAT_YAML)
    write_prompt(root, "skills/chat/main.md", CHAT_MD)
    with pytest.raises(PromptFileError, match="empty prompt body"):
        load_prompt_catalog(root)


def test_skill_id_must_match_directory(tmp_path: Path) -> None:
    root = tmp_path / "prompts"
    write_prompt(tmp_path / "rules", "global.md", GLOBAL_MD)
    write_prompt(root, "skills/other/skill.yaml", SKILL_YAML)
    write_prompt(root, "skills/other/main.md", SKILL_MD)
    write_prompt(root, "skills/chat/skill.yaml", CHAT_YAML)
    write_prompt(root, "skills/chat/main.md", CHAT_MD)
    with pytest.raises(PromptFileError):
        load_prompt_catalog(root)


def test_unknown_output_types_rejected(tmp_path: Path) -> None:
    root = tmp_path / "prompts"
    write_prompt(tmp_path / "rules", "global.md", GLOBAL_MD)
    bad_yaml = CHAT_YAML.replace(
        "prompts:", "output_types: [bogus]\nprompts:"
    )
    write_prompt(root, "skills/chat/skill.yaml", bad_yaml)
    write_prompt(root, "skills/chat/main.md", CHAT_MD)
    write_prompt(root, "skills/demo/skill.yaml", SKILL_YAML)
    write_prompt(root, "skills/demo/main.md", SKILL_MD)
    write_prompt(root, "skills/demo/subs/demo-a.md", SUB_MD)
    with pytest.raises(PromptFileError, match="output_types"):
        load_prompt_catalog(root)


def test_missing_default_skill_rejected(tmp_path: Path) -> None:
    root = tmp_path / "prompts"
    write_prompt(tmp_path / "rules", "global.md", GLOBAL_MD)
    write_prompt(root, "skills/demo/skill.yaml", SKILL_YAML)
    write_prompt(root, "skills/demo/main.md", SKILL_MD)
    write_prompt(root, "skills/demo/subs/demo-a.md", SUB_MD)
    with pytest.raises(PromptFileError):
        load_prompt_catalog(root)


def test_sub_file_without_yaml_entry_rejected(tmp_path: Path) -> None:
    root = tmp_path / "prompts"
    write_prompt(tmp_path / "rules", "global.md", GLOBAL_MD)
    no_subs_yaml = SKILL_YAML.split("  subs:")[0] + "\n"
    write_prompt(root, "skills/demo/skill.yaml", no_subs_yaml)
    write_prompt(root, "skills/demo/main.md", SKILL_MD)
    write_prompt(root, "skills/demo/subs/demo-a.md", SUB_MD)
    write_prompt(root, "skills/chat/skill.yaml", CHAT_YAML)
    write_prompt(root, "skills/chat/main.md", CHAT_MD)
    with pytest.raises(PromptFileError, match=r"prompts\.subs"):
        load_prompt_catalog(root)


def test_yaml_sub_entry_without_file_rejected(tmp_path: Path) -> None:
    root = tmp_path / "prompts"
    write_prompt(tmp_path / "rules", "global.md", GLOBAL_MD)
    write_prompt(root, "skills/demo/skill.yaml", SKILL_YAML)
    write_prompt(root, "skills/demo/main.md", SKILL_MD)
    write_prompt(root, "skills/chat/skill.yaml", CHAT_YAML)
    write_prompt(root, "skills/chat/main.md", CHAT_MD)
    with pytest.raises(PromptFileError, match=r"demo-a\.md"):
        load_prompt_catalog(root)


def test_invalid_tool_id_rejected(tmp_path: Path) -> None:
    root = tmp_path / "prompts"
    write_prompt(tmp_path / "rules", "global.md", GLOBAL_MD)
    bad_yaml = SKILL_YAML.replace("tools: [demo.tool]", "tools: [Demo.Tool]")
    write_prompt(root, "skills/demo/skill.yaml", bad_yaml)
    write_prompt(root, "skills/demo/main.md", SKILL_MD)
    write_prompt(root, "skills/demo/subs/demo-a.md", SUB_MD)
    write_prompt(root, "skills/chat/skill.yaml", CHAT_YAML)
    write_prompt(root, "skills/chat/main.md", CHAT_MD)
    with pytest.raises(PromptFileError, match="tool_id"):
        load_prompt_catalog(root)


def test_unknown_yaml_key_rejected(tmp_path: Path) -> None:
    root = tmp_path / "prompts"
    write_prompt(tmp_path / "rules", "global.md", GLOBAL_MD)
    bad_yaml = SKILL_YAML + "bogus_key: true\n"
    write_prompt(root, "skills/demo/skill.yaml", bad_yaml)
    write_prompt(root, "skills/demo/main.md", SKILL_MD)
    write_prompt(root, "skills/chat/skill.yaml", CHAT_YAML)
    write_prompt(root, "skills/chat/main.md", CHAT_MD)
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

    spec_path = root / "skills" / "demo" / "skill.yaml"
    spec_path.write_text(
        SKILL_YAML.replace("version: 2.0.0", "version: 2.1.0"),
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
    sub_path.write_text("子类A补充提示 v2 {{focus}}。\n", encoding="utf-8")
    second = cache.snapshot()
    assert second.skills["demo"].sub_skills["demo-a"].prompt_body != first.skills[
        "demo"
    ].sub_skills["demo-a"].prompt_body
    assert second.skills["demo"].manifest_digest != first.skills["demo"].manifest_digest


def test_catalog_cache_hot_reloads_spec_change(tmp_path: Path) -> None:
    root = make_catalog_dir(tmp_path)
    cache = PromptCatalogCache(root)
    first = cache.snapshot()

    spec_path = root / "skills" / "demo" / "skill.yaml"
    spec_path.write_text(
        SKILL_YAML.replace("preset a", "preset b"),
        encoding="utf-8",
    )
    second = cache.snapshot()
    assert second.skills["demo"].sub_skills["demo-a"].description == "preset b"
    assert second.skills["demo"].manifest_digest != first.skills["demo"].manifest_digest


def test_sop_collect_and_inheritance(tmp_path: Path) -> None:
    root = make_sop_catalog_dir(tmp_path)
    manifest = load_prompt_catalog(root).skills["demo"]
    main_steps = manifest.sop_for_prompt(None)
    assert [step.id for step in main_steps] == ["collect-destination", "answer"]
    collect = main_steps[0]
    assert collect.form is not None
    assert collect.form.submit_label == "开始"
    # demo-a/demo-b declare no extra steps -> inherit main's procedure;
    # demo-c's step is inserted before main's answer step (参属扩展)
    assert manifest.sop_for_prompt("demo-a") == main_steps
    assert manifest.sop_for_prompt("demo-b") == main_steps
    sub_c_steps = manifest.sop_for_prompt("demo-c")
    assert [step.id for step in sub_c_steps] == [
        "collect-destination",
        "collect-focus",
        "answer",
    ]


def test_sop_form_field_key_must_be_in_params_schema(tmp_path: Path) -> None:
    root = tmp_path / "prompts"
    write_prompt(tmp_path / "rules", "global.md", GLOBAL_MD)
    bad_yaml = SOP_YAML.replace("key: destination", "key: unknown_param")
    write_prompt(root, "skills/demo/skill.yaml", bad_yaml)
    write_prompt(root, "skills/demo/main.md", SOP_MAIN_MD)
    write_prompt(root, "skills/demo/subs/demo-a.md", SOP_SUB_MD)
    write_prompt(root, "skills/demo/subs/demo-b.md", SOP_SUB_MD)
    write_prompt(root, "skills/demo/subs/demo-c.md", SOP_SUB_MD)
    write_prompt(root, "skills/chat/skill.yaml", CHAT_YAML)
    write_prompt(root, "skills/chat/main.md", CHAT_MD)
    with pytest.raises(PromptFileError, match="params_schema"):
        load_prompt_catalog(root)


def test_sop_collect_requires_when_and_form(tmp_path: Path) -> None:
    root = tmp_path / "prompts"
    write_prompt(tmp_path / "rules", "global.md", GLOBAL_MD)
    when_block = (
        '      when:\n        all:\n        - keyword_any: ["规划", "攻略"]\n'
        "        - not:\n            param_exists: destination\n"
    )
    bad_yaml = SOP_YAML.replace(when_block, "")
    write_prompt(root, "skills/demo/skill.yaml", bad_yaml)
    write_prompt(root, "skills/demo/main.md", SOP_MAIN_MD)
    write_prompt(root, "skills/demo/subs/demo-a.md", SOP_SUB_MD)
    write_prompt(root, "skills/demo/subs/demo-b.md", SOP_SUB_MD)
    write_prompt(root, "skills/demo/subs/demo-c.md", SOP_SUB_MD)
    write_prompt(root, "skills/chat/skill.yaml", CHAT_YAML)
    write_prompt(root, "skills/chat/main.md", CHAT_MD)
    with pytest.raises(PromptFileError, match="when"):
        load_prompt_catalog(root)


def test_sop_answer_step_rejects_payload(tmp_path: Path) -> None:
    root = tmp_path / "prompts"
    write_prompt(tmp_path / "rules", "global.md", GLOBAL_MD)
    bad_yaml = SOP_YAML.replace(
        "    - id: answer\n      kind: answer\n",
        "    - id: answer\n      kind: answer\n      when: {param_exists: destination}\n",
    )
    write_prompt(root, "skills/demo/skill.yaml", bad_yaml)
    write_prompt(root, "skills/demo/main.md", SOP_MAIN_MD)
    write_prompt(root, "skills/demo/subs/demo-a.md", SOP_SUB_MD)
    write_prompt(root, "skills/demo/subs/demo-b.md", SOP_SUB_MD)
    write_prompt(root, "skills/demo/subs/demo-c.md", SOP_SUB_MD)
    write_prompt(root, "skills/chat/skill.yaml", CHAT_YAML)
    write_prompt(root, "skills/chat/main.md", CHAT_MD)
    with pytest.raises(PromptFileError):
        load_prompt_catalog(root)


def test_sop_duplicate_step_id_rejected(tmp_path: Path) -> None:
    root = tmp_path / "prompts"
    write_prompt(tmp_path / "rules", "global.md", GLOBAL_MD)
    dup_yaml = SOP_YAML.replace(
        "    - id: answer\n      kind: answer\n",
        "    - id: collect-destination\n      kind: answer\n",
    )
    write_prompt(root, "skills/demo/skill.yaml", dup_yaml)
    write_prompt(root, "skills/demo/main.md", SOP_MAIN_MD)
    write_prompt(root, "skills/demo/subs/demo-a.md", SOP_SUB_MD)
    write_prompt(root, "skills/demo/subs/demo-b.md", SOP_SUB_MD)
    write_prompt(root, "skills/demo/subs/demo-c.md", SOP_SUB_MD)
    write_prompt(root, "skills/chat/skill.yaml", CHAT_YAML)
    write_prompt(root, "skills/chat/main.md", CHAT_MD)
    with pytest.raises(PromptFileError, match="duplicate sop step id"):
        load_prompt_catalog(root)


def test_sop_merged_duplicate_step_id_rejected(tmp_path: Path) -> None:
    root = tmp_path / "prompts"
    write_prompt(tmp_path / "rules", "global.md", GLOBAL_MD)
    # demo-c's step id collides with main's "answer" only after merge
    bad_yaml = SOP_YAML.replace("id: collect-focus", "id: answer")
    write_prompt(root, "skills/demo/skill.yaml", bad_yaml)
    write_prompt(root, "skills/demo/main.md", SOP_MAIN_MD)
    write_prompt(root, "skills/demo/subs/demo-a.md", SOP_SUB_MD)
    write_prompt(root, "skills/demo/subs/demo-b.md", SOP_SUB_MD)
    write_prompt(root, "skills/demo/subs/demo-c.md", SOP_SUB_MD)
    write_prompt(root, "skills/chat/skill.yaml", CHAT_YAML)
    write_prompt(root, "skills/chat/main.md", CHAT_MD)
    with pytest.raises(PromptFileError, match="duplicate sop step id"):
        load_prompt_catalog(root)


def test_real_catalog_travel_sop() -> None:
    travel = get_skill_manifest("travel")
    assert travel is not None
    assert "form" in travel.output_types
    city_steps = travel.sop_for_prompt("travel-city")
    assert [step.id for step in city_steps] == [
        "collect-trip-constraints",
        "collect-city-plan",
        "answer",
    ]
    collect = city_steps[0]
    assert collect.form is not None
    field_keys = {field.key for field in collect.form.fields}
    assert field_keys <= {
        "destination",
        "dates",
        "budget",
        "group_size",
        "origin",
        "transport",
        "dietary",
    }
    scenario_step = city_steps[1]
    assert scenario_step.form is not None
    scenario_keys = {field.key for field in scenario_step.form.fields}
    assert scenario_keys == {
        "scenario",
        "interests",
        "pace",
        "stay_area",
        "must_visit",
        "avoid_spots",
    }
    # every sub extends main's L1 collect with its own L2 collect before answer
    expected_l2 = {
        "travel-business": "collect-business-trip",
        "travel-drive": "collect-drive-plan",
        "travel-family": "collect-family-trip",
        "travel-short": "collect-short-trip",
    }
    for sub_id, l2_id in expected_l2.items():
        assert [step.id for step in travel.sop_for_prompt(sub_id)] == [
            "collect-trip-constraints",
            l2_id,
            "answer",
        ]


def _sop_catalog_with_entry(tmp_path: Path, entry_yaml: str) -> Path:
    root = tmp_path / "prompts"
    write_prompt(tmp_path / "rules", "global.md", GLOBAL_MD)
    write_prompt(root, "skills/demo/skill.yaml", entry_yaml)
    write_prompt(root, "skills/demo/main.md", SOP_MAIN_MD)
    write_prompt(root, "skills/demo/subs/demo-a.md", SOP_SUB_MD)
    write_prompt(root, "skills/demo/subs/demo-b.md", SOP_SUB_MD)
    write_prompt(root, "skills/demo/subs/demo-c.md", SOP_SUB_MD)
    write_prompt(root, "skills/chat/skill.yaml", CHAT_YAML)
    write_prompt(root, "skills/chat/main.md", CHAT_MD)
    return root


def test_entry_step_resolves_and_inherits(tmp_path: Path) -> None:
    yaml_text = SOP_YAML.replace(
        "    tools: [demo.tool]\n    sop:",
        "    tools: [demo.tool]\n    entry_step: collect-destination\n    sop:",
    )
    root = _sop_catalog_with_entry(tmp_path, yaml_text)
    manifest = load_prompt_catalog(root).skills["demo"]
    assert manifest.prompt_entry_steps == {"main": "collect-destination"}
    assert manifest.entry_step_for_prompt(None) == "collect-destination"
    # sub nodes without their own declaration inherit main's entry step; the
    # referenced step exists in every merged SOP
    for sub_id in ("demo-a", "demo-b", "demo-c"):
        assert manifest.entry_step_for_prompt(sub_id) == "collect-destination"


def test_entry_step_on_sub_overrides_main(tmp_path: Path) -> None:
    yaml_text = SOP_YAML.replace(
        "    tools: [demo.tool]\n    sop:",
        "    tools: [demo.tool]\n    entry_step: collect-destination\n    sop:",
    ).replace(
        "      params:\n        focus: preset-focus\n      sop:\n"
        "      - id: collect-focus",
        "      params:\n        focus: preset-focus\n"
        "      entry_step: collect-focus\n      sop:\n"
        "      - id: collect-focus",
    )
    root = _sop_catalog_with_entry(tmp_path, yaml_text)
    manifest = load_prompt_catalog(root).skills["demo"]
    assert manifest.prompt_entry_steps["demo-c"] == "collect-focus"
    assert manifest.entry_step_for_prompt("demo-c") == "collect-focus"
    assert manifest.entry_step_for_prompt("demo-a") == "collect-destination"


def test_entry_step_unknown_step_rejected(tmp_path: Path) -> None:
    yaml_text = SOP_YAML.replace(
        "    tools: [demo.tool]\n    sop:",
        "    tools: [demo.tool]\n    entry_step: collect-missing\n    sop:",
    )
    root = _sop_catalog_with_entry(tmp_path, yaml_text)
    with pytest.raises(PromptFileError, match="entry_step"):
        load_prompt_catalog(root)


def test_entry_step_non_collect_step_rejected(tmp_path: Path) -> None:
    yaml_text = SOP_YAML.replace(
        "    tools: [demo.tool]\n    sop:",
        "    tools: [demo.tool]\n    entry_step: answer\n    sop:",
    )
    root = _sop_catalog_with_entry(tmp_path, yaml_text)
    with pytest.raises(PromptFileError, match="entry_step"):
        load_prompt_catalog(root)


def test_catalog_cache_keeps_previous_on_bad_reload(tmp_path: Path) -> None:
    root = make_catalog_dir(tmp_path)
    cache = PromptCatalogCache(root)
    first = cache.snapshot()

    (root / "skills" / "demo" / "skill.yaml").write_text("broken: [", encoding="utf-8")
    second = cache.snapshot()
    assert second.skills["demo"].version == first.skills["demo"].version


SOP_YAML = """skill_id: demo
version: 2.0.0
name: 演示
description: demo skill
params_schema:
  type: object
  additionalProperties: false
  properties:
    sub_skill:
      type: string
      maxLength: 64
    destination:
      type: string
      maxLength: 200
    focus:
      type: string
      maxLength: 64
prompts:
  main:
    tools: [demo.tool]
    sop:
    - id: collect-destination
      kind: collect
      when:
        all:
        - keyword_any: ["规划", "攻略"]
        - not:
            param_exists: destination
      form:
        title: 出行信息
        submit_label: 开始
        fields:
        - key: destination
          label: 目的地
          type: text
          required: true
    - id: answer
      kind: answer
  subs:
    demo-a:
      name: 子类A
      description: preset a
      params:
        focus: preset-focus
    demo-b:
      name: 子类B
      description: preset b
      params:
        focus: preset-focus
      sop: []
    demo-c:
      name: 子类C
      description: preset c
      params:
        focus: preset-focus
      sop:
      - id: collect-focus
        kind: collect
        when:
          param_exists: destination
        form:
          title: 补充信息
          fields:
          - key: focus
            label: 关注点
            type: text
"""

SOP_MAIN_MD = "演示提示词。\n"
SOP_SUB_MD = "子类提示词。\n"


def make_sop_catalog_dir(tmp_path: Path) -> Path:
    root = tmp_path / "prompts"
    write_prompt(tmp_path / "rules", "global.md", GLOBAL_MD)
    write_prompt(root, "skills/demo/skill.yaml", SOP_YAML)
    write_prompt(root, "skills/demo/main.md", SOP_MAIN_MD)
    write_prompt(root, "skills/demo/subs/demo-a.md", SOP_SUB_MD)
    write_prompt(root, "skills/demo/subs/demo-b.md", SOP_SUB_MD)
    write_prompt(root, "skills/demo/subs/demo-c.md", SOP_SUB_MD)
    write_prompt(root, "skills/chat/skill.yaml", CHAT_YAML)
    write_prompt(root, "skills/chat/main.md", CHAT_MD)
    return root


def test_prompts_dir_is_package_config() -> None:
    assert PROMPTS_DIR.name == "prompts"
    assert (PROMPTS_DIR / "skills").is_dir()
    assert RULES_DIR.name == "rules"
    assert (RULES_DIR / "global.md").is_file()
