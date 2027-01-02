"""Try labs side by side on a GNS3 server, each in a process of its own.

A lab that is stopped, or whose parent is gone, removes its own project. The parent never starts a lab while
another one is still being created. Commands don't have to know of each other: see netops_labs/labs/sharing.py.
"""

from __future__ import annotations

import _thread
import argparse
import contextlib
import multiprocessing
import signal
import sys
import threading
import time
import traceback
import uuid
from multiprocessing.connection import Connection
from multiprocessing.connection import wait as wait_for_any
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Tuple

import requests

from netops_labs.cli import apply_settings, resolve_node_actions
from netops_labs.cli import build_parser as build_generator_parser
from netops_labs.gns3.client import delete_project, explain_request_error, request_json
from netops_labs.gns3.interfaces import resolve_node_template_key
from netops_labs.labs.config_rendering import create_template_environment, resolve_template_dirs
from netops_labs.labs.trial import BUILDING, REMOVING, STARTING, LabNotTested, TrialFailed, try_lab
from netops_labs.settings import load_app_config

PROJECT_PREFIX = "NetOpsLabsTrial"
SECONDS_BETWEEN_LOOKS = 5
# How long the labs of a stopped run get to remove their projects.
SECONDS_TO_CLEAN_UP = 120
# For devices whose template doesn't say it, such as Alpine containers.
MEGABYTES_OF_A_SMALL_DEVICE = 128
# A lab that is still starting is already part of what the server uses, and its devices rarely fill their
# memory. Counting all of it on top kept places empty on a server that had used less than half.
SHARE_OF_A_STARTING_LAB = 0.25
# Booting devices keep the processor far busier than running ones, and memory doesn't show that.
MOST_LABS_STARTING = 12


class CannotTry(Exception):
    """The server is not available. That says nothing about the labs."""


def stop_gently(*_: Any) -> None:
    # Raises in the middle of the work, so that the lab in progress is removed on the way out.
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    raise KeyboardInterrupt


def new_project_name(owner: str, lab_id: str) -> str:
    return f"{PROJECT_PREFIX}_{owner}_{lab_id}_{uuid.uuid4().hex[:8]}"


def remove_projects(server_url: str, names: Iterable[str]) -> None:
    """Remove the projects with exactly these names, if they are still there. Never any other."""
    names = set(names)
    if not names:
        return
    for project in request_json("GET", server_url, "/v2/projects"):
        if project["name"] in names:
            print(f"Removing {project['name']}, which was cut off", flush=True)
            delete_project(server_url, project["project_id"])


def check_server(server_url: str, memory_limit: int) -> None:
    """Raise CannotTry unless the server answers and has memory to spare."""
    try:
        request_json("GET", server_url, "/v2/version")
        computes = request_json("GET", server_url, "/v2/computes")
    except (requests.RequestException, ValueError) as exc:
        raise CannotTry(explain_request_error(exc)) from exc
    for compute in computes or []:
        used = compute.get("memory_usage_percent") or 0
        if used > memory_limit:
            raise CannotTry(f"The GNS3 server uses {used:.0f}% of its memory. The limit is {memory_limit}%.")


def slowness(catalog: Dict[str, Any], lab_id: str) -> Tuple[int, int]:
    """Return a guess that is higher for a lab that takes longer: how long its network settles, then its size."""
    lab = catalog["scenarios"][lab_id]
    return lab.get("automatic_checks", {}).get("settle_seconds", 0), len(catalog["topologies"][lab["topology"]]["nodes"])


def memory_for(catalog: Dict[str, Any], lab_id: str) -> int:
    """Return how many bytes the devices of a lab can use."""
    topology = catalog["topologies"][catalog["scenarios"][lab_id]["topology"]]
    templates = [
        catalog["templates"].get(resolve_node_template_key(n, "alpine"), {}) for n in topology["nodes"].values()
    ]
    return sum(template.get("ram") or MEGABYTES_OF_A_SMALL_DEVICE for template in templates) * 1024 * 1024


def has_memory_for(server_url: str, needed: int, memory_limit: int) -> bool:
    """Return whether the server stays below the limit when this much more is used. False if it doesn't say."""
    try:
        servers = [entry["statistics"] for entry in request_json("GET", server_url, "/v2/statistics") or []]
        return bool(servers) and all(
            server["memory_total"] - server["memory_free"] + needed <= server["memory_total"] * memory_limit / 100
            for server in servers
        )
    except requests.RequestException as exc:
        raise CannotTry(explain_request_error(exc)) from exc
    except (KeyError, TypeError, ValueError):
        return False


