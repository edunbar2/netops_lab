"""List and manage projects on the GNS3 server in the background."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from urllib.error import HTTPError, URLError

from PySide6.QtCore import QThread, Signal

from netops_labs.desktop.workers.server_request import request_json


class ProjectManagerWorker(QThread):
    finished = Signal(bool, str, dict)

    def __init__(self, action: str, server: str, project_ids: Optional[List[str]] = None):
        super().__init__()
        self.action = action
        self.server = server.rstrip("/")
        self.project_ids = project_ids or []

    def project_nodes(self, project_id: str) -> List[Dict[str, Any]]:
        data = request_json(self.server, "GET", f"/v2/projects/{project_id}/nodes")
        return data if isinstance(data, list) else []

    def run(self) -> None:
        details: Dict[str, Any] = {"action": self.action, "projects": [], "results": {}}
        try:
            if not self.server:
                self.finished.emit(False, "GNS3 server is not configured.", details)
                return

            if self.action == "list":
                projects = request_json(self.server, "GET", "/v2/projects")
                if not isinstance(projects, list):
                    projects = []
                enriched: List[Dict[str, Any]] = []
                for project in projects:
                    if not isinstance(project, dict):
                        continue
                    project_id = str(project.get("project_id") or project.get("id") or "").strip()
                    nodes: List[Dict[str, Any]] = []
                    node_error = ""
                    if project_id:
                        try:
                            nodes = self.project_nodes(project_id)
                        except Exception as exc:
                            node_error = str(exc)
                    running = sum(1 for node in nodes if str(node.get("status", "")).lower() == "started")
                    enriched.append(
                        {
                            **project,
                            "project_id": project_id,
                            "nodes": nodes,
                            "node_count": len(nodes),
                            "running_node_count": running,
                            "node_error": node_error,
                        }
                    )
                details["projects"] = enriched
                self.finished.emit(True, f"Loaded {len(enriched)} project(s) from the GNS3 server.", details)
                return

            if self.action in {"start", "stop"}:
                endpoint = "start" if self.action == "start" else "stop"
                for project_id in self.project_ids:
                    result: Dict[str, Any] = {"nodes": {}, "ok": True}
                    try:
                        for node in self.project_nodes(project_id):
                            node_id = str(node.get("node_id") or node.get("id") or "")
                            name = str(node.get("name") or node.get("node_name") or node_id)
                            if not node_id:
                                continue
                            try:
                                result["nodes"][name] = request_json(
                                    self.server, "POST", f"/v2/projects/{project_id}/nodes/{node_id}/{endpoint}"
                                )
                            except Exception as exc:
                                result["ok"] = False
                                result["nodes"][name] = {"error": str(exc)}
                    except Exception as exc:
                        result["ok"] = False
                        result["error"] = str(exc)
                    details["results"][project_id] = result
                self.finished.emit(True, f"Requested {endpoint} for {len(self.project_ids)} project(s).", details)
                return

            if self.action == "delete":
                for project_id in self.project_ids:
                    try:
                        details["results"][project_id] = request_json(
                            self.server, "DELETE", f"/v2/projects/{project_id}"
                        )
                    except Exception as exc:
                        details["results"][project_id] = {"error": str(exc)}
                self.finished.emit(True, f"Requested delete for {len(self.project_ids)} project(s).", details)
                return

            self.finished.emit(False, f"Unsupported project-manager action: {self.action}", details)
        except HTTPError as exc:
            self.finished.emit(False, f"GNS3 API returned HTTP {exc.code}: {exc.reason}", details)
        except URLError as exc:
            self.finished.emit(False, f"Could not reach GNS3 server: {exc}", details)
        except Exception as exc:
            self.finished.emit(False, f"Server project action failed: {exc}", details)
