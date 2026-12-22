"""Cut lecture diagrams out of a course's PDFs and embed them in the notes they explain.

  python diagrams.py COURSE101.json                    check everything, write nothing
  python diagrams.py COURSE101.json --sheet out.png    contact sheet of the crops, to check by eye
  python diagrams.py COURSE101.json --write            write the PNGs and the note blocks

Run it from your study folder, or give --folder. The manifest's name is the course
code; it may sit anywhere. It is a list with one entry per diagram:

  file     PNG name, unique across the folder (Study Desk and Obsidian find it by name)
  pdf      path under Sources/courses/<COURSE>/
  page     1-based PDF page;  crop  [x0, y0, x1, y1] as fractions of the page, from its top left
  notes    the notes it goes in: a note name in Courses/<COURSE>/, or a path from the folder
  width    shown width in pixels;  caption  what it shows;  source  slide or page, for the caption

The PNGs go in Sources/courses/<COURSE>/figures/ (the vault template keeps Sources/
out of git: course material is not yours to share). In each note, only the block
between the diagram markers is added or replaced; nothing else in the note changes.
To change a caption or a crop, edit the manifest and run again.

Needs pypdfium2 and Pillow (pip install pypdfium2 pillow); the rest is standard library.
Study Desk itself never runs this and never writes into the notes.
"""
from __future__ import annotations

import argparse
import io
import json
import re
import sys
from pathlib import Path

START, END = "%% diagram:start %%", "%% diagram:end %%"
BLOCK = re.compile(re.escape(START) + r".*?" + re.escape(END) + r"(?:\r?\n)*", re.S)
ROADMAP = {"%% roadmap:start %%": True, "<!-- roadmap:start -->": True,
           "%% roadmap:end %%": False, "<!-- roadmap:end -->": False}
DPI = 220
NEEDS = "Cutting diagrams needs pypdfium2 and Pillow: pip install pypdfium2 pillow"


class ManifestError(ValueError):
    pass


# ---------------------------------------------------------------- the manifest
def load_manifest(path: Path) -> list[dict]:
    """The manifest's entries, checked; ManifestError names the first problem."""
    try:
        entries = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ManifestError(f"cannot read {path}: {e}") from None
    if not isinstance(entries, list) or not entries:
        raise ManifestError("the manifest must be a list of diagrams")
    names = set()
    for i, e in enumerate(entries, 1):
        where = f"entry {i}"
        if not isinstance(e, dict):
            raise ManifestError(f"{where} is not an object")
        missing = [k for k in ("file", "pdf", "page", "crop", "notes", "width", "caption", "source") if k not in e]
        if missing:
            raise ManifestError(f"{where} has no {', '.join(missing)}")
        f = e["file"]
        if not isinstance(f, str) or not re.fullmatch(r"[^/\\:*?\"<>|%\[\]]+\.png", f, re.I):
            raise ManifestError(f"{where}: file must be a plain name ending .png, not {f!r}")
        if f.lower() in names:
            raise ManifestError(f"two entries share the file name {f}")
        names.add(f.lower())
        if not isinstance(e["page"], int) or isinstance(e["page"], bool) or e["page"] < 1:
            raise ManifestError(f"{where} ({f}): page counts from 1")
        c = e["crop"]
        if (not isinstance(c, list) or len(c) != 4 or not all(isinstance(x, (int, float)) for x in c)
                or not (0 <= c[0] < c[2] <= 1 and 0 <= c[1] < c[3] <= 1)):
            raise ManifestError(f"{where} ({f}): crop is [x0, y0, x1, y1], fractions with x0 < x1 and y0 < y1")
        if not isinstance(e["width"], int) or isinstance(e["width"], bool) or e["width"] < 1:
            raise ManifestError(f"{where} ({f}): width is a number of pixels")
        if not isinstance(e["notes"], list) or not e["notes"] or not all(isinstance(n, str) and n for n in e["notes"]):
            raise ManifestError(f"{where} ({f}): notes is a list of note names")
        if ".." in Path(str(e["pdf"])).parts or Path(str(e["pdf"])).is_absolute():
            raise ManifestError(f"{where} ({f}): pdf is a path under the course's sources")
    return entries


# ---------------------------------------------------------------- the notes
def block(entries: list[dict], eol: str) -> str:
    lines = [START, "## Diagram" + ("s" if len(entries) > 1 else ""), ""]
    for e in entries:
        lines += [f"![[{e['file']}|{e['width']}]]", "", f"*{e['caption']} ({e['source']})*", ""]
    return eol.join(lines[:-1] + [END]) + eol


def insert_at(text: str) -> int:
    """Offset of the first `## ` heading outside frontmatter, code fences and a generated roadmap."""
    pos, fence, roadmap = 0, False, False
    front = text.startswith("---")
    for i, line in enumerate(text.splitlines(keepends=True)):
        s = line.strip()
        if front:
            front = not (i > 0 and s == "---")
        elif s.startswith("```"):
            fence = not fence
        elif s in ROADMAP:
            roadmap = ROADMAP[s]
        elif line.startswith("## ") and not fence and not roadmap:
            return pos
        pos += len(line)
    return len(text)


