from app.core.config import Settings
from app.services.context7 import Context7Client, HttpContext7Client


def create_context7_client(settings: Settings) -> Context7Client:
    if settings.context7_transport == "legacy_http":
        return HttpContext7Client(settings=settings)

    from app.services.context7_mcp import McpContext7Client

    return McpContext7Client(settings=settings)