def try_one(
    options: argparse.Namespace, catalog: Dict[str, Any], lab_id: str, name: str, on_stage: Callable[[str], None]
) -> Dict[str, Any]:
    """Build the lab in a new project with this name, and say whether it works."""
    args = build_generator_parser().parse_args(
        ["--scenario", lab_id, "--server", options.server, "--name", name, "--out", str(options.out)]
    )
    apply_settings(args, load_app_config(None))
    resolve_node_actions(args)
    # A lab waits with starting its devices until the server has the memory for them.
    args.memory_limit = options.memory_limit
    args.full_wait = getattr(options, "full_wait", False)
    args.walkthrough_recordings = options.recordings if getattr(options, "walkthrough", False) else None
    template_environment = create_template_environment(resolve_template_dirs(args, catalog))
    started = time.monotonic()
    result = {"lab": lab_id, "passed": False, "tested": True, "problem": ""}
    if args.walkthrough_recordings is not None:
        result["walkthrough"] = True

    def report_stage(stage: str) -> None:
        on_stage(stage)
        print(f"\n===== {lab_id}: {stage} [{time.monotonic() - started:.0f} s] =====", flush=True)

    try:
        try_lab(args, catalog, template_environment, lab_id, report_stage)
        result["passed"] = True
    except TrialFailed as exc:
        result.update(problem=str(exc), tested=not isinstance(exc, LabNotTested))
        if exc.rejected:
            result["rejected"] = [exc.rejected]
    except Exception as exc:
        # Also when the project could not be removed. The next labs would only add to the mess.
        traceback.print_exc()
        raise CannotTry(f"{lab_id} was interrupted, look for the project {name}. {explain_request_error(exc)}") from exc
    result["seconds"] = round(time.monotonic() - started)
    print(f"\n{lab_id}: {'works' if result['passed'] else result['problem']}", flush=True)
    return result


def _try_and_tell(
    news: Connection,
    on_stage: Callable[[str], None],
    options: argparse.Namespace,
    catalog: Dict[str, Any],
    lab_id: str,
    name: str,
) -> None:
    """Try the lab, and send how it ended."""
    try:
        ending = ("result", try_one(options, catalog, lab_id, name, on_stage))
    except CannotTry as exc:
        ending = ("cannot try", str(exc))
    except KeyboardInterrupt:
        ending = ("stopped", None)
    with contextlib.suppress(OSError):  # The parent can be gone.
        news.send(ending)


def _run_in_process(news: Connection, orders: Connection, log: Path, *what: Any) -> None:
    asked_to_stop = threading.Event()
    removing = threading.Event()

    def on_stage(stage: str) -> None:
        if stage == REMOVING:
            removing.set()
        with contextlib.suppress(OSError):  # The parent can be gone.
            news.send(("stage", stage))

    def interrupt(*_: Any) -> None:
        # Ctrl+C reaches this process too, but the parent decides. The clean-up is never cut off.
        if asked_to_stop.is_set() and not removing.is_set():
            asked_to_stop.clear()
            raise KeyboardInterrupt

    def listen() -> None:
        with contextlib.suppress(EOFError, OSError):  # That the parent is gone means the same.
            orders.recv()
        asked_to_stop.set()
        if hasattr(signal, "pthread_kill"):
            signal.pthread_kill(threading.main_thread().ident, signal.SIGINT)
        else:  # Windows
            _thread.interrupt_main()

    signal.signal(signal.SIGINT, interrupt)
    with log.open("a", encoding="utf-8", buffering=1) as file:
        with contextlib.redirect_stdout(file), contextlib.redirect_stderr(file):
            threading.Thread(target=listen, daemon=True).start()
            _try_and_tell(news, on_stage, *what)


