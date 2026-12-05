from __future__ import annotations

import pathlib
import sys


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: update-wechat-secret.py ENV_FILE")

    env_path = pathlib.Path(sys.argv[1])
    secret = sys.stdin.read().strip()
    if not secret:
        raise SystemExit("empty secret")

    lines = env_path.read_text(encoding="utf-8").splitlines()
    lines = [line for line in lines if not line.startswith("WX_APP_SECRET=")]
    lines.append(f"WX_APP_SECRET={secret}")
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    env_path.chmod(0o600)
    print("WX_APP_SECRET_UPDATED")


if __name__ == "__main__":
    main()
