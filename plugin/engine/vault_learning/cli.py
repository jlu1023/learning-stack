"""Command line: python -m vault_learning <command> ...

  roadmap [COURSE|all] [--dry-run] [--no-validate]   generate roadmaps into the vault
  graph COURSE                                       course graph as JSON (for /teach)
  next COURSE                                        next node to teach, never from an on-request module (JSON)
  due [COURSE|mixed] [--limit N] [--order urgent|recent] [--stale-days N] [--stale K]
                                                     due reviews and Error Log redos, each marked stale or not (JSON)
  relearn add|drop NOTE... | relearn list [COURSE|mixed]
                                                     notes to relearn: kept out of due and grill until passed
  show NOTE                                          one note's learner state, last cues and newest held_as lines (JSON)
  record NOTE --result pass|fail|slip [--piece|--repeat|--teach-back] [--confidence 1-5] [--cue CUE] [--stage 1-4]
                                                     apply a lock-in or review result and log it (--stage: proofs only)
  proofs [COURSE|mixed] [--limit N]                  the proof track: due and new proofs (JSON)
  anki push [COURSE|mixed] [--dry-run] | anki pull   optional phone reviews: due items as Anki cards, and answers back
  grill [COURSE|mixed] [--limit N]                   the concept grill: nodes at learning or above, weakest first (JSON)
  stats [COURSE|mixed] [--since YYYY-MM-DD]          retention by review gap, confidence and cue, from the attempt log (JSON)
  index [--dry-run]                                  regenerate _meta/Vault Index.md (also run by `roadmap all`)
  unit COURSE [all|next|N]                           teaching units (lecture, week, module) and their primers (JSON)
  check-primer [COURSE|all] [--no-validate]          lint lecture primers (exit 1 if any fail)
  where                                              the folder in use, its library, front end and courses (JSON)
  doctor                                             Python, optional extras and what each adds (JSON)
  init [FOLDER] [--frontend plain] [--no-example]    a new vault from the plugin's template (never overwrites)
  connect LIBRARY [--frontend plain|obsidian]        library mode: create the state folder (LIBRARY/_learn, or --state-dir)
  library-scan                                       library mode: new, changed and flagged files (JSON)
  review-queue [--dry-run]                           plain mode: rewrite the static Review Queue

Global options, before the command: --vault PATH or --state-dir PATH (the folder
the engine reads and writes; see vault.resolve_root for the defaults), and
--date YYYY-MM-DD (default: today).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

from .graph import (CourseGraph, canonical_code, course_moc_rel, course_of, course_spec, in_any_course,
                    kind_of, roadmap_courses)
from . import relearn
from .history import CUES, append_log, easy, last_cues, last_results, read_log, stats
from .schedule import exam_cap, exams_ahead, read_exams
from .index import write_index
from .primer_check import check_all
from .proofs import apply_proof_result, proofs_due, read_proof_progress, read_proof_state, write_proof_state
from .units import CourseUnits
from .render import OBSIDIAN_MARKERS, PLAIN_MARKERS, Renderer
from .state import (LEVELS, apply_result, apply_slip, teach_back_due, read_error_log, read_learner_model, read_progress,
                    read_state, write_state)
from . import config, miniyaml
from .library import connect as connect_library, scan as library_scan
from .review_queue import REVIEW_QUEUE_REL, review_queue_text
from .vault import Vault, parse_frontmatter, resolve_root, set_frontmatter_fields


# ---------- marker writing ----------
def replace_block(text: str, block: str) -> tuple[str, str]:
    """Insert or replace the roadmap marker block. Returns (new_text, action).

    First run: insert before the first H2 after the frontmatter (or at the end).
    Later runs: replace exactly the marked span; bytes outside it are untouched.
    """
    # an existing block keeps its place whichever marker style it uses
    start, end = next(((s, e) for s, e in (OBSIDIAN_MARKERS, PLAIN_MARKERS) if s in text or e in text),
                      OBSIDIAN_MARKERS)
    ns, ne = text.count(start), text.count(end)
    nl = "\r\n" if "\r\n" in text else "\n"
    blk = block.replace("\n", nl)
    if ns == 1 and ne == 1:
        a, b = text.index(start), text.index(end) + len(end)
        if a > b:
            raise ValueError("roadmap markers out of order")
        if text[a:b] == blk:
            return text, "unchanged"
        return text[:a] + blk + text[b:], "replaced"
    if ns or ne:
        raise ValueError(f"malformed roadmap markers ({ns} start, {ne} end)")
    _, _, body = parse_frontmatter(text)
    body_start = len(text) - len(body)
    lines = text[body_start:].split(nl)
    offset = body_start
    for line in lines:
        if line.startswith("## "):
            return text[:offset] + blk + nl + nl + text[offset:], "inserted"
        offset += len(line) + len(nl)
    sep = "" if text.endswith(nl) else nl
    return text + sep + nl + blk + nl, "inserted"


def bump_updated(text: str, today: dt.date) -> str:
    return set_frontmatter_fields(text, {"updated": today.isoformat()})


def cmd_roadmap(args, v: Vault, today: dt.date) -> int:
    report, code = roadmap_report(v, args.course, today, args.dry_run, args.no_validate)
    print(json.dumps(report, indent=1, default=str))
    return code


def roadmap_report(v: Vault, course: str | None, today: dt.date, dry_run: bool = False,
                   no_validate: bool = False) -> tuple[dict, int]:
    """Build, validate and (unless dry_run) write roadmaps. Returns (report, exit code)."""
    from .validate import ValidatorUnavailable, validate
    courses = roadmap_courses(v) if course in (None, "all") else [canonical_code(course)]
    report = {"date": today.isoformat(), "courses": {}, "validation": None, "skipped": [], "errors": []}
    plans = []   # (rel, new_text, action)
    all_diagrams = []
    exports = []  # (svg rel, diagram): plain mode only
    for code in courses:
        if not v.exists(course_moc_rel(code)):
            report["errors"].append(f"{code}: no course MOC '{course_moc_rel(code)}'")
            continue
        cg = CourseGraph(v, code)
        r = Renderer(cg)
        created = None
        if v.exists(cg.roadmap_rel):
            created = v.note(cg.roadmap_rel).fm.get("created")
            created = str(created) if created else None
        text, diags = r.roadmap_note(today, created)
        all_diagrams += diags
        if v.exists(cg.roadmap_rel):
            old = v.read_text(cg.roadmap_rel)
            same = _strip_updated(old) == _strip_updated(text)
            plans.append((cg.roadmap_rel, old if same else text, "unchanged" if same else "rewritten"))
        else:
            plans.append((cg.roadmap_rel, text, "created"))
        for m in cg.modules:
            if not m.moc_rel:
                report["skipped"].append(f"{code} {m.folder}: no module MOC")
                continue
            block, diags = r.module_block(m.folder)
            all_diagrams += diags
            plans.append(_moc_plan(v, m.moc_rel, block, today, report))
        plans.append(_moc_plan(v, cg.course_moc, r.course_moc_block(), today, report))
        report["courses"][code] = {"stats": cg.stats(), "spine": [cg.name(n) for n, _ in cg.spine()],
                                   "mastery": dict(r.mastery_counts())}
        exports += r.exports
    plans = [p for p in plans if p]
    if no_validate:
        report["validation"] = {"method": "skipped (--no-validate)", "diagrams": len(all_diagrams)}
    else:
        try:
            fails = validate(all_diagrams)
            report["validation"] = {"method": "mermaid-cli render (mmdc)",
                                    "diagrams": len(all_diagrams), "failures": fails}
        except ValidatorUnavailable as e:
            # optional dependency: write anyway, and say the diagrams were not checked
            fails = []
            report["validation"] = {"method": f"skipped (validator unavailable: {e})",
                                    "diagrams": len(all_diagrams)}
        if fails:
            report["errors"].append("validation failed; nothing written")
            return report, 1
    plans += _image_plans(v, exports, report)
    if config.plain() and course in (None, "all"):
        plans.append(_file_plan(v, REVIEW_QUEUE_REL, review_queue_text(v, today)))
    written = []
    for rel, text, action in plans:
        if action in ("unchanged",):
            continue
        if not dry_run:
            v.write_text(rel, text)
        written.append(f"{action}: {rel}")
    report["written" if not dry_run else "would_write"] = written
    if course in (None, "all"):
        report["index"] = write_index(v, today, dry_run=dry_run)
    return report, 0


def _strip_updated(text: str) -> str:
    return "\n".join(l for l in text.splitlines() if not l.startswith("updated:"))


def _file_plan(v: Vault, rel: str, text: str) -> tuple[str, str, str]:
    if not v.exists(rel):
        return (rel, text, "created")
    old = v.read_text(rel)
    return (rel, old, "unchanged") if _strip_updated(old) == _strip_updated(text) else (rel, text, "rewritten")


def _image_plans(v: Vault, exports: list[tuple[str, str]], report: dict) -> list[tuple[str, str, str]]:
    """Plain mode with mermaid-cli installed: each diagram as an SVG beside its note.
    (Without mermaid-cli the notes keep plain Mermaid blocks and nothing is exported.)"""
    from .validate import ValidatorUnavailable, render_svgs
    if not exports:
        return []
    try:
        svgs = render_svgs(exports)
    except ValidatorUnavailable as e:
        report["errors"].append(f"roadmap images were not drawn: {e}")
        return []
    missing = [rel for rel, _ in exports if rel not in svgs]
    if missing:
        report["errors"].append(f"{len(missing)} roadmap images did not render: {', '.join(missing)}")
    return [_file_plan(v, rel, svgs[rel]) for rel, _ in exports if rel in svgs]


def _moc_plan(v: Vault, rel: str, block: str, today: dt.date, report: dict):
    note = v.note(rel)
    if note.human_authored:
        report["skipped"].append(f"{rel}: human_authored, not edited")
        return None
    text = v.read_text(rel)
    try:
        new, action = replace_block(text, block)
    except ValueError as e:
        report["skipped"].append(f"{rel}: {e}")
        return None
    if action == "unchanged":
        return (rel, text, "unchanged")
    return (rel, bump_updated(new, today), f"markers {action}")


# ---------- errors ----------
class EngineError(Exception):
    """An expected failure: main prints {"error": ..., **extra} as JSON and exits 2."""

    def __init__(self, error: str, **extra):
        super().__init__(error)
        self.payload = {"error": error, **extra}


def _course(v: Vault, code: str) -> str:
    """The course code, or an EngineError naming the courses that exist."""
    known = roadmap_courses(v)
    if code not in known:
        raise EngineError(f"no course '{code}' (a course needs Courses/{code}/{code} Syllabus.md)",
                          courses=known)
    return code


# ---------- state commands ----------
def _find_note(v: Vault, name: str) -> str:
    hits = v.resolve(name)
    hits = [h for h in hits if in_any_course(h)]
    if len(hits) != 1:
        raise EngineError(f"'{name}' matches {len(hits)} course notes", matches=hits)
    return hits[0]


def graph_json(v: Vault, code: str) -> dict:
    cg = CourseGraph(v, _course(v, code))
    progress, pprogress = read_progress(v), read_proof_progress(v)
    results = last_results(read_log(v))
    order = cg.suggested_order()
    pos = {n: i for i, n in enumerate(order)}
    units = CourseUnits(v, code, cg)
    nodes = []
    for n in order:
        note = v.note(n)
        nodes.append({
            "name": note.name, "path": n, "type": note.type, "module": cg.module_of[n],
            "section": note.fm.get("section"), "lecture": note.fm.get("lecture"),
            "unit": units.unit_of.get(n), "on_request": cg.is_on_request(n), "order": pos[n],
            "prereqs": [cg.name(p) for p in sorted(cg.G.predecessors(n), key=pos.get)],
            "external_prereqs": [p[:-3] for p in sorted(cg.ext.get(n, ()))],
            "dependents": [cg.name(p) for p in sorted(cg.G.successors(n), key=pos.get)],
            "proofs": [cg.name(p) for p in cg.proofs_for.get(n, [])],
            "examples": sorted(cg.name(e) for e, a in cg.example_anchor.items() if n in a),
            "human_authored": note.human_authored,
            "state": read_state(v, n, progress).to_json(),
            "last_result": results.get(note.name),
        })
        if cg.kind.get(n) == "proof":       # a proof with no theorem note: on the proof track
            nodes[-1]["proof_state"] = read_proof_state(v, n, pprogress).to_json()
    return {"course": code, "nodes": nodes}


def next_node(v: Vault, code: str) -> dict:
    """The next node to teach. A node in an on-request module (module MOC
    `on_request: true`) is never picked, and counts as satisfied when it is
    another node's prerequisite."""
    g = graph_json(v, code)
    by = {n["name"]: n for n in g["nodes"]}
    # proofs are learned on the proof track, so they are never taught as nodes or block one
    proof = lambda n: "proof_state" in n  # noqa: E731
    ok = lambda n: proof(n) or n["on_request"] or LEVELS.index(n["state"]["mastery"]) >= 1  # noqa: E731
    unseen = [n for n in g["nodes"] if n["state"]["mastery"] == "unseen" and not proof(n)]
    candidates = [n for n in unseen if not n["on_request"]]
    elig = [n for n in candidates if all(ok(by[p]) for p in n["prereqs"])]
    if not elig:
        if candidates:
            reason = "no unseen node has all its prerequisites at learning or better"
        elif unseen:
            reason = "every node outside on-request modules is at learning or better"
        else:
            reason = "every node is at learning or better"
        return {"course": code, "next": None, "reason": reason}
    lectures = [n["lecture"] for n in elig if isinstance(n["lecture"], int)]
    if lectures:
        top = max(lectures)
        pick = next(n for n in elig if n["lecture"] == top)
        rule = f"latest lecture ({top}), then suggested order"
    else:
        pick, rule = elig[0], "suggested order"
    return {"course": code, "next": pick, "rule": rule, "eligible_count": len(elig)}