class LabRun:
    """One lab that is being tried."""

    def __init__(self, options: argparse.Namespace, catalog: Dict[str, Any], lab_id: str, name: str, log: Path):
        self.lab_id = lab_id
        self.name = name
        self.log = log
        self.started = time.monotonic()
        self.stage = BUILDING
        self.stopped_because = ""
        self._time_to_clean_up_ends = float("inf")
        # How it ended: "result", "cannot try", "stopped" or "crashed", and the result or what went wrong.
        self.ending: Tuple[str, Any] | None = None
        log.write_text("", encoding="utf-8")
        self._start(options, catalog)

    def _start(self, options: argparse.Namespace, catalog: Dict[str, Any]) -> None:
        # A fresh process everywhere, because Windows has no other kind.
        context = multiprocessing.get_context("spawn")
        self.news, their_news = context.Pipe(duplex=False)
        their_orders, self._orders = context.Pipe(duplex=False)
        what = (their_news, their_orders, self.log, options, catalog, self.lab_id, self.name)
        self._process = context.Process(target=_run_in_process, args=what)
        self._process.start()
        # Closed on this side, so that the end of the process is noticed.
        their_news.close()
        their_orders.close()

    @property
    def is_creating(self) -> bool:
        return self.ending is None and self.stage == BUILDING

    @property
    def is_starting(self) -> bool:
        """Whether its devices may still take more memory."""
        return self.ending is None and self.stage in (BUILDING, STARTING)

    def read_news(self) -> None:
        try:
            while self.ending is None and self.news.poll():
                kind, content = self.news.recv()
                if kind == "stage":
                    self.stage = content
                    print(f"{self.lab_id}: {content} [{time.monotonic() - self.started:.0f} s]", flush=True)
                else:
                    self.ending = (kind, content)
        except (EOFError, OSError):
            self.ending = ("crashed", "The process that tried it ended without a result.")
        if self.ending is None and time.monotonic() >= self._time_to_clean_up_ends:
            self.ending = ("crashed", "It did not stop when it was asked to.")

    def stop(self, because: str) -> None:
        """Ask it to remove its project and end."""
        if not self.stopped_because:
            self.stopped_because = because
            self._time_to_clean_up_ends = time.monotonic() + SECONDS_TO_CLEAN_UP
            with contextlib.suppress(OSError):
                self._orders.send("stop")

    def close(self) -> None:
        """Make sure that the process is gone."""
        self._process.join(0 if self.ending[0] == "crashed" else 10)
        if self._process.is_alive():
            self._process.kill()
            self._process.join()
        self.news.close()
        self._orders.close()


class LabRuns:
    """The labs that are being tried at this moment."""

    def __init__(self, options: argparse.Namespace, catalog: Dict[str, Any]):
        self.options = options
        self.catalog = catalog
        self.running: List[LabRun] = []

    def has_room_for(self, lab_id: str) -> bool:
        """Return whether this lab can start now. Raise CannotTry if the server is the problem, not the other labs."""
        if len(self.running) >= self.options.at_once or any(run.is_creating for run in self.running):
            return False
        if sum(run.is_starting for run in self.running) >= MOST_LABS_STARTING:
            return False
        try:
            check_server(self.options.server, self.options.memory_limit)
            if self.running:
                # Labs that are still starting have not taken all of their memory yet.
                starting = sum(memory_for(self.catalog, run.lab_id) for run in self.running if run.is_starting)
                needed = memory_for(self.catalog, lab_id) + int(starting * SHARE_OF_A_STARTING_LAB)
                if not has_memory_for(self.options.server, needed, self.options.memory_limit):
                    return False
            return True
        except CannotTry:
            if self.running:
                return False
            raise

    def start(self, lab_id: str, name: str, log: Path) -> None:
        self.running.append(LabRun(self.options, self.catalog, lab_id, name, log))

    def wait(self) -> List[LabRun]:
        """Wait a moment for news. Return the labs that have ended. They stay in `running` until `forget`."""
        if self.running:
            wait_for_any([run.news for run in self.running], SECONDS_BETWEEN_LOOKS)
        else:
            time.sleep(SECONDS_BETWEEN_LOOKS)
        for run in self.running:
            run.read_news()
        return [run for run in self.running if run.ending]

    def forget(self, run: LabRun) -> None:
        run.close()
        self.running.remove(run)

    def stop_all(self, because: str) -> List[LabRun]:
        """Let every lab remove its project. Return them all, also those that had to be ended by force."""
        if not self.running:
            return []
        print(f"{because} Removing the labs in progress.", flush=True)
        before = signal.signal(signal.SIGINT, signal.SIG_IGN)
        try:
            for run in self.running:
                run.stop(because)
            while len(self.wait()) < len(self.running):
                pass
            for run in self.running:
                run.close()
            stopped, self.running = self.running, []
            return stopped
        finally:
            signal.signal(signal.SIGINT, before)


def print_log(log: Path) -> None:
    """Show the whole log of a lab at once, so that labs side by side don't get mixed up."""
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    print(log.read_text(encoding="utf-8").encode(encoding, "replace").decode(encoding), flush=True)


def _number_of_labs(text: str) -> int:
    if not text.isdecimal() or int(text) < 1:
        raise argparse.ArgumentTypeError("has to be 1 or more")
    return int(text)


def add_shared_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--memory-limit", type=int, default=80, help="Don't start above this percentage. Default: 80.")
    parser.add_argument(
        "--at-once", type=_number_of_labs, default=1, help="How many labs to try side by side. Default: 1."
    )
    parser.add_argument(
        "--full-wait",
        action="store_true",
        help="Wait all of each lab's settle_seconds before confirming its fault. Slower. Use before a release.",
    )
    parser.add_argument("--out", type=Path, default=Path("generated_labs"), help="Folder for the labs' files.")
