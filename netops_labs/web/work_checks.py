"""Check My Work: ask the devices whether the lab is solved, and hint at what is still wrong."""

from __future__ import annotations

import asyncio
import math
import time
import traceback
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional, Set, Tuple

import requests

from netops_labs.catalog.checks_file import is_shown
from netops_labs.consoles.cisco import should_push_node
from netops_labs.consoles.endpoints import endpoint_push_driver
from netops_labs.learning.diagnosis import LAST_HINT, devices_near_first, find_cause, write_hint
from netops_labs.learning.lab_runner import LabError, LabRunner
from netops_labs.learning.store import READY, LearningStore
from netops_labs.web.consoles import Address, ConsoleBusy, ConsoleHub

WAITING, ASKING, WORKS, FAILS, UNKNOWN = "waiting", "asking", "works", "fails", "unknown"
SECONDS_BETWEEN_ROUNDS = 10
# Longer than this, the learner doesn't have to wait for the result. It then says that it may be too early.
LONGEST_WAIT = 60
# The network may need longer than usual. The lab tests wait just as long.
PATIENCE = 3


@dataclass
class RunningCheck:
    task: Optional[asyncio.Task] = None
    results: List[Dict[str, str]] = field(default_factory=list)
    settling_seconds: int = 0
    """How long the network still gets to settle after the learner's last change."""


