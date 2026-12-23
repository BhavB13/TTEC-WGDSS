"""Serves the finished web pages, so WGDSS is one program at one address."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from fastapi import FastAPI
from starlette.staticfiles import StaticFiles

# Everything the pages need comes from WGDSS itself. Leaflet and Chart.js set
# styles on elements, which needs unsafe-inline for styles only.
POLICY = (
    "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
    "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)


def folder() -> Path | None:
    """The built pages: packed into the program, or named by WGDSS_WEB_DIR."""

    packed = getattr(sys, "_MEIPASS", None)
    chosen = os.environ.get("WGDSS_WEB_DIR") or (Path(packed) / "web" if packed else None)
    return Path(chosen) if chosen and (Path(chosen) / "index.html").is_file() else None


class _Pages(StaticFiles):
    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        # Built files carry a fingerprint in their name, so they never change.
        lasting = path.replace("\\", "/").startswith("assets/") and response.status_code == 200
        response.headers["Cache-Control"] = (
            "public, max-age=31536000, immutable" if lasting else "no-cache"
        )
        response.headers["Content-Security-Policy"] = POLICY
        return response


def add_pages(app: FastAPI, web: Path) -> None:
    app.mount("/", _Pages(directory=web, html=True), name="pages")
