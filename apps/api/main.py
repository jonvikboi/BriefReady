"""Local ASGI entry point, also used by Docker and contract generation."""
from .app.server import app, hits

__all__ = ["app", "hits"]
