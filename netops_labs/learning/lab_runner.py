"""Build labs in the background, and remove them from the server again."""

from __future__ import annotations

import shutil
import threading
import traceback
from pathlib import Path
from typing import Any, Dict

from netops_labs.cli import apply_settings, build_parser, resolve_node_actions
from netops_labs.gns3.client import delete_project, explain_request_error, request_json
from netops_labs.gns3.servers import Gns3Server, ServerList
from netops_labs.labs.builder import build_project
from netops_labs.labs.config_rendering import create_template_environment, resolve_template_dirs
from netops_labs.labs.progress import ProgressReporter
from netops_labs.learning.store import BUILDING, FAILED, READY, REMOVED, LearningStore

PROJECT_PREFIX = "NetOpsLabs"


class LabError(Exception):
    """Something the learner should read."""


class LabRemoved(Exception):
    """The learner gave up on a lab that was still being built."""


class LabRunner:
    def __init__(
        self,
        catalog: Dict[str, Any],
        servers: ServerList,
        store: LearningStore,
        settings: Dict[str, Any],
        files_dir: Path,
        instance: str = "",
    ):
        self.catalog = catalog
        self.servers = servers
        self.store = store
        self.settings = settings
        self.files_dir = files_dir
        # Sites that share a GNS3 server can tell their labs apart by this.
        self.project_prefix = f"{PROJECT_PREFIX}_{instance}" if instance else PROJECT_PREFIX
        self._device_states: Dict[str, Dict[str, str]] = {}
        self._start_lock = threading.Lock()
        for session in store.current_sessions():
            if session["status"] == BUILDING:
                problem = "NetOps Labs was restarted while it was building this lab."
                store.update_session(session["id"], status=FAILED, problems=[problem])

    def device_states(self, session: Dict[str, Any]) -> Dict[str, str]:
        """Return how far each device is. After a restart, only what the session says is known."""
        nodes = self.catalog["topologies"][self.catalog["scenarios"][session["lab_id"]]["topology"]]["nodes"]
        known = self._device_states.get(session["id"], {})
        return {name: known.get(name, "ready" if session["status"] == READY else "waiting") for name in nodes}

    def start(self, lab_id: str, mode: str) -> Dict[str, Any]:
        """Start building a lab. If the learner already has this lab, return that one."""
        with self._start_lock:
            for session in self.store.current_sessions():
                if session["lab_id"] == lab_id:
                    return session
            try:
                server = self.servers.choose()
                request_json("GET", server.url, "/v2/version")
            except LookupError as exc:
                raise LabError(str(exc)) from exc
            except Exception as exc:
                raise LabError(explain_request_error(exc)) from exc
            session = self.store.add_session(lab_id, server.id, mode)
        self._device_states[session["id"]] = {}
        threading.Thread(target=self._build, args=(session, server), daemon=True).start()
        return session

    def _build(self, session: Dict[str, Any], server: Gns3Server) -> None:
        session_id = session["id"]
        problem = ""
        try:
            lab = self._build_on(session, server)
        except LabRemoved:
            return
        except SystemExit as exc:
            # The generator stops with a message, or prints one and stops with a number.
            problem = exc.code if isinstance(exc.code, str) else "GNS3 stopped answering while the lab was built."
        except Exception as exc:
            if self.store.session(session_id)["status"] != BUILDING:
                # The learner cancelled, so requests about the removed project fail.
                return
            traceback.print_exc()
            problem = explain_request_error(exc)
        else:
            nodes = {name: node["node_id"] for name, node in lab.nodes.items()}
            self.store.update_session(
                session_id, only_if_status=BUILDING, status=READY, nodes=nodes, problems=lab.problems
            )
            return
        self.store.update_session(session_id, only_if_status=BUILDING, status=FAILED, problems=[problem])

    def _build_on(self, session: Dict[str, Any], server: Gns3Server) -> Any:
        lab_id = session["lab_id"]
        name = f"{self.project_prefix}_{lab_id}_{session['id'][:8]}"
        args = build_parser().parse_args(
            ["--scenario", lab_id, "--server", server.url, "--name", name, "--out", str(self.files_dir)]
        )
        apply_settings(args, self.settings)
        resolve_node_actions(args)
        template_environment = create_template_environment(resolve_template_dirs(args, self.catalog))
        progress = SessionProgress(self, session["id"], server)
        return build_project(
            args, self.catalog, template_environment, lab_id, self.catalog["scenarios"][lab_id], progress
        )

    def discard(self, session_id: str) -> None:
        """Delete the lab from its server and keep nothing about it."""
        self.remove(session_id)
        self.store.forget_session(session_id)

    def remove(self, session_id: str, **result: Any) -> None:
        """Delete the lab from its server, then close the session with its notes and result."""
        session = self.store.session(session_id)
        if session["status"] == REMOVED:
            return
        try:
            server = self.servers.get(session["server_id"])
        except KeyError as exc:
            raise LabError(
                f"This lab runs on the server '{session['server_id']}', which is no longer in the settings."
            ) from exc
        if session["status"] == BUILDING:
            # From here on, the build stops by itself and removes a project that it is just creating.
            self.store.update_session(session_id, only_if_status=BUILDING, status=FAILED)
            session = self.store.session(session_id)
        if session["project_id"]:
            try:
                delete_project(server.url, session["project_id"])
            except Exception as exc:
                raise LabError(f"The lab is still on the server. {explain_request_error(exc)}") from exc
        self.store.update_session(session_id, status=REMOVED, **result)
        self._device_states.pop(session_id, None)
        for folder in self.files_dir.glob(f"{PROJECT_PREFIX}_*_{session_id[:8]}"):
            shutil.rmtree(folder, ignore_errors=True)


class SessionProgress(ProgressReporter):
    """Record progress for the site, and stop the build once its session is closed."""

    def __init__(self, runner: LabRunner, session_id: str, server: Gns3Server):
        super().__init__(1)
        self.runner = runner
        self.session_id = session_id
        self.server = server

    def project_created(self, project_id: str) -> None:
        if not self.runner.store.update_session(self.session_id, only_if_status=BUILDING, project_id=project_id):
            delete_project(self.server.url, project_id)
            raise LabRemoved

    def device(self, name: str, state: str) -> None:
        states = self.runner._device_states.get(self.session_id)
        if states is None or self.runner.store.session(self.session_id)["status"] != BUILDING:
            raise LabRemoved
        states[name] = state
