"""Locked editions (release.py lock/unlock; the editor, 2026-12-10): a printed
edition takes no more edits until enough have gathered in
books/pending-edits/ for a reprint. sign refuses it, status shows it, and
site.json marks it ready for audio.

  uv run --project colophon --group dev pytest colophon/tests
"""

import json
import subprocess
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import export  # noqa: E402
import fgb  # noqa: E402
import release  # noqa: E402
from test_release_editions import edit, lib, tag  # noqa: E402,F401

PENDING = '''[[edit]]
edition = "classic"
where = "chapters/typ/chapter-01.typ, paragraph 3"
current = "the church lied into the wilderness"
change = "the church fled into the wilderness"
why = "OCR slip: f read as l"
found = 2026-12-10
source = "a reader's email"

[[edit]]
edition = "classic"
where = "p. 12"
current = "he"
change = "be"
why = "b/h slip"
found = 2026-12-11
source = "Claude, proofread"

[[edit]]
edition = "modern"
where = "chapters/modern/chapter-01.typ, paragraph 1"
current = "modern words"
change = "modern wording"
why = "reads better"
found = 2026-12-11
source = "the editor"
'''


def lock(d, modern=False, reason="printed: Lulu revision 2", action="lock"):
    return release.cmd_lock(SimpleNamespace(book="b", modern=modern, reason=reason,
                                            action=action))


@pytest.fixture
def signed(lib, monkeypatch):
    monkeypatch.setattr(fgb, "find_book", lambda *a, **k: lib)
    monkeypatch.setattr(release, "signature", lambda t: (True, "good"))
    tag(lib.parents[2], "a/b/v2")
    tag(lib.parents[2], "a/b/modern/v1")
    return lib


def pub(lib):
    return tomllib.loads(release.PUBLISHING.read_text(encoding="utf-8"))


def test_lock_and_unlock_write_publishing(signed, capsys):
    release.PUBLISHING.write_text('["a/b"]\nyear = 1650\n', encoding="utf-8")
    lock(signed)
    p = pub(signed)
    assert p["a/b"]["locked"] and p["a/b"]["locked_reason"] == "printed: Lulu revision 2"
    assert p["a/b"]["year"] == 1650
    assert "a/b/modern" not in p
    lock(signed, modern=True, reason='printed: "Lulu" 1')
    assert pub(signed)["a/b/modern"]["locked_reason"] == 'printed: "Lulu" 1'
    with pytest.raises(SystemExit, match="locked already"):
        lock(signed)
    lock(signed, action="unlock")
    p = pub(signed)
    assert "locked" not in p["a/b"] and "locked_reason" not in p["a/b"]
    assert p["a/b"]["year"] == 1650 and p["a/b/modern"]["locked"]
    assert "unlocked" in capsys.readouterr().out


def test_lock_needs_a_sign_off_and_a_reason(lib, monkeypatch):
    monkeypatch.setattr(fgb, "find_book", lambda *a, **k: lib)
    with pytest.raises(SystemExit, match="never signed off"):
        lock(lib)
    tag(lib.parents[2], "a/b/v1")
    with pytest.raises(SystemExit, match="never signed off"):
        lock(lib, modern=True)
    with pytest.raises(SystemExit, match="--reason"):
        lock(lib, reason=None)
    assert not release.PUBLISHING.exists()


def test_pending_edits_count_per_edition(signed):
    f = signed.parents[2] / "books" / "pending-edits" / "a--b.toml"
    f.parent.mkdir()
    f.write_text(PENDING, encoding="utf-8")
    classic, modern = (release.state(signed, ed) for ed in release.editions(signed))
    assert len(release.pending_edits(classic)) == 2
    assert len(release.pending_edits(modern)) == 1


