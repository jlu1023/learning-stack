"""Learner state: mastery transitions, review ladder, due and next queries.

Fields (note frontmatter, or the progress store for human_authored notes):
  mastery          unseen | learning | secure | mastered   (missing = unseen)
  mastery_since    ISO date the current mastery level was reached
  last_quizzed     ISO date of the last lock-in or review attempt
  review           ISO date of the next review (the schema's existing field)
  review_interval  days, current rung of the 1, 3, 7, 21, 60 ladder
  fail_streak      consecutive fails since the last pass or level drop (missing = 0)

`updated:` is never bumped by a learner-state write: it means the content changed.
"""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, asdict

from .vault import Vault, set_frontmatter_fields

LEVELS = ["unseen", "learning", "secure", "mastered"]
LADDER = [1, 3, 7, 21, 60]
SECURE_AFTER_DAYS = 3
MASTERED_AFTER_DAYS = 21
FAILS_TO_DROP = 2   # consecutive fails before the level drops
LOW_CONFIDENCE = 2   # a pass at or below this keeps its rung and level (an answer marked `?`)
FIELDS = ["mastery", "mastery_since", "last_quizzed", "review", "review_interval", "fail_streak"]
LEARNING_DIR = "Courses/_learning"
PROGRESS_REL = f"{LEARNING_DIR}/progress.md"
ERROR_LOG_REL = f"{LEARNING_DIR}/Error Log.md"
LEARNER_MODEL_REL = f"{LEARNING_DIR}/Learner Model.md"


def _date(x) -> dt.date | None:
    if x is None or x == "":
        return None
    if isinstance(x, dt.datetime):
        return x.date()
    if isinstance(x, dt.date):
        return x
    m = re.match(r"(\d{4}-\d{2}-\d{2})", str(x))
    return dt.date.fromisoformat(m.group(1)) if m else None


@dataclass
class State:
    mastery: str = "unseen"
    mastery_since: dt.date | None = None
    last_quizzed: dt.date | None = None
    review: dt.date | None = None
    review_interval: int | None = None
    fail_streak: int = 0

    @classmethod
    def from_mapping(cls, d: dict) -> "State":
        m = str(d.get("mastery") or "unseen").strip().lower()
        if m not in LEVELS:
            m = "unseen"
        ri = d.get("review_interval")
        try:
            ri = int(ri) if ri not in (None, "") else None
        except (TypeError, ValueError):
            ri = None
        try:
            fs = max(int(d.get("fail_streak") or 0), 0)
        except (TypeError, ValueError):
            fs = 0
        return cls(m, _date(d.get("mastery_since")), _date(d.get("last_quizzed")),
                   _date(d.get("review")), ri, fs)

    def to_fields(self) -> dict:
        return {
            "mastery": self.mastery,
            "mastery_since": self.mastery_since.isoformat() if self.mastery_since else "",
            "last_quizzed": self.last_quizzed.isoformat() if self.last_quizzed else "",
            "review": self.review.isoformat() if self.review else "",
            "review_interval": self.review_interval if self.review_interval else "",
            # always written (0 included) so a reset clears an earlier streak
            "fail_streak": self.fail_streak,
        }

    def to_json(self) -> dict:
        d = asdict(self)
        return {k: (v.isoformat() if isinstance(v, dt.date) else v) for k, v in d.items()}


def teach_back_due(s: State, today: dt.date) -> bool:
    """True when only a teach-back can move this node on: secure for 21 days or more."""
    return (s.mastery == "secure" and s.mastery_since is not None
            and (today - s.mastery_since).days >= MASTERED_AFTER_DAYS)


def apply_slip(s: State, today: dt.date, repeat: bool = False) -> State:
    """A slip: the idea and the method were right and one small piece was not (a hypothesis
    left out, a sign, a dropped factor, a limit not converted).

    The level, the rung and the fail streak stay where they are, and the node comes back
    tomorrow, when the review asks only that piece. A slip on an unseen node makes it
    learning, as a first pass would.

    `repeat`: the same piece slipped again. However often it repeats it counts as one fail
    in total, so the streak is at least 1 and the rung goes back to 1 day, but slips alone
    never drop a level.
    """
    n = State(**asdict(s))
    n.last_quizzed = today
    if s.mastery == "unseen":
        n.mastery, n.mastery_since, n.review_interval = "learning", today, LADDER[0]
    elif not n.review_interval:
        n.review_interval = LADDER[0]
    if repeat:
        n.fail_streak, n.review_interval = max(s.fail_streak, 1), LADDER[0]
    n.review = today + dt.timedelta(days=1)
    return n


