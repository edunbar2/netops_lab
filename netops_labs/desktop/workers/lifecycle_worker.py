"""Control the nodes of one deployed lab in the background."""

from __future__ import annotations

import time
from typing import Any, Dict, List
from urllib.error import HTTPError, URLError

from PySide6.QtCore import QThread, Signal

from netops_labs.desktop.workers.server_request import request_json


class LifecycleWorker(QThread):
    finished = Signal(bool, str, dict)

    def __init__(self, action: str, server: str, project_id: str, node_ids: List[str]):
        super().__init__()
        self.action = action
        self.server = server.rstrip("/")
        self.project_id = project_id
        self.node_ids = node_ids

    def run(self) -> None:
        try:
            details: Dict[str, Any] = {"action": self.action, "project_id": self.project_id, "nodes": {}}
            if not self.server or not self.project_id:
                self.finished.emit(
                    False, "Missing GNS3 server or project ID in the loaded lab metadata/settings.", details
                )
                return
            if self.action == "status":
                project = request_json(self.server, "GET", f"/v2/projects/{self.project_id}")
                details["project"] = project
                for node_id in self.node_ids:
                    try:
                        details["nodes"][node_id] = request_json(
                            self.server, "GET", f"/v2/projects/{self.project_id}/nodes/{node_id}"
                        )
                    except Exception as exc:
                        details["nodes"][node_id] = {"error": str(exc)}
                self.finished.emit(True, "Deployment status refreshed.", details)
                return
            if self.action == "delete":
                request_json(self.server, "DELETE", f"/v2/projects/{self.project_id}")
                self.finished.emit(True, "GNS3 project deleted. Local generated lab files were kept.", details)
                return
            if self.action in {"start", "stop"}:
                endpoint = "start" if self.action == "start" else "stop"
                for node_id in self.node_ids:
                    try:
                        details["nodes"][node_id] = request_json(
                            self.server, "POST", f"/v2/projects/{self.project_id}/nodes/{node_id}/{endpoint}"
                        )
                    except Exception as exc:
                        details["nodes"][node_id] = {"error": str(exc)}
                self.finished.emit(True, f"Requested node {endpoint} for {len(self.node_ids)} node(s).", details)
                return
            if self.action == "reset":
                for node_id in self.node_ids:
                    try:
                        request_json(self.server, "POST", f"/v2/projects/{self.project_id}/nodes/{node_id}/stop")
                    except Exception:
                        pass
                time.sleep(1.0)
                for node_id in self.node_ids:
                    try:
                        details["nodes"][node_id] = request_json(
                            self.server, "POST", f"/v2/projects/{self.project_id}/nodes/{node_id}/start"
                        )
                    except Exception as exc:
                        details["nodes"][node_id] = {"error": str(exc)}
                self.finished.emit(True, f"Requested reset for {len(self.node_ids)} node(s).", details)
                return
            self.finished.emit(False, f"Unsupported lifecycle action: {self.action}", details)
        except HTTPError as exc:
            self.finished.emit(False, f"GNS3 API returned HTTP {exc.code}: {exc.reason}", {"action": self.action})
        except URLError as exc:
            self.finished.emit(False, f"Could not reach GNS3 server: {exc}", {"action": self.action})
        except Exception as exc:
            self.finished.emit(False, f"Lifecycle action failed: {exc}", {"action": self.action})