def unit_json(v: Vault, code: str, which: str) -> dict:
    cu = CourseUnits(v, _course(v, code))
    if which == "all":
        return cu.summary()
    if which == "next":
        nxt = next_node(v, code)["next"]
        if nxt is None or nxt.get("unit") is None:
            return {"course": cu.code, "next": None,
                    "reason": "no next node" if nxt is None else f"'{nxt['name']}' has no unit"}
        return {"next_node": nxt["name"], **cu.detail(nxt["unit"])}
    if not which.isdigit():
        raise EngineError(f"unit must be all, next or a number, not '{which}'")
    return cu.detail(int(which))


def grill_json(v: Vault, which: str | None, today: dt.date, limit: int = 0) -> dict:
    from .grill import grill_items
    mixed = which in (None, "mixed", "all")
    courses = roadmap_courses(v) if mixed else [_course(v, canonical_code(which))]
    if not courses:
        raise EngineError("no courses yet (a course needs Courses/<CODE>/<CODE> Syllabus.md)")
    return grill_items(v, courses, today, limit, mixed=mixed,
                       skip={r["path"] for r in relearn.read_relearn(v)})


def relearn_json(v: Vault, action: str, notes: list[str], today: dt.date) -> dict:
    if action == "list":
        if len(notes) > 1:
            raise EngineError("relearn list takes at most one course")
        which = notes[0] if notes else "mixed"
        rows = relearn.read_relearn(v)
        if which in ("mixed", "all"):
            return {"relearn": rows}
        code = _course(v, canonical_code(which))
        return {"relearn": [r for r in rows if r["course"] == code]}
    if not notes:
        raise EngineError(f"relearn {action} needs at least one note")
    paths = [_find_note(v, n) for n in notes]       # every name is checked before anything is written
    if action == "drop":
        return {"dropped": relearn.drop(v, paths)}
    bad = [v.note(p).name for p in paths if kind_of(v.note(p)) == "proof" or not course_of(p)]
    if bad:
        raise EngineError(f"not course nodes (proofs have their own track): {', '.join(bad)}")
    added = relearn.add(v, [(p, course_of(p)) for p in paths], today)
    return {"added": added, "already_there": [v.note(p).name for p in paths if v.note(p).name not in added]}


