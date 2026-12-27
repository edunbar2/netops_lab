"""List and manage projects on the GNS3 server in the background."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from PySide6.QtCore import QThread, Signal

from netops_labs.desktop.workers.server_answers import answer_or_error, explain_request_error
from netops_labs.gns3.client import request_json


class ProjectsWorker(QThread):
    finished = Signal(bool, str, dict)

    def __init__(self, action: str, server: str, project_ids: Optional[List[str]] = None):
        super().__init__()
        self.action = action
        self.server = server
        self.project_ids = project_ids or []
        self.details: Dict[str, Any] = {"action": action, "projects": [], "results": {}}

    def run(self) -> None:
        actions = {
            "list": self._list_projects,
            "start": self._start_projects,
            "stop": self._stop_projects,
            "delete": self._delete_projects,
        }
        if not self.server:
            self.finished.emit(False, "GNS3 server is not configured.", self.details)
            return
        try:
            message = actions[self.action]()
        except Exception as exc:
            self.finished.emit(False, explain_request_error(exc), self.details)
        else:
            self.finished.emit(True, message, self.details)

    def _read_nodes(self, project_id: str) -> List[Dict[str, Any]]:
        nodes = request_json("GET", self.server, f"/v2/projects/{project_id}/nodes")
        return nodes if isinstance(nodes, list) else []

    def _list_projects(self) -> str:
        projects = request_json("GET", self.server, "/v2/projects")
        for project in projects if isinstance(projects, list) else []:
            if isinstance(project, dict):
                self.details["projects"].append(self._with_node_counts(project))
        return f"Loaded {len(self.details['projects'])} project(s) from the GNS3 server."

    def _with_node_counts(self, project: Dict[str, Any]) -> Dict[str, Any]:
        project_id = str(project.get("project_id") or project.get("id") or "").strip()
        nodes: List[Dict[str, Any]] = []
        node_error = ""
        if project_id:
            try:
                nodes = self._read_nodes(project_id)
            except Exception as exc:
                node_error = explain_request_error(exc)
        return {
            **project,
            "project_id": project_id,
            "nodes": nodes,
            "node_count": len(nodes),
            "running_node_count": sum(1 for node in nodes if str(node.get("status", "")).lower() == "started"),
            "node_error": node_error,
        }

    def _start_projects(self) -> str:
        return self._send_to_all_nodes("start")

    def _stop_projects(self) -> str:
        return self._send_to_all_nodes("stop")

    def _send_to_all_nodes(self, command: str) -> str:
        for project_id in self.project_ids:
            self.details["results"][project_id] = self._send_to_project_nodes(project_id, command)
        return f"Requested {command} for {len(self.project_ids)} project(s)."

    def _send_to_project_nodes(self, project_id: str, command: str) -> Dict[str, Any]:
        result: Dict[str, Any] = {"nodes": {}, "ok": True}
        try:
            nodes = self._read_nodes(project_id)
        except Exception as exc:
            return {**result, "ok": False, "error": explain_request_error(exc)}
        for node in nodes:
            node_id = str(node.get("node_id") or node.get("id") or "")
            if not node_id:
                continue
            answer = answer_or_error("POST", self.server, f"/v2/projects/{project_id}/nodes/{node_id}/{command}")
            result["nodes"][str(node.get("name") or node.get("node_name") or node_id)] = answer
            if "error" in answer:
                result["ok"] = False
        return result

    def _delete_projects(self) -> str:
        for project_id in self.project_ids:
            self.details["results"][project_id] = answer_or_error("DELETE", self.server, f"/v2/projects/{project_id}")
        return f"Requested delete for {len(self.project_ids)} project(s)."
