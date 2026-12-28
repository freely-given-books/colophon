"""A print set (volume.toml texts): masters that are not books of their own, one release unit."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fgb  # noqa: E402
import print_check  # noqa: E402
import release  # noqa: E402


@pytest.fixture
def lib(tmp_path, monkeypatch):
    for t in ("one", "two", "three"):
        src = tmp_path / "books" / "a" / "work" / t / "source"
        src.mkdir(parents=True)
        (src / f"{t}.tcp.xml").write_text("<TEI/>")
        (src / f"{t}.tei.xml").write_text(
            f"<TEI><titleStmt><title>Book {t}</title></titleStmt>"
            "<edition>First &amp; only</edition></TEI>")
    (tmp_path / "books" / "a" / "other").mkdir()
    (tmp_path / "books" / "a" / "other" / "x.typ").write_text("x")
    d = tmp_path / "books" / "a" / "the-set"
    d.mkdir()
    (d / "volume.toml").write_text(
        'title = "The Set"\nauthor = "A"\ntexts = ["a/work/one", "a/work/two"]\n'
        'print = ["the-set-vol-1.typ", "the-set-vol-2.typ"]\ninside = 1.125\nnote_pages = true\n')
    for n in (1, 2):
        (d / f"the-set-vol-{n}.typ").write_text("text\n")
    pub = tmp_path / "books" / "publishing.toml"
    pub.write_text("")
    for m in (fgb, release):
        monkeypatch.setattr(m, "REPO", tmp_path)
    monkeypatch.setattr(release, "PUBLISHING", pub)
    g = lambda *a: subprocess.run(["git", "-C", str(tmp_path), *a], check=True,
                                  capture_output=True, text=True).stdout
    g("init", "-q", "-b", "main")
    g("config", "user.email", "t@example.org")
    g("config", "user.name", "T")
    g("config", "commit.gpgsign", "false")
    g("config", "tag.gpgsign", "false")
    g("add", "-A")
    g("commit", "-qm", "one")
    return tmp_path, d, g


def test_set_is_a_unit_with_its_masters(lib):
    root, d, g = lib
    assert fgb.volume_problems(d) == []
    assert [t.name for t in release.held_with(d)] == ["one", "two"]
    s = release.state(d)
    assert s["set"] and not s["one_book"] and "made_from" not in s and release.print_only(s)


def test_missing_master(lib):
    root, d, g = lib
    (d / "volume.toml").write_text('title = "S"\ntexts = ["a/work/none"]\nprint = ["the-set-vol-1.typ"]\n')
    assert fgb.volume_problems(d) == ["volume.toml: a/work/none has no source/*.tei.xml"]


def test_record_lists_each_master(lib):
    root, d, g = lib
    release.record_set(d)
    s = release.state(d)
    assert [x["description"] for x in s["record"]["source"]] == [
        "Book one; First & only", "Book two; First & only"]
    assert release.gate_record(s) == ["no summary in RELEASE.toml"]
    p = d / "RELEASE.toml"
    p.write_text(p.read_text().replace('summary = ""', 'summary = "Kept."'))
    assert release.gate_record(release.state(d)) == []
    (root / "books/a/work/two/source/two.tcp.xml").write_text("<TEI>new</TEI>")
    assert "checksum differs" in release.gate_record(release.state(d))[0]
    release.record_set(d)
    s = release.state(d)
    assert s["record"]["summary"] == "Kept." and release.gate_record(s) == []


def test_site_data_needed(lib):
    root, d, g = lib
    s = release.state(d)
    assert len(release.gate_site(s)) == 2
    release.PUBLISHING.write_text('["a/the-set"]\nyear = 1746\ndescription = "D"\n'
                                  'volume_descriptions = ["one"]\n')
    assert "has volume 2" in release.gate_site(s)[0]


def test_changed_master_holds_the_set_back(lib):
    root, d, g = lib
    g("tag", "-a", "a/the-set/v1", "-m", "v1")
    assert release.state(d)["holds"]
    (root / "books/a/work/three/source/three.tcp.xml").write_text("<TEI>new</TEI>")
    assert release.state(d)["holds"]            # not one of its masters
    (root / "books/a/work/one/source/one.tei.xml").write_text("<TEI>new</TEI>")
    assert release.state(d)["changed"] == ["books/a/work/one/source/one.tei.xml"]


def test_stable_keeps_only_its_masters(lib):
    root, d, g = lib
    g("tag", "-a", "a/the-set/v1", "-m", "v1")
    commit, _ = release.stable_commit("r", [release.state(d)], "md", "{}")
    kept = {"/".join(p.split("/")[1:4]) for p in g("ls-tree", "-r", "--name-only", commit).split()
            if p.startswith("books/a/")}
    assert {"a/work/one", "a/work/two"} <= kept
    assert "a/work/three" not in kept and "a/other/x.typ" not in kept


def test_note_faults(lib, monkeypatch):
    root, d, g = lib
    rows = [[5, 5, 5], [5, 6, 6], [5, 6, 6], [8, 8, 9]]
    monkeypatch.setattr(fgb, "run", lambda *a, **k: json.dumps(rows))
    assert fgb.note_faults(fgb.Book(d), d / "the-set-vol-1.typ") == [
        "a footnote is set on page 6, its marker on page 5 (2 of them)",
        "a footnote is broken over from page 8 to page 9"]


def test_wider_inside_margin(monkeypatch):
    # 200 pages (Lulu 1in), text 1.125in from the spine
    pages = [(6, 9, [(1.125 if i % 2 else 0.6, 1, 5.4 if i % 2 else 4.875, 8)])
             for i in range(1, 201)]
    monkeypatch.setattr(print_check, "pages_of", lambda pdf: pages)
    monkeypatch.setattr(print_check, "stray_footnotes", lambda pdf: [("1", 2, 3)])
    monkeypatch.setattr(print_check, "split_footnotes", lambda pdf: [])
    assert len(print_check.check("x")[0]) == 2
    assert print_check.check("x", 1.125, False)[0] == []
    assert "the book's own is 1.3in" in print_check.check("x", 1.3, False)[0][0]


def test_master_that_is_its_own_source(lib):
    root, d, g = lib
    (root / "books/a/work/one/source/one.tcp.xml").unlink()
    bk = fgb.Book(root / "books/a/work/one")
    assert [f.name for f in release.source_files(bk)] == ["one.tei.xml"]
    release.record_set(d)
    text = (d / "RELEASE.toml").read_text()
    assert "../work/one/source/one.tei.xml" in text and "../work/two/source/two.tcp.xml" in text


def test_maker_says_whether_the_print_text_is_the_masters(lib):
    root, d, g = lib
    assert fgb.Book(d).made() == []                 # no maker: nothing to ask
    toml = d / "volume.toml"
    toml.write_text(toml.read_text() + 'maker = "make.py"\n')
    assert fgb.Book(d).made() == ["volume.toml: no maker make.py"]
    (d / "make.py").write_text("import sys\nsys.exit('stale: one.typ' if '--check' in sys.argv else 0)\n")
    assert fgb.Book(d).made() == ["make.py --check: stale: one.typ"]
    (d / "make.py").write_text("print('fine')\n")
    assert fgb.Book(d).made() == []


def test_own_source_checks_its_links(tmp_path, capsys):
    import verify
    tei = tmp_path / "x.tei.xml"
    tei.write_text('<TEI><p xml:id="a" corresp="#b"/><p xml:id="b" corresp="#a"/></TEI>')
    assert verify.own_source(tei, None, None)
    tei.write_text('<TEI><p xml:id="a" corresp="#gone"/></TEI>')
    assert not verify.own_source(tei, None, None)
    assert "corresp=#gone" in capsys.readouterr().out
