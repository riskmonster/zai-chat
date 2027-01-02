"""Unit tests for skill param validation backed by ``jsonschema``."""

from pathlib import Path

import pytest

from app.capabilities.prompts import (
    SkillManifest,
    SkillParamsError,
    load_prompt_catalog,
    validate_skill_params,
)


def write_prompt(root: Path, rel: str, content: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


GLOBAL_MD = "---\ndescription: test global\n---\n"

SKILL_YAML = """skill_id: demo
version: 1.0.0
name: 演示
description: demo skill
params_schema:
  type: object
  additionalProperties: false
  required: [email, tags]
  properties:
    email:
      type: string
      format: email
    code:
      type: string
      pattern: "^[A-Z]{3}-[0-9]{3}$"
    tags:
      type: array
      minItems: 1
      items:
        type: string
        minLength: 2
    profile:
      type: object
      required: [age]
      additionalProperties: false
      properties:
        age:
          type: integer
          minimum: 0
    mode:
      type: string
      enum: [fast, slow]
prompts:
  main:
    tools: []
"""

SKILL_MD = "演示提示词。\n"

CHAT_YAML = """skill_id: chat
version: 1.0.0
name: 通用助手
description: chat skill
prompts:
  main:
    tools: []
"""

CHAT_MD = "聊天提示词。\n"


@pytest.fixture
def manifest(tmp_path: Path) -> SkillManifest:
    root = tmp_path / "prompts"
    write_prompt(tmp_path / "rules", "global.md", GLOBAL_MD)
    write_prompt(root, "skills/demo/skill.yaml", SKILL_YAML)
    write_prompt(root, "skills/demo/main.md", SKILL_MD)
    write_prompt(root, "skills/chat/skill.yaml", CHAT_YAML)
    write_prompt(root, "skills/chat/main.md", CHAT_MD)
    snapshot = load_prompt_catalog(root)
    return snapshot.skills["demo"]


def test_valid_params_pass(manifest: SkillManifest) -> None:
    validate_skill_params(
        manifest,
        {
            "email": "user@example.com",
            "code": "ABC-123",
            "tags": ["内科"],
            "profile": {"age": 42},
            "mode": "fast",
        },
    )


def test_missing_required_rejected(manifest: SkillManifest) -> None:
    with pytest.raises(SkillParamsError):
        validate_skill_params(manifest, {"email": "user@example.com"})


def test_invalid_pattern_rejected(manifest: SkillManifest) -> None:
    with pytest.raises(SkillParamsError):
        validate_skill_params(
            manifest,
            {
                "email": "user@example.com",
                "tags": ["内科"],
                "code": "abc-123",
            },
        )


def test_invalid_format_rejected(manifest: SkillManifest) -> None:
    with pytest.raises(SkillParamsError):
        validate_skill_params(manifest, {"email": "not-an-email", "tags": ["内科"]})


def test_array_item_constraint_rejected(manifest: SkillManifest) -> None:
    with pytest.raises(SkillParamsError):
        validate_skill_params(manifest, {"email": "user@example.com", "tags": ["x"]})


def test_nested_object_constraint_rejected(manifest: SkillManifest) -> None:
    with pytest.raises(SkillParamsError):
        validate_skill_params(
            manifest,
            {
                "email": "user@example.com",
                "tags": ["内科"],
                "profile": {"age": -1},
            },
        )


def test_unknown_field_rejected(manifest: SkillManifest) -> None:
    with pytest.raises(SkillParamsError):
        validate_skill_params(
            manifest,
            {
                "email": "user@example.com",
                "tags": ["内科"],
                "bogus": True,
            },
        )


def test_invalid_enum_rejected(manifest: SkillManifest) -> None:
    with pytest.raises(SkillParamsError):
        validate_skill_params(
            manifest,
            {
                "email": "user@example.com",
                "tags": ["内科"],
                "mode": "turbo",
            },
        )
