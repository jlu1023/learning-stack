"""The lecture-diagram tool (tools/diagrams/diagrams.py): the note blocks it
writes, the manifest checks and, when pypdfium2 and Pillow are installed, the
cutting itself. Everything runs in a throwaway folder."""
import json
import sys
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parent.parent / "tools" / "diagrams"
sys.path.insert(0, str(TOOL))
import diagrams as d  # noqa: E402

NOTE = "---\ntitle: T\nreview: 2030-01-01\n---\n# T\n\n> [!theorem] X\n> $a$ ^id\n\n## Reading\n- one\n"
ONE = [{"file": "A.png", "width": 560, "caption": "Shows $a$.", "source": "L1 slide 2, p. 3"}]
TWO = ONE + [{"file": "B.png", "width": 400, "caption": "Second.", "source": "p. 4"}]
ENTRY = {"file": "a.png", "pdf": "L1.pdf", "page": 1, "crop": [0, 0, 0.5, 1], "notes": ["Limit"],
         "width": 400, "caption": "Left half.", "source": "slide 1"}


# ---------------------------------------------------------------- note blocks
def test_block_goes_before_the_first_heading_and_leaves_the_rest_alone():
    out = d.embed(NOTE.encode(), ONE).decode()
    head, tail = out.split("%% diagram:start %%")
    assert head == NOTE.split("## Reading")[0]
    assert tail.endswith("%% diagram:end %%\n\n## Reading\n- one\n")
    assert "## Diagram\n\n![[A.png|560]]\n\n*Shows $a$. (L1 slide 2, p. 3)*\n" in tail


def test_running_twice_changes_nothing_and_a_changed_entry_replaces_the_block():
    once = d.embed(NOTE.encode(), ONE)
    assert d.embed(once, ONE) == once
    two = d.embed(once, TWO).decode()
    assert two.count("diagram:start") == 1 and "B.png" in two and "## Diagrams\n" in two
    assert d.embed(two.encode(), ONE) == once


def test_crlf_notes_stay_crlf():
    out = d.embed(NOTE.replace("\n", "\r\n").encode(), TWO)
    assert out.count(b"\n") == out.count(b"\r\n")


def test_frontmatter_comments_and_fences_are_not_mistaken_for_headings():
    src = "---\ntitle: T\n---\n# T\n\n```\n## not a heading\n```\n\ntext\n"
    out = d.embed(src.encode(), ONE).decode()
    assert out.startswith(src.rstrip("\n") + "\n\n%% diagram:start %%")
    assert out.endswith("%% diagram:end %%\n")


@pytest.mark.parametrize("start,end", [("%% roadmap:start %%", "%% roadmap:end %%"),
                                       ("<!-- roadmap:start -->", "<!-- roadmap:end -->")])
def test_block_never_lands_inside_a_generated_roadmap(start, end):
    src = f"# M\n\n{start}\n## Map\nx\n{end}\n\n## Notes\n"
    out = d.embed(src.encode(), ONE).decode()
    assert out.index("roadmap:end") < out.index("diagram:start") < out.index("## Notes")


def test_notes_must_exist_once(tmp_path):
    for sub in ("a", "b"):
        (tmp_path / sub).mkdir()
        (tmp_path / sub / "Same.md").write_text("x")
    (tmp_path / "a" / "Only.md").write_text("x")
    assert d.find_note(tmp_path, "Only") == tmp_path / "a" / "Only.md"
    with pytest.raises(SystemExit, match="2 notes"):
        d.find_note(tmp_path, "Same")
    with pytest.raises(SystemExit, match="no note"):
        d.find_note(tmp_path, "Missing")


def test_a_note_outside_the_course_is_given_by_its_path(tmp_path):
    (tmp_path / "Other").mkdir()
    (tmp_path / "Other" / "Straddle.md").write_text("x")
    assert d.find_note(tmp_path / "Courses", "Other/Straddle", tmp_path) == tmp_path / "Other" / "Straddle.md"
    with pytest.raises(SystemExit, match="no note"):
        d.find_note(tmp_path / "Courses", "Other/Nope", tmp_path)
    with pytest.raises(SystemExit, match="no note"):
        d.find_note(tmp_path / "Courses", "../Other/Straddle", tmp_path)


# ---------------------------------------------------------------- the manifest
def test_the_example_manifest_is_valid():
    entries = d.load_manifest(TOOL / "example" / "COURSE101.json")
    assert len(entries) == 2 and all(e["file"].endswith(".png") for e in entries)


