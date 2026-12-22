"""The relearn list, and the places `due --stale K` keeps for long-overdue items."""
import datetime as dt
import json

from vault_learning import cli
from vault_learning.relearn import REL

from .conftest import write

D = dt.date(2025, 3, 3)


def day(n):
    return str(D + dt.timedelta(days=n))


def _run(vault, *argv, capsys, date=day(19)):
    rc = cli.main(["--vault", str(vault), "--date", date, *argv])
    return rc, json.loads(capsys.readouterr().out)


def _names(out):
    return [i["name"] for i in out["due"]]


def _history(vault, capsys):
    """By day 19 Alpha and Delta Method are stale; Beta and Gamma Theorem are fresh."""
    for name, d in [("Alpha", day(0)), ("Delta Method", day(1)), ("Gamma Theorem", day(15)), ("Beta", day(17))]:
        _run(vault, "record", name, "--result", "pass", capsys=capsys, date=d)


def test_a_note_to_relearn_leaves_reviews_redos_and_grill_until_it_is_passed(vault, capsys):
    _history(vault, capsys)
    write(vault, "Courses/_learning/Error Log.md",
          f"- [date:: {day(15)}] [course:: XX201] [node:: Beta] [category:: logic] [redo:: {day(18)}] x\n")
    assert len(_run(vault, "due", "XX201", capsys=capsys)[1]["redos"]) == 1
    _, out = _run(vault, "relearn", "add", "Beta", "Alpha", capsys=capsys)
    assert out == {"added": ["Beta", "Alpha"], "already_there": []}
    assert _run(vault, "relearn", "add", "Beta", capsys=capsys)[1] == {"added": [], "already_there": ["Beta"]}
    for which in ("XX201", "mixed"):
        _, due = _run(vault, "due", which, "--order", "recent", capsys=capsys)
        assert _names(due) == ["Gamma Theorem", "Delta Method"] and due["redos"] == []
        assert due["relearn"] == ["Beta", "Alpha"] and due["due_total"] == 2 and due["stale_total"] == 1
    _, grill = _run(vault, "grill", "XX201", capsys=capsys)
    assert not {"Alpha", "Beta"} & {i["name"] for i in grill["grill"]}
    _, rec = _run(vault, "record", "Beta", "--result", "fail", capsys=capsys)   # still lost: stays on the list
    assert "relearnt" not in rec
    _, listed = _run(vault, "relearn", "list", "XX201", capsys=capsys)
    assert [r["note"] for r in listed["relearn"]] == ["Beta", "Alpha"] and listed["relearn"][0]["date"] == day(19)
    _, rec = _run(vault, "record", "Beta", "--result", "pass", capsys=capsys)
    assert rec["relearnt"] is True
    _, due = _run(vault, "due", "XX201", capsys=capsys, date=day(22))           # back on the ladder, 3 days on
    assert "Beta" in _names(due) and due["relearn"] == ["Alpha"]
    assert _run(vault, "relearn", "drop", "Alpha", capsys=capsys)[1] == {"dropped": ["Alpha"]}
    assert "Alpha" in _names(_run(vault, "due", "XX201", capsys=capsys)[1])
    assert _run(vault, "relearn", "list", capsys=capsys)[1] == {"relearn": []}


def test_relearn_writes_nothing_when_a_name_is_wrong_or_missing(vault, capsys):
    rc, out = _run(vault, "relearn", "add", "Alpha", "No Such Note", capsys=capsys)
    assert rc == 2 and "No Such Note" in out["error"]
    rc, out = _run(vault, "relearn", "add", capsys=capsys)
    assert rc == 2 and "at least one note" in out["error"]
    rc, out = _run(vault, "relearn", "add", "Proof - Gamma Theorem (Part 1)", capsys=capsys)
    assert rc == 2 and "own track" in out["error"]
    rc, out = _run(vault, "relearn", "list", "NOPE", capsys=capsys)
    assert rc == 2 and out["courses"] == ["XX201"]
    assert not (vault / REL).exists()


def test_due_stale_places_follow_the_fresh_limit(vault, capsys):
    _history(vault, capsys)
    _, due = _run(vault, "due", "XX201", "--order", "recent", "--limit", "1", "--stale", "2", capsys=capsys)
    assert _names(due)[0] == "Beta" and set(_names(due)[1:]) == {"Alpha", "Delta Method"}
    assert due["due_total"] == 4 and due["stale_total"] == 2
    _, none = _run(vault, "due", "XX201", "--order", "recent", "--limit", "1", "--stale", "0", capsys=capsys)
    assert _names(none) == ["Beta"]
    _, all_fresh = _run(vault, "due", "XX201", "--order", "recent", "--stale", "1", capsys=capsys)
    assert _names(all_fresh)[:2] == ["Beta", "Gamma Theorem"] and len(all_fresh["due"]) == 3


def test_spread_stale_takes_courses_then_units_in_turn(monkeypatch):
    units = {"A": {"a1": 1, "a2": 1, "a3": 2}, "B": {"b1": 1}}
    monkeypatch.setattr(cli, "CourseGraph", lambda v, code: code)
    monkeypatch.setattr(cli, "CourseUnits", lambda v, code, cg: type("U", (), {"unit_of": units[code]}))
    items = [{"course": p[0].upper(), "path": p} for p in ("a1", "a2", "a3", "b1")]
    assert [i["path"] for i in cli.spread_stale(None, items, 3)] == ["a1", "b1", "a3"]
    assert len(cli.spread_stale(None, items, 9)) == 4


def test_the_relearn_list_works_in_a_connected_library(tmp_path, capsys):
    lib = tmp_path / "Notes"
    write(lib, "week 1.md", "# Week 1\n")
    state = lib / "_learn"
    write(state, "vault-learning.yaml", 'library: ".."\nfrontend: plain\n')
    write(state, "Courses/NOTES/NOTES Syllabus.md", "---\ntype: moc\ncourse: NOTES\n---\n# NOTES\n")
    write(state, "Courses/NOTES/1 Basics/Axioms.md",
          '---\ntype: card\ncourse: NOTES\nsource: "week 1.md"\n---\n# Axioms\n\n## Prompt\nState them.\n')
    before = (lib / "week 1.md").read_bytes()
    _run(state, "record", "Axioms", "--result", "pass", capsys=capsys, date=day(0))
    _run(state, "relearn", "add", "Axioms", capsys=capsys, date=day(1))
    _, due = _run(state, "due", capsys=capsys, date=day(2))
    assert due["due"] == [] and due["relearn"] == ["Axioms"]
    assert (state / REL).exists() and (lib / "week 1.md").read_bytes() == before
