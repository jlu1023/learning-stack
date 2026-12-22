"""Dictation, which is optional: without faster-whisper the page hides the mic
and the server says how to install it; with it, posted samples are turned into
text with the tab's word list, in memory only. The speech model is never
loaded here: a stand-in transcriber takes its place."""
import json
import struct
import subprocess
import sys

import pytest

from conftest import APP, HEADER
from studydesk import voice

SAMPLES = struct.pack("<4000f", *([0.0] * 4000))     # a quarter of a second of silence


class FakeTranscriber:
    def __init__(self) -> None:
        self.calls = []
        self.warmed = 0

    def warm(self) -> None:
        self.warmed += 1

    def __call__(self, body: bytes, prompt):
        voice.check(body)
        self.calls.append((len(body), prompt))
        return "the supremum is the least upper bound"


@pytest.fixture()
def dictation(running, monkeypatch):
    fake = FakeTranscriber()
    monkeypatch.setattr(voice, "available", lambda: True)
    monkeypatch.setattr(running.desk, "voice", fake)
    return fake


def test_without_faster_whisper_the_mic_is_hidden_and_the_server_says_why(running, client, monkeypatch):
    monkeypatch.setattr(voice, "available", lambda: False)
    assert client.get_json("/api/config")["voice"] is False
    status, _, body = client.post("/api/voice/General", body=SAMPLES, headers=HEADER)
    assert status == 503 and "pip install faster-whisper" in json.loads(body)["detail"]
    assert client.post("/api/voice/warm", headers=HEADER)[0] == 200      # harmless either way


def test_the_server_stays_standard_library_until_dictation_is_used():
    code = "import sys, studydesk.server; print(sorted({'numpy', 'faster_whisper'} & set(sys.modules)))"
    out = subprocess.run([sys.executable, "-c", code], cwd=str(APP), capture_output=True, text=True, encoding="utf-8")
    assert out.returncode == 0 and out.stdout.strip() == "[]", out.stderr


def test_samples_become_text_with_the_tabs_word_list(running, client, dictation):
    (running.desk.data / "vocab.json").write_text(json.dumps(
        {"_all": ["eigenvalue"], "XX201": ["supremum", "eigenvalue"], "YY202": ["metric"]}), encoding="utf-8")
    assert client.get_json("/api/config")["voice"] is True
    status, _, body = client.post("/api/voice/XX201", body=SAMPLES, headers=HEADER)
    assert status == 200 and json.loads(body) == {"text": "the supremum is the least upper bound"}
    assert dictation.calls == [(len(SAMPLES), "Glossary: eigenvalue, supremum.")]
    client.post("/api/voice/General", body=SAMPLES, headers=HEADER)
    assert dictation.calls[-1][1] == "Glossary: eigenvalue."
    assert client.post("/api/voice/warm", headers=HEADER)[0] == 200 and dictation.warmed == 1


def test_dictation_writes_nothing_and_checks_its_input(running, client, dictation, tmp_path):
    client.get_json("/api/config")
    before = sorted(p.name for p in running.desk.data.rglob("*"))
    assert client.post("/api/voice/XX201", body=SAMPLES, headers=HEADER)[0] == 200
    assert sorted(p.name for p in running.desk.data.rglob("*")) == before
    status, _, body = client.post("/api/voice/XX201", body=b"abc", headers=HEADER)
    assert status == 400 and "float32" in json.loads(body)["detail"]
    too_long = {**HEADER, "Content-Length": str(voice.MAX_BYTES + 4)}
    status, _, body = client.post("/api/voice/XX201", body=b"x", headers=too_long)
    assert status == 413 and "10 minutes" in json.loads(body)["detail"]
    assert client.post("/api/voice/NOPE", body=SAMPLES, headers=HEADER)[0] == 404
    assert client.post("/api/voice/XX201", body=SAMPLES)[0] == 403                     # the write header
    assert client.post("/api/voice/XX201", body=SAMPLES, headers={**HEADER, "Origin": "https://evil.example"})[0] == 403


def test_word_lists_keep_the_tabs_own_words_when_trimmed(tmp_path):
    vocab = tmp_path / "vocab.json"
    assert voice.prompt_for(vocab, "XX201") is None                    # no file: no prompt
    vocab.write_text("not json", encoding="utf-8")
    assert voice.word_list(vocab, "XX201") == []
    vocab.write_text(json.dumps({"_all": [f"shared{i:03d}" for i in range(200)], "XX201": ["  last word ", 7, ""]}),
                     encoding="utf-8")
    words = voice.word_list(vocab, "XX201")
    assert words[-1] == "last word" and 7 not in words and "" not in words
    prompt = voice.prompt_for(vocab, "XX201")
    assert len(prompt) <= voice.PROMPT_CHARS and prompt.startswith("Glossary: shared") and prompt.endswith("last word.")
    vocab.write_text(json.dumps(["a list"]), encoding="utf-8")
    assert voice.word_list(vocab, "XX201") == []


def test_the_real_transcriber_refuses_bad_samples_before_loading_a_model():
    pytest.importorskip("numpy")
    t = voice.Transcriber()
    with pytest.raises(ValueError, match="bad samples"):
        t(struct.pack("<2f", float("nan"), 0.0), None)
    with pytest.raises(ValueError, match="float32"):
        t(b"abc", None)
    assert t(struct.pack("<10f", *([0.0] * 10)), None) == "" and t.model is None     # too short to hold a word
