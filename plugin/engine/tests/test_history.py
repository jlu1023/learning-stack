"""Confidence-weighted passes, the attempt log, cue classes and `stats`."""
import datetime as dt
import json

import pytest

from vault_learning import cli
from vault_learning.history import COLUMNS, LOG_REL, read_log
from vault_learning.state import State, apply_result
from vault_learning.vault import Vault

D = dt.date(2025, 3, 3)


def day(n, base=D):
    return base + dt.timedelta(days=n)


def _run(vault, *argv, capsys, date=D):
    rc = cli.main(["--vault", str(vault), "--date", str(date), *argv])
    return rc, json.loads(capsys.readouterr().out)


# ---------- confidence ----------
def test_low_confidence_pass_keeps_rung_and_level():
    s = State("learning", day(-10), day(-3), D, 3)
    n = apply_result(s, True, D, confidence=2)
    assert (n.mastery, n.review_interval, n.review) == ("learning", 3, day(3))
    assert apply_result(s, True, D).mastery == "secure"                 # no confidence: as before
    assert apply_result(s, True, D, confidence=3) == apply_result(s, True, D)   # mid band: as before


def test_high_confidence_is_an_ordinary_pass():
    s = State("learning", day(-10), day(-1), D, 1)
    assert apply_result(s, True, D, confidence=5) == apply_result(s, True, D)
    s = State("secure", day(-30), day(-21), D, 21)
    assert apply_result(s, True, D, confidence=5).review_interval == 60


def test_first_pass_on_unseen_makes_learning_even_at_low_confidence():
    n = apply_result(State(), True, D, confidence=1)
    assert (n.mastery, n.review_interval) == ("learning", 1)


def test_fail_ignores_confidence():
    s = State("secure", day(-30), day(-7), D, 7)
    assert apply_result(s, False, D, confidence=5) == apply_result(s, False, D)


# ---------- the attempt log ----------
def test_record_logs_every_attempt(vault, capsys):
    _run(vault, "record", "Alpha", "--result", "pass", "--confidence", "3", capsys=capsys, date=day(0))
    _, out = _run(vault, "record", "Alpha", "--result", "pass", "--confidence", "5", capsys=capsys, date=day(1))
    assert out["confidence"] == 5 and out["after"]["review_interval"] == 3
    rows = read_log(Vault(vault))
    assert [r["result"] for r in rows] == ["pass", "pass"]
    assert rows[0]["was_due"] == "0" and rows[0]["level_before"] == "unseen" and rows[0]["gap_days"] == ""
    assert rows[1]["was_due"] == "1" and rows[1]["rung_before"] == "1" and rows[1]["confidence"] == "5"
    assert rows[1]["course"] == "XX201" and rows[1]["kind"] == "node" and rows[1]["gap_days"] == "1"
    assert rows[1]["source"] == "cli"


def test_a_proof_attempt_is_logged_with_its_stage(vault, capsys):
    rc, _ = _run(vault, "record", "Proof - Gamma Theorem (Part 1)", "--result", "pass", "--stage", "2",
                 capsys=capsys)
    assert rc == 0
    row = read_log(Vault(vault))[-1]
    assert (row["kind"], row["stage"], row["rung_before"], row["level_before"]) == ("proof", "2", "1", "unseen")


def test_a_refused_record_logs_nothing(vault, capsys):
    rc, out = _run(vault, "record", "Alpha", "--result", "pass", "--stage", "2", capsys=capsys)
    assert rc == 2 and "error" in out
    assert not (vault / LOG_REL).exists()


def test_record_logs_the_cue_and_stats_rate_each_cue(vault, capsys):
    _run(vault, "record", "Alpha", "--result", "pass", "--cue", "lecture", capsys=capsys, date=day(0))
    _run(vault, "record", "Alpha", "--result", "fail", "--cue", "setting", capsys=capsys, date=day(1))
    _, out = _run(vault, "record", "Alpha", "--result", "pass", capsys=capsys, date=day(2))
    assert "cue" not in out                                     # no cue given: logged empty
    assert [r["cue"] for r in read_log(Vault(vault))] == ["lecture", "setting", ""]
    _, st = _run(vault, "stats", capsys=capsys)
    assert st["by_cue"] == {"lecture": {"n": 1, "passed": 1, "rate": 1.0},
                            "setting": {"n": 1, "passed": 0, "rate": 0.0}}
    _, shown = _run(vault, "show", "Alpha", capsys=capsys)
    assert shown["last_cues"] == ["lecture", "setting"]


def test_an_unknown_cue_or_confidence_is_refused(vault, capsys):
    with pytest.raises(SystemExit):
        cli.main(["--vault", str(vault), "record", "Alpha", "--result", "pass", "--cue", "vibes"])
    with pytest.raises(SystemExit):
        cli.main(["--vault", str(vault), "record", "Alpha", "--result", "pass", "--confidence", "9"])
    capsys.readouterr()
    with pytest.raises(cli.EngineError):
        cli.record_result(Vault(vault), "Courses/XX201/1 Basics/Alpha.md", True, D, cue="vibes")
    assert not (vault / LOG_REL).exists()


