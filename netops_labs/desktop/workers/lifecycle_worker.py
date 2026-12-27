"""Control the nodes of one deployed lab in the background."""

from __future__ import annotations

import time
from typing import Any, Dict, List

from PySide6.QtCore import QThread, Signal

from netops_labs.desktop.workers.server_answers import answer_or_error, explain_request_error
from netops_labs.gns3.client import request_json


class LifecycleWorker(QThread):
    finished = Signal(bool, str, dict)

    def __init__(self, action: str, server: str, project_id: str, node_ids: List[str]):
        super().__init__()
        self.action = action
        self.server = server
        self.project_path = f"/v2/projects/{project_id}"
        self.node_ids = node_ids
        self.details: Dict[str, Any] = {"action": action, "project_id": project_id, "nodes": {}}

    def run(self) -> None:
        actions = {
            "status": self._read_status,
            "start": self._start_nodes,
            "stop": self._stop_nodes,
            "reset": self._reset_nodes,
            "delete": self._delete_project,
        }
        try:
            message = actions[self.action]()
        except Exception as exc:
            self.finished.emit(False, explain_request_error(exc), {"action": self.action})
        else:
            self.finished.emit(True, message, self.details)

    def _read_status(self) -> str:
        self.details["project"] = request_json("GET", self.server, self.project_path)
        for node_id in self.node_ids:
            self.details["nodes"][node_id] = answer_or_error("GET", self.server, f"{self.project_path}/nodes/{node_id}")
        return "Deployment status refreshed."

    def _send_to_nodes(self, command: str) -> None:
        for node_id in self.node_ids:
            self.details["nodes"][node_id] = answer_or_error(
                "POST", self.server, f"{self.project_path}/nodes/{node_id}/{command}"
            )

    def _start_nodes(self) -> str:
        self._send_to_nodes("start")
        return f"Requested node start for {len(self.node_ids)} node(s)."

    def _stop_nodes(self) -> str:
        self._send_to_nodes("stop")
        return f"Requested node stop for {len(self.node_ids)} node(s)."

    def _reset_nodes(self) -> str:
        self._send_to_nodes("stop")
        time.sleep(1.0)
        self._send_to_nodes("start")
        return f"Requested reset for {len(self.node_ids)} node(s)."

    def _delete_project(self) -> str:
        request_json("DELETE", self.server, self.project_path)
        return "GNS3 project deleted. Local generated lab files were kept."
