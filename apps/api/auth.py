"""Local operator access, separate from customer authentication."""

from base64 import b64decode
from secrets import compare_digest

from fastapi import HTTPException, Request

from apps.api.settings import Settings


def require_admin(request: Request, config: Settings) -> None:
    # The edge hands requests over in plain HTTP, so this report is closed in production. Its
    # accounts never cross the public network: use the health of the containers instead.
    if config.environment == "production" and request.scope["scheme"] != "https":
        raise HTTPException(403)
    values = request.headers.getlist("authorization")
    scheme, _, token = (values[0] if len(values) == 1 else "").partition(" ")
    credentials = b""
    if scheme.lower() == "basic" and len(token) <= 256:
        try:
            credentials = b64decode(token, validate=True)
        except ValueError:
            pass
    admin = compare_digest(credentials, b"admin:" + config.status_admin.get_secret_value().encode())
    viewer = compare_digest(
        credentials, b"viewer:" + config.status_viewer.get_secret_value().encode()
    )
    if not admin:
        raise HTTPException(403 if viewer else 401)