def embed(raw: bytes, entries: list[dict]) -> bytes:
    """The note with its diagram block added or replaced. Bytes in and out, so line endings survive."""
    text = raw.decode("utf-8")
    eol = "\r\n" if "\r\n" in text else "\n"
    text = BLOCK.sub("", text)
    at = insert_at(text)
    head, tail = text[:at], text[at:]
    if not tail:
        head = head.rstrip("\r\n") + eol * 2
    return (head + block(entries, eol) + (eol + tail if tail else "")).encode("utf-8")


def find_note(root: Path, name: str, folder: Path | None = None) -> Path:
    """A note by name under `root` (it must be there exactly once), or by its
    path from `folder` when the name has a slash. SystemExit otherwise."""
    if folder and "/" in name:
        p = folder / f"{name}.md"
        if ".." in Path(name).parts or not p.is_file():
            sys.exit(f"no note at {name!r}")
        return p
    hits = sorted(root.rglob(f"{name}.md")) if root.is_dir() else []
    if len(hits) != 1:
        sys.exit(f"{len(hits)} notes called {name!r} under {root}" if hits else f"no note called {name!r} under {root}")
    return hits[0]


# ---------------------------------------------------------------- the PDFs
def _libs():
    try:
        import pypdfium2
        from PIL import Image
    except ImportError:
        sys.exit(NEEDS)
    return pypdfium2, Image


def cut(entry: dict, source: Path):
    """The cropped diagram as a Pillow image, rendered at DPI."""
    pdfium, _ = _libs()
    path = source / entry["pdf"]
    if not path.is_file():
        sys.exit(f"{entry['file']}: no PDF at {path}")
    pdf = pdfium.PdfDocument(str(path))
    try:
        if entry["page"] > len(pdf):
            sys.exit(f"{entry['file']}: page {entry['page']}, but {entry['pdf']} has {len(pdf)}")
        page = pdf[entry["page"] - 1]
        w, h = page.get_size()
        x0, y0, x1, y1 = entry["crop"]
        # pdfium crops by the amount taken off each side: left, bottom, right, top
        bitmap = page.render(scale=DPI / 72, crop=(x0 * w, (1 - y1) * h, (1 - x1) * w, y0 * h))
        return bitmap.to_pil().convert("RGB")
    finally:
        pdf.close()


def png(image) -> bytes:
    buf = io.BytesIO()
    image.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def sheet(entries: list[dict], source: Path, out: str) -> None:
    _, Image = _libs()
    from PIL import ImageDraw
    cw, ch, cols = 460, 330, 4
    img = Image.new("RGB", (cols * cw, -(-len(entries) // cols) * ch), (90, 90, 90))
    for i, e in enumerate(entries):
        t = cut(e, source)
        t.thumbnail((cw - 8, ch - 24))
        x, y = (i % cols) * cw, (i // cols) * ch
        img.paste(t, (x + 4, y + 20))
        ImageDraw.Draw(img).text((x + 4, y + 4), e["file"], fill=(255, 255, 255))
    img.save(out)


# ---------------------------------------------------------------- run
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="diagrams.py", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("manifest", help="COURSE.json: the course code is its name")
    ap.add_argument("--folder", default=".", help="the study folder (default: the current folder)")
    ap.add_argument("--write", action="store_true", help="write the PNGs and the notes (default: a dry run)")
    ap.add_argument("--sheet", help="write a contact sheet of the crops to this PNG, and nothing else")
    args = ap.parse_args(argv)
    manifest = Path(args.manifest)
    course = manifest.stem
    folder = Path(args.folder).resolve()
    try:
        entries = load_manifest(manifest)
    except ManifestError as e:
        sys.exit(f"{manifest.name}: {e}")
    source = folder / "Sources" / "courses" / course
    if args.sheet:
        sheet(entries, source, args.sheet)
        print(f"{len(entries)} diagrams on {args.sheet}")
        return 0
    per_note: dict[str, list[dict]] = {}
    for e in entries:
        for n in e["notes"]:
            away = "/" in n   # a note outside this course: its caption names the course
            per_note.setdefault(n, []).append({**e, "source": f"{course} {e['source']}"} if away else e)
    paths = {n: find_note(folder / "Courses" / course, n, folder) for n in per_note}   # all checked before any write
    pngs = {e["file"]: png(cut(e, source)) for e in entries}
    if args.write:
        (source / "figures").mkdir(parents=True, exist_ok=True)
        for name, data in pngs.items():
            (source / "figures" / name).write_bytes(data)
    changed = 0
    for n, p in paths.items():
        old = p.read_bytes()
        new = embed(old, per_note[n])
        if new != old:
            changed += 1
            if args.write:
                p.write_bytes(new)
    print(f"{len(entries)} diagrams, {len(paths)} notes, {changed} {'changed' if args.write else 'to change (dry run)'}, "
          f"{sum(map(len, pngs.values())) // 1024} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
