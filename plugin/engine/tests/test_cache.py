"""The parse cache: parsed notes kept between runs, outside the vault."""
import datetime as dt
import os
import time
from pathlib import Path

from vault_learning import cache, vault as vault_mod
from vault_learning.vault import Vault

from .conftest import write


def snapshot(v):
    return {rel: (n.fm, n.fm_error, n.body) for rel, n in v.notes.items()}


def _age(root: Path, seconds: int = 60):
    """Files written by a test are seconds old; the cache skips anything under two."""
    t = time.time() - seconds
    for p in root.rglob("*"):
        if p.is_file():
            os.utime(p, (t, t))


def _on(monkeypatch, tmp_path_factory) -> Path:
    d = tmp_path_factory.mktemp("cache")
    monkeypatch.setenv("VAULT_LEARNING_CACHE", str(d))
    return d


def test_a_cached_scan_equals_a_fresh_scan_and_skips_parsing(vault, tmp_path_factory, monkeypatch):
    write(vault, "Courses/XX201/1 Basics/Dated.md",
          "---\ntype: definition\ncreated: 2025-01-02\nwhen: 2025-01-02 10:30:00\n"
          "tags: [a, b]\nnested: {k: [1, 2.5, true, null]}\n---\n# Dated\n\nBody text.\n")
    _age(vault)
    plain = snapshot(Vault(vault))
    _on(monkeypatch, tmp_path_factory)
    assert snapshot(Vault(vault)) == plain          # builds the cache
    calls = []
    real = vault_mod.parse_frontmatter
    monkeypatch.setattr(vault_mod, "parse_frontmatter", lambda t: calls.append(1) or real(t))
    again = Vault(vault)
    assert snapshot(again) == plain and calls == []  # served from it, dates and all
    fm = again.notes["Courses/XX201/1 Basics/Dated.md"].fm
    assert fm["created"] == dt.date(2025, 1, 2) and isinstance(fm["when"], dt.datetime)


def test_an_edited_or_deleted_note_is_picked_up(vault, tmp_path_factory, monkeypatch):
    _age(vault)
    _on(monkeypatch, tmp_path_factory)
    first = Vault(vault)
    rel = next(r for r, n in first.notes.items() if n.fm.get("type") == "moc")
    path = vault / rel
    path.write_text(path.read_text(encoding="utf-8").replace("type: moc", "type: reference", 1), encoding="utf-8")
    assert Vault(vault).notes[rel].fm["type"] == "reference"
    path.unlink()
    assert rel not in Vault(vault).notes
    assert rel not in Vault(vault).notes             # and the rewritten cache drops it too


def test_a_note_changed_in_the_last_two_seconds_is_never_cached(vault, tmp_path_factory, monkeypatch):
    _age(vault)
    d = _on(monkeypatch, tmp_path_factory)
    write(vault, "Courses/XX201/1 Basics/Fresh.md", "---\ntype: definition\n---\n# Fresh\n")
    Vault(vault)
    (f,) = list(d.iterdir())
    assert "Fresh.md" not in f.read_text(encoding="utf-8") and "Alpha.md" in f.read_text(encoding="utf-8")


def test_a_corrupt_or_foreign_cache_is_ignored(vault, tmp_path_factory, monkeypatch):
    _age(vault)
    plain = snapshot(Vault(vault))
    d = _on(monkeypatch, tmp_path_factory)
    Vault(vault)
    for f in d.iterdir():
        f.write_bytes(b"not json")
    assert snapshot(Vault(vault)) == plain
    for f in d.iterdir():
        f.write_text('{"version": 999, "notes": {}}', encoding="utf-8")
    assert snapshot(Vault(vault)) == plain


def test_the_cache_is_never_inside_the_vault_and_off_writes_nothing(vault, tmp_path_factory, monkeypatch):
    _age(vault)
    d = _on(monkeypatch, tmp_path_factory)
    before = sorted(p.as_posix() for p in vault.rglob("*"))
    Vault(vault)
    assert sorted(p.as_posix() for p in vault.rglob("*")) == before and len(list(d.iterdir())) == 1
    monkeypatch.setenv("VAULT_LEARNING_CACHE", "off")
    assert cache.cache_file(vault) is None


def test_the_default_cache_folder_is_per_user_and_per_platform(tmp_path):
    home = tmp_path
    assert cache.cache_dir({}, "win32", home) == home / "AppData" / "Local" / "learn-plugin" / "cache"
    assert cache.cache_dir({"LOCALAPPDATA": str(tmp_path / "L")}, "win32", home) == tmp_path / "L" / "learn-plugin" / "cache"
    assert cache.cache_dir({}, "darwin", home) == home / "Library" / "Caches" / "learn-plugin"
    assert cache.cache_dir({}, "linux", home) == home / ".cache" / "learn-plugin"
    assert cache.cache_dir({"XDG_CACHE_HOME": str(tmp_path / "x")}, "linux", home) == tmp_path / "x" / "learn-plugin"
    assert cache.cache_dir({"VAULT_LEARNING_CACHE": "OFF"}, "linux", home) is None
