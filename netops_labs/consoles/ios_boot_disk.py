"""Give an IOSvL2 switch a saved config before it first boots, so that Plug and Play never starts.

A switch that boots without one looks for a provisioning server, and that search has crashed
switches. GNS3 builds the disk: it copies the files of the node's `config.zip` onto a config disk,
and IOS applies `ios_config.txt` on first boot and saves it.

The lab's own config is still typed into the console afterwards. So a switch that does not get the
disk, such as on a server without mtools, is set up as before.
"""

from __future__ import annotations

import hashlib
import io
import zipfile
from typing import Any, Dict

import requests

from netops_labs.gns3.client import explain_request_error, request_json
from netops_labs.gns3.interfaces import resolve_node_template_key

TEMPLATES = {"iosvl2"}

# The switch only has to have a saved config. The line changes nothing a lab uses. There is no
# hostname on purpose: it could arrive after the typed one and replace it, and a switch that
# restarts before its config is saved must still show its factory name.
BOOT_CONFIG = "no service config\nend\n"


def boot_archive(text: str = BOOT_CONFIG) -> bytes:
    """Return the `config.zip` GNS3 makes the disk from."""
    data = text.encode("utf-8")
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr("ios_config.txt", data)
        zipped.writestr("ios_config_checksum", hashlib.md5(data).hexdigest() + "\n")
    return archive.getvalue()


def attach_boot_disks(
    server_url: str,
    project_id: str,
    topology: Dict[str, Any],
    node_map: Dict[str, Dict[str, Any]],
    host_type: str,
) -> None:
    """Give each IOSvL2 switch its disk. This must happen before it first starts."""
    for device, node in node_map.items():
        if resolve_node_template_key(topology["nodes"].get(device, {}), host_type) not in TEMPLATES:
            continue
        where = f"/v2/projects/{project_id}/nodes/{node['node_id']}"
        try:
            request_json("POST", server_url, f"{where}/files/config.zip", data=boot_archive())
            request_json("PUT", server_url, where, json={"properties": {"create_config_disk": True}})
        except (requests.RequestException, ValueError) as exc:
            print(f"{device}: no boot disk, so it is set up through its console only. {explain_request_error(exc)}")
