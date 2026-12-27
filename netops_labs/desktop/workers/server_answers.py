"""Send GNS3 requests from the desktop window, where problems are shown instead of raised."""

from __future__ import annotations

from typing import Any, Dict

import requests

from netops_labs.gns3.client import request_json


def explain_request_error(error: Exception) -> str:
    if isinstance(error, requests.HTTPError):
        return f"GNS3 API returned HTTP {error.response.status_code}: {error.response.reason}"
    if isinstance(error, requests.RequestException):
        return f"Could not reach GNS3 server: {error}"
    return str(error)


def answer_or_error(method: str, server: str, path: str) -> Dict[str, Any]:
    """Return the server's answer, or {"error": ...} so one failing node does not stop the rest."""
    try:
        return request_json(method, server, path) or {}
    except Exception as exc:
        return {"error": explain_request_error(exc)}
