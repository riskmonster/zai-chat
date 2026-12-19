"""Windows dev runner: uvicorn's asyncio loop factory hardcodes
``ProactorEventLoop`` on win32, which psycopg's async pool cannot use.
This runner installs the selector policy and drives ``Server.serve`` on a
selector loop directly. On non-Windows platforms it is equivalent to
``uvicorn app.main:app``.

    python run_dev_server.py [--port 8000]
"""

import argparse
import asyncio
import sys

if sys.platform == "win32":
    asyncio.set_event_loop_policy(  # pyright: ignore[reportDeprecated]
        asyncio.WindowsSelectorEventLoopPolicy()
    )

from uvicorn import Config, Server  # noqa: E402


async def _serve(port: int) -> None:
    config = Config("app.main:app", host="127.0.0.1", port=port)
    server = Server(config)
    await server.serve()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    asyncio.run(_serve(args.port))


if __name__ == "__main__":
    main()
