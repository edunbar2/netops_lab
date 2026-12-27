"""Only answer requests that come from the site itself.

The site has no login yet. Without this check, any page open in the learner's browser
could type into device consoles or remove labs.
"""

from __future__ import annotations

from typing import Any, Iterable
from urllib.parse import urlsplit

LOCAL_NAMES = ("localhost", "127.0.0.1", "::1")
# Kubernetes asks for this by the address of the pod, which nobody types in a browser.
HEALTH_PATH = "/health"


class RequestGuard:
    def __init__(self, app: Any, allowed_hosts: Iterable[str]):
        self.app = app
        self.allowed_hosts = {host.lower() for host in (*LOCAL_NAMES, *allowed_hosts)}

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] == "lifespan" or scope["path"] == HEALTH_PATH or self._is_from_the_site(scope):
            await self.app(scope, receive, send)
        elif scope["type"] == "websocket":
            await receive()
            await send({"type": "websocket.close", "code": 1008})
        else:
            body = b"This address is not allowed. Start the site with --allowed-host and the name you use for it."
            await send({"type": "http.response.start", "status": 403, "headers": [(b"content-type", b"text/plain")]})
            await send({"type": "http.response.body", "body": body})

    def _is_from_the_site(self, scope: Any) -> bool:
        headers = {name.decode("latin-1"): value.decode("latin-1") for name, value in scope["headers"]}
        host = headers.get("host", "")
        try:
            if (urlsplit(f"//{host}").hostname or "") not in self.allowed_hosts:
                return False
            # Browsers name the page that sends a request. Other programs leave this out.
            return "origin" not in headers or urlsplit(headers["origin"]).netloc.lower() == host.lower()
        except ValueError:
            return False
