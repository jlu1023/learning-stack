"""Concept grill: the last stage of every Roadmap.

A rapid-fire pass over a whole course on concepts only (definitions,
hypotheses, when to use which, true or false with a one-line reason, telling
look-alikes apart), never computations or proofs. `/learn:quiz <COURSE> grill`
runs it; the rules for the session are in the method skill.

The concept nodes are the graph nodes of the core types (graph.CORE_TYPES):
definitions, theorems, lemmas, corollaries, propositions, axioms, methods,
concepts, intuitions and library cards. Proofs (folded or not) and examples
never count. A node is ready to grill at `learning` or above.

`grill_items` orders the ready nodes weakest first: lowest level, then longest
since `last_quizzed` (never quizzed counts as longest), then course and
suggested order. Within one level it interleaves: the next item is the weakest
whose module differs from the one before, when such an item is left.
"""
from __future__ import annotations

import datetime as dt

from .graph import CourseGraph, course_spec
from .history import last_cues, read_log
from .state import LEVELS, read_learner_model, read_progress, read_state

READY = "learning"


def concept_nodes(cg: CourseGraph) -> list[str]:
    """The course's grillable nodes, in suggested order."""
    return [n for n in cg.suggested_order() if cg.kind.get(n) == "core"]


def is_ready(mastery: str) -> bool:
    return LEVELS.index(mastery) >= LEVELS.index(READY)


def _interleave(items: list[dict]) -> list[dict]:
    """Items arrive weakest first. Keep that order, but within a level take the
    first item from a different module than the previous one, if any is left."""
    out, rest = [], list(items)
    while rest:
        level = rest[0]["state"]["mastery"]
        prev = (out[-1]["course"], out[-1]["module"]) if out else None
        i = next((j for j, it in enumerate(rest) if it["state"]["mastery"] == level
                  and (it["course"], it["module"]) != prev), 0)
        out.append(rest.pop(i))
    return out


def grill_items(v, courses: list[str], today: dt.date, limit: int = 0, mixed: bool = False,
                skip: set[str] = frozenset()) -> dict:
    """The ready concept nodes of `courses`, weakest first. Paths in `skip` (the
    relearn list) are left out and not counted as ready."""
    progress = read_progress(v)
    cues, model = last_cues(read_log(v)), read_learner_model(v)
    items, counts = [], {}
    for ci, code in enumerate(courses):
        cg = CourseGraph(v, code)
        nodes = concept_nodes(cg)
        ready = 0
        for pos, n in enumerate(nodes):
            s = read_state(v, n, progress)
            if n in skip or not is_ready(s.mastery):
                continue
            ready += 1
            name, note = cg.name(n), v.note(n)
            items.append({"course": code, "name": name, "path": n, "module": cg.module_of[n],
                          "type": note.type, "state": s.to_json(),
                          "days_since_quizzed": (today - s.last_quizzed).days if s.last_quizzed else None,
                          "last_cue": (cues.get(name) or [None])[-1],
                          "held_as": (model.get(name) or [{}])[-1].get("text"),
                          "_key": (LEVELS.index(s.mastery), s.last_quizzed or dt.date.min, ci, pos)})
        counts[code] = {"ready": ready, "concept_nodes": len(nodes)}
    items.sort(key=lambda x: x["_key"])
    capped = 0
    if mixed:
        # as in `due`: a registered course's mixed_cap keeps only its weakest items
        kept, seen = [], {}
        for it in items:
            cap = course_spec(it["course"]).mixed_cap
            seen[it["course"]] = seen.get(it["course"], 0) + 1
            if cap and seen[it["course"]] > cap:
                capped += 1
                continue
            kept.append(it)
        items = kept
    for it in items:
        del it["_key"]
    items = _interleave(items)
    return {"date": today.isoformat(), "course": "mixed" if mixed else courses[0],
            "grill": items[:limit] if limit else items, "grill_total": len(items), "capped": capped,
            "ready": sum(c["ready"] for c in counts.values()),
            "concept_nodes": sum(c["concept_nodes"] for c in counts.values()),
            "by_course": counts}