STALE_DAYS = 14


def is_stale(state: dict, overdue_days: int, today: dt.date, stale_days: int = STALE_DAYS) -> bool:
    """Long overdue: untouched for `stale_days` or more AND late by at least one full
    interval, so an on-schedule long review (a 21-day rung a day late) is not stale.
    Stale items are ordinary reviews at lower priority (the method, Choosing reviews)."""
    last = state.get("last_quizzed")
    untouched = (today - dt.date.fromisoformat(last)).days if last else None
    interval = state.get("review_interval") or 0
    return (untouched is None or untouched >= stale_days) and overdue_days >= interval


def spread_stale(v: Vault, items: list[dict], k: int) -> list[dict]:
    """Up to k stale items taken evenly across courses, then across each course's units,
    keeping the given order within a tie."""
    unit_of = {code: CourseUnits(v, code, CourseGraph(v, code)).unit_of for code in {it["course"] for it in items}}
    unit = lambda it: (it["course"], unit_of[it["course"]].get(it["path"]))  # noqa: E731
    rest, out, per_course, per_unit = list(items), [], {}, {}
    while rest and len(out) < k:
        i = min(range(len(rest)), key=lambda j: (per_course.get(rest[j]["course"], 0),
                                                 per_unit.get(unit(rest[j]), 0), j))
        it = rest.pop(i)
        per_course[it["course"]] = per_course.get(it["course"], 0) + 1
        per_unit[unit(it)] = per_unit.get(unit(it), 0) + 1
        out.append(it)
    return out


