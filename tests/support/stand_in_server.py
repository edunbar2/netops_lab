"""Run a pretend GNS3 server, to work on the site without a real one.

    python -m tests.support.stand_in_server
    python -m netops_labs.web --server http://127.0.0.1:38000

Only the lab "My PC is plugged in, but nothing loads" has devices that answer properly.
"""

from __future__ import annotations

import threading

from netops_labs.catalog.storage import read_catalog
from netops_labs.paths import DEFAULT_CATALOG
from tests.support.fake_gns3 import FakeGns3Server
from tests.support.simulated_devices import simulated_consoles

PORT = 38000


def main() -> None:
    with FakeGns3Server(read_catalog(DEFAULT_CATALOG), first_port=PORT, open_console=simulated_consoles()) as server:
        print(f"Pretend GNS3 server at {server.url}. Stop it with Ctrl+C.", flush=True)
        try:
            threading.Event().wait()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
