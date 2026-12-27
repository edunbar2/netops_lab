"""Keep checked copies of the learning site's database in a second place, and restore them.

    python -m netops_labs.learning.backup now
    python -m netops_labs.learning.backup list
    python -m netops_labs.learning.backup restore latest

The site makes its own copies each night and before an update. docs/STORAGE.md has the whole picture.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import threading
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, List, Optional, Sequence

from netops_labs.learning.store import DATABASE_NAME, SCHEMA_VERSION

DEFAULT_KEEP = 14
DEFAULT_INSTANCE = "netops"
BACKUP_HOUR = 3
SECONDS_BETWEEN_CHECKS = 300
RETRY_AFTER = timedelta(hours=1)
# One missed night can be a restart. After two, somebody should look.
TOO_OLD = timedelta(hours=36)

RESTORE_NAME = "restore.sqlite3"
REPLACED_NAME = "replaced-by-restore.sqlite3"
LAST_BUILD_NAME = "last-build.txt"
LAST_RESTORE_NAME = "last-restore.txt"
STAMP = "%Y%m%d-%H%M%S"


class BackupError(Exception):
    """Something the person who runs the site should read."""


def check_database(path: Path) -> None:
    """Raise BackupError if this is not a whole database that this version can read."""
    try:
        with closing(sqlite3.connect(path)) as database:
            result = database.execute("PRAGMA integrity_check").fetchone()[0]
            version = database.execute("PRAGMA user_version").fetchone()[0]
    except sqlite3.Error as exc:
        raise BackupError(f"{path.name} is damaged: {exc}") from exc
    if result != "ok":
        raise BackupError(f"{path.name} is damaged: {result}")
    if version == 0:
        raise BackupError(f"{path.name} is not a database of NetOps Labs.")
    if version > SCHEMA_VERSION:
        raise BackupError(f"{path.name} was written by a newer version of NetOps Labs.")


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Backups:
    """The copies of one instance. Several instances can use the same folder."""

    def __init__(self, data_dir: Path, folder: Path, instance: str = DEFAULT_INSTANCE, keep: int = DEFAULT_KEEP):
        self.database = data_dir / DATABASE_NAME
        self.data_dir = data_dir
        self.folder = folder
        self.instance = instance
        self.keep = keep
        self._name = re.compile(rf"learning-{re.escape(instance)}-(\d{{8}}-\d{{6}})\.sqlite3")
        self._one_at_a_time = threading.Lock()

    def copies(self) -> List[Path]:
        """Return the finished copies, oldest first."""
        if not self.folder.is_dir():
            # Making it could hide that a network share is not connected.
            raise BackupError(f"The backup folder {self.folder} does not exist.")
        return sorted(path for path in self.folder.iterdir() if self._name.fullmatch(path.name))

    def made_at(self, copy: Path) -> datetime:
        return datetime.strptime(self._name.fullmatch(copy.name)[1], STAMP).replace(tzinfo=timezone.utc)

    def back_up(self) -> Path:
        """Write a checked copy, and delete all but the newest ones."""
        with self._one_at_a_time:
            try:
                return self._back_up()
            except (OSError, sqlite3.Error) as exc:
                raise BackupError(f"The backup failed. {exc}") from exc

    def _back_up(self) -> Path:
        if not self.database.is_file():
            raise BackupError(f"There is no database at {self.database}.")
        self.copies()
        target = self.folder / f"learning-{self.instance}-{datetime.now(timezone.utc):{STAMP}}.sqlite3"
        unfinished = target.with_suffix(".partial")
        with tempfile.TemporaryDirectory() as temporary:
            # SQLite needs file locks, which network shares often lack. So the copy is made here first.
            copy = Path(temporary) / DATABASE_NAME
            with closing(sqlite3.connect(self.database, timeout=30)) as live, closing(sqlite3.connect(copy)) as copied:
                live.backup(copied)
            check_database(copy)
            try:
                shutil.copyfile(copy, unfinished)
                if _digest(unfinished) != _digest(copy):
                    raise BackupError("The copy in the backup folder differs from the database.")
                os.replace(unfinished, target)
            finally:
                unfinished.unlink(missing_ok=True)
        for old in self.copies()[: -self.keep]:
            old.unlink()
        return target

    def prepare_restore(self, name: str) -> Path:
        """Check a copy and put it beside the database. The site uses it when it starts again."""
        copies = self.copies()
        if name == "latest":
            if not copies:
                raise BackupError(f"There are no copies of '{self.instance}' in {self.folder}.")
            copy = copies[-1]
        else:
            copy = self.folder / Path(name).name
            if not copy.is_file():
                raise BackupError(f"There is no copy called {name} in {self.folder}.")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        unfinished = self.data_dir / f"{RESTORE_NAME}.partial"
        try:
            shutil.copyfile(copy, unfinished)
            check_database(unfinished)
            os.replace(unfinished, self.data_dir / RESTORE_NAME)
        finally:
            unfinished.unlink(missing_ok=True)
        return copy


def finish_restore(data_dir: Path) -> bool:
    """Swap in a database that `restore` has prepared. Only call this before the database is opened."""
    prepared = data_dir / RESTORE_NAME
    if not prepared.is_file():
        return False
    database = data_dir / DATABASE_NAME
    if database.is_file():
        os.replace(database, data_dir / REPLACED_NAME)
    for ending in ("-journal", "-wal", "-shm"):
        # These belong to the old database, and would damage the new one.
        leftover = data_dir / f"{DATABASE_NAME}{ending}"
        if leftover.exists():
            os.replace(leftover, data_dir / f"{REPLACED_NAME}{ending}")
    os.replace(prepared, database)
    return True


def restore_once(backups: Backups, name: str) -> bool:
    """Go back to a copy while the site starts, for when it cannot start with its present database.

    The setting that asks for this stays in place after the restore. So a copy is only used the
    first time, or every restart would throw away what learners did since.
    """
    done = backups.data_dir / LAST_RESTORE_NAME
    if done.is_file() and done.read_text(encoding="utf-8") == name:
        return False
    backups.prepare_restore(name)
    finish_restore(backups.data_dir)
    done.write_text(name, encoding="utf-8")
    return True


class BackupSchedule:
    """Back up each night while the site runs, and know whether that works."""

    def __init__(self, backups: Backups, now: Callable[[], datetime] = lambda: datetime.now().astimezone()):
        self.backups = backups
        self._now = now
        self._problem: Optional[str] = None
        self._failed_at: Optional[datetime] = None
        self._running_since = now()
        self._stop = threading.Event()

    def back_up_before_update(self, build: str) -> None:
        """Back up when another build of the app used this database last."""
        last_build = self.backups.data_dir / LAST_BUILD_NAME
        if self.backups.database.is_file() and (not last_build.is_file() or last_build.read_text() != build):
            if not self._try():
                return
        last_build.parent.mkdir(parents=True, exist_ok=True)
        last_build.write_text(build)

    def start(self) -> None:
        threading.Thread(target=self._run, name="backups", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        while not self._stop.is_set():
            self.back_up_if_due()
            self._stop.wait(SECONDS_BETWEEN_CHECKS)

    def back_up_if_due(self) -> None:
        now = self._now()
        if self._failed_at and now - self._failed_at < RETRY_AFTER:
            return
        due_since = now.replace(hour=BACKUP_HOUR, minute=0, second=0, microsecond=0)
        if due_since > now:
            due_since -= timedelta(days=1)
        # The folder tells when the last copy was made, so a night that the site slept through is made up for.
        last = self._last()
        if last is None or last < due_since:
            self._try()

    def _try(self) -> bool:
        try:
            print(f"Backup saved: {self.backups.back_up()}", flush=True)
        except BackupError as exc:
            print(exc, file=sys.stderr, flush=True)
            self._problem, self._failed_at = str(exc), self._now()
            return False
        self._problem = self._failed_at = None
        return True

    def _last(self) -> Optional[datetime]:
        try:
            copies = self.backups.copies()
        except (BackupError, OSError):
            return None
        return self.backups.made_at(copies[-1]) if copies else None

    def status(self) -> dict:
        """Say when the last copy was made, and whether somebody should look at the backups."""
        last = self._last()
        now = self._now()
        too_old = now - (last or self._running_since) > TOO_OLD
        return {
            "last": last.isoformat() if last else None,
            "working": self._problem is None and not too_old,
        }


def main(arguments: Optional[Sequence[str]] = None) -> int:
    env = os.environ
    parser = argparse.ArgumentParser(
        prog="python -m netops_labs.learning.backup", description="Back up and restore the learning site's database."
    )
    parser.add_argument("--data-dir", type=Path, default=env.get("NETOPS_DATA_DIR"), help="[NETOPS_DATA_DIR]")
    parser.add_argument("--backup-dir", type=Path, default=env.get("NETOPS_BACKUP_DIR"), help="[NETOPS_BACKUP_DIR]")
    parser.add_argument("--instance", default=env.get("NETOPS_INSTANCE") or DEFAULT_INSTANCE, help="[NETOPS_INSTANCE]")
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("now", help="Make a copy.")
    actions.add_parser("list", help="Show the copies of this instance.")
    restore = actions.add_parser("restore", help="Go back to a copy, once the site is started again.")
    restore.add_argument("name", help="The file name of a copy, or 'latest'.")
    args = parser.parse_args(arguments)
    if args.data_dir is None or args.backup_dir is None:
        parser.error("--data-dir and --backup-dir are needed.")
    backups = Backups(args.data_dir, args.backup_dir, args.instance)
    try:
        if args.action == "now":
            print(f"Saved {backups.back_up()}")
        elif args.action == "list":
            for copy in backups.copies():
                print(copy.name)
        else:
            print(f"{backups.prepare_restore(args.name).name} is ready. Restart the site to use it.")
    except (BackupError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
