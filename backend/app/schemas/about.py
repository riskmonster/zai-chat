"""Meta domain DTOs."""

from app.schemas.common import CamelModel


class AboutOut(CamelModel):
    name: str
    version: str
    description: str
    content: str