@pytest.mark.parametrize("change,message", [
    ({"file": "../a.png"}, "plain name"), ({"file": "a.jpg"}, "plain name"), ({"page": 0}, "page"),
    ({"crop": [0.5, 0, 0.4, 1]}, "crop"), ({"crop": [0, 0, 1.2, 1]}, "crop"), ({"width": "wide"}, "width"),
    ({"notes": []}, "notes"), ({"pdf": "../x.pdf"}, "pdf"),
])
def test_a_bad_manifest_entry_is_named(tmp_path, change, message):
    m = tmp_path / "C1.json"
    m.write_text(json.dumps([{**ENTRY, **change}]))
    with pytest.raises(d.ManifestError, match=message):
        d.load_manifest(m)


def test_a_manifest_needs_every_field_and_unique_names(tmp_path):
    m = tmp_path / "C1.json"
    m.write_text(json.dumps([{k: v for k, v in ENTRY.items() if k != "caption"}]))
    with pytest.raises(d.ManifestError, match="no caption"):
        d.load_manifest(m)
    m.write_text(json.dumps([ENTRY, {**ENTRY, "file": "A.PNG"}]))
    with pytest.raises(d.ManifestError, match="share"):
        d.load_manifest(m)
    m.write_text("{}")
    with pytest.raises(d.ManifestError, match="list"):
        d.load_manifest(m)


def test_missing_libraries_are_named(monkeypatch):
    monkeypatch.setitem(sys.modules, "pypdfium2", None)
    with pytest.raises(SystemExit, match="pip install pypdfium2 pillow"):
        d.cut(ENTRY, Path("."))


# ---------------------------------------------------------------- cutting (optional libraries)
def study_folder(tmp_path: Path) -> tuple[Path, Path]:
    pdfium = pytest.importorskip("pypdfium2")
    pytest.importorskip("PIL")
    folder = tmp_path / "study"
    note = folder / "Courses" / "C1" / "1 Basics" / "Limit.md"
    note.parent.mkdir(parents=True)
    note.write_bytes(NOTE.encode())
    src = folder / "Sources" / "courses" / "C1"
    src.mkdir(parents=True)
    pdf = pdfium.PdfDocument.new()
    pdf.new_page(144, 72)          # 2 by 1 inches
    pdf.save(str(src / "L1.pdf"))
    pdf.close()
    manifest = tmp_path / "C1.json"
    manifest.write_text(json.dumps([ENTRY]))
    return folder, manifest


def test_a_crop_is_cut_at_the_right_size(tmp_path):
    folder, _ = study_folder(tmp_path)
    img = d.cut(ENTRY, folder / "Sources" / "courses" / "C1")
    assert abs(img.width - d.DPI) <= 2 and abs(img.height - d.DPI) <= 2     # the left inch of a 2 by 1 inch page
    assert d.png(img).startswith(b"\x89PNG")
    with pytest.raises(SystemExit, match="has 1"):
        d.cut({**ENTRY, "page": 3}, folder / "Sources" / "courses" / "C1")


def test_a_dry_run_writes_nothing_and_write_is_idempotent(tmp_path, capsys):
    folder, manifest = study_folder(tmp_path)
    note = folder / "Courses" / "C1" / "1 Basics" / "Limit.md"
    figures = folder / "Sources" / "courses" / "C1" / "figures"
    assert d.main([str(manifest), "--folder", str(folder)]) == 0
    assert "1 to change (dry run)" in capsys.readouterr().out
    assert note.read_bytes() == NOTE.encode() and not figures.exists()
    assert d.main([str(manifest), "--folder", str(folder), "--write"]) == 0
    assert (figures / "a.png").read_bytes().startswith(b"\x89PNG")
    assert "![[a.png|400]]" in note.read_text(encoding="utf-8")
    written = note.read_bytes()
    d.main([str(manifest), "--folder", str(folder), "--write"])
    assert note.read_bytes() == written and "0 changed" in capsys.readouterr().out.splitlines()[-1]


def test_a_contact_sheet_is_drawn(tmp_path):
    folder, manifest = study_folder(tmp_path)
    out = tmp_path / "sheet.png"
    assert d.main([str(manifest), "--folder", str(folder), "--sheet", str(out)]) == 0
    assert out.read_bytes().startswith(b"\x89PNG")