def test_an_older_log_header_is_upgraded_without_touching_rows(vault, capsys):
    old_cols = COLUMNS[:-1]
    row = "2025-03-01,XX201,Alpha,node,pass,,,unseen,,,0,2025-03-02,0,cli"
    p = vault / LOG_REL
    p.write_text(",".join(old_cols) + "\n" + row + "\n", encoding="utf-8")
    _run(vault, "record", "Alpha", "--result", "pass", "--cue", "twin", capsys=capsys, date=day(1))
    lines = p.read_text(encoding="utf-8").splitlines()
    assert lines[0] == ",".join(COLUMNS) and lines[1] == row
    assert [r["cue"] for r in read_log(Vault(vault))] == [None, "twin"]


# ---------- stats ----------
def test_stats_groups_scheduled_reviews_by_gap(vault, capsys):
    _run(vault, "record", "Alpha", "--result", "pass", capsys=capsys, date=day(0))   # lock-in
    _run(vault, "record", "Alpha", "--result", "pass", capsys=capsys, date=day(1))   # due, rung 1
    _run(vault, "record", "Alpha", "--result", "fail", capsys=capsys, date=day(4))   # due, rung 3
    _run(vault, "record", "Beta", "--result", "pass", "--confidence", "2", capsys=capsys, date=day(4))
    rc, out = _run(vault, "stats", capsys=capsys)
    assert rc == 0 and out["attempts"] == 4 and out["reviews"]["n"] == 2
    assert out["retention_by_gap"]["1-2d"]["passed"] == 1 and out["retention_by_gap"]["3-5d"]["passed"] == 0
    assert out["retention_by_gap"]["1-2d"]["verdict"].startswith("too few")
    assert out["reviews_by_course"] == {"XX201": {"n": 2, "passed": 1, "rate": 0.5}}
    assert out["calibration_by_confidence"] == {"2": {"n": 1, "passed": 1, "rate": 1.0}}
    assert (out["first"], out["last"]) == (str(day(0)), str(day(4)))
    _, later = _run(vault, "stats", "XX201", "--since", str(day(2)), capsys=capsys)
    assert later["attempts"] == 2 and later["reviews"]["n"] == 1
    _, other = _run(vault, "stats", "PRE100", capsys=capsys)
    assert other["attempts"] == 0 and other["reviews"]["rate"] is None


def test_stats_with_no_log_and_a_bad_since(vault, capsys):
    _, out = _run(vault, "stats", capsys=capsys)
    assert out["attempts"] == 0 and out["retention_by_gap"] == {}
    rc, bad = _run(vault, "stats", "--since", "soon", capsys=capsys)
    assert rc == 2 and "--since" in bad["error"]


def test_stats_puts_a_late_review_in_the_gap_that_really_passed(vault, capsys):
    _run(vault, "record", "Alpha", "--result", "pass", capsys=capsys, date=day(0))
    _run(vault, "record", "Alpha", "--result", "fail", capsys=capsys, date=day(40))    # rung 1, 39 days late
    _, out = _run(vault, "stats", capsys=capsys)
    assert list(out["retention_by_gap"]) == ["36d+"]
    assert out["pass_rate_by_rung"]["1d"]["n"] == 1 and "verdict" not in out["pass_rate_by_rung"]["1d"]


# ---------- slips ----------
def test_a_slip_and_its_check_are_logged_apart_and_left_out_of_the_rates(vault, capsys):
    _run(vault, "record", "Alpha", "--result", "pass", capsys=capsys, date=day(0))
    _run(vault, "record", "Alpha", "--result", "slip", capsys=capsys, date=day(9))
    _, out = _run(vault, "record", "Alpha", "--result", "pass", "--piece", capsys=capsys, date=day(10))
    assert out["after"]["mastery"] == "learning" and out["after"]["review_interval"] == 3
    _, st = _run(vault, "stats", capsys=capsys)
    assert st["reviews"] == {"n": 0, "passed": 0, "rate": None, "slips": 1}
    assert [(r["result"], r["source"]) for r in read_log(Vault(vault))] == [("pass", "cli"), ("slip", "cli"), ("pass", "piece")]


@pytest.mark.parametrize("argv", [("fail", "--piece"), ("pass", "--repeat"), ("slip", "--teach-back")])
def test_slip_flags_that_do_not_go_together_are_refused(vault, capsys, argv):
    rc, out = _run(vault, "record", "Alpha", "--result", *argv, capsys=capsys)
    assert rc == 2 and argv[1] in out["error"]


# ---------- late passes ----------
def test_a_late_pass_earns_the_wait_only_on_an_easy_note(vault, capsys):
    for note, second in (("Alpha", "pass"), ("Beta", "slip")):
        _run(vault, "record", note, "--result", "pass", capsys=capsys, date=day(0))
        _run(vault, "record", note, "--result", second, capsys=capsys, date=day(1))
        _, out = _run(vault, "record", note, "--result", "pass", capsys=capsys, date=day(35))
        assert out["after"]["review_interval"] == (21 if note == "Alpha" else 3)


def test_a_late_pass_marked_unsure_earns_nothing(vault, capsys):
    for n in (0, 1):
        _run(vault, "record", "Alpha", "--result", "pass", capsys=capsys, date=day(n))
    _, out = _run(vault, "record", "Alpha", "--result", "pass", "--confidence", "2", capsys=capsys, date=day(35))
    assert out["after"]["review_interval"] == 3