def due_items(v: Vault, which: str | None, today: dt.date, limit: int, order: str = "urgent",
              stale_days: int = STALE_DAYS, stale: int | None = None) -> dict:
    """Due reviews and Error Log redos.

    order "urgent" (default): most overdue plus logged errors first.
    order "recent": fresh items first, most recently quizzed first, then the stale
    ones in the same order; redos newest first.
    stale: when given, `limit` counts fresh items only and up to this many stale ones
    follow, spread across courses and units, so a batch always keeps places for them.
    Notes on the relearn list, and their redos, are left out and named in `relearn`.
    """
    if order not in ("urgent", "recent"):
        raise EngineError(f"--order must be urgent or recent, not '{order}'")
    mixed = which in (None, "mixed", "all")
    courses = roadmap_courses(v) if mixed else [_course(v, canonical_code(which))]
    progress = read_progress(v)
    errors = read_error_log(v)
    model = read_learner_model(v)
    log = read_log(v)
    cues, results = last_cues(log), last_results(log)
    waiting = [r for r in relearn.read_relearn(v) if r["course"] in courses]
    held = {r["path"] for r in waiting}
    held_names = {(r["course"].upper(), r["note"]) for r in waiting}
    err_count = {}
    for e in errors:
        err_count[e.get("node", "")] = err_count.get(e.get("node", ""), 0) + 1
    items = []
    for code in courses:
        cg = CourseGraph(v, code)
        for n in cg.nodes:
            if cg.kind.get(n) == "proof" or n in held:  # proofs are drawn by `proofs`, never by `due`
                continue
            s = read_state(v, n, progress)
            if s.mastery == "unseen" and not s.last_quizzed:
                continue
            if s.review and s.review <= today:
                name = cg.name(n)
                state, overdue = s.to_json(), (today - s.review).days
                items.append({"course": code, "name": name, "path": n, "state": state,
                              "overdue_days": overdue,
                              "stale": is_stale(state, overdue, today, stale_days),
                              "errors_logged": err_count.get(name, 0),
                              "last_result": results.get(name),
                              "teach_back": teach_back_due(s, today),
                              "last_cue": (cues.get(name) or [None])[-1],
                              "held_as": (model.get(name) or [{}])[-1].get("text")})
    items.sort(key=lambda x: (-(x["overdue_days"] + 3 * x["errors_logged"]), x["state"]["last_quizzed"] or ""))
    if order == "recent":   # stable sorts: ties keep the urgent order
        items.sort(key=lambda x: x["state"]["last_quizzed"] or "", reverse=True)
        items.sort(key=lambda x: x["stale"])
    capped = 0
    if mixed:
        # a registered course's mixed_cap keeps only its first items in the chosen order
        kept, seen = [], {}
        for it in items:
            cap = course_spec(it["course"]).mixed_cap
            seen[it["course"]] = seen.get(it["course"], 0) + 1
            if cap and seen[it["course"]] > cap:
                capped += 1
                continue
            kept.append(it)
        items = kept
    redos, problems = [], []
    for e in errors:
        if not e.get("redo") or e.get("redone") or (e.get("course", "").upper(), e.get("node")) in held_names:
            continue
        try:
            when = dt.date.fromisoformat(e["redo"][:10])
        except ValueError:          # a hand-typed line: report it, keep going
            problems.append(f"{e.get('node', '?')}: redo date '{e['redo']}' is not YYYY-MM-DD")
            continue
        if when <= today and (mixed or e.get("course", "").upper() == which.upper()):
            try:    # a redo logged stale_days or more ago is stale too: recent ones lead
                old = (today - dt.date.fromisoformat(e.get("date", "")[:10])).days >= stale_days
            except ValueError:
                old = False
            redos.append({**e, "stale": old})
    if order == "recent":
        redos.sort(key=lambda e: e.get("date", ""), reverse=True)
    stale_by_course: dict[str, int] = {}
    for it in items:
        if it["stale"]:
            stale_by_course[it["course"]] = stale_by_course.get(it["course"], 0) + 1
    if stale is None:
        shown = items[:limit] if limit else items
    else:
        fresh = [it for it in items if not it["stale"]]
        shown = (fresh[:limit] if limit else fresh) + spread_stale(v, [it for it in items if it["stale"]], stale)
    out = {"date": today.isoformat(), "due": shown,
           "due_total": len(items), "stale_total": sum(stale_by_course.values()),
           "stale_by_course": stale_by_course, "capped": capped, "redos": redos,
           "relearn": [r["note"] for r in waiting],
           "exams": [e for e in exams_ahead(v, today) if mixed or e["course"] in courses]}
    if problems:
        out["error_log_problems"] = problems
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="vault_learning", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    from . import __version__
    ap.add_argument("--version", action="version", version=f"learn engine {__version__}")
    ap.add_argument("--vault", default=None)
    ap.add_argument("--state-dir", default=None, help="library mode: where cards and state live")
    ap.add_argument("--date", default=None, help="YYYY-MM-DD, default today")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("roadmap"); p.add_argument("course", nargs="?", default="all")
    p.add_argument("--dry-run", action="store_true"); p.add_argument("--no-validate", action="store_true")
    p = sub.add_parser("graph"); p.add_argument("course")
    p = sub.add_parser("next"); p.add_argument("course")
    p = sub.add_parser("due"); p.add_argument("course", nargs="?", default="mixed")
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--order", choices=["urgent", "recent"], default="urgent",
                   help="urgent: most overdue first; recent: fresh items, most recently quizzed first, stale ones last")
    p.add_argument("--stale-days", type=int, default=STALE_DAYS,
                   help="days untouched before an item at least one interval late counts as stale")
    p.add_argument("--stale", type=int, default=None, metavar="K",
                   help="--limit counts fresh items only, then up to K stale ones spread across courses and units")
    p = sub.add_parser("relearn"); p.add_argument("action", choices=["add", "drop", "list"])
    p.add_argument("notes", nargs="*", help="add, drop: note names; list: a course, or mixed (the default)")
    p = sub.add_parser("show"); p.add_argument("note")
    p = sub.add_parser("record"); p.add_argument("note")
    p.add_argument("--result", choices=["pass", "fail", "slip"], required=True,
                   help="slip: the idea right, one small piece wrong; keeps the level and rung, due tomorrow")
    p.add_argument("--piece", action="store_true",
                   help="with --result pass: only the piece that slipped was asked; one rung up, no new level")
    p.add_argument("--repeat", action="store_true",
                   help="with --result slip: the same piece slipped again; counts as one fail in total")
    p.add_argument("--teach-back", action="store_true",
                   help="the learner explained the note in their own words; the only way to mastered")
    p.add_argument("--stage", type=int, choices=[1, 2, 3, 4], default=None,
                   help="proof notes only: the scaffold stage attempted")
    p.add_argument("--confidence", type=int, choices=[1, 2, 3, 4, 5], default=None,
                   help="2 for an answer marked ? (unsure): a pass keeps its rung and level; otherwise leave it out")
    p.add_argument("--cue", choices=CUES, default=None,
                   help="how the question was dressed (logged only; never changes the schedule)")
    p = sub.add_parser("anki"); p.add_argument("action", choices=["push", "pull"])
    p.add_argument("course", nargs="?", default="mixed"); p.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("stats"); p.add_argument("course", nargs="?", default="mixed")
    p.add_argument("--since", default=None, help="YYYY-MM-DD")
    p = sub.add_parser("proofs"); p.add_argument("course", nargs="?", default="mixed")
    p.add_argument("--limit", type=int, default=0)
    p = sub.add_parser("grill"); p.add_argument("course", nargs="?", default="mixed")
    p.add_argument("--limit", type=int, default=0)
    p = sub.add_parser("index"); p.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("unit"); p.add_argument("course"); p.add_argument("which", nargs="?", default="all")
    p = sub.add_parser("check-primer"); p.add_argument("course", nargs="?", default="all")
    p.add_argument("--no-validate", action="store_true")
    sub.add_parser("where")
    sub.add_parser("doctor")
    p = sub.add_parser("init"); p.add_argument("folder", nargs="?", default=".")
    p.add_argument("--frontend", choices=list(config.FRONTENDS), default="obsidian")
    p.add_argument("--no-example", action="store_true")
    sub.add_parser("library-scan")
    p = sub.add_parser("connect"); p.add_argument("library")
    p.add_argument("--frontend", choices=list(config.FRONTENDS), default="plain")
    p = sub.add_parser("review-queue"); p.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        return _run(args)
    except EngineError as e:
        out = e.payload
    except miniyaml.YAMLError as e:
        out = {"error": f"could not read YAML: {e}"}
    except (PermissionError, ValueError, OSError, UnicodeDecodeError) as e:
        out = {"error": f"{type(e).__name__}: {e}"}
    print(json.dumps(out, indent=1, default=str))
    return 2


