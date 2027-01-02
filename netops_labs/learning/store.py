"""Keep running labs, notes and finished lessons in a small database file."""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

# A lab session goes from building to ready, and from there to removed. It can fail while building.
BUILDING = "building"
READY = "ready"
FAILED = "failed"
REMOVED = "removed"

DATABASE_NAME = "learning.sqlite3"

SCHEMA = """
CREATE TABLE lab_sessions (
    id TEXT PRIMARY KEY,
    lab_id TEXT NOT NULL,
    server_id TEXT NOT NULL,
    project_id TEXT,
    status TEXT NOT NULL,
    mode TEXT NOT NULL,
    step INTEGER NOT NULL DEFAULT 0,
    hints_shown INTEGER NOT NULL DEFAULT 0,
    notes TEXT NOT NULL DEFAULT '',
    nodes TEXT NOT NULL DEFAULT '{}',
    problems TEXT NOT NULL DEFAULT '[]',
    completed INTEGER NOT NULL DEFAULT 0,
    started_at TEXT NOT NULL,
    removed_at TEXT
);
CREATE TABLE finished_lessons (lesson_id TEXT PRIMARY KEY, finished_at TEXT NOT NULL);
"""
SCHEMA_VERSION = 1
# Added after the first release, without a new version number, so that an older site still opens the database.
MY_TRACKS = "CREATE TABLE my_tracks (track_id TEXT PRIMARY KEY, used_at TEXT NOT NULL)"
# Also added later. `known` lists the titles of the modules that the learner can leave for later.
SKILL_CHECKS = """
CREATE TABLE IF NOT EXISTS skill_checks (track_id TEXT PRIMARY KEY, known TEXT NOT NULL, taken_at TEXT NOT NULL)
"""
# Also added later. What each device showed when its lab was ready, and the result of the last check.
CHECKED_WORK = """
CREATE TABLE IF NOT EXISTS first_settings (
    session_id TEXT, device TEXT, settings TEXT NOT NULL, PRIMARY KEY (session_id, device)
);
CREATE TABLE IF NOT EXISTS last_checks (session_id TEXT PRIMARY KEY, outcome TEXT NOT NULL);
"""
# Added later as well. Settings of one device that the learner may want to go back to.
CHECKPOINTS = """
CREATE TABLE IF NOT EXISTS checkpoints (
    id TEXT PRIMARY KEY, session_id TEXT NOT NULL, device TEXT NOT NULL, name TEXT NOT NULL,
    saved_at TEXT NOT NULL, settings TEXT NOT NULL
);
"""
# Added later too. Projects of closed labs that are still to be deleted from their server.
REMOVALS = """
CREATE TABLE IF NOT EXISTS removals (project_id TEXT PRIMARY KEY, server_id TEXT NOT NULL)
"""
# For each device. An older one makes room for a new one.
CHECKPOINTS_KEPT = 5
JSON_FIELDS = ("nodes", "problems")


