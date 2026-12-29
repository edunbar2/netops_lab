"""Checkpoints: keep the settings of one device, to put it back to them later."""

from __future__ import annotations

import asyncio
from typing import Any, Dict

from netops_labs.consoles.ios_checkpoint import (
    RUNNING_CONFIG,
    SSH_KEYS,
    VLANS,
    can_keep_checkpoints,
    is_complete,
    settings_to_type,
)
from netops_labs.learning.lab_runner import LabError, LabRunner
from netops_labs.learning.store import READY, LearningStore
from netops_labs.web.consoles import ConsoleBusy, NotUnderstood
from netops_labs.web.work_checks import WorkChecks


class Checkpoints:
    def __init__(self, catalog: Dict[str, Any], runner: LabRunner, store: LearningStore, work_checks: WorkChecks):
        self.catalog = catalog
        self.runner = runner
        self.store = store
        self.work_checks = work_checks

    async def save(self, session: Dict[str, Any], device: str, name: str) -> None:
        """Read the settings through the learner's console, which stays as it is."""
        nodes = self.catalog["topologies"][self.catalog["scenarios"][session["lab_id"]]["topology"]]["nodes"]
        if device not in nodes:
            raise LabError(f"This lab has no device called {device}.")
        if not can_keep_checkpoints(nodes[device]):
            raise LabError(f"{device} is a kind of device that can’t have checkpoints yet.")
        try:
            running_config = await self.work_checks.ask(session, device, RUNNING_CONFIG)
            if not is_complete(running_config):
                raise LabError(f"{device} did not show all of its settings, so nothing was saved. Try again.")
            more = [await self._ask_if_known(session, device, command) for command in (VLANS, SSH_KEYS)]
        except ConsoleBusy as exc:
            raise LabError(f"Nothing was saved. {exc}") from exc
        settings = settings_to_type(running_config, *more)
        now = await asyncio.to_thread(self.store.session, session["id"])
        if now["status"] != READY or now["nodes"].get(device) != session["nodes"].get(device):
            raise LabError("The lab changed meanwhile, so nothing was saved.")
        await asyncio.to_thread(self.store.add_checkpoint, session["id"], device, name.strip(), settings)

    async def _ask_if_known(self, session: Dict[str, Any], device: str, command: str) -> str:
        try:
            return await self.work_checks.ask(session, device, command)
        except NotUnderstood:
            return ""

    def put_back(self, session_id: str, checkpoint_id: str) -> str:
        """Replace the device with a new one that gets the saved settings. Return its name."""
        checkpoint = self.store.checkpoint(session_id, checkpoint_id)
        self.runner.reset_device(session_id, checkpoint["device"], checkpoint["settings"])
        return checkpoint["device"]