class WorkChecks:
    def __init__(
        self,
        catalog: Dict[str, Any],
        runner: LabRunner,
        store: LearningStore,
        consoles: ConsoleHub,
        host_type: str,
        find_address: Callable[[str, str], Awaitable[Address]],
    ):
        self.catalog = catalog
        self.runner = runner
        self.store = store
        self.consoles = consoles
        self.host_type = host_type
        self.find_address = find_address
        self._running: Dict[str, RunningCheck] = {}
        self._reading: Dict[str, Set[asyncio.Task]] = {}

    # ---------- What a learner can ask for ----------

    def running(self, session_id: str) -> Optional[RunningCheck]:
        return self._running.get(session_id)

    def start(self, session: Dict[str, Any]) -> None:
        """Start a check in the background. If one is running already, leave it at that."""
        checks = self.catalog["scenarios"][session["lab_id"]].get("automatic_checks")
        if not checks:
            raise LabError("This lab can’t check your work yet.")
        if session["status"] != READY:
            raise LabError("This lab is not running.")
        device = self.runner.resetting(session["id"])
        if device:
            raise LabError(f"{device} is still being set up. Wait for it to finish.")
        if session["id"] in self._running:
            return
        running = RunningCheck(results=[{"title": each["title"], "state": WAITING} for each in checks["checks"]])
        self._running[session["id"]] = running
        running.task = asyncio.create_task(self._run(session, checks, running))

    async def stop(self, session_id: str) -> None:
        """Stop asking the devices of a lab, because they are about to be removed or replaced."""
        running = self._running.get(session_id)
        tasks = [*self._reading.get(session_id, ()), *([running.task] if running and running.task else [])]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    async def stop_all(self) -> None:
        for session_id in {*self._running, *self._reading}:
            await self.stop(session_id)

    # ---------- What the devices looked like at first ----------

    def remember_first_settings(self, session_id: str, devices: List[str]) -> None:
        """Read the settings of devices that are ready, to tell the learner's own changes apart later."""
        task = asyncio.create_task(self._remember(session_id, devices))
        tasks = self._reading.setdefault(session_id, set())
        tasks.add(task)

        def forget(done: asyncio.Task) -> None:
            tasks.discard(done)
            if not tasks and self._reading.get(session_id) is tasks:
                del self._reading[session_id]

        task.add_done_callback(forget)

    async def _remember(self, session_id: str, devices: List[str]) -> None:
        try:
            session = await asyncio.to_thread(self.store.session, session_id)
            if "automatic_checks" not in self.catalog["scenarios"][session["lab_id"]]:
                return
            settings, _ = await self._read_settings(session, devices)
            for device, text in settings.items():
                await asyncio.to_thread(self.store.save_first_settings, session_id, device, text)
        except KeyError:
            pass  # The lab was discarded meanwhile.

    # ---------- One check ----------

    async def _run(self, session: Dict[str, Any], checks: Dict[str, Any], running: RunningCheck) -> None:
        session_id = session["id"]
        try:
            # The first settings have to be known before anything is compared with them.
            if self._reading.get(session_id):
                await asyncio.wait(set(self._reading[session_id]))
            await self._ask_all(session, checks["checks"], running)
            await self._let_it_settle(session, checks, running)
            outcome = await self._judge(session, checks, running.results)
            await asyncio.to_thread(self.store.save_last_check, session_id, outcome)
        except Exception:
            traceback.print_exc()
            results = [{**each, "state": UNKNOWN} if each["state"] != WORKS else each for each in running.results]
            note = "Something went wrong while checking. Try again."
            outcome = {"at": _now(), "results": [{**results[0], "note": note}, *results[1:]]}
            await asyncio.to_thread(self.store.save_last_check, session_id, outcome)
        finally:
            self._running.pop(session_id, None)

    async def _ask_all(self, session: Dict[str, Any], checks: List[Dict[str, Any]], running: RunningCheck) -> None:
        """Ask in the given order, because one check can depend on the traffic of the one before."""
        out_of_reach: Dict[str, str] = {}
        for number, check in enumerate(checks):
            result = running.results[number]
            if result["state"] == WORKS:
                continue
            device = check["device"]
            running.results[number] = {"title": check["title"], "state": ASKING}
            if device not in out_of_reach:
                try:
                    answer = await self.ask(session, device, check["command"])
                    state = WORKS if is_shown(check, answer) else FAILS
                    running.results[number] = {"title": check["title"], "state": state}
                    continue
                except ConsoleBusy as exc:
                    out_of_reach[device] = str(exc)
            running.results[number] = {"title": check["title"], "state": UNKNOWN, "note": out_of_reach[device]}

    async def _let_it_settle(self, session: Dict[str, Any], checks: Dict[str, Any], running: RunningCheck) -> None:
        """If the learner has only just changed something, ask again until the network had its time."""
        while any(each["state"] == FAILS for each in running.results):
            wait = min(checks["settle_seconds"], LONGEST_WAIT)
            left = self.consoles.last_change(session["id"]) + wait - time.monotonic()
            if left <= 0:
                return
            running.settling_seconds = int(left) + 1
            await asyncio.sleep(min(left, SECONDS_BETWEEN_ROUNDS))
            running.settling_seconds = 0
            await self._ask_all(session, checks["checks"], running)

    async def _judge(
        self, session: Dict[str, Any], checks: Dict[str, Any], results: List[Dict[str, str]]
    ) -> Dict[str, Any]:
        """Return what is saved about this check. If something fails, that includes a hint."""
        outcome: Dict[str, Any] = {"at": _now(), "results": results}
        failed = next((number for number, each in enumerate(results) if each["state"] == FAILS), None)
        before = await asyncio.to_thread(self.store.last_check, session["id"]) or {}
        if failed is None:
            if any(each["state"] == UNKNOWN for each in results):
                # Nothing new is known, so the next hint goes on from the last one.
                outcome.update({key: before[key] for key in ("about", "level") if key in before})
            return outcome

        failed_check = checks["checks"][failed]
        lab = self.catalog["scenarios"][session["lab_id"]]
        topology = self.catalog["topologies"][lab["topology"]]
        devices = [device for device in topology["nodes"] if self._kind(topology, device)]
        now, not_read = await self._read_settings(session, devices)
        finding = find_cause(
            rendered=await asyncio.to_thread(self.runner.start_and_finish, session),
            before=await asyncio.to_thread(self.store.first_settings, session["id"]),
            now=now,
            computers={device for device in devices if self._kind(topology, device) == "computer"},
            near_first=devices_near_first(topology.get("links", []), devices, failed_check["device"]),
            worked_at_start=failed_check["passes_at_start"],
        )
        seconds = self.consoles.last_change(session["id"]) + checks["settle_seconds"] * PATIENCE - time.monotonic()
        if seconds > 0 and len(now) == len(devices) and not finding:
            # Everything is set as it should be, so this is no failure yet.
            outcome.update(
                {key: before[key] for key in ("about", "level") if key in before}, minutes_left=math.ceil(seconds / 60)
            )
            return outcome

        area = f"{finding.device}: {finding.area.name}, {finding.changed_by_learner}" if finding else ""
        about = [results[failed]["title"], area]
        level = min(before.get("level", 0) + 1, LAST_HINT) if before.get("about") == about else 1
        works = next((each["title"] for each in reversed(results[:failed]) if each["state"] == WORKS), "")
        outcome.update(
            about=about,
            level=level,
            hint=write_hint(finding, level, lab["hints"], results[failed]["title"], works, len(now) == len(devices)),
            # For Guided mode, which may point to the step that makes the repair.
            lab_fault=bool(finding and not finding.changed_by_learner),
            # A check that asked the same device already says why it could not be asked.
            not_read=[why for why in not_read if why not in {each.get("note") for each in results}],
        )
        return outcome

    # ---------- Asking devices ----------

    def _kind(self, topology: Dict[str, Any], device: str) -> str:
        """Return "cisco", "nxos", "computer", or nothing for a device that can't be asked yet."""
        node = topology["nodes"][device]
        if should_push_node(node):
            return "nxos" if node.get("device_os") == "nxos" else "cisco"
        return "computer" if endpoint_push_driver(node, self.host_type) == "linux-shell" else ""

    async def ask(self, session: Dict[str, Any], device: str, command: str) -> str:
        """Ask through the learner's console. Raise ConsoleBusy, with advice, if that is not possible now."""
        topology = self.catalog["topologies"][self.catalog["scenarios"][session["lab_id"]]["topology"]]
        kind = self._kind(topology, device)
        if not kind:
            raise ConsoleBusy(f"{device} is a kind of device that can’t be checked yet.")
        try:
            console = await self.consoles.connect(
                session["id"], device, lambda: self.find_address(session["id"], device)
            )
        except LabError as exc:
            raise ConsoleBusy(str(exc)) from exc
        except (OSError, asyncio.TimeoutError, requests.RequestException) as exc:
            raise ConsoleBusy(f"The console of {device} can’t be reached. Try again in a moment.") from exc
        return await console.ask(command, device, kind)

    async def _read_settings(self, session: Dict[str, Any], devices: List[str]) -> Tuple[Dict[str, str], List[str]]:
        """Read the settings of several devices at once. For each one that can't be asked, say why."""
        topology = self.catalog["topologies"][self.catalog["scenarios"][session["lab_id"]]["topology"]]

        not_read: Dict[str, str] = {}

        async def read(device: str) -> str:
            kind = self._kind(topology, device)
            commands = ["show running-config"] if kind in ("cisco", "nxos") else ["ip addr show", "ip route"]
            try:
                return "\n".join([await self.ask(session, device, command) for command in commands])
            except ConsoleBusy as exc:
                not_read[device] = str(exc)
                return ""

        texts = await asyncio.gather(*(read(device) for device in devices))
        settings = {device: text for device, text in zip(devices, texts) if text}
        return settings, [not_read[device] for device in devices if device in not_read]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