def _moment() -> str:
    """A time that also tells apart two clicks in the same second."""
    return datetime.now(timezone.utc).isoformat()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class LearningStore:
    """Every call opens its own connection, so it can be used from any thread."""

    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as connection:
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version > SCHEMA_VERSION:
                raise RuntimeError(f"{path} was written by a newer version of NetOps Labs.")
            if version == 0:
                connection.executescript(f"{SCHEMA} PRAGMA user_version = {SCHEMA_VERSION};")
            found = connection.execute("SELECT 1 FROM sqlite_master WHERE name = 'my_tracks'").fetchone()
            # True once, when tracks can first be joined. The site then joins the ones already in use.
            self.new_to_tracks = not found
            if not found:
                connection.execute(MY_TRACKS)
            connection.execute(SKILL_CHECKS)
            connection.executescript(CHECKED_WORK + CHECKPOINTS)
            connection.execute(REMOVALS)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        return connection

    def _query(self, sql: str, *values: Any) -> List[sqlite3.Row]:
        with closing(self._connect()) as connection:
            return connection.execute(sql, values).fetchall()

    def _write(self, sql: str, *values: Any) -> int:
        with closing(self._connect()) as connection, connection:
            return connection.execute(sql, values).rowcount

    def add_session(self, lab_id: str, server_id: str, mode: str) -> Dict[str, Any]:
        session_id = uuid.uuid4().hex
        self._write(
            "INSERT INTO lab_sessions (id, lab_id, server_id, status, mode, started_at) VALUES (?, ?, ?, ?, ?, ?)",
            *(session_id, lab_id, server_id, BUILDING, mode, _now()),
        )
        return self.session(session_id)

    def session(self, session_id: str) -> Dict[str, Any]:
        """Return a session. Raise KeyError if there is none."""
        rows = self._query("SELECT * FROM lab_sessions WHERE id = ?", session_id)
        if not rows:
            raise KeyError(session_id)
        return self._as_session(rows[0])

    def current_sessions(self) -> List[Dict[str, Any]]:
        """Return the sessions that still have something on a server, newest first."""
        rows = self._query("SELECT * FROM lab_sessions WHERE status != ? ORDER BY rowid DESC", REMOVED)
        return [self._as_session(row) for row in rows]

    @staticmethod
    def _as_session(row: sqlite3.Row) -> Dict[str, Any]:
        session = dict(row)
        for field in JSON_FIELDS:
            session[field] = json.loads(session[field])
        session["completed"] = bool(session["completed"])
        return session

    def update_session(self, session_id: str, only_if_status: Optional[str] = None, **fields: Any) -> bool:
        """Change fields of a session. Return False if it no longer has the expected status."""
        for field in JSON_FIELDS:
            if field in fields:
                fields[field] = json.dumps(fields[field])
        if fields.get("status") == REMOVED:
            fields["removed_at"] = _now()
        assignments = ", ".join(f"{field} = ?" for field in fields)
        sql, values = f"UPDATE lab_sessions SET {assignments} WHERE id = ?", [*fields.values(), session_id]
        if only_if_status:
            sql, values = f"{sql} AND status = ?", [*values, only_if_status]
        return self._write(sql, *values) == 1

    def close_session(self, session_id: str, **result: Any) -> None:
        """Mark a session removed, and remember that its project, if it has one, is still to be deleted.

        Both are written at once, so a site that stops here never loses track of the project.
        """
        fields = {**result, "status": REMOVED, "removed_at": _now()}
        assignments = ", ".join(f"{field} = ?" for field in fields)
        with closing(self._connect()) as connection, connection:
            connection.execute(
                "INSERT OR REPLACE INTO removals"
                " SELECT project_id, server_id FROM lab_sessions WHERE id = ? AND project_id IS NOT NULL",
                (session_id,),
            )
            connection.execute(f"UPDATE lab_sessions SET {assignments} WHERE id = ?", (*fields.values(), session_id))

    def removals(self) -> List[Dict[str, Any]]:
        """List the projects that are still to be deleted."""
        return [dict(row) for row in self._query("SELECT project_id, server_id FROM removals ORDER BY rowid")]

    def forget_removal(self, project_id: str) -> None:
        self._write("DELETE FROM removals WHERE project_id = ?", project_id)

    def forget_session(self, session_id: str) -> None:
        """Drop a session with everything it saved. Earlier runs of the same lab stay."""
        self.forget_checks(session_id)
        self.forget_checkpoints(session_id)
        self._write("DELETE FROM lab_sessions WHERE id = ?", session_id)

    def save_first_settings(self, session_id: str, device: str, settings: str) -> None:
        """Keep what a device showed before the learner changed anything."""
        self._write("INSERT OR REPLACE INTO first_settings VALUES (?, ?, ?)", session_id, device, settings)

    def forget_first_settings(self, session_id: str, device: str) -> None:
        self._write("DELETE FROM first_settings WHERE session_id = ? AND device = ?", session_id, device)

    def first_settings(self, session_id: str) -> Dict[str, str]:
        rows = self._query("SELECT device, settings FROM first_settings WHERE session_id = ?", session_id)
        return {row["device"]: row["settings"] for row in rows}

    def save_last_check(self, session_id: str, outcome: Dict[str, Any]) -> None:
        self._write("INSERT OR REPLACE INTO last_checks VALUES (?, ?)", session_id, json.dumps(outcome))

    def last_check(self, session_id: str) -> Optional[Dict[str, Any]]:
        rows = self._query("SELECT outcome FROM last_checks WHERE session_id = ?", session_id)
        return json.loads(rows[0]["outcome"]) if rows else None

    def forget_checks(self, session_id: str) -> None:
        """Drop what is known about the devices and the checks of a session, because its lab is gone."""
        self._write("DELETE FROM first_settings WHERE session_id = ?", session_id)
        self._write("DELETE FROM last_checks WHERE session_id = ?", session_id)

    def add_checkpoint(self, session_id: str, device: str, name: str, settings: str) -> None:
        self._write(
            "INSERT INTO checkpoints VALUES (?, ?, ?, ?, ?, ?)",
            *(uuid.uuid4().hex, session_id, device, name, _now(), settings),
        )
        self._write(
            "DELETE FROM checkpoints WHERE session_id = ? AND device = ? AND rowid NOT IN"
            " (SELECT rowid FROM checkpoints WHERE session_id = ? AND device = ? ORDER BY rowid DESC LIMIT ?)",
            *(session_id, device, session_id, device, CHECKPOINTS_KEPT),
        )

    def checkpoints(self, session_id: str) -> List[Dict[str, Any]]:
        """List the checkpoints of a lab, newest first, without the settings in them."""
        rows = self._query(
            "SELECT id, device, name, saved_at FROM checkpoints WHERE session_id = ? ORDER BY rowid DESC", session_id
        )
        return [dict(row) for row in rows]

    def checkpoint(self, session_id: str, checkpoint_id: str) -> Dict[str, Any]:
        """Return a checkpoint with its settings. Raise KeyError if there is none."""
        rows = self._query("SELECT * FROM checkpoints WHERE session_id = ? AND id = ?", session_id, checkpoint_id)
        if not rows:
            raise KeyError(checkpoint_id)
        return dict(rows[0])

    def forget_checkpoints(self, session_id: str) -> None:
        self._write("DELETE FROM checkpoints WHERE session_id = ?", session_id)

    def my_tracks(self) -> List[str]:
        """Return the joined tracks, the one used last first."""
        rows = self._query("SELECT track_id FROM my_tracks ORDER BY used_at DESC, rowid DESC")
        return [row["track_id"] for row in rows]

    def join_track(self, track_id: str) -> None:
        self._write("INSERT OR REPLACE INTO my_tracks VALUES (?, ?)", track_id, _moment())

    def use_track(self, track_id: str) -> None:
        """Note that a joined track was used. Other tracks stay as they are."""
        self._write("UPDATE my_tracks SET used_at = ? WHERE track_id = ?", _moment(), track_id)

    def leave_track(self, track_id: str) -> None:
        self._write("DELETE FROM my_tracks WHERE track_id = ?", track_id)

    def save_skill_check(self, track_id: str, known: List[str]) -> None:
        """Keep the result of a skill check in place of an earlier one."""
        self._write("INSERT OR REPLACE INTO skill_checks VALUES (?, ?, ?)", track_id, json.dumps(known), _moment())

    def skill_check(self, track_id: str) -> Optional[Dict[str, Any]]:
        """Return the modules a learner knew, and when that was found out. None without a result."""
        rows = self._query("SELECT known, taken_at FROM skill_checks WHERE track_id = ?", track_id)
        return {"known": set(json.loads(rows[0]["known"])), "taken_at": rows[0]["taken_at"]} if rows else None

    def forget_skill_check(self, track_id: str) -> None:
        self._write("DELETE FROM skill_checks WHERE track_id = ?", track_id)

    def activity(self) -> Dict[tuple, str]:
        """Say when each lab was last started or finished, and each lesson finished.

        A lab that was removed before its devices were ready does not count.
        """
        labs = self._query(
            "SELECT lab_id, MAX(COALESCE(removed_at, started_at)) AS at FROM lab_sessions "
            "WHERE status != ? OR completed OR nodes != '{}' GROUP BY lab_id",
            REMOVED,
        )
        lessons = self._query("SELECT lesson_id, finished_at AS at FROM finished_lessons")
        return {
            **{("lab", row["lab_id"]): row["at"] for row in labs},
            **{("lesson", row["lesson_id"]): row["at"] for row in lessons},
        }

    def completed_labs(self) -> Set[str]:
        return {row["lab_id"] for row in self._query("SELECT DISTINCT lab_id FROM lab_sessions WHERE completed")}

    def tried_labs(self) -> Set[str]:
        """Return the labs that were taken and removed again without being solved. A running one is not among them."""
        rows = self._query(
            "SELECT lab_id FROM lab_sessions GROUP BY lab_id "
            "HAVING MAX(completed) = 0 AND MIN(status = ?) = 1 AND MAX(nodes != '{}') = 1",
            REMOVED,
        )
        return {row["lab_id"] for row in rows}

    def finish_lesson(self, lesson_id: str) -> None:
        self._write("INSERT OR IGNORE INTO finished_lessons VALUES (?, ?)", lesson_id, _now())

    def finished_lessons(self) -> Set[str]:
        return {row["lesson_id"] for row in self._query("SELECT lesson_id FROM finished_lessons")}
