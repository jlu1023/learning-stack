"""due: the recent-first order, stale marks on items and redos, and last_result."""
import datetime as dt
import json

from vault_learning import cli
from vault_learning.state import read_state, write_state
from vault_learning.vault import Vault

from .conftest import write

D = dt.date(2025, 3, 3)


def day(n):
    return str(D + dt.timedelta(days=n))


def _run(vault, *argv, capsys, date=day(19)):
    rc = cli.main(["--vault", str(vault), "--date", date, *argv])
    return rc, json.loads(capsys.readouterr().out)


def _names(out):
    return [i["name"] for i in out["due"]]


def test_recent_order_puts_fresh_items_first_and_marks_stale_ones(vault, capsys):
    # Alpha: seen day 0 on a 1-day interval, so by day 19 it is 18 days late and untouched 19 days: stale.
    # Beta: seen day 17, due day 18: fresh, and the most recent. Gamma: seen day 15: fresh, older.
    _run(vault, "record", "Alpha", "--result", "pass", capsys=capsys, date=day(0))
    _run(vault, "record", "Gamma Theorem", "--result", "pass", capsys=capsys, date=day(15))
    _run(vault, "record", "Beta", "--result", "pass", capsys=capsys, date=day(17))
    _, urgent = _run(vault, "due", "XX201", capsys=capsys)
    assert _names(urgent)[0] == "Alpha"                     # the default order: most overdue first
    assert {i["name"]: i["stale"] for i in urgent["due"]} == {"Alpha": True, "Gamma Theorem": False, "Beta": False}
    assert urgent["stale_total"] == 1 and urgent["stale_by_course"] == {"XX201": 1}
    _, recent = _run(vault, "due", "XX201", "--order", "recent", capsys=capsys)
    assert _names(recent) == ["Beta", "Gamma Theorem", "Alpha"]
    _, top = _run(vault, "due", "mixed", "--order", "recent", "--limit", "1", capsys=capsys)
    assert _names(top) == ["Beta"] and top["due_total"] == 3 and top["stale_total"] == 1


def test_stale_needs_a_full_interval_late_not_just_two_weeks_untouched(vault, capsys):
    # a 21-day review one day late has been untouched for 22 days but is on schedule: not stale
    v = Vault(vault)
    rel = "Courses/XX201/1 Basics/Alpha.md"
    s = read_state(v, rel, {})
    s.mastery, s.mastery_since = "secure", D + dt.timedelta(days=-30)
    s.last_quizzed, s.review, s.review_interval = D + dt.timedelta(days=-22), D + dt.timedelta(days=-1), 21
    write_state(v, rel, s)
    _, out = _run(vault, "due", "XX201", capsys=capsys, date=day(0))
    assert next(i for i in out["due"] if i["name"] == "Alpha")["stale"] is False
    _, later = _run(vault, "due", "XX201", "--stale-days", "30", capsys=capsys, date=day(30))
    assert next(i for i in later["due"] if i["name"] == "Alpha")["stale"] is True


def test_redos_are_stale_by_the_date_the_mistake_was_logged(vault, capsys):
    write(vault, "Courses/_learning/Error Log.md", "# Error Log\n\n"
          f"- [date:: {day(-30)}] [course:: XX201] [node:: Alpha] [category:: logic] [redo:: {day(-23)}] old\n"
          f"- [date:: {day(10)}] [course:: XX201] [node:: Beta] [category:: logic] [redo:: {day(13)}] new\n")
    _, out = _run(vault, "due", "XX201", "--order", "recent", capsys=capsys)
    assert [(r["node"], r["stale"]) for r in out["redos"]] == [("Beta", False), ("Alpha", True)]
    _, urgent = _run(vault, "due", "XX201", capsys=capsys)
    assert [r["node"] for r in urgent["redos"]] == ["Alpha", "Beta"]       # file order


def test_a_missed_node_is_still_known_as_missed_after_its_streak_resets(vault, capsys):
    # the second fail in a row drops the level and resets fail_streak, and a record clears
    # `stale`: last_result is what says the node was missed
    for d, result in ((day(0), "pass"), (day(18), "fail"), (day(18), "fail")):
        _run(vault, "record", "Alpha", "--result", result, capsys=capsys, date=d)
    _run(vault, "record", "Beta", "--result", "pass", capsys=capsys, date=day(18))
    _, out = _run(vault, "due", "XX201", "--order", "recent", capsys=capsys)
    due = {i["name"]: i for i in out["due"]}
    assert due["Alpha"]["state"]["fail_streak"] == 0 and due["Alpha"]["stale"] is False
    assert due["Alpha"]["last_result"] == "fail" and due["Beta"]["last_result"] == "pass"
    _, g = _run(vault, "graph", "XX201", capsys=capsys, date=day(18))
    graph = {n["name"]: n["last_result"] for n in g["nodes"]}
    assert graph["Alpha"] == "fail" and graph["Beta"] == "pass" and graph["Gamma Theorem"] is None


def test_due_items_keep_their_last_cue(vault, capsys):
    _run(vault, "record", "Alpha", "--result", "pass", "--cue", "notation", capsys=capsys, date=day(0))
    _, out = _run(vault, "due", "XX201", capsys=capsys, date=day(1))
    assert out["due"][0]["last_cue"] == "notation"
