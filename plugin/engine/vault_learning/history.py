"""Attempt log and retention stats.

Every `record` appends one row to `Courses/_learning/record-log.csv` (append
only: a data row is never rewritten). `stats` reads it back:

- retention by gap: scheduled reviews only (the node was due on the day),
  grouped by the days that really passed since the last attempt. The target is
  85 to 90 percent; below 80 the gap is too long, above 95 it could be longer.
  `pass_rate_by_rung` groups by the ladder rung instead and gives no verdict: a
  1-day review done a month late still counts there as a 1-day one.
- slips and one-piece checks (source `piece`) are left out of the rates.
- by course, calibration (pass rate per confidence), pass rate per cue class
  and proofs by stage.

A row's `cue` is how the question was dressed (CUES, the method's "Varying the
cue"): a node that passes only in its `lecture` dress has not transferred. The
cue is logged only; it never changes the schedule. A log written before a
column existed reads back with that column empty; its header line is upgraded
in place on the next append.

History starts with the first `record` after this log was added, so early
stats are thin.
"""
from __future__ import annotations

import csv
import datetime as dt
import io

from .state import LEARNING_DIR
from .vault import Vault

LOG_REL = f"{LEARNING_DIR}/record-log.csv"
COLUMNS = ["date", "course", "note", "kind", "result", "confidence", "stage", "level_before",
           "rung_before", "gap_days", "was_due", "review_after", "exam_capped", "source", "cue"]
CUES = ("lecture", "notation", "setting", "reverse", "twin", "combined")
MIN_N = 10
TARGET = (0.85, 0.90)


def append_log(v: Vault, row: dict) -> None:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator="\n")
    old = v.read_text(LOG_REL) if v.exists(LOG_REL) else ""
    if not old.strip():
        old = ""
        w.writeheader()
    w.writerow({k: ("" if row.get(k) is None else row.get(k)) for k in COLUMNS})
    head, sep, rest = old.partition("\n")
    cols = head.strip().split(",")
    if old and cols != COLUMNS and COLUMNS[:len(cols)] == cols:
        old = ",".join(COLUMNS) + sep + rest      # an older header: add the new columns, rows untouched
    if old and not old.endswith("\n"):
        old += "\n"
    v.write_text(LOG_REL, old + buf.getvalue())


def read_log(v: Vault) -> list[dict]:
    if not v.exists(LOG_REL):
        return []
    return list(csv.DictReader(io.StringIO(v.read_text(LOG_REL))))


def last_cues(rows: list[dict]) -> dict[str, list[str]]:
    """Note name -> its logged cues, oldest first (rows without a cue skipped)."""
    out: dict[str, list[str]] = {}
    for r in rows:
        if r.get("kind") == "node" and r.get("cue"):
            out.setdefault(r["note"], []).append(r["cue"])
    return out


def last_results(rows: list[dict]) -> dict[str, str]:
    """Note name -> its newest logged result, pass or fail (proof attempts skipped).

    `fail_streak` cannot say this: it resets when a second fail drops the level.
    """
    return {r["note"]: r["result"] for r in rows if r.get("kind") == "node"}


def easy(rows: list[dict], course: str, note: str) -> bool:
    """True when the note's last two logged attempts were both clean passes: no slip, no
    `?` (confidence 1 or 2) and not a one-piece check. A late pass then earns the wait."""
    last = [r for r in rows if r.get("kind") == "node" and r.get("note") == note
            and (r.get("course") or "") == course][-2:]
    return len(last) == 2 and all(r.get("result") == "pass" and r.get("confidence") not in ("1", "2")
                                  and r.get("source") != "piece" for r in last)


def _rate(rows: list[dict]) -> dict:
    """Pass rate over passes and fails; slips are counted apart and left out of it."""
    slips = sum(r["result"] == "slip" for r in rows)
    n = len(rows) - slips
    p = sum(r["result"] == "pass" for r in rows)
    out = {"n": n, "passed": p, "rate": round(p / n, 3) if n else None}
    if slips:
        out["slips"] = slips
    return out


GAPS = [(0, 2, "1-2d"), (3, 5, "3-5d"), (6, 10, "6-10d"), (11, 20, "11-20d"),
        (21, 35, "21-35d"), (36, 10 ** 6, "36d+")]     # days that really passed


def _verdict(r: dict) -> str:
    if r["n"] < MIN_N:
        return f"too few (under {MIN_N})"
    if r["rate"] < 0.80:
        return "gap too long: pass rate under 80%"
    if r["rate"] > 0.95:
        return "gap could be longer: over 95%"
    return "on target" if TARGET[0] <= r["rate"] <= TARGET[1] else "fine"


def _rung(r: dict) -> int | None:
    try:
        return int(r.get("rung_before") or "")
    except ValueError:
        return None


def _gap(r: dict) -> int | None:
    try:
        return int(r.get("gap_days") or "")
    except ValueError:
        return None


def stats(v: Vault, which: str | None, since: dt.date | None) -> dict:
    rows = read_log(v)
    mixed = which in (None, "mixed", "all")
    if not mixed:
        rows = [r for r in rows if (r.get("course") or "").upper() == which.upper()]
    if since:
        rows = [r for r in rows if (r.get("date") or "") >= since.isoformat()]
    nodes = [r for r in rows if r.get("kind") == "node"]
    nodes = [r for r in nodes if r.get("source") != "piece"]
    reviews = [r for r in nodes if r.get("was_due") == "1"]
    by_gap = {}
    for lo, hi, label in GAPS:
        rr = _rate([r for r in reviews if _gap(r) is not None and lo <= _gap(r) <= hi])
        if rr["n"] or rr.get("slips"):
            by_gap[label] = {**rr, "verdict": _verdict(rr)}
    by_rung = {}
    for rung in sorted({_rung(r) for r in reviews} - {None}):
        rr = _rate([r for r in reviews if _rung(r) == rung])
        by_rung[f"{rung}d"] = rr
    by_course = {c: _rate([r for r in reviews if r.get("course") == c])
                 for c in sorted({r.get("course") or "" for r in reviews})}
    calibration = {c: _rate([r for r in nodes if r.get("confidence") == c])
                   for c in sorted({r.get("confidence") for r in nodes if r.get("confidence")})}
    by_cue = {c: _rate([r for r in nodes if r.get("cue") == c])
              for c in CUES if any(r.get("cue") == c for r in nodes)}
    proofs = [r for r in rows if r.get("kind") == "proof"]
    by_stage = {f"stage {s}": _rate([r for r in proofs if r.get("stage") == s])
                for s in sorted({r.get("stage") for r in proofs if r.get("stage")})}
    dates = sorted(r.get("date") or "" for r in rows)
    return {"course": "mixed" if mixed else which, "attempts": len(rows),
            "first": dates[0] if dates else None, "last": dates[-1] if dates else None,
            "reviews": _rate(reviews), "retention_by_gap": by_gap, "pass_rate_by_rung": by_rung,
            "reviews_by_course": by_course,
            "calibration_by_confidence": calibration, "by_cue": by_cue, "proofs_by_stage": by_stage,
            "target": "85 to 90% at every gap",
            "note": "retention counts scheduled reviews only, by the days that really passed; slips and one-piece "
                    "checks are left out of the rates; probes, lock-ins and early reviews are in attempts"}