def _run(args) -> int:
    if args.cmd == "init":          # creates the vault, so before one is opened
        from .scaffold import init_vault
        out = init_vault(Path(args.folder), args.frontend, example=not args.no_example)
        print(json.dumps(out, indent=1, default=str))
        return 2 if "error" in out else 0
    if args.cmd == "doctor":        # works even where no vault exists yet
        print(json.dumps(doctor_json(), indent=1, default=str))
        return 0
    if args.cmd == "connect":       # the state folder may not exist yet
        state = Path(args.state_dir) if args.state_dir else Path(args.library) / "_learn"
        out = connect_library(Path(args.library), state, args.frontend)
        print(json.dumps(out, indent=1, default=str))
        return 2 if "error" in out else 0
    v = Vault(resolve_root(args.vault, args.state_dir))
    try:
        today = dt.date.fromisoformat(args.date) if args.date else dt.date.today()
    except ValueError:
        raise EngineError(f"--date must be YYYY-MM-DD, not '{args.date}'") from None

    if args.cmd == "roadmap":
        return cmd_roadmap(args, v, today)
    if args.cmd == "check-primer":
        out = check_all(v, args.course, validate_diagrams=not args.no_validate)
        print(json.dumps(out, indent=1, default=str))
        return 1 if out["failing"] else 0
    if args.cmd == "where":
        out = {"root": str(v.root.resolve()), "frontend": config.SETTINGS["frontend"],
               "library": str(config.SETTINGS["library"]) if config.SETTINGS["library"] else None,
               "settings_file": v.exists(config.CONFIG_NAME),
               "courses": roadmap_courses(v)}
    elif args.cmd == "library-scan":
        out = library_scan(v)
    elif args.cmd == "review-queue":
        rel, text, action = _file_plan(v, REVIEW_QUEUE_REL, review_queue_text(v, today))
        if action != "unchanged" and not args.dry_run:
            v.write_text(rel, text)
        out = {"review_queue": rel, "action": action, "dry_run": args.dry_run}
    elif args.cmd == "index":
        out = write_index(v, today, dry_run=args.dry_run)
    elif args.cmd == "graph":
        out = graph_json(v, canonical_code(args.course))
    elif args.cmd == "next":
        out = next_node(v, _course(v, canonical_code(args.course)))
    elif args.cmd == "unit":
        out = unit_json(v, canonical_code(args.course), args.which)
    elif args.cmd == "due":
        out = due_items(v, args.course, today, args.limit, args.order, args.stale_days, args.stale)
    elif args.cmd == "relearn":
        out = relearn_json(v, args.action, args.notes, today)
    elif args.cmd == "proofs":
        mixed = args.course in (None, "mixed", "all")
        courses = roadmap_courses(v) if mixed else [_course(v, canonical_code(args.course))]
        out = proofs_due(v, courses, today, args.limit)
    elif args.cmd == "grill":
        out = grill_json(v, args.course, today, args.limit)
    elif args.cmd == "show":
        out = show_json(v, args.note)
    elif args.cmd == "record":
        out = record_json(v, args.note, args.result, today, args.stage, args.confidence, args.cue,
                          piece=args.piece, repeat=args.repeat, teach_back=args.teach_back)
    elif args.cmd == "anki":
        out = anki_json(v, args.action, args.course, today, args.dry_run)
    elif args.cmd == "stats":
        try:
            since = dt.date.fromisoformat(args.since) if args.since else None
        except ValueError:
            raise EngineError(f"--since must be YYYY-MM-DD, not '{args.since}'") from None
        out = stats(v, args.course, since)
    print(json.dumps(out, indent=1, default=str))
    return 0


