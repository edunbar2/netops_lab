"""Build labs in the background, and remove them from the server again."""

from __future__ import annotations

import shutil
import threading
import traceback
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from netops_labs.cli import apply_settings, build_parser, resolve_node_actions
from netops_labs.gns3.client import delete_project, explain_request_error, request_json
from netops_labs.gns3.servers import Gns3Server, ServerList
from netops_labs.labs.builder import build_project, rebuild_device
from netops_labs.labs.config_rendering import create_template_environment, resolve_template_dirs
from netops_labs.labs.faults import render_start_and_finish
from netops_labs.labs.progress import ProgressReporter
from netops_labs.learning.store import BUILDING, FAILED, READY, REMOVED, LearningStore

PROJECT_PREFIX = "NetOpsLabs"
# How long to wait before a project that could not be deleted is tried again: twice as long each time, up to the limit.
FIRST_RETRY_SECONDS = 5.0
LONGEST_RETRY_SECONDS = 300.0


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
        # Called with a session's id and the devices that have just been set up, from the thread that did it.
        self.when_ready: Callable[[str, List[str]], None] = lambda session_id, devices: None
        # Called with a session's id when a device has been put back to a checkpoint, also from another thread.
        self.when_put_back: Callable[[str], None] = lambda session_id: None
        self._start_lock = threading.Lock()
        # The one device that is being started over or put back, by session.
        self._resetting: Dict[str, str] = {}
        # Projects that a thread is deleting now.
        self._removing: Set[str] = set()
        self._removing_lock = threading.Lock()
        self._closing = threading.Event()
        for session in store.current_sessions():
            if session["status"] == BUILDING:
                problem = "NetOps Labs was restarted while it was building this lab."
                store.update_session(session["id"], status=FAILED, problems=[problem])

    def resume_removals(self) -> None:
        """Delete the projects of closed labs that are still on a server, each in a thread of its own."""
        self._closing.clear()
        for removal in self.store.removals():
            self._delete_in_background(removal["project_id"], removal["server_id"])

    def stop_removals(self) -> None:
        """Stop trying. What is left is taken up again when the site next starts."""
        self._closing.set()

    def _delete_in_background(self, project_id: str, server_id: str) -> None:
        with self._removing_lock:
            if project_id in self._removing:
                return
            self._removing.add(project_id)
        threading.Thread(target=self._delete, args=(project_id, server_id), daemon=True).start()

    def _delete(self, project_id: str, server_id: str) -> None:
        """Delete one project, trying again until the server has done it."""
        wait = FIRST_RETRY_SECONDS
        try:
            while not self._closing.is_set():
                try:
                    delete_project(self.servers.get(server_id).url, project_id)
                except KeyError:
                    # The server was taken out of the settings. It may be back after a restart.
                    print(f"Project {project_id} is still on '{server_id}', which is not in the settings.", flush=True)
                    return
                except Exception as exc:
                    print(
                        f"Project {project_id} is still on the server. {explain_request_error(exc)}"
                        f" Trying again in {wait:.0f} s.",
                        flush=True,
                    )
                else:
                    self.store.forget_removal(project_id)
                    return
                self._closing.wait(wait)
                wait = min(wait * 2, LONGEST_RETRY_SECONDS)
        finally:
            with self._removing_lock:
                self._removing.discard(project_id)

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

    def resetting(self, session_id: str) -> str:
        """Return the device that is being started over or put back, or nothing."""
        return self._resetting.get(session_id, "")

    def reset(self, session_id: str) -> None:
        """Start the whole lab over. Notes, the mode and the hints already opened stay."""
        with self._start_lock:
            session = self.store.session(session_id)
            self._require_idle(session, (READY, FAILED))
            server = self._server_of(session)
            # From here on, this counts as building, so a second reset is refused.
            self.store.update_session(session_id, status=BUILDING)
        if session["project_id"]:
            try:
                delete_project(server.url, session["project_id"])
            except Exception as exc:
                self.store.update_session(session_id, only_if_status=BUILDING, status=session["status"])
                raise LabError(f"The lab could not be removed. {explain_request_error(exc)}") from exc
        fresh = {"project_id": None, "nodes": {}, "problems": [], "step": 0}
        if not self.store.update_session(session_id, only_if_status=BUILDING, **fresh):
            return
        self._remove_files(session_id)
        self.store.forget_checks(session_id)
        self._device_states[session_id] = {}
        session = self.store.session(session_id)
        threading.Thread(target=self._build, args=(session, server), daemon=True).start()

    def reset_device(self, session_id: str, device: str, settings: Optional[str] = None) -> None:
        """Start one device of a running lab over. The other devices keep what was done to them.

        With settings, such as those of a checkpoint, the new device gets these instead of the lab's own.
        """
        with self._start_lock:
            session = self.store.session(session_id)
            self._require_idle(session, (READY,))
            if device not in session["nodes"]:
                raise LabError(f"This lab has no device called {device}.")
            server = self._server_of(session)
            self._resetting[session_id] = device
            if settings is None:
                self.store.forget_first_settings(session_id, device)
            # Kept until the device is ready, so that a restart of the site does not forget it.
            problems = [*_without_device(session["problems"], device), _unfinished_reset(device, settings is not None)]
            self.store.update_session(session_id, problems=problems)
        self._device_states.setdefault(session_id, {})[device] = "creating"
        threading.Thread(target=self._rebuild, args=(session_id, device, server, settings), daemon=True).start()

    def _require_idle(self, session: Dict[str, Any], allowed: tuple) -> None:
        if self.resetting(session["id"]):
            raise LabError(f"{self.resetting(session['id'])} is still being set up. Wait for it to finish.")
        if session["status"] not in allowed:
            raise LabError("This lab can't be started over now.")

    def _server_of(self, session: Dict[str, Any]) -> Gns3Server:
        try:
            return self.servers.get(session["server_id"])
        except KeyError as exc:
            raise LabError(
                f"This lab runs on the server '{session['server_id']}', which is no longer in the settings."
            ) from exc

    def _rebuild(self, session_id: str, device: str, server: Gns3Server, settings: Optional[str]) -> None:
        session = self.store.session(session_id)
        node_ids = dict(session["nodes"])
        progress = DeviceProgress(self, session_id, server)
        found: list = []
        try:
            args, template_environment = self._arguments(session, server)
            found = rebuild_device(
                args,
                self.catalog,
                template_environment,
                self.catalog["scenarios"][session["lab_id"]],
                session["project_id"],
                node_ids,
                device,
                progress,
                settings,
            )
        except LabRemoved:
            self._resetting.pop(session_id, None)
            return
        except (Exception, SystemExit) as exc:
            traceback.print_exc()
            reason = "GNS3 stopped answering." if isinstance(exc, SystemExit) else explain_request_error(exc)
            what = "started over" if settings is None else "put back"
            found = [f"{device}: it could not be {what}. {reason} Try again."]
        if settings is not None:
            self.when_put_back(session_id)
        try:
            current = self.store.session(session_id)["problems"]
            problems = [*_without_device(current, device), *found]
            self.store.update_session(session_id, only_if_status=READY, nodes=node_ids, problems=problems)
        except KeyError:
            pass
        finally:
            # Only now, so that whoever sees the device ready also sees what went wrong with it.
            states = self._device_states.get(session_id)
            if states is not None:
                states[device] = "problem" if found else "ready"
            self._resetting.pop(session_id, None)
        if not found and settings is None:
            self.when_ready(session_id, [device])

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
            if not self._is_building(session_id):
                # The learner cancelled, so requests about the removed project fail.
                return
            traceback.print_exc()
            problem = explain_request_error(exc)
        else:
            nodes = {name: node["node_id"] for name, node in lab.nodes.items()}
            # Some devices get no config typed in, such as the ASAv. Nothing else will mark them.
            states = self._device_states.get(session_id, {})
            for name in nodes:
                if states.get(name) != "problem":
                    states[name] = "ready"
            if self.store.update_session(
                session_id, only_if_status=BUILDING, status=READY, nodes=nodes, problems=lab.problems
            ):
                self.when_ready(session_id, list(nodes))
            return
        self.store.update_session(session_id, only_if_status=BUILDING, status=FAILED, problems=[problem])

    def _is_building(self, session_id: str) -> bool:
        try:
            return self.store.session(session_id)["status"] == BUILDING
        except KeyError:
            return False  # Discarded.

    def _build_on(self, session: Dict[str, Any], server: Gns3Server) -> Any:
        lab_id = session["lab_id"]
        args, template_environment = self._arguments(session, server)
        progress = SessionProgress(self, session["id"], server)
        return build_project(
            args, self.catalog, template_environment, lab_id, self.catalog["scenarios"][lab_id], progress
        )

    def start_and_finish(self, session: Dict[str, Any]) -> Dict[str, Tuple[str, str]]:
        """Return what the builder makes for each device: its settings at the start and in the finished lab."""
        args, template_environment = self._arguments(session, self._server_of(session))
        lab = self.catalog["scenarios"][session["lab_id"]]
        topology = self.catalog["topologies"][lab["topology"]]
        start, finished = render_start_and_finish(template_environment, topology, lab, args.host_type)
        return {device: (start[device], finished[device]) for device in start}

    def _arguments(self, session: Dict[str, Any], server: Gns3Server) -> Any:
        """Return the generator's options for this session, and its config templates."""
        lab_id = session["lab_id"]
        name = f"{self.project_prefix}_{lab_id}_{session['id'][:8]}"
        args = build_parser().parse_args(
            ["--scenario", lab_id, "--server", server.url, "--name", name, "--out", str(self.files_dir)]
        )
        apply_settings(args, self.settings)
        resolve_node_actions(args)
        return args, create_template_environment(resolve_template_dirs(args, self.catalog))

    def discard(self, session_id: str) -> None:
        """Take the lab off its server and keep nothing about it."""
        self.remove(session_id)
        self.store.forget_session(session_id)

    def remove(self, session_id: str, **result: Any) -> None:
        """Close the session with its notes and result, and have the lab deleted from its server.

        The project is deleted in the background, so the learner does not wait for it.
        """
        session = self.store.session(session_id)
        if session["status"] == REMOVED:
            return
        server = self._server_of(session)
        if session["status"] == BUILDING:
            # From here on, the build stops by itself and removes a project that it is just creating.
            self.store.update_session(session_id, only_if_status=BUILDING, status=FAILED)
        self.store.close_session(session_id, **result)
        self._device_states.pop(session_id, None)
        self.store.forget_checks(session_id)
        self.store.forget_checkpoints(session_id)
        self._remove_files(session_id)
        # Read again, because a build may have recorded its project just now.
        project_id = self.store.session(session_id)["project_id"]
        if project_id:
            self._delete_in_background(project_id, server.id)

    def _remove_files(self, session_id: str) -> None:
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


class DeviceProgress(SessionProgress):
    """Record how far one device of a running lab is, and stop once the lab is closed."""

    def device(self, name: str, state: str) -> None:
        states = self.runner._device_states.get(self.session_id)
        if states is None or self.runner.store.session(self.session_id)["status"] != READY:
            raise LabRemoved
        # The end is recorded by the runner, after it has saved what went wrong.
        if state not in ("ready", "problem"):
            states[name] = state


def _unfinished_reset(device: str, to_checkpoint: bool) -> str:
    if to_checkpoint:
        return f"{device}: putting it back did not finish. Put it back again, or start it over."
    return f"{device}: starting it over did not finish. Start it over again."


def _without_device(problems: list, device: str) -> list:
    """Drop what was said about a device before it was replaced."""
    return [problem for problem in problems if not problem.startswith((f"{device}:", f"{device} rejected "))]
