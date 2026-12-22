"""Optional phone reviews through Anki (the AnkiConnect add-on on 127.0.0.1:8765).

The engine stays the only scheduler; Anki is just a front end for answering
due reviews away from the computer.

  push: every due node not already in the deck becomes a card in the `Learn
        Recall` deck (front: what to recall; back: the note's statement), then
        Anki syncs.
  pull: Anki syncs, then each card's FIRST answer is recorded through the same
        path as `record`, dated the day it was answered, and the card is deleted.
        Again = fail; Hard = pass at confidence 2 (rung stays); Good = pass;
        Easy = pass at confidence 5 (two rungs up). A card whose node was already
        recorded that day or later (at the computer) is deleted without recording.

Proof notes are never pushed: proofs are written on paper, on the proof track.
Nothing here writes to the notes except through `record`; Anki itself gets
the deck, its note type and the deck's options (no daily limit on new cards).
"""
from __future__ import annotations

import datetime as dt
import html
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

from . import config
from .vault import Vault

URL = "http://127.0.0.1:8765"
DECK = "Learn Recall"
MODEL = "Learn Recall"
FIELDS = ["Front", "Back", "Path"]
EASE = {1: ("fail", None), 2: ("pass", 2), 3: ("pass", None), 4: ("pass", 5)}
BACK_CHARS = 1200
PROMPTS = {"definition": "State the definition.", "method": "When do you use it, and what are the steps?",
           "concept": "Explain it in a sentence or two.", "intuition": "Explain it in a sentence or two.",
           "axiom": "State it."}
THEOREMISH = {"theorem", "lemma", "corollary", "proposition"}
SECTION_RE = r"^##\s+{}\s*$(.*?)(?=^##\s|\Z)"


class AnkiError(RuntimeError):
    pass


def invoke(action: str, **params):
    body = json.dumps({"action": action, "version": 6, "params": params}).encode("utf-8")
    try:
        with urllib.request.urlopen(urllib.request.Request(URL, body), timeout=30) as r:
            out = json.loads(r.read().decode("utf-8"))
    except OSError as e:
        raise AnkiError(f"AnkiConnect not reachable at {URL} (is Anki open with the AnkiConnect "
                        f"add-on installed?): {e}") from e
    if out.get("error"):
        raise AnkiError(f"{action}: {out['error']}")
    return out.get("result")


# ---------- card content ----------
def _math(s: str) -> str:
    s = re.sub(r"\$\$(.+?)\$\$", lambda m: r"\[" + m[1] + r"\]", s, flags=re.S)
    return re.sub(r"(?<![\\$])\$(?!\s)([^$\n]+?)(?<!\s)\$", lambda m: r"\(" + m[1] + r"\)", s)


def _links(s: str) -> str:
    s = re.sub(r"\[\[[^\]|]+\|([^\]]+)\]\]", r"\1", s)
    s = re.sub(r"\[\[([^\]#|]+)(#[^\]]*)?\]\]", r"\1", s)
    return re.sub(r"(?<!!)\[([^\]\n]+)\]\([^)\n]+\)", r"\1", s)        # Markdown links: their text


def _to_html(md: str) -> str:
    s = _math(_links(html.escape(md, quote=False)))
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    return s.strip().replace("\n", "<br>")


def _clip(text: str) -> str:
    text = text.strip()
    return text[:BACK_CHARS] + (" ..." if len(text) > BACK_CHARS else "")


def section(body: str, heading: str) -> str:
    m = re.search(SECTION_RE.format(re.escape(heading)), body, re.M | re.S)
    return _clip(m.group(1)) if m else ""


def statement(body: str) -> str:
    """The first callout after the title (the statement), else the text before the first H2."""
    lines = body.splitlines()
    i = 0
    while i < len(lines) and (not lines[i].strip() or lines[i].startswith("# ")):
        i += 1
    out = []
    if i < len(lines) and lines[i].startswith(">"):
        while i < len(lines) and lines[i].startswith(">"):
            line = re.sub(r"^>\s?", "", lines[i])
            line = re.sub(r"^\[!\w+\][+-]?\s*", "", line)
            out.append(line)
            i += 1
    else:
        while i < len(lines) and not lines[i].startswith("## "):
            if not re.match(r"^\^[\w-]+$", lines[i].strip()):
                out.append(lines[i])
            i += 1
    return _clip("\n".join(out))


def open_link(v: Vault, rel: str) -> tuple[str, str]:
    """(link text, URL) to open the note, or for a library card its source file."""
    note = v.note(rel)
    lib, src = config.SETTINGS["library"], str(note.fm.get("source") or "")
    if lib is not None and src:
        return "open source", (Path(lib) / src).resolve().as_uri()
    if config.plain():
        return "open note", (v.root / rel).resolve().as_uri()
    return "open note", ("obsidian://open?vault=" + urllib.parse.quote(v.root.resolve().name)
                         + "&file=" + urllib.parse.quote(rel[:-3]))