def test_sign_refuses_a_locked_edition(signed, monkeypatch):
    monkeypatch.setattr(release, "run_gates", lambda s, out, **k: ([], {"record": []}))
    tags, real_run = [], subprocess.run

    def fake_run(cmd, *a, **k):
        if "tag" in cmd and "-s" in cmd:
            tags.append(cmd[cmd.index("-s") + 1])
            return SimpleNamespace(returncode=0)
        return real_run(cmd, *a, **k)
    monkeypatch.setattr(release.subprocess, "run", fake_run)
    edit(signed, "chapters/typ/chapter-01.typ", "= Chapter One\nwords mended\n")
    lock(signed)
    args = dict(book="b", note=None, modern=False, version=None)
    for point in (False, True):
        with pytest.raises(SystemExit) as e:
            release.cmd_sign(SimpleNamespace(point=point, **args))
        msg = str(e.value)
        assert "locked since" in msg and "printed: Lulu revision 2" in msg
        assert "0 pending edits" in msg and "./fgb release unlock a/b" in msg
    assert tags == []
    # the Modern is not locked: it signs as before
    edit(signed, "chapters/modern/chapter-01.typ", "= Chapter One\nnew modern words\n")
    release.cmd_sign(SimpleNamespace(point=False, **{**args, "modern": True}))
    assert tags == ["a/b/modern/v2"]
    lock(signed, action="unlock")
    release.cmd_sign(SimpleNamespace(point=False, **args))
    assert tags[-1] == "a/b/v3"


def test_status_shows_the_lock(signed, monkeypatch, capsys):
    monkeypatch.setattr(release, "candidates", lambda: [signed])
    monkeypatch.setattr(release, "gate_site", lambda s: [])
    monkeypatch.setattr(release, "gate_record", lambda s: [])
    f = signed.parents[2] / "books" / "pending-edits" / "a--b.toml"
    f.parent.mkdir()
    f.write_text(PENDING, encoding="utf-8")
    lock(signed, modern=True)
    capsys.readouterr()
    release.cmd_status(SimpleNamespace(check=False))
    lines = capsys.readouterr().out.splitlines()
    classic = next(x for x in lines if x.strip().startswith("a/b ") and "(Modern)" not in x)
    modern = next(x for x in lines if "a/b (Modern)" in x)
    assert "locked" not in classic
    assert "locked since" in modern and "(1 pending edit)" in modern
    # in CI, a change to the locked edition is a warning naming the lock
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    edit(signed, "chapters/modern/chapter-01.typ", "= Chapter One\nchanged\n")
    release.cmd_status(SimpleNamespace(check=False))
    out = capsys.readouterr().out
    assert "::warning::a/b (Modern) is locked since" in out
    assert "printed: Lulu revision 2" in out


def test_site_json_locked_is_audio_ready(tmp_path, monkeypatch):
    """audioReady: audio_ready = true (as before) or the unit locked; a Modern
    does not take its book's lock."""
    monkeypatch.setattr(export, "REPO", tmp_path)
    pub = tmp_path / "books" / "publishing.toml"
    pub.parent.mkdir(parents=True)
    monkeypatch.setattr(export, "PUBLISHING", pub)
    rel = tmp_path / "rel"
    rel.mkdir()
    entry = lambda unit, edition, f: {
        "book": "a/b", "unit": unit, "edition": edition, "folder": "b", "title": "B",
        "author": "A", "version": "v1", "summary": "", "files": [{"name": f}]}
    (rel / "catalog.json").write_text(json.dumps({"release": "r", "books": [
        entry("a/b", "classic", "b-v1.epub"),
        entry("a/b/modern", "modern", "b-v1-modern.epub")]}), encoding="utf-8")
    ready = lambda: [b["audioReady"] for b in export.site_manifest(rel)["books"]]
    pub.write_text('["a/b"]\nyear = 1650\n', encoding="utf-8")
    assert ready() == [False, False]
    pub.write_text('["a/b"]\nlocked = "2026-12-10"\nlocked_reason = "printed"\n',
                   encoding="utf-8")
    assert ready() == [True, False]
    pub.write_text('["a/b"]\n\n["a/b/modern"]\naudio_ready = true\n', encoding="utf-8")
    assert ready() == [False, True]
