"""Let commands that run at the same time, also on different computers, share one GNS3 server.

The server is all they have in common, so each command says on its project that it is still there: it
changes a sign on the project every few seconds. A project whose sign stops changing was left behind.
The sign also says whether a lab is waiting for memory or has been allowed to start its devices.

The sign is the address in the project's "supplier" field, which GNS3 only stores. It must not be a
project variable: GNS3 2.2 removes and recreates every Docker device when the variables change.
"""

from __future__ import annotations

import threading
import time
from typing import Any, Dict, Iterable, List, Optional, Tuple

import requests

from netops_labs.gns3.client import request_json
from netops_labs.labs.progress import ProgressReporter

SIGN_PREFIX = "netops-in-use:"
WAITING, STARTED = "waiting", "started"
SECONDS_BETWEEN_SIGNS = 10
# A project whose sign stays the same this long has nobody behind it any more.
SECONDS_WITHOUT_SIGN = 35
SECONDS_BETWEEN_LOOKS = 5
# Longer than any lab takes. A server that stays full is full for another reason.
SECONDS_FOR_MEMORY = 1800
# For devices for which GNS3 doesn't say it, such as Alpine containers.
MEGABYTES_OF_A_SMALL_DEVICE = 128


class ServerFull(RuntimeError):
    """The server did not get enough free memory for a lab's devices."""


def sign_of(project: Dict[str, Any]) -> Optional[str]:
    """Return what a command last said on this project, if one did."""
    address = str((project.get("supplier") or {}).get("url", ""))
    return address[len(SIGN_PREFIX) :] if address.startswith(SIGN_PREFIX) else None


class Sign:
    """Keeps saying that a project is in use, until it is stopped."""

    def __init__(self, server_url: str, project_id: str):
        self.path = f"/v2/projects/{project_id}"
        self.server_url = server_url
        self.state = WAITING
        self._count = 0
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self.show()
        threading.Thread(target=self._keep_showing, daemon=True).start()

    def show(self, state: str = "") -> None:
        with self._lock:
            self.state = state or self.state
            self._count += 1
            value = f"{self.state}:{self._count}"
            try:
                # GNS3 expects a logo too, when it tidies up a project.
                body = {"supplier": {"logo": "", "url": SIGN_PREFIX + value}}
                request_json("PUT", self.server_url, self.path, json=body)
            except (requests.RequestException, ValueError):
                pass  # The next one may get through. A sign is not a reason to stop the work.

    def _keep_showing(self) -> None:
        while not self._stop.wait(SECONDS_BETWEEN_SIGNS):
            self.show()

    def stop(self) -> None:
        self._stop.set()


def abandoned(server_url: str, projects: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Return those of the projects that no command is using. This takes a while, if there are any."""
    before = {project["project_id"]: sign_of(project) for project in projects}
    if not before:
        return []
    print(f"Looking whether {len(before)} project(s) are still in use", flush=True)
    time.sleep(SECONDS_WITHOUT_SIGN)
    return [
        project
        for project in request_json("GET", server_url, "/v2/projects")
        if project["project_id"] in before and sign_of(project) == before[project["project_id"]]
    ]


def _memory_not_yet_used(server_url: str, project_id: str) -> int:
    """Return how many bytes the devices of a project that are not running yet can take."""
    nodes = request_json("GET", server_url, f"/v2/projects/{project_id}/nodes")
    return sum(
        (node.get("properties") or {}).get("ram") or MEGABYTES_OF_A_SMALL_DEVICE
        for node in nodes
        if node.get("status") != "started"
    ) * (1024 * 1024)


def _fits(server_url: str, needed: int, memory_limit: int) -> bool:
    """Return whether the server stays below the limit with this much more. True if it doesn't say."""
    servers = request_json("GET", server_url, "/v2/statistics") or []
    try:
        return all(
            (s := entry["statistics"])["memory_total"] - s["memory_free"] + needed
            <= s["memory_total"] * memory_limit / 100
            for entry in servers
        )
    except (KeyError, TypeError, ValueError):
        return True


class _Others:
    """The labs of other commands that go before this one."""

    def __init__(self, server_url: str, project_id: str):
        self.server_url = server_url
        self.project_id = project_id
        self._signs: Dict[str, Tuple[str, float]] = {}

    def ahead(self) -> List[str]:
        """Return the projects that may start devices before this one, or are running."""
        now = time.monotonic()
        ahead = []
        for project in request_json("GET", self.server_url, "/v2/projects"):
            key, sign = project["project_id"], sign_of(project)
            if key == self.project_id or sign is None or project.get("status") != "opened":
                continue
            if self._signs.get(key, ("", 0.0))[0] != sign:
                self._signs[key] = (sign, now)
            alive = now - self._signs[key][1] < SECONDS_WITHOUT_SIGN
            # Of those that wait, the one with the lowest id goes first, so that not all wait for each other.
            if alive and (sign.startswith(STARTED) or key < self.project_id):
                ahead.append(key)
        return ahead


def wait_for_memory(server_url: str, project_id: str, memory_limit: int) -> None:
    """Wait until the server has memory for this lab's devices and for those of the labs ahead of it.

    A lab with no other one ahead starts, as a lab that runs alone always has.
    """
    others = _Others(server_url, project_id)
    deadline = time.monotonic() + SECONDS_FOR_MEMORY
    announced = False
    while True:
        try:
            ahead = others.ahead()
            needed = sum(_memory_not_yet_used(server_url, key) for key in [project_id, *ahead])
            if not ahead or _fits(server_url, needed, memory_limit):
                return
        except requests.HTTPError as exc:
            if exc.response.status_code not in (403, 404):  # A project was removed while we looked.
                raise
        if time.monotonic() >= deadline:
            raise ServerFull(f"The GNS3 server did not get below {memory_limit}% of its memory for this lab.")
        if not announced:
            print("Waiting for memory on the GNS3 server, which other labs are using", flush=True)
            announced = True
        time.sleep(SECONDS_BETWEEN_LOOKS)


class SharedProgress(ProgressReporter):
    """For a command that builds a lab while others may do the same."""

    def __init__(self, server_url: str, memory_limit: Optional[int] = None):
        super().__init__(1)
        self.server_url = server_url
        self.memory_limit = memory_limit
        self.project_id = ""
        self._sign: Optional[Sign] = None

    def project_created(self, project_id: str) -> None:
        self.project_id = project_id
        self._sign = Sign(self.server_url, project_id)

    def before_start(self) -> None:
        if self._sign and self.memory_limit is not None:
            wait_for_memory(self.server_url, self.project_id, self.memory_limit)
            self._sign.show(STARTED)

    def close(self) -> None:
        """Call this when the lab is removed, or left to whoever wants it."""
        if self._sign:
            self._sign.stop()
