"""Send GNS3 requests from the desktop window, where problems are shown instead of raised."""

from __future__ import annotations

from typing import Any, Dict

from netops_labs.gns3.client import explain_request_error, request_json


def answer_or_error(method: str, server: str, path: str) -> Dict[str, Any]:
    """Return the server's answer, or {"error": ...} so one failing node does not stop the rest."""
    try:
        return request_json(method, server, path) or {}
    except Exception as exc:
        return {"error": explain_request_error(exc)}
