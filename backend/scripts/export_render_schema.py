"""Export the structured message render envelope as a standalone JSON Schema.

The committed artifact ``docs/api/render-envelope.schema.json`` is the single
source of truth for the assistant message content the client must render
(``markdown``/``table``/``form``/``blocks`` plus legacy ``text``/``doc``/
``translation_jobs``). It is derived from the Pydantic ``MessageContent``
discriminated union in ``app.domains.chat.schemas.message`` — the same model
the backend validates at runtime — so the wire contract and the validator
cannot drift.

Usage (from backend/):
    .venv/Scripts/python.exe scripts/export_render_schema.py [--out PATH]

Besides the canonical ``docs/api/render-envelope.schema.json``, the script
mirrors the file into ``src/pages/chat/models/render-envelope.schema.json`` so
the WeChat client can import it at build time without a cross-root path.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.domains.chat.render_schema import render_envelope_schema  # noqa: E402


def serialize(schema: dict[str, Any]) -> str:
    return json.dumps(schema, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        type=Path,
        default=REPO_DIR / "docs" / "api" / "render-envelope.schema.json",
        help="output JSON Schema path",
    )
    parser.add_argument(
        "--frontend-out",
        type=Path,
        default=REPO_DIR / "src" / "pages" / "chat" / "models" / "render-envelope.schema.json",
        help="mirror output for the WeChat client import",
    )
    args = parser.parse_args()

    out_path: Path = args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    serialized = serialize(render_envelope_schema())
    out_path.write_text(serialized, encoding="utf-8")
    print(f"render envelope schema written: {out_path}", file=sys.stderr)

    frontend_path: Path = args.frontend_out
    frontend_path.parent.mkdir(parents=True, exist_ok=True)
    frontend_path.write_text(serialized, encoding="utf-8")
    print(f"render envelope schema mirrored: {frontend_path}", file=sys.stderr)


if __name__ == "__main__":
    main()
