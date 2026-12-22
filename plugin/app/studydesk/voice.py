"""Dictation: speech to text on this computer, never anywhere else. Optional.

It needs faster-whisper (`pip install faster-whisper`, which brings numpy);
without it the app hides the mic button and nothing here is imported beyond
the standard library. The browser records, converts to 16 kHz mono float32
and posts the raw samples. They are transcribed in memory and dropped: no
audio and no transcript is ever written to disk or logged.

Each tab's word list nudges the model towards that course's terms. The lists
are `vocab.json` in the data folder, edited by hand and read afresh each time:

  {"_all": ["eigenvalue", "Bayes"], "COURSE101": ["Cauchy sequence", "supremum"]}
"""
from __future__ import annotations

import importlib.util
import json
import os
import threading
from pathlib import Path

RATE = 16_000
MAX_SECONDS = 10 * 60
MAX_BYTES = RATE * MAX_SECONDS * 4
PROMPT_CHARS = 700   # whisper keeps only the last ~224 tokens of a prompt
INSTALL = "dictation is not installed: pip install faster-whisper"


def available() -> bool:
    """True when faster-whisper can be imported (found, not loaded: loading is slow)."""
    try:
        return importlib.util.find_spec("faster_whisper") is not None
    except (ImportError, ValueError):
        return False


def word_list(vocab_file: Path, tab: str) -> list[str]:
    """The shared words first, the tab's own last (so they survive any trimming)."""
    try:
        vocab = json.loads(Path(vocab_file).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(vocab, dict):
        return []
    words: list[str] = []
    for group in (vocab.get("_all"), vocab.get(tab)):
        for w in group if isinstance(group, list) else []:
            if isinstance(w, str) and w.strip() and w.strip() not in words:
                words.append(w.strip())
    return words


def prompt_for(vocab_file: Path, tab: str) -> str | None:
    words = word_list(vocab_file, tab)
    if not words:
        return None
    text = "Glossary: " + ", ".join(words) + "."
    # Trim from the front: the tab's own words are at the end and matter most.
    return text if len(text) <= PROMPT_CHARS else "Glossary: " + text[-(PROMPT_CHARS - 10):].split(", ", 1)[-1]


def check(body: bytes) -> None:
    """ValueError unless the body can be float32 samples of at most ten minutes."""
    if len(body) % 4:
        raise ValueError("not float32 samples")
    if len(body) > MAX_BYTES:
        raise ValueError("recording over 10 minutes")


class Transcriber:
    """Loads the model once, on first use, and runs one transcription at a time."""

    def __init__(self, model: str = "small", language: str = "en") -> None:
        self.name = model
        self.language = language or None
        self.model = None
        self.lock = threading.Lock()

    def load(self):
        with self.lock:
            if self.model is None:
                from faster_whisper import WhisperModel   # heavy import: only when dictation is used
                self.model = WhisperModel(self.name, device="cpu", compute_type="int8",
                                          cpu_threads=min(8, os.cpu_count() or 4))
            return self.model

    def warm(self) -> None:
        """Start loading in the background, so the model is ready when the speaking stops."""
        if available():
            threading.Thread(target=self._warm, daemon=True).start()

    def _warm(self) -> None:
        try:
            self.load()
        except Exception:    # reported when a recording is actually sent
            pass

    def __call__(self, body: bytes, prompt: str | None) -> str:
        check(body)
        import numpy as np
        audio = np.frombuffer(body, dtype=np.float32)
        if not np.isfinite(audio).all():
            raise ValueError("bad samples")
        if len(audio) < RATE // 4:   # under a quarter of a second: nothing said
            return ""
        model = self.load()
        # temperature=0.0: no retries. With a glossary prompt, whisper's confidence checks can fail on clean
        # speech, and each fallback decodes the whole clip again (many times slower, the same text).
        with self.lock:
            segments, _ = model.transcribe(audio, language=self.language, initial_prompt=prompt, beam_size=1,
                                           temperature=0.0, vad_filter=True, condition_on_previous_text=False)
            return " ".join(s.text.strip() for s in segments).strip()
