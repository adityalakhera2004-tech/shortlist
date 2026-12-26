"""
Optional: serve the built UI from FastAPI, for hosts that run a single container.

Installed as the router's *default* handler, which only runs when no route
matched at all. /api routes (including their 404 and 405 responses) therefore
behave exactly as they do without it.
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from starlette.types import Receive, Scope, Send


def mount_spa(app: FastAPI, directory: str) -> None:
    root = Path(directory).resolve()
    index = root / "index.html"
    not_found = app.router.default

    async def serve(scope: Scope, receive: Receive, send: Send) -> None:
        path = scope.get("path", "")
        is_api = path == "/api" or path.startswith("/api/")
        if scope["type"] != "http" or scope["method"] not in ("GET", "HEAD") or is_api:
            await not_found(scope, receive, send)
            return

        try:
            target = (root / path.lstrip("/")).resolve()
            found = target.is_relative_to(root) and target.is_file()
        except (OSError, ValueError):  # over-long or malformed path
            found = False

        hashed = path.startswith("/assets/")
        if hashed and not found:  # a missing bundle must 404, not return HTML
            await not_found(scope, receive, send)
            return

        # Same caching rules as frontend/nginx.conf
        cache = "public, max-age=31536000, immutable" if hashed else "no-cache"
        response = FileResponse(target if found else index, headers={"Cache-Control": cache})
        await response(scope, receive, send)

    app.router.default = serve
