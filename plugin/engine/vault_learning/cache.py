"""Parse cache: parsed notes kept between runs, outside the notes.

Parsing every note's frontmatter is most of a command's run time on a large
vault. The parsed notes (frontmatter, any parse error, body) are kept in one
JSON file per vault in the per-user cache folder, keyed by each file's
modification time and size, so a changed, new or deleted note is always
picked up. A note changed in the last two seconds is never cached, since
some file systems keep modification times to the second only. The cache is never inside the vault or the library, and can be
deleted at any time.

Where it lives: $VAULT_LEARNING_CACHE (a folder, or `off` to turn the cache
off), else %LOCALAPPDATA%\\learn-plugin\\cache on Windows,
~/Library/Caches/learn-plugin on macOS and $XDG_CACHE_HOME/learn-plugin (or
~/.cache/learn-plugin) elsewhere.

JSON rather than pickle, so reading a cache file can never run code. Dates
are tagged; a note whose frontmatter holds anything else JSON cannot carry (a
rare YAML type) is simply parsed again on every run.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import sys
import time
from pathlib import Path

from . import miniyaml

VERSION = 1      # bump when Note or parse_frontmatter changes shape
APP = "learn-plugin"
RACY_NS = 2_000_000_000   # a file changed this recently is never cached (coarse file-system clocks)


def cache_dir(env=None, platform: str | None = None, home: Path | None = None) -> Path | None:
    env = os.environ if env is None else env
    where = env.get("VAULT_LEARNING_CACHE", "")
    if where.strip().lower() == "off":
        return None
    if where:
        return Path(where).expanduser()
    platform = sys.platform if platform is None else platform
    home = Path.home() if home is None else Path(home)
    if platform == "win32":
        base = env.get("LOCALAPPDATA")
        return (Path(base) if base else home / "AppData" / "Local") / APP / "cache"
    if platform == "darwin":
        return home / "Library" / "Caches" / APP
    base = env.get("XDG_CACHE_HOME")
    return (Path(base) if base else home / ".cache") / APP


def cache_file(root: Path) -> Path | None:
    """The cache file for the vault at `root`, or None when caching is off."""
    base = cache_dir()
    if base is None:
        return None
    key = str(Path(root).resolve())
    if sys.platform == "win32":
        key = key.lower()
    return base / f"notes-{hashlib.sha1(key.encode('utf-8')).hexdigest()[:16]}.json"


class Uncacheable(Exception):
    pass


def _enc(x):
    if isinstance(x, dt.datetime):
        return {"__datetime__": x.isoformat()}
    if isinstance(x, dt.date):
        return {"__date__": x.isoformat()}
    if isinstance(x, (str, int, float, bool)) or x is None:
        return x
    if isinstance(x, list):
        return [_enc(i) for i in x]
    if isinstance(x, dict) and all(isinstance(k, str) and not k.startswith("__") for k in x):
        return {k: _enc(val) for k, val in x.items()}
    raise Uncacheable(type(x).__name__)


def _dec(d: dict):
    if len(d) == 1:
        if "__date__" in d:
            return dt.date.fromisoformat(d["__date__"])
        if "__datetime__" in d:
            return dt.datetime.fromisoformat(d["__datetime__"])
    return d


def _parser() -> str:
    # PyYAML and the built-in reader may parse a rare form differently
    return "pyyaml" if miniyaml._pyyaml is not None else "builtin"


def load(path: Path | None) -> dict:
    """rel -> (stamp, (fm, err, body)); empty when missing, unreadable or stale."""
    if path is None:
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f, object_hook=_dec)
        if data.get("version") != VERSION or data.get("parser") != _parser():
            return {}
        return {rel: (tuple(e[0]), (e[1], e[2], e[3])) for rel, e in data["notes"].items()}
    except Exception:  # noqa: BLE001 - missing, half-written or foreign: just rebuild
        return {}


def save(path: Path | None, entries: dict) -> None:
    """Write the cache atomically; a cache that cannot be written only costs speed."""
    if path is None:
        return
    notes = {}
    racy = time.time_ns() - RACY_NS
    for rel, (stamp, (fm, err, body)) in entries.items():
        if stamp[0] >= racy:
            # a second write in the same clock tick could keep both mtime and size,
            # so a note this fresh is parsed again next time instead
            continue
        try:
            notes[rel] = [list(stamp), _enc(fm), err, body]
        except Uncacheable:
            continue
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"version": VERSION, "parser": _parser(), "notes": notes}, f, ensure_ascii=False)
        os.replace(tmp, path)
    except OSError:
        pass
