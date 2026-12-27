"""Start the learning site: python -m netops_labs.web"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    import uvicorn

    from netops_labs.web.app import create_app
except ImportError as exc:
    print(
        "The learning site needs a few more packages.\n"
        "Install them with: python3 -m pip install -r install/requirements-web.txt\n"
        f"Import error: {exc}",
        file=sys.stderr,
    )
    raise SystemExit(2) from exc

from netops_labs.catalog.loader import apply_template_overrides, load_catalog
from netops_labs.gns3.client import GNS3_DEFAULT
from netops_labs.gns3.servers import ServerList
from netops_labs.paths import APP_DIR, USER_APP_DIR
from netops_labs.settings import load_settings


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m netops_labs.web", description="Start the NetOps Labs site.")
    parser.add_argument("--host", default="127.0.0.1", help="Address to listen on. Default: only this computer.")
    parser.add_argument("--port", type=int, default=8600, help="Default: 8600.")
    parser.add_argument(
        "--allowed-host",
        action="append",
        default=[],
        help="A name or address that people type in their browser to reach the site from another computer. Repeatable.",
    )
    parser.add_argument("--server", help="Use this GNS3 server instead of the ones in the settings.")
    parser.add_argument("--data-dir", type=Path, default=USER_APP_DIR / "data", help="Where progress is kept.")
    args = parser.parse_args()

    settings = load_settings()
    if args.server or not (settings.get("gns3_servers") or settings.get("gns3_server")):
        settings.update(gns3_servers=None, gns3_server=args.server or GNS3_DEFAULT)
    catalog = load_catalog(settings.get("catalog_path"))
    apply_template_overrides(catalog, settings.get("template_overrides_path"))
    try:
        servers = ServerList.from_settings(settings)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2

    app = create_app(catalog, servers, settings, args.data_dir, APP_DIR / "web" / "build", args.allowed_host)
    print(f"NetOps Labs is starting at http://{args.host}:{args.port}")
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