def anki_json(v: Vault, action: str, course: str, today: dt.date, dry_run: bool = False) -> dict:
    """Phone reviews through AnkiConnect (anki.py). Anki not open is a JSON error."""
    from . import anki
    try:
        if action == "push":
            return anki.push(v, due_items(v, course, today, 0)["due"], dry_run=dry_run)
        exams = read_exams(v)

        def rec(rel, passed, confidence, when):
            if not v.exists(rel):
                return "missing"
            last = (read_proof_state(v, rel).proof_last if kind_of(v.note(rel)) == "proof"
                    else read_state(v, rel).last_quizzed)
            if last and last >= when:
                return None
            return record_result(v, rel, passed, when, confidence=confidence, source="anki", exams=exams)
        return anki.pull(rec)
    except anki.AnkiError as e:
        raise EngineError(str(e)) from None


def doctor_json() -> dict:
    """What the engine has, and what each optional extra would add. Never fails."""
    from . import validate
    problem = None
    try:
        root = resolve_root()
    except (miniyaml.YAMLError, OSError) as e:
        root, problem = Path.cwd(), f"{config.CONFIG_NAME} here could not be read: {e}"
    ok = sys.version_info >= (3, 10)
    cfg = Path(root) / config.CONFIG_NAME
    try:
        settings = (miniyaml.safe_load(cfg.read_text(encoding="utf-8")) or {}) if cfg.is_file() else {}
    except miniyaml.YAMLError:
        settings = {}
    kind = ("library state" if isinstance(settings, dict) and settings.get("library") else
            "vault" if (Path(root) / "Courses").is_dir() else
            "neither: run /learn:setup to make a vault here or connect your notes")
    return {
        "python": {"version": sys.version.split()[0], "ok": ok,
                   **({} if ok else {"fix": "install Python 3.10 or later from https://www.python.org"})},
        "required_packages": "none: the engine uses the standard library only",
        "folder": {"path": str(root), "settings_file": cfg.is_file(), "looks_like": kind,
                   **({"problem": problem} if problem else {})},
        "optional": [
            {"name": "PyYAML", "present": miniyaml._pyyaml is not None,
             "adds": "reads every kind of YAML frontmatter; without it a few rare forms "
                     "(lists of mappings, anchors) are reported as unreadable",
             "install": "python3 -m pip install PyYAML"},
            {"name": "mermaid-cli", "present": validate.available(),
             "adds": "checks every diagram renders before writing it; in plain mode also saves "
                     "roadmaps as SVG images for editors that do not draw Mermaid",
             "install": "npm install -g @mermaid-js/mermaid-cli (needs Node.js)"},
        ],
    }


