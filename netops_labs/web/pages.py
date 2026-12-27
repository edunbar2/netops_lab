"""Serve the built pages of the site."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from starlette.exceptions import HTTPException
from starlette.responses import PlainTextResponse, Response
from starlette.staticfiles import StaticFiles

NOT_BUILT = "The site has not been built yet. Run 'npm ci' and 'npm run build' in web/."


class Pages(StaticFiles):
    """Files of the built site. Every other address gets index.html, which draws the page in the browser."""

    def __init__(self, folder: Path):
        super().__init__(directory=folder, check_dir=False)

    async def check_config(self) -> None:
        """Allow a missing folder. It appears when the site is built."""

    async def get_response(self, path: str, scope: Any) -> Response:
        try:
            response = await super().get_response(path, scope)
        except HTTPException as exc:
            if exc.status_code != 404:
                raise
            return await self._index(scope)
        # Files under _app/immutable have their version in their name.
        is_versioned = Path(path).parts[:2] == ("_app", "immutable")
        response.headers["cache-control"] = "public, max-age=31536000, immutable" if is_versioned else "no-cache"
        return response

    async def _index(self, scope: Any) -> Response:
        try:
            response = await super().get_response("index.html", scope)
        except HTTPException:
            return PlainTextResponse(NOT_BUILT, 503)
        response.headers["cache-control"] = "no-cache"
        return response
