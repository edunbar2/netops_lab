"""A stand-in GNS3 server with device consoles, for tests that need no real lab."""

from __future__ import annotations

import itertools
import json
import re
import socketserver
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Dict, List, Optional

from tests.support.fake_screen import FakeScreen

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
            # A router that pings gets its replies.
            if b"ping " in data:
                self.request.sendall(b"\r\nSuccess rate is 100 percent (3/3)")
            self.request.sendall(self.server.prompt * _line_ends(data).count(b"\n"))
        typed = _line_ends(TELNET_NEGOTIATION.sub(b"", received)).replace(b"\x00", b"")
        # A bare connection is only the readiness check, so it is not recorded.
        if typed:
            # Blank lines depend on timing: they are sent until a prompt appears.
            lines = [line for line in typed.decode("utf-8", "replace").split("\n") if line]
            # Only Enter was pressed, to see whether the device still answers.
            if lines:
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


class NotFound(Exception):
    pass


class _ApiHandler(BaseHTTPRequestHandler):
    def log_message(self, *args: Any) -> None:
        pass

    def _reply(self, payload: Any, status: int = 200) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _handle(self) -> None:
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length)
        # An uploaded image or node file is sent as it is.
        body = raw if "/qemu/images/" in self.path or "/files/" in self.path else json.loads(raw or b"null")
        try:
            self._reply(self.server.gns3.respond(self.command, self.path, body))
        except NotFound:
            self._reply({"message": f"{self.path} doesn't exist", "status": 404}, status=404)

    do_GET = do_POST = do_PUT = do_DELETE = _handle


class FakeGns3Server:
    """Records requests and returns predictable identifiers."""

    def __init__(
        self,
        catalog: Dict[str, Any],
        with_consoles: bool = False,
        first_port: int = 0,
        open_console: Optional[Callable[[str, str], Any]] = None,
    ):
        """Listen on free ports, or on numbered ones when first_port is given.

        open_console gets a project id and device name, and returns a console server to use for that device.
        """
        self.catalog = catalog
        self.with_consoles = with_consoles or open_console is not None
        self._open_console = open_console or (
            lambda _project_id, name: FakeConsole(self._take_port(), f"\r\n{name}# ".encode())
        )
        self.requests: List[Dict[str, Any]] = []
        self.consoles: Dict[str, FakeConsole] = {}
        self._next_port = first_port
        self._numbers = itertools.count(1)
        self._project_numbers = itertools.count(1)
        self._projects: List[Dict[str, Any]] = []
        self._nodes: List[Dict[str, Any]] = []
        self.images: Dict[str, bytes] = {}
        # Devices that GNS3 would have removed and made again, because their project's variables changed.
        self.recreated: List[str] = []
        # Set to give every new device an IOL number: called with the project id and device name.
        self.device_number: Optional[Callable[[str, str], int]] = None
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
        if method == "GET" and path == "/v2/compute/qemu/images":
            return [{"filename": name} for name in self.images]
        if method == "POST" and path.startswith("/v2/compute/qemu/images/"):
            self.images[path.rsplit("/", 1)[1]] = body
            return {}
        if method == "GET" and path == "/v2/projects":
            return self._projects
        project_id = path.split("/")[3] if path.startswith("/v2/projects/") else ""
        if project_id and project_id not in {project["project_id"] for project in self._projects}:
            raise NotFound
        if method == "DELETE" and path == f"/v2/projects/{project_id}":
            self._projects = [project for project in self._projects if project["project_id"] != project_id]
            self._nodes = [node for node in self._nodes if node["project_id"] != project_id]
            return None
        if method == "DELETE" and "/nodes/" in path:
            self._nodes.remove(self._find_node(path))
            return None
        if method == "GET" and path.endswith("/nodes"):
            return [node for node in self._nodes if node["project_id"] == project_id]
        if method == "GET" and "/nodes/" in path:
            return self._find_node(path)
        if method == "GET":
            return {}
        if method == "PUT" and path == f"/v2/projects/{project_id}":
            project = next(p for p in self._projects if p["project_id"] == project_id)
            if "variables" in body and body["variables"] != project.get("variables"):
                self.recreated += [node["name"] for node in self._nodes if node["project_id"] == project_id]
            project.update(body)
            return project
        if method == "PUT":
            node = self._find_node(path)
            if "console_type" not in body:
                node.update(body)
                return node
            node.update(body, console=node["console"] + 900)
            if body.get("console_type") == "vnc" and self.with_consoles:
                # Port 0: the system picks a free port, so a fixed number
                # cannot clash with a socket that is already open.
                self.consoles[node["name"]] = FakeScreen(0)
                node["console"] = self.consoles[node["name"]].port
            return node
        if method == "POST" and path == "/v2/projects":
            self._projects.append(
                {"project_id": f"project-{next(self._project_numbers)}", "name": body["name"], "status": "opened"}
            )
            return self._projects[-1]
        if method == "POST" and path.endswith("/links"):
            return {"link_id": f"link-{next(self._numbers)}"}
        if method == "POST" and ("/templates/" in path or path.endswith("/nodes")):
            return self._node(project_id, body["name"])
        return {}

    def _find_node(self, path: str) -> Dict[str, Any]:
        for node in self._nodes:
            if path.endswith(f"/nodes/{node['node_id']}"):
                return node
        raise NotFound

    def _node(self, project_id: str, name: str) -> Dict[str, Any]:
        number = next(self._numbers)
        console_port = 5000 + number
        if self.with_consoles:
            self.consoles[name] = self._open_console(project_id, name)
            console_port = self.consoles[name].port
        node = {
            "node_id": f"node-{number}",
            "project_id": project_id,
            "name": name,
            "console": console_port,
            "console_host": "0.0.0.0",
            "console_type": "telnet",
            "status": "stopped",
        }
        self._nodes.append(node)
        if self.device_number:
            number = self.device_number(project_id, name)
            node.update(node_type="iou", compute_id="local", properties={"application_id": number})
        return node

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
