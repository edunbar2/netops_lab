"""The GNS3 servers that labs can run on.

Settings hold a list:

    "gns3_servers": [{"id": "main", "name": "Main server", "url": "http://gns3.example:3080"}]

Settings from before the list existed only have `gns3_server`, which counts as a list of one.
Whoever starts a lab must remember the id of its server, and ask for that server again later.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List

ONLY_SERVER_ID = "main"


@dataclass(frozen=True)
class Gns3Server:
    id: str
    name: str
    url: str


class ServerList:
    def __init__(self, servers: List[Gns3Server]):
        self._servers = {server.id: server for server in servers}
        if len(self._servers) != len(servers):
            raise ValueError("Two GNS3 servers in the settings have the same id.")

    @classmethod
    def from_settings(cls, settings: Dict[str, Any]) -> ServerList:
        entries = settings.get("gns3_servers")
        if not entries:
            url = settings.get("gns3_server")
            entries = [{"id": ONLY_SERVER_ID, "url": url}] if url else []
        servers = []
        for entry in entries:
            if not entry.get("id") or not entry.get("url"):
                raise ValueError("Every GNS3 server in the settings needs an id and a url.")
            servers.append(Gns3Server(entry["id"], entry.get("name") or entry["id"], entry["url"]))
        return cls(servers)

    def get(self, server_id: str) -> Gns3Server:
        """Return the server a lab was started on. Raise KeyError if it is no longer in the settings."""
        return self._servers[server_id]

    def choose(self) -> Gns3Server:
        """Pick a server for a new lab. For now that is the first one in the settings."""
        if not self._servers:
            raise LookupError("No GNS3 server is set up. Add its address to config/app_config.local.json.")
        return next(iter(self._servers.values()))
