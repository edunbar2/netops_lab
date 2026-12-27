"""A stand-in GNS3 server with device consoles, for tests that need no real lab."""

from __future__ import annotations

import itertools
import json
import re
import socketserver
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional

HOST = "127.0.0.1"
TELNET_NEGOTIATION = re.compile(rb"\xff[\xfb-\xfe].|\xff\xfa.*?\xff\xf0", re.DOTALL)


def _line_ends(typed: bytes) -> bytes:
    """Cisco lines end with a carriage return and a line feed, Linux lines with a carriage return."""
    return typed.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


class _ConsoleHandler(socketserver.BaseRequestHandler):
    """Answers every line with a privileged prompt and records what was typed."""

    def handle(self) -> None:
        received = b""
        self.request.sendall(self.server.prompt)
        while True:
            try:
                data = self.request.recv(4096)
            except OSError:
                break
            if not data:
                break
            received += data
            self.request.sendall(self.server.prompt * _line_ends(data).count(b"\n"))
        typed = _line_ends(TELNET_NEGOTIATION.sub(b"", received)).replace(b"\x00", b"")
        # A bare connection is only the readiness check, so it is not recorded.
        if typed:
            # Blank lines depend on timing: they are sent until a prompt appears.
            lines = [line for line in typed.decode("utf-8", "replace").split("\n") if line]
            self.server.sessions.append(lines)
        self.server.idle.set()


class FakeConsole(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, port: int = 0, prompt: bytes = b"\r\nDEVICE# "):
        super().__init__((HOST, port), _ConsoleHandler)
        self.prompt = prompt
        self.sessions: List[List[str]] = []
        self.idle = threading.Event()
        threading.Thread(target=self.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    @property
    def port(self) -> int:
        return self.server_address[1]


class _ApiHandler(BaseHTTPRequestHandler):
    def log_message(self, *args: Any) -> None:
        pass

    def _reply(self, payload: Any) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _handle(self) -> None:
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length) or b"null")
        self._reply(self.server.gns3.respond(self.command, self.path, body))

    do_GET = do_POST = do_PUT = do_DELETE = _handle


class FakeGns3Server:
    """Records requests and returns predictable identifiers."""

    def __init__(self, catalog: Dict[str, Any], with_consoles: bool = False, first_port: int = 0):
        """Listen on free ports, or on numbered ones when first_port is given."""
        self.catalog = catalog
        self.with_consoles = with_consoles
        self.requests: List[Dict[str, Any]] = []
        self.consoles: Dict[str, FakeConsole] = {}
        self._next_port = first_port
        self._numbers = itertools.count(1)
        self._projects: List[Dict[str, Any]] = []
        self._nodes: List[Dict[str, Any]] = []
        self._http = ThreadingHTTPServer((HOST, self._take_port()), _ApiHandler)
        self._http.gns3 = self
        threading.Thread(target=self._http.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    def __enter__(self) -> "FakeGns3Server":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    def _take_port(self) -> int:
        port = self._next_port
        if port:
            self._next_port += 1
        return port

    @property
    def url(self) -> str:
        return f"http://{HOST}:{self._http.server_port}"

    def close(self) -> None:
        for server in [self._http, *self.consoles.values()]:
            server.shutdown()
            server.server_close()

    def respond(self, method: str, path: str, body: Optional[Dict[str, Any]]) -> Any:
        self.requests.append({"method": method, "path": path, "body": body})
        if method == "GET" and path == "/v2/version":
            return {"version": "2.2.0"}
        if method == "GET" and path == "/v2/templates":
            return [self._template(key, item) for key, item in self.catalog["templates"].items()]
        if method == "GET" and path == "/v2/projects":
            return self._projects
        if method == "GET" and path.endswith("/nodes"):
            return self._nodes
        if method == "GET":
            return {}
        if method == "PUT":
            node = next(node for node in self._nodes if path.endswith(f"/nodes/{node['node_id']}"))
            node.update(body, console=node["console"] + 900)
            return node
        if method == "POST" and path == "/v2/projects":
            self._projects.append({"project_id": "project-1", "name": body["name"], "status": "opened"})
            return self._projects[-1]
        if method == "POST" and path.endswith("/links"):
            return {"link_id": f"link-{next(self._numbers)}"}
        if method == "POST" and ("/templates/" in path or path.endswith("/nodes")):
            return self._node(body["name"])
        return {}

    def _node(self, name: str) -> Dict[str, Any]:
        number = next(self._numbers)
        console_port = 5000 + number
        if self.with_consoles:
            self.consoles[name] = FakeConsole(self._take_port())
            console_port = self.consoles[name].port
        self._nodes.append(
            {
                "node_id": f"node-{number}",
                "name": name,
                "console": console_port,
                "console_host": "0.0.0.0",
                "console_type": "telnet",
                "status": "stopped",
            }
        )
        return self._nodes[-1]

    @staticmethod
    def _template(key: str, template: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "template_id": template.get("template_id", key),
            "name": template.get("name", key),
            "template_type": template.get("template_type", "qemu"),
            "adapters": 64,
            "ethernet_adapters": 64,
            "serial_adapters": 0,
        }
