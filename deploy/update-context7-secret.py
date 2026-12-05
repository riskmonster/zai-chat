from __future__ import annotations

import pathlib
import sys

MANAGED_KEYS = {
    "CONTEXT7_API_KEY",
    "CONTEXT7_BASE_URL",
    "CONTEXT7_MCP_URL",
    "CONTEXT7_CONNECT_TIMEOUT_SECONDS",
    "CONTEXT7_READ_TIMEOUT_SECONDS",
    "CONTEXT7_WRITE_TIMEOUT_SECONDS",
    "CONTEXT7_POOL_TIMEOUT_SECONDS",
    "CONTEXT7_MAX_CONNECTIONS",
    "CONTEXT7_MAX_KEEPALIVE_CONNECTIONS",
    "CONTEXT7_MAX_CONCURRENCY",
    "CONTEXT7_MAX_RETRIES",
    "CONTEXT7_RETRY_BASE_DELAY_SECONDS",
    "CONTEXT7_CACHE_TTL_SECONDS",
    "CONTEXT7_TIMEOUT_SECONDS",
}


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: update-context7-secret.py ENV_FILE")

    env_path = pathlib.Path(sys.argv[1])
    secret = sys.stdin.read().strip()
    if not secret.startswith("ctx7sk-"):
        raise SystemExit("invalid Context7 API key")

    retained = [
        line
        for line in env_path.read_text(encoding="utf-8").splitlines()
        if line.split("=", 1)[0] not in MANAGED_KEYS
    ]
    retained.extend(
        [
            f"CONTEXT7_API_KEY={secret}",
            "CONTEXT7_MCP_URL=https://mcp.context7.com/mcp",
            "CONTEXT7_CONNECT_TIMEOUT_SECONDS=10",
            "CONTEXT7_READ_TIMEOUT_SECONDS=20",
            "CONTEXT7_WRITE_TIMEOUT_SECONDS=10",
            "CONTEXT7_POOL_TIMEOUT_SECONDS=5",
            "CONTEXT7_MAX_CONNECTIONS=4",
            "CONTEXT7_MAX_KEEPALIVE_CONNECTIONS=2",
            "CONTEXT7_MAX_CONCURRENCY=2",
            "CONTEXT7_MAX_RETRIES=2",
            "CONTEXT7_RETRY_BASE_DELAY_SECONDS=0.2",
            "CONTEXT7_CACHE_TTL_SECONDS=60",
        ],
    )

    temporary_path = env_path.with_name(f"{env_path.name}.tmp")
    temporary_path.write_text("\n".join(retained) + "\n", encoding="utf-8")
    temporary_path.chmod(0o600)
    temporary_path.replace(env_path)
    print("CONTEXT7_CONFIGURATION_UPDATED")


if __name__ == "__main__":
    main()
