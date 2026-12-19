"""One-off migration: skill front-matter -> ``skill.yaml`` AST + pure bodies.

For every ``config/prompts/skills/<id>/`` directory this script:

1. Parses ``main.md`` / ``subs/*.md`` YAML front-matter (attributes).
2. Writes ``skill.yaml`` — the orchestration AST holding identity, UI
   metadata, ``params_schema`` and a ``prompts:`` section that maps each
   prompt node (``main`` + every sub) to the skill's tool allowlist.
3. Rewrites the ``.md`` files keeping only the prompt body.

Run from ``backend/``: ``.venv/Scripts/python.exe tools/migrate_skill_spec.py``.
Originals are backed up under ``backups/prompts-skills-frontmatter/``.
"""

from pathlib import Path
from typing import Any

import yaml

from app.capabilities.prompts.manifest import split_front_matter

SKILLS_ROOT = (
    Path(__file__).resolve().parents[1] / "config" / "prompts" / "skills"
)

SPEC_KEY_ORDER = (
    "skill_id",
    "version",
    "name",
    "description",
    "output_types",
    "permissions",
    "params_schema",
    "ui",
    "prompts",
)


def _load_prompt_file(path: Path) -> tuple[dict[str, Any], str]:
    text = path.read_text(encoding="utf-8")
    meta, body = split_front_matter(text, source=str(path))
    return meta, body


def _ordered_spec(meta: dict[str, Any], prompts: dict[str, Any]) -> dict[str, Any]:
    spec: dict[str, Any] = {}
    for key in SPEC_KEY_ORDER:
        if key == "prompts":
            spec[key] = prompts
            continue
        value = meta.get(key)
        if value is None or value == [] or value == {}:
            continue
        spec[key] = value
    return spec


def migrate_skill_dir(skill_dir: Path) -> None:
    main_meta, main_body = _load_prompt_file(skill_dir / "main.md")
    tools = list(main_meta.get("allowed_tools") or [])

    subs_dir = skill_dir / "subs"
    sub_files: dict[str, tuple[dict[str, Any], str]] = {}
    if subs_dir.is_dir():
        for sub_path in sorted(subs_dir.glob("*.md")):
            sub_files[sub_path.stem] = _load_prompt_file(sub_path)

    prompts: dict[str, Any] = {"main": {"tools": list(tools)}}
    if sub_files:
        subs_nodes: dict[str, Any] = {}
        for sub_id, (meta, _body) in sub_files.items():
            node: dict[str, Any] = {"name": meta["name"]}
            if meta.get("description"):
                node["description"] = meta["description"]
            if meta.get("params"):
                node["params"] = meta["params"]
            if meta.get("ui"):
                node["ui"] = meta["ui"]
            node["tools"] = list(tools)
            subs_nodes[sub_id] = node
        prompts["subs"] = subs_nodes

    spec = _ordered_spec(main_meta, prompts)
    spec_path = skill_dir / "skill.yaml"
    spec_path.write_text(
        yaml.safe_dump(spec, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )

    (skill_dir / "main.md").write_text(main_body.rstrip() + "\n", encoding="utf-8")
    for sub_id, (_meta, body) in sub_files.items():
        (subs_dir / f"{sub_id}.md").write_text(body.rstrip() + "\n", encoding="utf-8")
    print(f"migrated {skill_dir.name}: {len(sub_files)} sub-skills")


def main() -> None:
    for skill_dir in sorted(SKILLS_ROOT.iterdir()):
        if skill_dir.is_dir():
            migrate_skill_dir(skill_dir)


if __name__ == "__main__":
    main()
