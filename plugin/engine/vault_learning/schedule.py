"""Exam-aware review dates.

Exam dates come from the `Exams` section of `Courses/_learning/Timetable.md`
(a heading named Exams, at any level, then a `| Course | Exam |` table). The
first date in a row's Exam cell counts, written as ISO (`2025-01-14`) or as
`14 January 2025`; a cell with no date ("not set", "January") means no capping
for that course yet.

Rule: a review that would land after `exam - 2 days` is pulled into the final
week, on a day between `exam - 7` and `exam - 2` picked from the note's path,
so a course's notes spread over that week instead of piling onto one day. A
review already on or before `exam - 2` is untouched, and once the exam date has
passed nothing is capped. The ladder rung (`review_interval`) never changes:
only the date moves. Proof reviews (`proof_review`) follow the same rule.
"""
from __future__ import annotations

import datetime as dt
import re
import zlib

from .graph import canonical_code
from .state import LEARNING_DIR
from .vault import Vault

TIMETABLE_REL = f"{LEARNING_DIR}/Timetable.md"
WINDOW_START = 7     # days before the exam the final-week spread starts
LAST_LOOK = 2        # latest review: this many days before the exam
REVISION_DAYS = 21   # `due` flags revision mode inside this many days of an exam

MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august",
     "september", "october", "november", "december"], 1)}
ISO_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")
LONG_RE = re.compile(r"(\d{1,2})\s+(" + "|".join(MONTHS) + r")\s+(\d{4})", re.I)


def parse_date(cell: str) -> dt.date | None:
    """The first date in a table cell, ISO or '14 January 2025'; None if there is none."""
    hits = []
    for m in ISO_RE.finditer(cell):
        try:
            hits.append((m.start(), dt.date(int(m[1]), int(m[2]), int(m[3]))))
        except ValueError:
            pass
    for m in LONG_RE.finditer(cell):
        try:
            hits.append((m.start(), dt.date(int(m[3]), MONTHS[m[2].lower()], int(m[1]))))
        except ValueError:
            pass
    return min(hits)[1] if hits else None


def read_exams(v: Vault) -> dict[str, dt.date]:
    """Course code -> exam date, from the Timetable's Exams table. Rows without a date are left out."""
    if not v.exists(TIMETABLE_REL):
        return {}
    out, in_section = {}, False
    for line in v.read_text(TIMETABLE_REL).splitlines():
        if line.startswith("#"):
            in_section = line.lstrip("#").strip().lower() == "exams"
            continue
        if not in_section or not line.lstrip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2 or not cells[0] or cells[0].lower() == "course" or set(cells[0]) <= {"-", ":"}:
            continue
        d = parse_date(cells[1])
        if d:
            out[canonical_code(cells[0])] = d
    return out


def exam_cap(review: dt.date, today: dt.date, exam: dt.date | None, key: str) -> tuple[dt.date, bool]:
    """(review date, whether it was moved). See the module docstring for the rule."""
    if exam is None or exam <= today:
        return review, False
    last = exam - dt.timedelta(days=LAST_LOOK)
    if review <= last:
        return review, False
    lo = max(today + dt.timedelta(days=1), exam - dt.timedelta(days=WINDOW_START))
    if lo > last:                    # inside the last two days: nothing earlier to move to
        return review, False
    span = (last - lo).days + 1
    return lo + dt.timedelta(days=zlib.crc32(key.encode("utf-8")) % span), True


def exams_ahead(v: Vault, today: dt.date) -> list[dict]:
    """Upcoming exams with days to go and whether revision mode is on."""
    return sorted(({"course": c, "exam": d.isoformat(), "days_to_go": (d - today).days,
                    "revision": (d - today).days <= REVISION_DAYS}
                   for c, d in read_exams(v).items() if d >= today), key=lambda x: x["exam"])
