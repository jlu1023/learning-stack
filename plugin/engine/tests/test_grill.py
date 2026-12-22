"""Concept grill: the Roadmap's last stage and the `grill` command."""
import datetime as dt
import json

from vault_learning import cli
from vault_learning.graph import CourseGraph
from vault_learning.grill import concept_nodes, grill_items
from vault_learning.render import Renderer
from vault_learning.vault import Vault

from .conftest import write
from .test_extra_courses import reading  # noqa: F401  (fixture)

D = dt.date(2025, 3, 3)


def day(n):
    return str(D + dt.timedelta(days=n))


def _run(vault, *argv, capsys, date=day(9)):
    rc = cli.main(["--vault", str(vault), "--date", date, *argv])
    return rc, json.loads(capsys.readouterr().out)


def _orphan_proof(vault):
    # a proof with no theorem note is drawn as its own node, but is never grilled
    write(vault, "Courses/XX201/2 Methods/Proof - Orphan Claim.md", """
        ---
        type: proof
        course: XX201
        depends_on: ["[[Delta Method]]"]
        ---
        # Proof
        """)


def _history(vault, capsys):
    """Alpha secure; Beta, Lemma Zeta (module 1) and Delta Method (module 2)
    learning, quizzed on different days; Gamma Theorem failed while unseen."""
    for name, d in [("Alpha", day(0)), ("Beta", day(1)), ("Lemma Zeta", day(2)),
                    ("Delta Method", day(3)), ("Alpha", day(4))]:
        _run(vault, "record", name, "--result", "pass", capsys=capsys, date=d)
    _run(vault, "record", "Beta", "--result", "pass", "--confidence", "2", "--cue", "twin",
         capsys=capsys, date=day(1))
    _run(vault, "record", "Gamma Theorem", "--result", "fail", capsys=capsys, date=day(2))


def test_concept_nodes_leave_out_proofs_and_examples(vault):
    _orphan_proof(vault)
    cg = CourseGraph(Vault(vault), "XX201")
    names = [cg.name(n) for n in concept_nodes(cg)]
    assert "Proof - Orphan Claim" in [cg.name(n) for n in cg.nodes]       # a node in the graph...
    assert sorted(names) == ["Alpha", "Beta", "Delta Method", "Gamma Theorem", "Lemma Zeta"]  # ...not grilled
    assert names == [cg.name(n) for n in cg.suggested_order() if n in concept_nodes(cg)]


def test_roadmap_ends_its_order_with_the_concept_grill(vault, capsys):
    _orphan_proof(vault)
    text, _ = Renderer(CourseGraph(Vault(vault), "XX201")).roadmap_note(D, None)
    assert text.index("## Suggested order") < text.index("## Concept grill") < text.index("## Connections")
    grill = text.split("## Concept grill", 1)[1].split("## Connections", 1)[0]
    assert "`/learn:quiz XX201 grill`" in grill
    assert "Ready to grill: 0 of 5 nodes (learning or above; proofs and examples are not counted)." in grill
    assert "[[" not in grill and "\u2014" not in grill
    _history(vault, capsys)
    text, _ = Renderer(CourseGraph(Vault(vault), "XX201")).roadmap_note(D, None)
    assert "Ready to grill: 4 of 5 nodes" in text       # Gamma Theorem failed while unseen: not ready


def test_grill_is_weakest_first_and_interleaves_modules(vault, capsys):
    _history(vault, capsys)
    write(vault, "Courses/_learning/Learner Model.md",
          f"# Learner Model\n\n- [date:: {day(1)}] [course:: XX201] [node:: Beta] Held as: alpha plus a bound.\n")
    rc, out = _run(vault, "grill", "XX201", capsys=capsys)
    assert rc == 0
    # learning before secure; among learning, longest since quizzed first, but Delta Method
    # (module 2) comes before Lemma Zeta so module 1 does not run twice in a row
    assert [i["name"] for i in out["grill"]] == ["Beta", "Delta Method", "Lemma Zeta", "Alpha"]
    assert [i["state"]["mastery"] for i in out["grill"]] == ["learning"] * 3 + ["secure"]
    beta = out["grill"][0]
    assert beta["module"] == "1 Basics" and beta["type"] == "definition"
    assert beta["days_since_quizzed"] == 8
    assert beta["last_cue"] == "twin" and beta["held_as"] == "Held as: alpha plus a bound."
    assert out["grill"][1]["last_cue"] is None and out["grill"][1]["held_as"] is None
    assert (out["ready"], out["concept_nodes"], out["grill_total"]) == (4, 5, 4)
    assert out["by_course"] == {"XX201": {"ready": 4, "concept_nodes": 5}}
    _, two = _run(vault, "grill", "XX201", "--limit", "2", capsys=capsys)
    assert [i["name"] for i in two["grill"]] == ["Beta", "Delta Method"] and two["grill_total"] == 4


def test_grill_is_read_only_and_empty_before_any_lock_in(vault, capsys):
    before = {p: p.read_bytes() for p in vault.rglob("*") if p.is_file()}
    rc, out = _run(vault, "grill", "XX201", capsys=capsys)
    assert rc == 0 and out["grill"] == [] and (out["ready"], out["concept_nodes"]) == (0, 5)
    assert {p: p.read_bytes() for p in vault.rglob("*") if p.is_file()} == before


def test_grill_of_an_unknown_course_is_a_json_error(vault, capsys):
    rc, out = _run(vault, "grill", "NOPE", capsys=capsys)
    assert rc == 2 and "NOPE" in out["error"] and out["courses"] == ["XX201"]


def test_grill_mixed_caps_a_registered_course_and_mixes_courses(reading, capsys):  # noqa: F811
    # Reading (mixed_cap 1) has Premise at learning from its fixture, quizzed 2025-10-02
    _history(reading, capsys)
    v = Vault(reading)
    mixed = grill_items(v, ["XX201", "Reading"], D, mixed=True)
    names = [(i["course"], i["name"]) for i in mixed["grill"]]
    assert names[0] == ("XX201", "Beta")
    assert [n for c, n in names if c == "Reading"] == ["Premise"] and mixed["capped"] == 1
    assert mixed["by_course"]["Reading"] == {"ready": 2, "concept_nodes": 3}
    alone = grill_items(v, ["Reading"], D)
    assert [i["name"] for i in alone["grill"]] == ["Premise", "Argument"] and alone["capped"] == 0