def show_json(v: Vault, name: str) -> dict:
    rel = _find_note(v, name)
    stem = Path(rel).stem
    out = {"note": rel, "state": read_state(v, rel).to_json(), "human_authored": v.note(rel).human_authored,
           "last_cues": last_cues(read_log(v)).get(stem, [])[-3:],
           "held_as": read_learner_model(v).get(stem, [])[-2:]}
    if kind_of(v.note(rel)) == "proof":
        out["proof_state"] = read_proof_state(v, rel).to_json()
    return out


def record_json(v: Vault, name: str, result: str, today: dt.date, stage: int | None = None,
                confidence: int | None = None, cue: str | None = None, piece: bool = False,
                repeat: bool = False, teach_back: bool = False) -> dict:
    return record_result(v, _find_note(v, name), result == "pass", today, stage=stage,
                         confidence=confidence, cue=cue, slip=result == "slip", piece=piece,
                         repeat=repeat, teach_back=teach_back)


def record_result(v: Vault, rel: str, passed: bool, today: dt.date, stage: int | None = None,
                  confidence: int | None = None, cue: str | None = None, source: str = "cli",
                  exams: dict | None = None, slip: bool = False, piece: bool = False,
                  repeat: bool = False, teach_back: bool = False) -> dict:
    """Apply one result to the note at `rel`, move the next review before the course's
    exam if needed (schedule.py) and log the attempt in record-log.csv.

    `slip`: one small piece was wrong (`passed` is then ignored), `repeat` the same piece
    again. `piece`: a pass on the check that follows a slip. `teach_back`: the learner
    explained the note. The last three are logged in the row's `source`."""
    note = v.note(rel)
    is_proof = kind_of(note) == "proof"
    if is_proof and stage is None:
        raise EngineError(f"'{note.name}' is a proof: give --stage 1 to 4, the scaffold stage attempted")
    if not is_proof and stage is not None:
        raise EngineError(f"--stage is for proof notes only, and '{note.name}' is not a proof")
    if confidence is not None and confidence not in range(1, 6):
        raise EngineError(f"--confidence must be 1 to 5, not {confidence}")
    if cue is not None and cue not in CUES:
        raise EngineError(f"--cue must be one of {', '.join(CUES)}, not '{cue}'")
    if is_proof and (slip or piece or teach_back):
        raise EngineError("a proof attempt is pass or fail: --result slip, --piece and --teach-back are for other notes")
    if piece and (slip or not passed):
        raise EngineError("--piece goes with --result pass: the check after a slip")
    if repeat and not slip:
        raise EngineError("--repeat goes with --result slip: the same piece slipped again")
    if teach_back and (slip or piece):
        raise EngineError("--teach-back goes with --result pass or fail")
    source = "piece" if piece else "repeat" if repeat else "teach-back" if teach_back else source
    result = "slip" if slip else "pass" if passed else "fail"
    course = course_of(rel)
    exam = (read_exams(v) if exams is None else exams).get(course) if course else None
    if is_proof:
        before = read_proof_state(v, rel)
        after = apply_proof_result(before, passed, stage, today)
        after.proof_review, capped = exam_cap(after.proof_review, today, exam, rel)
        where = write_proof_state(v, rel, after)
        lvl, rung, last, due, review = (before.proof_level, before.proof_stage, before.proof_last,
                                        before.proof_review, after.proof_review)
    else:
        before = read_state(v, rel)
        waited = ((today - before.last_quizzed).days
                  if before.last_quizzed and easy(read_log(v), course or "", note.name) else 0)
        after = (apply_slip(before, today, repeat) if slip
                 else apply_result(before, passed, today, confidence, piece, teach_back, waited))
        after.review, capped = exam_cap(after.review, today, exam, rel)
        where = write_state(v, rel, after)
        lvl, rung, last, due, review = (before.mastery, before.review_interval, before.last_quizzed,
                                        before.review, after.review)
    append_log(v, {"date": today.isoformat(), "course": course or "", "note": note.name,
                   "kind": "proof" if is_proof else "node", "result": result,
                   "confidence": confidence, "stage": stage, "level_before": lvl, "rung_before": rung,
                   "gap_days": (today - last).days if last else None,
                   "was_due": int(bool(due and due <= today)), "review_after": review.isoformat(),
                   "exam_capped": int(capped), "source": source, "cue": cue})
    out = {"note": rel, "result": result}
    if is_proof:
        out["stage"] = stage
    out.update({"before": before.to_json(), "after": after.to_json(), "written_to": where})
    if confidence is not None:
        out["confidence"] = confidence
    if cue:
        out["cue"] = cue
    if passed and not slip and not piece and not is_proof and relearn.drop(v, [rel]):
        out["relearnt"] = True      # off the relearn list, back into the ordinary reviews
    if not is_proof and passed and not teach_back and teach_back_due(before, today):
        out["teach_back_due"] = "still secure: only a teach-back (--teach-back) makes it mastered"
    if capped:
        out["exam_capped"] = f"review moved before the {course} exam ({exam.isoformat()})"
    return out
