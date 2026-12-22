"""On-request modules: a module MOC with `on_request: true` is studied only when asked.

`next` never picks its nodes and treats them as satisfied prerequisites; `graph` and
`unit` keep every node and mark them; `due`, `grill` and `proofs` are unchanged.
"""
import datetime as dt

from vault_learning.cli import due_items, graph_json, next_node, unit_json
from vault_learning.grill import grill_items
from vault_learning.proofs import proofs_due
from vault_learning.state import apply_result, read_state, write_state
from vault_learning.vault import Vault

TODAY = dt.date(2025, 10, 10)
BASICS = ["Alpha", "Beta", "Lemma Zeta", "Gamma Theorem"]


def _flag(vault, value="true", folder="1 Basics"):
    p = vault / f"Courses/XX201/{folder}/{folder}.md"
    p.write_text(p.read_text(encoding="utf-8").replace("type: moc", f"type: moc\non_request: {value}"),
                 encoding="utf-8")


def _pass(vault, *names):
    v = Vault(vault)
    for name in names:
        rel = next(r for r in v.notes if r.startswith("Courses/XX201/") and r.endswith(f"/{name}.md"))
        write_state(v, rel, apply_result(read_state(v, rel), True, TODAY))


def test_graph_marks_every_node_of_the_module_and_drops_none(vault):
    before = [n["name"] for n in graph_json(Vault(vault), "XX201")["nodes"]]
    _flag(vault)
    g = graph_json(Vault(vault), "XX201")
    assert [n["name"] for n in g["nodes"]] == before          # same nodes, same order
    assert {n["name"]: n["on_request"] for n in g["nodes"]} == {**{b: True for b in BASICS},
                                                                "Delta Method": False}


def test_only_a_true_flag_counts(vault):
    _flag(vault, "false")
    assert not any(n["on_request"] for n in graph_json(Vault(vault), "XX201")["nodes"])
    assert next_node(Vault(vault), "XX201")["next"]["name"] == "Alpha"
    _flag(vault, '"yes"', "2 Methods")
    assert not any(n["on_request"] for n in graph_json(Vault(vault), "XX201")["nodes"])


def test_next_skips_the_module_and_counts_its_nodes_as_satisfied(vault):
    assert next_node(Vault(vault), "XX201")["next"]["name"] == "Alpha"
    _flag(vault)
    out = next_node(Vault(vault), "XX201")
    # Delta Method's in-course prerequisite, Gamma Theorem, is unseen but on request
    assert out["next"]["name"] == "Delta Method" and out["eligible_count"] == 1
    assert out["next"]["on_request"] is False


def test_unit_next_follows_next(vault):
    _flag(vault)
    nxt = unit_json(Vault(vault), "XX201", "next")
    assert nxt["next_node"] == "Delta Method" and nxt["unit"] == 3 and nxt["on_request"] is False


def test_next_reason_when_only_on_request_nodes_are_unseen(vault):
    _flag(vault)
    _pass(vault, "Delta Method")
    out = next_node(Vault(vault), "XX201")
    assert out["next"] is None
    assert out["reason"] == "every node outside on-request modules is at learning or better"


def test_unit_all_flags_whole_units_and_unit_n_still_serves_them(vault):
    _flag(vault)
    v = Vault(vault)
    s = unit_json(v, "XX201", "all")
    assert [(u["unit"], u["on_request"]) for u in s["units"]] == [(1, True), (2, True), (3, False)]
    assert all("on_request_nodes" not in u for u in s["units"])
    d = unit_json(v, "XX201", "1")                            # /learn:teach asks for it by name
    assert d["on_request"] is True and d["following"]["on_request"] is True
    assert [(n["name"], n["on_request"]) for n in d["node_list"]] == [("Alpha", True), ("Beta", True)]
    assert unit_json(v, "XX201", "3")["previous"]["on_request"] is True


def test_a_mixed_unit_is_not_flagged_but_counts_its_flagged_nodes(vault):
    p = vault / "Courses/XX201/2 Methods/Delta Method.md"
    p.write_text(p.read_text(encoding="utf-8").replace("lecture: 3", "lecture: 2"), encoding="utf-8")
    _flag(vault)
    v = Vault(vault)
    u2 = next(u for u in unit_json(v, "XX201", "all")["units"] if u["unit"] == 2)
    assert u2["on_request"] is False and u2["nodes"] == 3 and u2["on_request_nodes"] == 2
    assert unit_json(v, "XX201", "next")["unit"] == 2         # next can still land in it
    assert [n["on_request"] for n in unit_json(v, "XX201", "2")["node_list"]] == [True, True, False]


def test_due_grill_and_proofs_show_the_module_only_once_studied(vault):
    _flag(vault)
    v = Vault(vault)
    later = TODAY + dt.timedelta(days=1)
    assert due_items(v, "XX201", later, 0)["due"] == []
    assert grill_items(v, ["XX201"], later)["grill"] == []
    assert proofs_due(v, ["XX201"], later)["new"] == []
    # the module is studied on request: its reviews then come round as usual
    _pass(vault, "Alpha", "Gamma Theorem")
    v = Vault(vault)
    assert {d["name"] for d in due_items(v, "XX201", later, 0)["due"]} == {"Alpha", "Gamma Theorem"}
    assert {g["name"] for g in grill_items(v, ["XX201"], later)["grill"]} == {"Alpha", "Gamma Theorem"}
    assert [p["theorem"] for p in proofs_due(v, ["XX201"], later)["new"]] == ["Gamma Theorem"]
