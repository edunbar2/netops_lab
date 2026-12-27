"""Start the learning site: python -m netops_labs.web

Every option can also come from the environment, which is how the container is set up.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path
from typing import Optional, Sequence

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
from netops_labs.learning.backup import (
    DEFAULT_INSTANCE,
    BackupError,
    Backups,
    BackupSchedule,
    finish_restore,
    restore_once,
)
from netops_labs.paths import APP_DIR, USER_APP_DIR
from netops_labs.settings import load_settings

# A page that is waiting keeps its console open, and proxies close connections that stay silent.
SECONDS_BETWEEN_PINGS = 20
# Open consoles would otherwise hold up a restart.
SECONDS_TO_STOP = 5


def read_options(arguments: Optional[Sequence[str]] = None) -> argparse.Namespace:
    env = os.environ
    parser = argparse.ArgumentParser(prog="python -m netops_labs.web", description="Start the NetOps Labs site.")
    parser.add_argument(
        "--host",
        default=env.get("NETOPS_HOST") or "127.0.0.1",
        help="Address to listen on. Default: only this computer. [NETOPS_HOST]",
    )
    parser.add_argument("--port", type=int, default=env.get("NETOPS_PORT") or 8600, help="Default: 8600. [NETOPS_PORT]")
    parser.add_argument(
        "--allowed-host",
        action="append",
        help="A name or address that people type in their browser to reach the site from another computer. Repeatable. "
        "[NETOPS_ALLOWED_HOSTS, separated by commas]",
    )
    parser.add_argument(
        "--server",
        default=env.get("NETOPS_GNS3_SERVER"),
        help="Use this GNS3 server instead of the ones in the settings. [NETOPS_GNS3_SERVER]",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=env.get("NETOPS_DATA_DIR") or USER_APP_DIR / "data",
        help="Where progress is kept. [NETOPS_DATA_DIR]",
    )
    parser.add_argument(
        "--backup-dir",
        type=Path,
        default=env.get("NETOPS_BACKUP_DIR"),
        help="An existing folder for nightly copies, best on another disk. Default: no backups. [NETOPS_BACKUP_DIR]",
    )
    parser.add_argument(
        "--instance",
        default=env.get("NETOPS_INSTANCE") or "",
        help="A short name for this site, such as home. It is part of the names of its labs and backups. "
        "[NETOPS_INSTANCE]",
    )
    parser.add_argument(
        "--restore",
        metavar="COPY",
        default=env.get("NETOPS_RESTORE"),
        help="Go back to this copy in the backup folder before starting. Each copy is only restored once. "
        "[NETOPS_RESTORE]",
    )
    options = parser.parse_args(arguments)
    if options.restore and not options.backup_dir:
        parser.error("--restore needs --backup-dir.")
    if options.restore == "latest":
        parser.error("--restore needs the file name of a copy, because the latest one changes.")
    if options.instance and not re.fullmatch(r"[a-z0-9-]{1,20}", options.instance):
        parser.error("--instance can have up to 20 lowercase letters, digits and hyphens.")
    if options.allowed_host is None:
        options.allowed_host = [name.strip() for name in env.get("NETOPS_ALLOWED_HOSTS", "").split(",") if name.strip()]
    return options


def this_build() -> str:
    """Name the version, and in a container also the commit it was built from."""
    version = (APP_DIR / "VERSION").read_text(encoding="utf-8").strip()
    return f"{version} {os.environ.get('NETOPS_BUILD', '')}".strip()


def main() -> int:
    args = read_options()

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

    if finish_restore(args.data_dir):
        print("The database was restored from a backup.")
    schedule = None
    if args.backup_dir:
        backups = Backups(args.data_dir, args.backup_dir, args.instance or DEFAULT_INSTANCE)
        try:
            if args.restore and restore_once(backups, args.restore):
                print(f"The database was restored from {args.restore}.")
        except (BackupError, OSError) as exc:
            # Starting anyway would let learners work with a database that is about to be replaced.
            print(f"The site did not start, because the restore failed. {exc}", file=sys.stderr)
            return 1
        schedule = BackupSchedule(backups)
        schedule.back_up_before_update(this_build())

    app = create_app(
        catalog,
        servers,
        settings,
        args.data_dir,
        APP_DIR / "web" / "build",
        args.allowed_host,
        args.instance,
        schedule,
        os.environ.get("NETOPS_BUILD", ""),
    )
    print(f"NetOps Labs is starting at http://{args.host}:{args.port}")
    uvicorn.run(
        app,
        host=args.host,
        port=args.port,
        log_level="warning",
        ws_ping_interval=SECONDS_BETWEEN_PINGS,
        timeout_graceful_shutdown=SECONDS_TO_STOP,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