def apply_result(s: State, passed: bool, today: dt.date, confidence: int | None = None,
                 piece: bool = False, teach_back: bool = False, waited: int = 0) -> State:
    """Pure transition function; the method skill, 'Spacing and interleaving'.

    `confidence` (1 to 5, optional; the skills pass 2 for an answer the learner
    marked `?`): at 1 or 2 a pass keeps the rung and the level (a guess is not
    evidence); any other value changes nothing. A fail ignores it. A first pass
    on an unseen node always makes it learning. A slip is `apply_slip`.

    `piece`: a pass on the one-piece check after a slip, worth one rung at most and
    never a new level. `teach_back`: the only pass that turns secure into mastered.
    `waited`: days since the last attempt, given only for an easy node
    (`history.easy`): the pass earns the longest rung already survived when that
    beats the next one, never longer than the wait itself.
    """
    low = passed and confidence is not None and confidence <= LOW_CONFIDENCE
    lvl = LEVELS.index(s.mastery)
    n = State(**asdict(s))
    n.last_quizzed = today
    if passed:
        n.fail_streak = 0
        if s.mastery == "unseen":
            n.mastery, n.mastery_since, n.review_interval = "learning", today, LADDER[0]
        else:
            since = s.mastery_since or today
            if low or piece:
                pass
            elif s.mastery == "learning" and (today - since).days >= SECURE_AFTER_DAYS:
                n.mastery, n.mastery_since = "secure", today
            elif teach_back and teach_back_due(s, today):
                n.mastery, n.mastery_since = "mastered", today
            cur = s.review_interval or LADDER[0]
            higher = [x for x in LADDER if x > cur]
            if low:
                n.review_interval = cur
            else:
                n.review_interval = higher[0] if higher else LADDER[-1]
                if not piece:
                    n.review_interval = max([n.review_interval] + [x for x in LADDER if x <= waited])
    else:
        # one fail brings the node back tomorrow; only a second fail in a row drops the level
        n.fail_streak = s.fail_streak + 1
        if n.fail_streak >= FAILS_TO_DROP:
            if lvl > 0:
                n.mastery, n.mastery_since = LEVELS[lvl - 1], today
            n.fail_streak = 0
        n.review_interval = LADDER[0]
    n.review = today + dt.timedelta(days=n.review_interval)
    return n


# ---------- progress store (human_authored notes) ----------
PROGRESS_HEADER = ("| Note | Path | mastery | mastery_since | last_quizzed | review | review_interval | fail_streak |\n"
                   "|---|---|---|---|---|---|---|---|\n")
# rows written before fail_streak existed have 7 cells; they read as fail_streak 0
PROGRESS_CELLS = (7, 8)


def read_progress(v: Vault) -> dict[str, State]:
    if not v.exists(PROGRESS_REL):
        return {}
    out = {}
    for line in v.read_text(PROGRESS_REL).splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) not in PROGRESS_CELLS or cells[0] in ("Note", "---") or set(cells[0]) <= {"-"}:
            continue
        out[cells[1]] = State.from_mapping(dict(zip(FIELDS, cells[2:])))
    return out


def write_progress_row(v: Vault, rel: str, s: State) -> None:
    if not v.exists(PROGRESS_REL):      # first human-authored note: start the store
        v.write_text(PROGRESS_REL, "---\ntitle: \"progress\"\ntype: reference\n---\n\n"
                                   "# Progress store for human-authored notes\n\n" + PROGRESS_HEADER)
    text = v.read_text(PROGRESS_REL)
    f = s.to_fields()
    name = rel.rsplit("/", 1)[-1][:-3]
    row = f"| {name} | {rel} | " + " | ".join(str(f[k]) for k in FIELDS) + " |"
    lines = text.splitlines()
    for i, line in enumerate(lines):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) in PROGRESS_CELLS and cells[1] == rel:
            lines[i] = row
            break
    else:
        # append after the last table row
        last = max((i for i, l in enumerate(lines) if l.startswith("|")), default=len(lines) - 1)
        lines.insert(last + 1, row)
    v.write_text(PROGRESS_REL, "\n".join(lines) + "\n")


def read_state(v: Vault, rel: str, progress: dict[str, State] | None = None) -> State:
    note = v.note(rel)
    if note.human_authored:
        progress = read_progress(v) if progress is None else progress
        return progress.get(rel, State())
    return State.from_mapping(note.fm)


def write_state(v: Vault, rel: str, s: State) -> str:
    """Returns where the state went: 'frontmatter' or 'progress'."""
    note = v.note(rel)
    if note.human_authored:
        write_progress_row(v, rel, s)
        return "progress"
    text = v.read_text(rel)
    # empty values are not written: a missing field reads the same as an empty one
    fields = {k: val for k, val in s.to_fields().items() if val != ""}
    new = set_frontmatter_fields(text, fields)
    v.write_text(rel, new)
    return "frontmatter"


# ---------- error log ----------
ENTRY_RE = re.compile(r"^\s*-\s.*\[date::\s*(\d{4}-\d{2}-\d{2})\]")
FIELD_RE = re.compile(r"\[(\w+)::\s*([^\]]*)\]")


def read_error_log(v: Vault) -> list[dict]:
    if not v.exists(ERROR_LOG_REL):
        return []
    out = []
    for line in v.read_text(ERROR_LOG_REL).splitlines():
        if ENTRY_RE.match(line):
            d = {k: val.strip() for k, val in FIELD_RE.findall(line)}
            out.append(d)
    return out


# ---------- learner model ----------
def read_learner_model(v: Vault) -> dict[str, list[dict]]:
    """Note name -> its Learner Model lines, oldest first, as {date, text}.

    The Learner Model holds dated lines on how the learner holds a node, in their own
    words, appended by the teaching session (never by the engine):
    `- [date:: YYYY-MM-DD] [course:: CODE] [node:: Name] Held as: ... Shaky: ...`.
    The text is everything after the last field. Lines without a node are skipped."""
    if not v.exists(LEARNER_MODEL_REL):
        return {}
    out: dict[str, list[dict]] = {}
    for line in v.read_text(LEARNER_MODEL_REL).splitlines():
        m = ENTRY_RE.match(line)
        fields = list(FIELD_RE.finditer(line))
        node = next((f.group(2).strip() for f in fields if f.group(1) == "node"), "")
        if not m or not node:
            continue
        out.setdefault(node, []).append({"date": m.group(1), "text": line[fields[-1].end():].strip()})
    for lines in out.values():
        lines.sort(key=lambda x: x["date"])      # stable: same-day lines keep file order
    return out
