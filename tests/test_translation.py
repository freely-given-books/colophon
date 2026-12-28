"""A book in another language (translation.py): what the check counts, whose English it follows,
and the ebook's words in that language."""
import hashlib
import subprocess
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import tei_epub  # noqa: E402
import tei_to_html  # noqa: E402
import translation  # noqa: E402

ENGLISH = """#import "x.typ": y

== Chapter I

First words of the chapter.#footnote[A note of his.]

// a comment

#pad(left: 2.0em)[Second paragraph, set in.]

Rom 8:13.
"""


def test_nothing_changed_is_all_still_english():
    faults, left, total = translation.compare(ENGLISH, ENGLISH)
    assert faults == [] and len(left) == total == 2      # a heading's number, a reference: no words


def test_a_lost_paragraph_and_note_are_faults():
    out = ENGLISH.replace("First words of the chapter.#footnote[A note of his.]\n\n", "")
    faults, left, _ = translation.compare(ENGLISH, out)
    assert any("paragraphs" in f for f in faults) and any("footnotes" in f for f in faults)
    assert len(left) == 1


def test_a_heading_at_another_level_is_a_fault():
    assert any("headings" in f for f in
               translation.compare(ENGLISH, ENGLISH.replace("== Ch", "=== Ch"))[0])


@pytest.mark.parametrize("code, ok", [("xx", True), ("xxx", True), ("xx-YY", True),
                                      ("xx-Latn", True), ("XX", False), ("english", False),
                                      ("../x", False), ("xx_YY", False)])
def test_language_codes(code, ok):
    assert bool(translation.LANG.fullmatch(code)) is ok


def test_changed_english_is_no_fault(tmp_path):
    eng, own = tmp_path / "eng", tmp_path / "own"
    eng.mkdir(), own.mkdir()
    (eng / "a.typ").write_text(ENGLISH)
    (own / "a.typ").write_text(ENGLISH)
    t = SimpleNamespace(english=eng, chapters=own, follows={"a.typ": translation.sha(eng / "a.typ")})
    assert translation.examine(t).changed == []
    (eng / "a.typ").write_text(ENGLISH + "\nOne paragraph more in the English.\n")
    r = translation.examine(t)
    assert r.changed == ["a.typ"] and r.faults == []
    (own / "b.typ").write_text("x")
    assert translation.examine(t).faults == ["chapters/b.typ: no such chapter in the English"]


def test_follow_keeps_the_settings(tmp_path):
    eng = tmp_path / "eng"
    eng.mkdir()
    for f in "ab":
        (eng / f"{f}.typ").write_text(f)
    (tmp_path / translation.SETTINGS).write_text(
        '# note\ntitle = "T"\ncommit = "old"\n\n[labels]\ncontents = "C"\n')
    translation.write_follows(tmp_path, eng, ["a.typ", "b.typ"], "")
    (eng / "a.typ").write_text("new")
    (eng / "b.typ").write_text("new")
    translation.write_follows(tmp_path, eng, ["a.typ"], "")
    text = (tmp_path / translation.SETTINGS).read_text()
    cfg = tomllib.loads(text)
    assert text.startswith("# note") and cfg["labels"] == {"contents": "C"} and cfg["commit"] == "old"
    assert cfg["follows"]["a.typ"] == hashlib.sha256(b"new").hexdigest()
    assert cfg["follows"]["b.typ"] == hashlib.sha256(b"b").hexdigest()


def test_layout_words():
    words = {"Part One": "Zz <1>", "Short": "Kk"}
    head, lines = tei_epub.layout_in_language(
        words, "Part One", ['<section id="p" class="part">', "<h2>Part One</h2>"], True)
    assert head == "Zz <1>" and lines[1] == "<h2>Zz &lt;1&gt;</h2>"
    _, lines = tei_epub.layout_in_language(
        words, "x", ['<h3 data-toc="Short" data-toc-modern="S">C</h3>', '<h3 data-toc="Other">C</h3>',
                     '<p class="kicker">Part One</p>'], False)
    assert lines == ['<h3 data-toc="Kk">C</h3>', "<h3>C</h3>", '<p class="kicker">Zz &lt;1&gt;</p>']


def test_direction_only_where_it_is_right_to_left():
    assert ' dir="rtl"' in tei_to_html.xhtml("t", ["<p>x</p>"], (), "ar")
    assert "dir=" not in tei_to_html.xhtml("t", ["<p>x</p>"], (), "en")


def test_an_import_of_the_books_own_helper_is_named_from_the_root(tmp_path, monkeypatch):
    monkeypatch.setattr(translation, "REPO", tmp_path)
    f = tmp_path / "c.typ"
    f.write_text('#import "../../help.typ": a\n#import "@local/fgbooks:0.16.0": *\n')
    translation.own_imports(f, tmp_path / "books/a/b/chapters/typ")
    assert f.read_text() == '#import "/books/a/b/help.typ": a\n#import "@local/fgbooks:0.16.0": *\n'


def test_the_stable_branch_leaves_translations_out(tmp_path, monkeypatch):
    import release
    g = lambda *a: subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c",
                                   "user.email=t@example.org", *a], check=True,
                                  capture_output=True, text=True).stdout
    for f in ("README.md", "translations/xx/a/b/chapters/c.typ", "translations/README.md"):
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / f).write_text("x")
    g("init", "-q"), g("add", "."), g("commit", "-qm", "x")
    g("config", "user.name", "t"), g("config", "user.email", "t@example.org")
    monkeypatch.setattr(release, "REPO", tmp_path)
    release.stable_commit("2026.01.01", [], "md", "{}", branch="stable-test")
    assert g("ls-tree", "-r", "--name-only", "stable-test").split() == [
        "CATALOG.md", "README.md", "catalog.json"]
