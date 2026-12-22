"""The relearn list: notes the learner has said they need to relearn.

While a note is on it, `due` (with its Error Log redos) and `grill` leave it
out, so reviews stop asking about something the learner already knows they
have lost. A recorded pass takes it off, and the ordinary schedule carries on
from there; `relearn drop` takes one off without a pass. `/learn:teach
<COURSE> relearn` works through it. Kept in `Courses/_learning/relearn.csv`,
beside the attempt log, so it works the same in a vault and in a library's
state folder.
"""
from __future__ import annotations

import csv
import datetime as dt
import io

from .state import LEARNING_DIR
from .vault import Vault

REL = f"{LEARNING_DIR}/relearn.csv"
COLUMNS = ["date", "course", "note", "path"]


def read_relearn(v: Vault) -> list[dict]:
    if not v.exists(REL):
        return []
    return [r for r in csv.DictReader(io.StringIO(v.read_text(REL))) if r.get("path")]


def _write(v: Vault, rows: list[dict]) -> None:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator="\n")
    w.writeheader()
    w.writerows({k: r.get(k, "") for k in COLUMNS} for r in rows)
    v.write_text(REL, buf.getvalue())


def add(v: Vault, notes: list[tuple[str, str]], today: dt.date) -> list[str]:
    """Put (path, course) pairs on the list; returns the names that were not on it already."""
    rows = read_relearn(v)
    have, new = {r["path"] for r in rows}, []
    for rel, course in notes:
        if rel not in have:
            have.add(rel)
            new.append(v.note(rel).name)
            rows.append({"date": today.isoformat(), "course": course, "note": new[-1], "path": rel})
    if new:
        _write(v, rows)
    return new


def drop(v: Vault, paths: list[str]) -> list[str]:
    """Take paths off the list; returns the names removed. Writes only when something changes."""
    rows = read_relearn(v)
    gone = [r["note"] for r in rows if r["path"] in paths]
    if gone:
        _write(v, [r for r in rows if r["path"] not in paths])
    return gone
