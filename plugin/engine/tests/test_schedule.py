"""Exam-aware review dates: the Timetable's Exams table caps reviews before an exam."""
import datetime as dt
import json

from vault_learning import cli
from vault_learning.history import read_log
from vault_learning.schedule import exam_cap, parse_date, read_exams
from vault_learning.vault import Vault

from .conftest import write

EXAM = dt.date(2025, 6, 16)


def day(n, base=EXAM):
    return base + dt.timedelta(days=n)


def _run(vault, *argv, capsys, date):
    rc = cli.main(["--vault", str(vault), "--date", str(date), *argv])
    return rc, json.loads(capsys.readouterr().out)


def _timetable(root, cell="16 June 2025 (two hours)"):
    write(root, "Courses/_learning/Timetable.md",
          "# Timetable\n\n## Exams\n\n| Course | Exam |\n|---|---|\n"
          f"| XX201 | {cell} |\n| PRE100 | June |\n\n## Later\n\n| Course | When |\n"
          "|---|---|\n| XX201 | 2025-09-01 |\n")


def test_parse_date_reads_iso_and_long_form_and_ignores_month_only():
    assert parse_date("2025-06-16") == EXAM
    assert parse_date("Mon 16 June 2025, 10:00") == EXAM
    assert parse_date("June (one paper)") is None
    assert parse_date("2025-02-30") is None
    assert parse_date("16 June 2025 or 2025-06-20") == EXAM          # the first date in the cell


def test_read_exams_uses_only_the_exams_table(vault):
    _timetable(vault)
    assert read_exams(Vault(vault)) == {"XX201": EXAM}
    (vault / "Courses/_learning/Timetable.md").unlink()
    assert read_exams(Vault(vault)) == {}


def test_exam_cap_moves_late_reviews_into_the_final_week_only():
    today = day(-60)
    assert exam_cap(day(-10), today, EXAM, "a") == (day(-10), False)        # well before
    assert exam_cap(day(30), today, None, "a") == (day(30), False)          # no exam date
    for key in "abcdefgh":
        r, moved = exam_cap(day(10), today, EXAM, key)
        assert moved and day(-7) <= r <= day(-2)
    assert exam_cap(day(60), day(1), EXAM, "a") == (day(60), False)         # exam passed
    assert exam_cap(day(3), day(-1), EXAM, "a") == (day(3), False)          # too late to move


def test_exam_cap_never_lands_today_or_earlier():
    today = day(-5)
    r, moved = exam_cap(day(16), today, EXAM, "x")
    assert moved and today < r <= day(-2)


def test_record_caps_a_far_review_before_the_exam_and_logs_it(vault, capsys):
    _timetable(vault)
    p = vault / "Courses/XX201/1 Basics/Beta.md"
    p.write_text(p.read_text(encoding="utf-8").replace(
        "lecture: 1\n", f"lecture: 1\nmastery: secure\nmastery_since: {day(-60)}\nreview: {day(-14)}\n"
        "review_interval: 21\n", 1), encoding="utf-8")
    rc, out = _run(vault, "record", "Beta", "--result", "pass", capsys=capsys, date=day(-14))
    assert rc == 0 and out["after"]["review_interval"] == 60 and "XX201 exam" in out["exam_capped"]
    assert str(day(-7)) <= out["after"]["review"] <= str(day(-2))
    assert read_log(Vault(vault))[-1]["exam_capped"] == "1"
    _, near = _run(vault, "record", "Alpha", "--result", "pass", capsys=capsys, date=day(-10))
    assert "exam_capped" not in near and near["after"]["review"] == str(day(-9))


def test_a_proof_review_is_capped_too(vault, capsys):
    _timetable(vault)
    _, out = _run(vault, "record", "Proof - Gamma Theorem (Part 1)", "--result", "pass", "--stage", "4",
                  capsys=capsys, date=day(-10))
    assert out["exam_capped"] and str(day(-7)) <= out["after"]["proof_review"] <= str(day(-2))


def test_due_reports_exams_and_revision_mode(vault, capsys):
    _timetable(vault)
    _, out = _run(vault, "due", "XX201", capsys=capsys, date=day(-13))
    assert out["exams"] == [{"course": "XX201", "exam": str(EXAM), "days_to_go": 13, "revision": True}]
    _, early = _run(vault, "due", "mixed", capsys=capsys, date=day(-40))
    assert early["exams"][0]["revision"] is False
    _, after = _run(vault, "due", "XX201", capsys=capsys, date=day(1))
    assert after["exams"] == []
