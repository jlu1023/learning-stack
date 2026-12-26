"""Optional phone reviews through Anki. AnkiConnect is always faked: no test talks to a real Anki."""
import datetime as dt
import json

import pytest

from vault_learning import anki, cli
from vault_learning.history import read_log
from vault_learning.vault import Vault

from .conftest import write

D = dt.date(2025, 3, 3)


def day(n):
    return D + dt.timedelta(days=n)


def _run(vault, *argv, capsys, date=D):
    rc = cli.main(["--vault", str(vault), "--date", str(date), *argv])
    return rc, json.loads(capsys.readouterr().out)


def _ms(d: dt.date, hour: int) -> int:
    return int(dt.datetime(d.year, d.month, d.day, hour).timestamp() * 1000)


class FakeAnki:
    def __init__(self):
        self.notes, self.reviews, self.next_id, self.synced, self.calls = {}, {}, 100, 0, []

    def __call__(self, action, **p):
        self.calls.append(action)
        if action == "modelNames":
            return []
        if action == "getDeckConfig":
            return {"id": 1, "name": anki.DECK, "new": {"perDay": 20}}
        if action in ("createModel", "createDeck", "saveDeckConfig"):
            return None
        if action == "sync":
            self.synced += 1
            return None
        if action == "findNotes":
            return list(self.notes)
        if action == "notesInfo":
            return [{"noteId": i, "fields": {k: {"value": v} for k, v in self.notes[i].items()},
                     "cards": [i * 10]} for i in p["notes"]]
        if action == "addNotes":
            ids = []
            for n in p["notes"]:
                self.next_id += 1
                self.notes[self.next_id] = n["fields"]
                ids.append(self.next_id)
            return ids
        if action == "getReviewsOfCards":
            return {c: self.reviews.get(int(c), []) for c in p["cards"]}
        if action == "deleteNotes":
            for i in p["notes"]:
                del self.notes[i]
            return None
        raise AssertionError(action)


@pytest.fixture
def fake(monkeypatch):
    f = FakeAnki()
    monkeypatch.setattr(anki, "invoke", f)
    return f


def test_statement_takes_the_first_callout_and_converts_maths():
    body = ("\n# Open Ball\n\n> [!definition] Definition 1.2 (Open ball)\n> Let $(X, d)$ be a metric space.\n"
            "> $$B(x, r) = \\{ y \\mid d(x, y) < r \\}$$\n^def\n\n## Plain\n- more\n")
    st = anki.statement(body)
    assert st.startswith("Definition 1.2 (Open ball)") and "more" not in st
    h = anki._to_html(st + " See [[Open Set|open sets]] and [the ball](Ball.md).")
    assert r"\((X, d)\)" in h and r"\[B(x, r)" in h and "&lt; r" in h and "open sets" in h
    assert "the ball" in h and "Ball.md" not in h


def test_statement_without_a_callout_uses_the_text_before_the_first_h2():
    assert anki.statement("# T\n\nPlain text here.\n\n## Next\nno\n") == "Plain text here."


def test_push_then_pull_records_the_first_answer_and_deletes_the_card(vault, capsys, fake):
    _run(vault, "record", "Alpha", "--result", "pass", capsys=capsys, date=day(0))
    _run(vault, "record", "Beta", "--result", "pass", capsys=capsys, date=day(0))
    _, out = _run(vault, "anki", "push", "XX201", capsys=capsys, date=day(2))
    assert out["pushed"] == 2 and not out["failed"] and out["sync_error"] is None
    _, out = _run(vault, "anki", "push", "XX201", capsys=capsys, date=day(2))
    assert out["pushed"] == 0 and out["already_in_deck"] == 2       # no duplicates
    by_path = {f["Path"]: i for i, f in fake.notes.items()}
    a = by_path["Courses/XX201/1 Basics/Alpha.md"]
    assert "obsidian://open?vault=" in fake.notes[a]["Back"] and "State the definition." in fake.notes[a]["Front"]
    fake.reviews[a * 10] = [{"id": _ms(day(3), 9) + 5000, "ease": 3}, {"id": _ms(day(3), 9), "ease": 4}]
    _, out = _run(vault, "anki", "pull", capsys=capsys, date=day(4))
    assert out["recorded"] == [{"path": "Courses/XX201/1 Basics/Alpha.md", "result": "pass",
                                "confidence": 5, "date": str(day(3))}]       # the first answer was Easy
    assert out["waiting"] == 1 and a not in fake.notes
    _, show = _run(vault, "show", "Alpha", capsys=capsys)
    assert show["state"]["last_quizzed"] == str(day(3)) and show["state"]["review_interval"] == 3
    assert read_log(Vault(vault))[-1]["source"] == "anki"


