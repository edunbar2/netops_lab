"""Send one request to the GNS3 server."""

from __future__ import annotations

import json
from typing import Any
from urllib.request import Request, urlopen


def request_json(server: str, method: str, path: str) -> Any:
    request = Request(server + path, method=method)
    request.add_header("Content-Type", "application/json")
    with urlopen(request, timeout=30) as response:
        body = response.read().decode("utf-8", errors="replace")
        return json.loads(body) if body.strip() else {}