def card_fields(v: Vault, rel: str, course: str) -> dict:
    note = v.note(rel)
    t = (note.type or "").lower()
    if t == "card":
        prompt = html.escape(section(note.body, "Prompt") or "Recall it.")
        answer = section(note.body, "Answer")
        if note.fm.get("cite_only") is True or not answer:
            answer = "(an exercise with no answer on the card: work it from the source)"
        front_prompt, back = _to_html(prompt), _to_html(answer)
    else:
        front_prompt = PROMPTS.get(t) or ("State it, with its hypotheses." if t in THEOREMISH else "Recall it.")
        back = _to_html(statement(note.body) or "(no statement found: open the note)")
    label = t.capitalize() if t else "Note"
    front = (f"<b>{html.escape(note.name)}</b><br><small>{html.escape(course)} · {label}</small>"
             f"<br><br>{front_prompt}")
    text, link = open_link(v, rel)
    return {"Front": front, "Back": f'{back}<br><br><small><a href="{html.escape(link)}">{text}</a></small>',
            "Path": rel}


# ---------- deck ----------
def ensure_deck() -> None:
    if MODEL not in invoke("modelNames"):
        invoke("createModel", modelName=MODEL, inOrderFields=FIELDS, isCloze=False,
               css=".card{font-family:sans-serif;font-size:20px;text-align:left;}",
               cardTemplates=[{"Name": "Recall", "Front": "{{Front}}",
                               "Back": "{{FrontSide}}<hr id=answer>{{Back}}"}])
    invoke("createDeck", deck=DECK)
    # Anki's default limit of 20 new cards a day would hide most of a backlog
    conf = invoke("getDeckConfig", deck=DECK)
    if conf.get("name") != DECK:
        cid = invoke("cloneDeckConfigId", name=DECK, cloneFrom=conf["id"])
        invoke("setDeckConfigId", decks=[DECK], configId=cid)
        conf = invoke("getDeckConfig", deck=DECK)
    if conf["new"]["perDay"] < 9999:
        conf["new"]["perDay"] = 9999
        invoke("saveDeckConfig", config=conf)


def _deck_notes() -> list[dict]:
    ids = invoke("findNotes", query=f'"deck:{DECK}"')
    return invoke("notesInfo", notes=ids) if ids else []


def sync() -> str | None:
    try:
        invoke("sync")
        return None
    except AnkiError as e:          # no AnkiWeb login, offline: cards still work on the computer
        return str(e)


def push(v: Vault, due: list[dict], dry_run: bool = False) -> dict:
    if dry_run:
        return {"would_push": [d["name"] for d in due], "count": len(due)}
    ensure_deck()
    have = {n["fields"]["Path"]["value"] for n in _deck_notes()}
    new = [d for d in due if d["path"] not in have]
    notes = [{"deckName": DECK, "modelName": MODEL, "fields": card_fields(v, d["path"], d["course"]),
              "tags": ["learn-recall", d["course"]], "options": {"allowDuplicate": False}} for d in new]
    added = invoke("addNotes", notes=notes) if notes else []
    failed = [d["name"] for d, nid in zip(new, added) if nid is None]
    return {"pushed": len(new) - len(failed), "already_in_deck": len(due) - len(new),
            "failed": failed, "sync_error": sync()}


def pull(record) -> dict:
    """`record(rel, passed, confidence, date)` applies one result and returns the record
    output, None when the node was already recorded on or after `date`, or "missing"
    when the note is gone (renamed or deleted since the push)."""
    sync_error = sync()
    notes = _deck_notes()
    if not notes:
        return {"recorded": [], "skipped_already_reviewed": [], "missing_notes": [], "waiting": 0,
                "sync_error": sync_error}
    cards = [c for n in notes for c in n["cards"]]
    reviews = invoke("getReviewsOfCards", cards=[str(c) for c in cards])
    recorded, skipped, missing, done, waiting = [], [], [], [], 0
    for n in notes:
        revs = sorted((r for c in n["cards"] for r in reviews.get(str(c), [])), key=lambda r: r["id"])
        if not revs:
            waiting += 1
            continue
        first = revs[0]
        result, conf = EASE.get(first["ease"], ("pass", None))
        when = dt.datetime.fromtimestamp(first["id"] / 1000).date()
        rel = n["fields"]["Path"]["value"]
        out = record(rel, result == "pass", conf, when)
        done.append(n["noteId"])
        if out == "missing":
            missing.append(rel)
            continue
        (recorded if out else skipped).append({"path": rel, "result": result, "confidence": conf,
                                               "date": when.isoformat()})
    if done:
        invoke("deleteNotes", notes=done)
        sync_error = sync() or sync_error
    return {"recorded": recorded, "skipped_already_reviewed": skipped, "missing_notes": missing,
            "waiting": waiting, "sync_error": sync_error}
