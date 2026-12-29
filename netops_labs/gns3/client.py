"""Send requests to the GNS3 server."""

from __future__ import annotations

import os
import sys
from typing import Any, Callable, Dict, List, Optional

import requests

GNS3_DEFAULT = os.environ.get("GNS3_SERVER", "")
_API_SESSION: Optional[requests.Session] = None


def gns3_session() -> requests.Session:
    """Return a shared requests session so GNS3 API calls reuse HTTP connections."""
    global _API_SESSION
    if _API_SESSION is None:
        _API_SESSION = requests.Session()
        _API_SESSION.headers.update({"Accept": "application/json"})
    return _API_SESSION


def request_json(method: str, server_url: str, path: str, **kwargs) -> Any:
    """Send one request and return the decoded answer. Problems are raised as requests exceptions."""
    session = kwargs.pop("_session", None) or gns3_session()
    response = session.request(method, request_url(server_url, path), timeout=30, **kwargs)
    response.raise_for_status()
    return response.json() if response.text else None


def request_url(server_url: str, path: str) -> str:
    return f"{server_url.rstrip('/')}/{path.lstrip('/')}"


def explain_request_error(error: Exception) -> str:
    if isinstance(error, requests.HTTPError):
        try:
            reason = error.response.json()["message"]
        except (ValueError, KeyError, TypeError):
            reason = error.response.reason
        return f"GNS3 API returned HTTP {error.response.status_code}: {reason}"
    if isinstance(error, requests.RequestException):
        return f"Could not reach GNS3 server: {error}"
    return str(error)


def send_gns3_request(method: str, server_url: str, path: str, **kwargs) -> Any:
    """Send one request for the command line, which explains problems and stops if the server is unreachable."""
    url = request_url(server_url, path)
    try:
        return request_json(method, server_url, path, **kwargs)
    except requests.exceptions.ConnectionError as exc:
        print(f"Could not connect to the GNS3 API at {url}", file=sys.stderr)
        print(f"Test from this machine: curl {GNS3_DEFAULT}/v2/version", file=sys.stderr)
        raise SystemExit(2) from exc
    except requests.exceptions.Timeout as exc:
        print(f"Timed out connecting to the GNS3 API at {url}", file=sys.stderr)
        raise SystemExit(2) from exc
    except requests.HTTPError as exc:
        print(f"API call failed: {method} {url}", file=sys.stderr)
        print(exc.response.text, file=sys.stderr)
        raise


def create_project(server_url: str, name: str) -> Dict[str, Any]:
    return send_gns3_request("POST", server_url, "/v2/projects", json={"name": name})


def create_node(
    server_url: str, project_id: str, name: str, template: Dict[str, Any], x: int, y: int
) -> Dict[str, Any]:
    if template.get("create_mode") == "direct_vpcs":
        payload = {
            "name": name,
            "node_type": "vpcs",
            "compute_id": template.get("compute_id") or "local",
            "x": x,
            "y": y,
            "properties": {},
        }
        return send_gns3_request("POST", server_url, f"/v2/projects/{project_id}/nodes", json=payload)

    payload = {"name": name, "x": x, "y": y}
    return send_gns3_request(
        "POST", server_url, f"/v2/projects/{project_id}/templates/{template['template_id']}", json=payload
    )


def list_nodes(server_url: str, project_id: str) -> List[Dict[str, Any]]:
    return send_gns3_request("GET", server_url, f"/v2/projects/{project_id}/nodes")


def delete_node(server_url: str, project_id: str, node_id: str) -> None:
    """Remove a device and its cables. GNS3 stops it first."""
    send_gns3_request("DELETE", server_url, f"/v2/projects/{project_id}/nodes/{node_id}")


def upload_missing_image(server_url: str, name: str, content: Callable[[], bytes]) -> None:
    """Put a file in the server's QEMU images folder, unless one of that name is there."""

    def is_there() -> bool:
        images = send_gns3_request("GET", server_url, "/v2/compute/qemu/images")
        return any(image.get("filename") == name for image in images)

    if is_there():
        return
    try:
        send_gns3_request("POST", server_url, f"/v2/compute/qemu/images/{name}", data=content())
    except requests.HTTPError:
        # Two commands can send the same file at once, and then GNS3 refuses one of them.
        if not is_there():
            raise


def set_node_properties(server_url: str, project_id: str, node_id: str, properties: Dict[str, Any]) -> None:
    """Change settings of a stopped node, such as what is in its CD drive."""
    send_gns3_request("PUT", server_url, f"/v2/projects/{project_id}/nodes/{node_id}", json={"properties": properties})


def create_link(
    server_url: str,
    project_id: str,
    a_id: str,
    a_adapter: int,
    b_id: str,
    b_adapter: int,
    a_port: int = 0,
    b_port: int = 0,
) -> Dict[str, Any]:
    payload = {
        "nodes": [
            {"node_id": a_id, "adapter_number": a_adapter, "port_number": a_port},
            {"node_id": b_id, "adapter_number": b_adapter, "port_number": b_port},
        ]
    }
    return send_gns3_request("POST", server_url, f"/v2/projects/{project_id}/links", json=payload)


def start_node(server_url: str, project_id: str, node_id: str) -> None:
    send_gns3_request("POST", server_url, f"/v2/projects/{project_id}/nodes/{node_id}/start", json={})


def set_node_console_type(server_url: str, project_id: str, node_id: str, console_type: str) -> Dict[str, Any]:
    """Change the console type of a stopped node. The answer holds its new console port."""
    return send_gns3_request(
        "PUT", server_url, f"/v2/projects/{project_id}/nodes/{node_id}", json={"console_type": console_type}
    )


def delete_project(server_url: str, project_id: str) -> None:
    """Remove a project with all its devices. A project that is already gone is fine."""
    for method in ("DELETE", "GET"):
        try:
            request_json(method, server_url, f"/v2/projects/{project_id}")
        except requests.HTTPError as exc:
            if exc.response.status_code == 404:
                return
            raise
    raise RuntimeError("GNS3 accepted the request, but the project is still on the server.")


def read_node(server_url: str, project_id: str, node_id: str) -> Dict[str, Any]:
    return send_gns3_request("GET", server_url, f"/v2/projects/{project_id}/nodes/{node_id}")
