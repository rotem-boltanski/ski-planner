"""Memory for the planner: who is skiing and which runs they have already done.

Plain SQLite from the standard library (no extra install). One file holds everything.
Runs are identified by a text key chosen by the caller, for example "n_6.78_46.18->n_6.79_46.19".
"""

import json
import sqlite3
import threading
from datetime import date
from pathlib import Path

DISCIPLINES = ("ski", "snowboard")

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    level INTEGER NOT NULL CHECK (level BETWEEN 1 AND 5),
    discipline TEXT NOT NULL CHECK (discipline IN ('ski', 'snowboard')),
    notes TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS groups (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    settings TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS group_members (
    group_id INTEGER NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
    member_id INTEGER NOT NULL REFERENCES members(id) ON DELETE CASCADE,
    PRIMARY KEY (group_id, member_id)
);
CREATE TABLE IF NOT EXISTS runs_done (
    member_id INTEGER NOT NULL REFERENCES members(id) ON DELETE CASCADE,
    area TEXT NOT NULL,
    run_key TEXT NOT NULL,
    done_on TEXT NOT NULL,
    PRIMARY KEY (member_id, area, run_key)
);
"""


def _locked(method):
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)

    wrapper.__name__ = method.__name__
    wrapper.__doc__ = method.__doc__
    return wrapper


class MemberNotFoundError(LookupError):
    """Raised when a member id does not exist."""


class GroupNotFoundError(LookupError):
    """Raised when a group (trip) id does not exist."""


class Store:
    def __init__(self, path: str | Path = ":memory:"):
        # the web server uses several threads, so one lock guards the single connection
        self._lock = threading.RLock()
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA foreign_keys = ON")
        self._db.executescript(SCHEMA)

    @_locked
    def close(self) -> None:
        self._db.close()

    # --- members -------------------------------------------------------

    @_locked
    def add_member(self, name: str, level: int, discipline: str = "ski", notes: str = "") -> int:
        name = name.strip()
        _check(name, level, discipline)
        with self._db:
            cursor = self._db.execute(
                "INSERT INTO members (name, level, discipline, notes) VALUES (?, ?, ?, ?)",
                (name, level, discipline, notes),
            )
        return cursor.lastrowid

    @_locked
    def update_member(self, member_id: int, *, name=None, level=None, discipline=None, notes=None) -> None:
        current = self.get_member(member_id)
        merged = {
            "name": current["name"] if name is None else name.strip(),
            "level": current["level"] if level is None else level,
            "discipline": current["discipline"] if discipline is None else discipline,
            "notes": current["notes"] if notes is None else notes,
        }
        _check(merged["name"], merged["level"], merged["discipline"])
        with self._db:
            self._db.execute(
                "UPDATE members SET name = ?, level = ?, discipline = ?, notes = ? WHERE id = ?",
                (merged["name"], merged["level"], merged["discipline"], merged["notes"], member_id),
            )

    @_locked
    def get_member(self, member_id: int) -> dict:
        row = self._db.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
        if row is None:
            raise MemberNotFoundError(f"no member with id {member_id}")
        return dict(row)

    @_locked
    def members(self) -> list[dict]:
        rows = self._db.execute("SELECT * FROM members ORDER BY name").fetchall()
        return [dict(r) for r in rows]

    @_locked
    def delete_member(self, member_id: int) -> None:
        self.get_member(member_id)  # raises if missing
        with self._db:
            self._db.execute("DELETE FROM members WHERE id = ?", (member_id,))

    # --- runs already done ----------------------------------------------

    @_locked
    def mark_done(self, member_id: int, area: str, run_keys, day: date | None = None) -> int:
        """Remember runs as done. Returns how many were new (repeats are ignored)."""
        self.get_member(member_id)
        stamp = (day or date.today()).isoformat()
        before = self._count(member_id, area)
        with self._db:
            self._db.executemany(
                "INSERT OR IGNORE INTO runs_done (member_id, area, run_key, done_on) VALUES (?, ?, ?, ?)",
                [(member_id, area, key, stamp) for key in run_keys],
            )
        return self._count(member_id, area) - before

    @_locked
    def done_runs(self, member_id: int, area: str) -> set[str]:
        rows = self._db.execute(
            "SELECT run_key FROM runs_done WHERE member_id = ? AND area = ?", (member_id, area)
        ).fetchall()
        return {r["run_key"] for r in rows}

    @_locked
    def done_by_all(self, member_ids, area: str) -> set[str]:
        """Runs that EVERY member of the group has done: only those count as 'seen' for the group."""
        sets = [self.done_runs(m, area) for m in member_ids]
        return set.intersection(*sets) if sets else set()

    @_locked
    def forget(self, member_id: int, area: str) -> int:
        """Clear the history of one member in one area. Returns how many rows were removed."""
        with self._db:
            cursor = self._db.execute(
                "DELETE FROM runs_done WHERE member_id = ? AND area = ?", (member_id, area)
            )
        return cursor.rowcount

    # --- groups (trips): the shared choices of a few members ------------------
    # A member (profile) is personal: level, discipline, notes, history.
    # A group is the trip: area, dates, hours, breaks, start and end, and who comes along.

    @_locked
    def add_group(self, name: str, settings: dict | None = None, member_ids=()) -> int:
        name = name.strip()
        if not name:
            raise ValueError("name must not be empty")
        for member_id in member_ids:
            self.get_member(member_id)
        with self._db:
            cursor = self._db.execute(
                "INSERT INTO groups (name, settings) VALUES (?, ?)", (name, json.dumps(settings or {}))
            )
            self._set_group_members(cursor.lastrowid, member_ids)
        return cursor.lastrowid

    @_locked
    def update_group(self, group_id: int, *, name=None, settings=None, member_ids=None) -> None:
        current = self.get_group(group_id)
        new_name = current["name"] if name is None else name.strip()
        if not new_name:
            raise ValueError("name must not be empty")
        if member_ids is not None:
            for member_id in member_ids:
                self.get_member(member_id)
        with self._db:
            self._db.execute(
                "UPDATE groups SET name = ?, settings = ? WHERE id = ?",
                (new_name, json.dumps(current["settings"] if settings is None else settings), group_id),
            )
            if member_ids is not None:
                self._set_group_members(group_id, member_ids)

    @_locked
    def get_group(self, group_id: int) -> dict:
        row = self._db.execute("SELECT * FROM groups WHERE id = ?", (group_id,)).fetchone()
        if row is None:
            raise GroupNotFoundError(f"no group with id {group_id}")
        return self._group_dict(row)

    @_locked
    def groups(self) -> list[dict]:
        rows = self._db.execute("SELECT * FROM groups ORDER BY name").fetchall()
        return [self._group_dict(r) for r in rows]

    @_locked
    def delete_group(self, group_id: int) -> None:
        self.get_group(group_id)  # raises if missing
        with self._db:
            self._db.execute("DELETE FROM groups WHERE id = ?", (group_id,))

    def _set_group_members(self, group_id: int, member_ids) -> None:
        self._db.execute("DELETE FROM group_members WHERE group_id = ?", (group_id,))
        self._db.executemany(
            "INSERT OR IGNORE INTO group_members (group_id, member_id) VALUES (?, ?)",
            [(group_id, m) for m in member_ids],
        )

    def _group_dict(self, row) -> dict:
        ids = self._db.execute(
            "SELECT member_id FROM group_members WHERE group_id = ? ORDER BY member_id", (row["id"],)
        ).fetchall()
        return {
            "id": row["id"],
            "name": row["name"],
            "settings": json.loads(row["settings"]),
            "member_ids": [r["member_id"] for r in ids],
        }

    def _count(self, member_id: int, area: str) -> int:
        return self._db.execute(
            "SELECT COUNT(*) FROM runs_done WHERE member_id = ? AND area = ?", (member_id, area)
        ).fetchone()[0]


def _check(name: str, level: int, discipline: str) -> None:
    if not name:
        raise ValueError("name must not be empty")
    if not isinstance(level, int) or not 1 <= level <= 5:
        raise ValueError("level must be a whole number from 1 to 5")
    if discipline not in DISCIPLINES:
        raise ValueError(f"discipline must be one of {DISCIPLINES}")
