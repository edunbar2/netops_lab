"""What the pages of the desktop window share."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from netops_labs.catalog.browsing import CatalogStore
from netops_labs.desktop.generator_command import generator_command
from netops_labs.paths import APP_DIR, DEFAULT_OUTPUT_DIR, LOCAL_SETTINGS, USER_APP_DIR, is_frozen_app
from netops_labs.settings import load_settings


class LabSession:
    """The settings, the catalog and the loaded lab, shared by every page."""

    def __init__(self) -> None:
        self.settings = load_settings()
        self.catalog_store = CatalogStore()
        self.last_lab_dir: Optional[Path] = None
        self.workspace_metadata: Dict[str, Any] = {}

    def output_dir(self) -> Path:
        value = self.settings.get("output_dir") or DEFAULT_OUTPUT_DIR
        path = Path(str(value)).expanduser()
        base = USER_APP_DIR if is_frozen_app() else APP_DIR
        return path if path.is_absolute() else (base / path).resolve()

    def base_generator_args(self) -> List[str]:
        args = generator_command()
        if self.settings.get("gns3_server"):
            args += ["--server", str(self.settings["gns3_server"])]
        if LOCAL_SETTINGS.exists():
            args += ["--config", str(LOCAL_SETTINGS)]
        args += ["--out", str(self.output_dir())]
        args += ["--host-type", str(self.settings.get("host_type", "alpine"))]
        if self.settings.get("linux_endpoint_username"):
            args += ["--linux-endpoint-username", str(self.settings.get("linux_endpoint_username"))]
        if self.settings.get("linux_endpoint_password"):
            args += ["--linux-endpoint-password", str(self.settings.get("linux_endpoint_password"))]
        args += ["--endpoint-timeout", str(int(self.settings.get("endpoint_timeout", 180)))]
        args += ["--console-timeout", str(int(self.settings.get("console_timeout", 420)))]
        return args

    def extract_lab_dir(self, output: str) -> Optional[Path]:
        match = re.search(r"Local files:\s*(.+)", output)
        if match:
            path = Path(match.group(1).strip()).expanduser()
            if not path.is_absolute():
                path = (APP_DIR / path).resolve()
            return path
        candidates = sorted(
            self.output_dir().glob("*"), key=lambda p: p.stat().st_mtime if p.exists() else 0, reverse=True
        )
        return candidates[0] if candidates else None

    def deployment_metadata(self) -> Dict[str, Any]:
        return self.workspace_metadata.get("deployment", {}) if self.workspace_metadata else {}

    def gns3_server_for_lab(self) -> str:
        deployment = self.deployment_metadata()
        project = self.workspace_metadata.get("project", {}) if self.workspace_metadata else {}
        return str(
            deployment.get("gns3_server") or project.get("gns3_server") or self.settings.get("gns3_server") or ""
        ).strip()

    def gns3_project_id_for_lab(self) -> str:
        deployment = self.deployment_metadata()
        return str(deployment.get("gns3_project_id") or deployment.get("project_id") or "").strip()

    def gns3_node_ids_for_lab(self) -> List[str]:
        deployment = self.deployment_metadata()
        nodes = deployment.get("nodes", {}) if isinstance(deployment, dict) else {}
        result: List[str] = []
        if isinstance(nodes, dict):
            for info in nodes.values():
                if isinstance(info, dict) and info.get("node_id"):
                    result.append(str(info.get("node_id")))
        elif isinstance(nodes, list):
            for info in nodes:
                if isinstance(info, dict) and info.get("node_id"):
                    result.append(str(info.get("node_id")))
        return result

    def console_nodes(self) -> Dict[str, Dict[str, Any]]:
        deployment = self.workspace_metadata.get("deployment", {}) if self.workspace_metadata else {}
        nodes = deployment.get("nodes", {}) if isinstance(deployment, dict) else {}
        server = str(deployment.get("gns3_server") or self.settings.get("gns3_server") or "").strip()
        fallback_host = "127.0.0.1"
        if server:
            try:
                parsed = urlparse(server)
                if parsed.hostname and parsed.hostname not in {"0.0.0.0", "::"}:
                    fallback_host = parsed.hostname
            except Exception:
                pass
        result: Dict[str, Dict[str, Any]] = {}
        iterable = nodes.items() if isinstance(nodes, dict) else []
        for name, info in iterable:
            if not isinstance(info, dict):
                continue
            port = info.get("console") or info.get("console_port")
            if port in {None, ""}:
                continue
            host = str(info.get("console_host") or info.get("host") or fallback_host).strip()
            if host in {"0.0.0.0", "::", ""}:
                host = fallback_host
            try:
                result[str(name)] = {"host": host, "port": int(port), **info}
            except Exception:
                continue
        return result