def test_pull_skips_a_node_already_reviewed_and_drops_a_missing_note(vault, capsys, fake):
    _run(vault, "record", "Alpha", "--result", "pass", capsys=capsys, date=day(0))
    _run(vault, "record", "Beta", "--result", "pass", capsys=capsys, date=day(0))
    _run(vault, "anki", "push", "XX201", capsys=capsys, date=day(2))
    _run(vault, "record", "Alpha", "--result", "pass", capsys=capsys, date=day(3))
    (vault / "Courses/XX201/1 Basics/Beta.md").unlink()
    for i in fake.notes:
        fake.reviews[i * 10] = [{"id": _ms(day(3), 20), "ease": 1}]
    _, out = _run(vault, "anki", "pull", capsys=capsys, date=day(4))
    assert out["recorded"] == [] and len(out["skipped_already_reviewed"]) == 1
    assert out["missing_notes"] == ["Courses/XX201/1 Basics/Beta.md"] and not fake.notes


def test_push_dry_run_never_calls_anki(vault, capsys, fake):
    _run(vault, "record", "Alpha", "--result", "pass", capsys=capsys, date=day(0))
    _, out = _run(vault, "anki", "push", "--dry-run", capsys=capsys, date=day(2))
    assert out == {"would_push": ["Alpha"], "count": 1} and fake.calls == []


def test_anki_unreachable_is_a_json_error(vault, capsys, monkeypatch):
    def down(action, **p):
        raise anki.AnkiError("AnkiConnect not reachable")
    monkeypatch.setattr(anki, "invoke", down)
    rc = cli.main(["--vault", str(vault), "anki", "pull"])
    assert rc == 2 and "not reachable" in json.loads(capsys.readouterr().out)["error"]


def test_a_library_card_shows_its_prompt_and_answer_and_links_its_source(tmp_path, capsys, fake):
    lib = tmp_path / "My Notes"
    write(lib, "week 1.md", "# Week 1\n")
    state = lib / "_learn"
    write(state, "vault-learning.yaml", 'library: ".."\nfrontend: plain\n')
    write(state, "Courses/NOTES/NOTES Syllabus.md", "---\ntype: moc\ncourse: NOTES\n---\n# NOTES\n")
    write(state, "Courses/NOTES/1 Basics/Axioms.md",
          '---\ntype: card\ncourse: NOTES\nsource: "week 1.md"\n---\n# Axioms\n\n'
          "## Prompt\nState the axioms.\n\n## Answer\nThree of them, $P(\\Omega) = 1$.\n")
    write(state, "Courses/NOTES/1 Basics/Sheet Q1.md",
          '---\ntype: card\ncourse: NOTES\nsource: "week 1.md"\ncite_only: true\n---\n# Sheet Q1\n\n'
          "## Prompt\nQuestion 1 of the sheet.\n\n## Answer\nAttempt it first.\n")
    v = Vault(state)
    f = anki.card_fields(v, "Courses/NOTES/1 Basics/Axioms.md", "NOTES")
    assert "State the axioms." in f["Front"] and r"\(P(\Omega) = 1\)" in f["Back"]
    assert "file:" in f["Back"] and "week%201.md" in f["Back"] and "open source" in f["Back"]
    q = anki.card_fields(v, "Courses/NOTES/1 Basics/Sheet Q1.md", "NOTES")
    assert "work it from the source" in q["Back"]
