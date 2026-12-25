from procrastinate import App, PsycopgConnector
from sqlalchemy.engine import make_url

from app.core.config import get_settings


def procrastinate_conninfo() -> str:
    settings = get_settings()
    url = make_url(settings.database_url).set(drivername="postgresql")
    return url.render_as_string(hide_password=False)


task_app = App(
    connector=PsycopgConnector(conninfo=procrastinate_conninfo()),
    import_paths=[
        "app.domains.chat.run_jobs",
        "app.domains.translation.jobs",
        "app.domains.medrag.jobs",
    ],
)
