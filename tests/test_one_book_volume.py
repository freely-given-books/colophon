"""A print volume that is one book (volume.toml one_book = true): its EPUB
settings (fgb.Book.volume_epub), its release as one unit with its books
(release.py: record, changes, candidates, gates on the books' TEIs), and the
site export leaving its books out, in a git repository made for the test (its
tags are plain annotated tags, never signed). A volume without one_book is a
print volume as before (test_volume_editions.py).

  uv run --project colophon --group dev pytest colophon/tests
"""

import json
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import export  # noqa: E402
import fgb  # noqa: E402
import release  # noqa: E402
from test_release_editions import FILES, commit, edit, git, tag  # noqa: E402
from test_volume_editions import VOLUME_FILES  # noqa: E402

VOLUME = '''title = "Vol"
author = "A"
books = ["a/x", "a/y"]
print = ["vol.typ", "vol-modern.typ"]
one_book = true
'''


@pytest.fixture
def vol(tmp_path, monkeypatch):
    for b in ("x", "y"):
        for rel, text in FILES.items():
            p = tmp_path / "books" / "a" / b / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text.replace('"title": "Book"', f'"title": "Book {b.upper()}"'),
                         encoding="utf-8")
        # each book's own record, its source described
        (tmp_path / "books" / "a" / b / "RELEASE.toml").write_text(
            'summary = "The book."\n\n[[source]]\nfile = "source/A00001.tcp.xml"\n'
            f'description = "Source of {b}"\nurl = "https://example.org/{b}"\n'
            'sha256 = "0"\n\n[[witness]]\n'
            f'description = "A witness of {b}"\n', encoding="utf-8")
    v = tmp_path / "books" / "a" / "vol"
    v.mkdir(parents=True)
    for rel, text in VOLUME_FILES.items():
        (v / rel).write_text(text, encoding="utf-8")
    (v / "ebook-front.html").write_text("<p>Vol</p>\n", encoding="utf-8")
    (v / "volume.toml").write_text(VOLUME, encoding="utf-8")
    (tmp_path / "books" / "publishing.toml").write_text(
        '["a/vol"]\nyear = 1736\ndescription = "Three writings."\n', encoding="utf-8")
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.email", "test@example.org")
    git(tmp_path, "config", "user.name", "Test")
    git(tmp_path, "config", "tag.gpgSign", "false")
    git(tmp_path, "config", "commit.gpgSign", "false")
    commit(tmp_path, "the books and the volume")
    monkeypatch.setattr(fgb, "REPO", tmp_path)
    monkeypatch.setattr(release, "REPO", tmp_path)
    monkeypatch.setattr(release, "SIGNERS", tmp_path / "allowed_signers")
    monkeypatch.setattr(release, "REVISIONS", tmp_path / "books" / "revisions.json")
    monkeypatch.setattr(release, "PUBLISHING", tmp_path / "books" / "publishing.toml")
    monkeypatch.setattr(export, "REPO", tmp_path)
    monkeypatch.setattr(export, "PUBLISHING", tmp_path / "books" / "publishing.toml")
    return v


def test_epub_settings(vol):
    bk = fgb.Book(vol)
    assert bk.one_book
    e = bk.cfg["EPUB"]
    assert e["title"] == "Vol" and e["file"] == "vol.epub" and e["books"] == ["a/x", "a/y"]
    assert e["front"] == "ebook-front.html" and e["cover"] == "cover.typ"
    assert e["css"] == ["../../resources/css/ebook.css"]
    assert e["modern"] == {"file": "vol-modern.epub", "chapters": "chapters/modern",
                           "front": "ebook-front.html", "cover": "cover-modern.typ"}
    assert [fgb.Book(m).title for m in bk.members()] == ["Book X", "Book Y"]
    # [epub] in volume.toml overrides, [epub.modern] the Modern's
    (vol / "volume.toml").write_text(VOLUME + '[epub]\ncss = ["a.css"]\n'
                                     '[epub.modern]\nfront = "m.html"\n', encoding="utf-8")
    e = fgb.Book(vol).cfg["EPUB"]
    assert e["css"] == ["a.css"] and e["modern"]["front"] == "m.html"
    assert e["modern"]["cover"] == "cover-modern.typ"


def test_print_volume_without_one_book_has_no_epub(vol):
    (vol / "volume.toml").write_text(VOLUME.replace("one_book = true\n", ""), encoding="utf-8")
    bk = fgb.Book(vol)
    assert not bk.one_book and "EPUB" not in bk.cfg
    assert release.whole_books(vol) == []


def test_books_are_not_units_of_their_own(vol):
    repo = vol.parents[2]
    assert release.candidates() == []             # the books' records aside
    tag(repo, "a/vol/v1")
    assert release.candidates() == [vol]
    assert release.whole_of(repo / "books" / "a" / "x") == vol
    with pytest.raises(SystemExit, match="part of a/vol"):
        release.cmd_sign(SimpleNamespace(book="a/x", modern=False, point=False,
                                         version=None, note=None))
    with pytest.raises(SystemExit, match="part of a/vol"):
        release.cmd_record(SimpleNamespace(book="a/y"))


def test_record_lists_the_books_sources(vol):
    release.cmd_record(SimpleNamespace(book="a/vol"))
    rec = tomllib.loads((vol / "RELEASE.toml").read_text(encoding="utf-8"))
    assert [x["file"] for x in rec["source"]] == ["../x/source/A00001.tcp.xml",
                                                  "../y/source/A00001.tcp.xml"]
    assert [x["description"] for x in rec["source"]] == ["Source of x", "Source of y"]
    assert [w["description"] for w in rec["witness"]] == ["A witness of x", "A witness of y"]
    assert "modern" in rec
    s = release.state(vol)
    assert s["one_book"] and "made_from" not in s
    assert release.gate_record(s) == ["no summary in RELEASE.toml"]
    text = (vol / "RELEASE.toml").read_text(encoding="utf-8").replace(
        'summary = ""', 'summary = "Three."', 1)
    (vol / "RELEASE.toml").write_text(text, encoding="utf-8")
    assert release.gate_record(release.state(vol)) == []
    assert release.gate_record(release.state(vol, release.MODERN)) == []
    assert release.gate_site(release.state(vol)) == []
    # a source changed, or one not listed, fails the record
    (vol.parent / "x" / "source" / "A00001.tcp.xml").write_text("<TEI>changed</TEI>")
    assert any("checksum differs" in p for p in release.gate_record(release.state(vol)))
    (vol.parent / "y" / "source" / "N00002.witness.xml").write_text("<TEI/>")
    assert any("a/y: its source source/N00002.witness.xml is not in" in p
               for p in release.gate_record(release.state(vol)))


def test_a_books_change_holds_the_volume_back(vol):
    repo = vol.parents[2]
    tag(repo, "a/vol/v1")
    tag(repo, "a/vol/modern/v1")
    c, m = release.state(vol), release.state(vol, release.MODERN)
    assert c["holds"] and m["holds"]
    # a book's Modern chapter: only the Modern volume
    edit(vol.parent / "y", "chapters/modern/chapter-01.typ", "= Chapter One\nnew\n")
    c, m = release.state(vol), release.state(vol, release.MODERN)
    assert c["holds"] and m["changed"] == ["books/a/y/chapters/modern/chapter-01.typ"]
    # a book's TEI: the Classic (and the Modern only if its outline changed)
    edit(vol.parent / "x", "source/b.tei.xml", FILES["source/b.tei.xml"].replace("words", "w"))
    c = release.state(vol)
    assert c["changed"] == ["books/a/x/source/b.tei.xml"]
    # uncommitted in a book's folder: the clean gate
    (vol.parent / "x" / "chapters" / "typ" / "chapter-01.typ").write_text("x")
    assert release.unit_dirty(release.state(vol)) == ["books/a/x/chapters/typ/chapter-01.typ"]


def test_site_json_leaves_the_books_out(vol, tmp_path):
    rel = tmp_path / "rel"
    rel.mkdir()
    entry = lambda book, files: {"book": book, "folder": book.split("/")[1], "title": book,
                                 "author": "A", "version": "v1", "summary": "",
                                 "files": [{"name": f} for f in files]}
    cat = {"release": "r", "books": [entry("a/vol", ["vol-v1.epub", "vol-v1-reader.html"]),
                                     entry("a/x", ["x-v1.epub"])]}
    (rel / "catalog.json").write_text(json.dumps(cat), encoding="utf-8")
    data = export.site_manifest(rel)
    assert [b["book"] for b in data["books"]] == ["a/vol"] and data["print_volumes"] == []
    assert data["books"][0]["year"] == 1736
    assert data["books"][0]["editions"][0]["files"] == {"epub": "vol-v1.epub",
                                                        "reader": "vol-v1-reader.html"}


def test_one_epub_of_several_teis(vol, tmp_path):
    """tei_epub.py with several TEIs: each book's divisions after its part page,
    pages named p<N>-..., in the order given."""
    import subprocess
    import zipfile
    out = tmp_path / "vol.epub"
    teis = [str(vol.parent / b / "source" / "b.tei.xml") for b in ("x", "y")]
    subprocess.run([sys.executable, str(Path(fgb.HERE) / "tei_epub.py"), *teis, str(out),
                    "--title", "Vol", "--author", "A", "--part-title", "Book X",
                    "--part-title", "Book Y"], check=True, capture_output=True)
    z = zipfile.ZipFile(out)
    opf = z.read("OEBPS/content.opf").decode()
    spine = [x.split('"')[1] for x in opf.split("<itemref ")[1:]]
    assert spine == ["p1-part", "p1-chapter-01", "p2-part", "p2-chapter-01"]
    nav = z.read("OEBPS/nav.xhtml").decode()
    assert nav.index("Book X") < nav.index("p1-chapter-01") < nav.index("Book Y")
    # one TEI: as before, no prefix and no part page
    subprocess.run([sys.executable, str(Path(fgb.HERE) / "tei_epub.py"), teis[0], str(out),
                    "--title", "X", "--author", "A"], check=True, capture_output=True)
    names = zipfile.ZipFile(out).namelist()
    assert "OEBPS/chapter-01.xhtml" in names and not any("part" in n for n in names)


def test_stable_keeps_the_books_with_the_volume(vol):
    """`stable` has the volume's books' folders with it (as tagged when the
    volume is carried), and no other book's."""
    repo = vol.parents[2]
    other = repo / "books" / "a" / "z"
    other.mkdir()
    (other / "README.md").write_text("z\n")
    commit(repo, "another book")
    tag(repo, "a/vol/v1")
    s = release.state(vol)
    assert s["done"] is False and s["holds"]       # unsigned: as a trial would take it
    commit_, _ = release.stable_commit("r1", [s], "md\n", "{}\n", branch="stable-test")
    tree = git(repo, "ls-tree", "-r", "--name-only", commit_, "books").splitlines()
    assert {p.split("/")[2] for p in tree if p.count("/") >= 3} == {"vol", "x", "y"}
    # a book changed since the sign-off: the volume is carried, its books as tagged
    edit(vol.parent / "x", "chapters/typ/chapter-01.typ", "= Chapter One\nchanged\n")
    s = release.state(vol)
    assert s["changed"] == ["books/a/x/chapters/typ/chapter-01.typ"]
    commit_, _ = release.stable_commit("r2", [], "md\n", "{}\n", branch="stable-test",
                                       carried=[s])
    assert git(repo, "show", f"{commit_}:books/a/x/chapters/typ/chapter-01.typ") == \
        FILES["chapters/typ/chapter-01.typ"].strip()


def test_site_json_downloads_from_the_files_worker(vol, tmp_path, monkeypatch):
    """site.json's download base is the files Worker's /r/<release>/ (FILES_URL
    overrides the Worker), every file at download + name, and no paths map."""
    rel = tmp_path / "rel"
    rel.mkdir()
    files = [{"name": "vol-v1.epub", "sha256": "e" * 64},
             {"name": "vol-v1-reader.html", "sha256": "a" * 64}]
    cat = {"release": "2026.12.05", "books": [{"book": "a/vol", "folder": "vol",
                                               "title": "a/vol", "author": "A",
                                               "version": "v1", "summary": "",
                                               "files": files}]}
    (rel / "catalog.json").write_text(json.dumps(cat), encoding="utf-8")
    monkeypatch.delenv("FILES_URL", raising=False)
    data = export.site_manifest(rel)
    assert data["download"] == \
        "https://commonweal-files.commonweal-cf.workers.dev/r/2026.12.05/"
    assert "paths" not in data
    monkeypatch.setenv("FILES_URL", "http://127.0.0.1:8787/")
    assert export.site_manifest(rel)["download"] == "http://127.0.0.1:8787/r/2026.12.05/"


def test_site_json_marks_audio_ready(vol, tmp_path):
    """Every book entry says audioReady: true only when publishing.toml's
    audio_ready is true for its own unit (card #236); a Modern English edition
    does not take its book's."""
    rel = tmp_path / "rel"
    rel.mkdir()
    entry = lambda book, unit, edition, files: {
        "book": book, "unit": unit, "edition": edition, "folder": book.split("/")[1],
        "title": book, "author": "A", "version": "v1", "summary": "",
        "files": [{"name": f} for f in files]}
    cat = {"release": "r", "books": [
        entry("a/vol", "a/vol", "classic", ["vol-v1.epub"]),
        entry("a/vol", "a/vol/modern", "modern", ["vol-v1-modern.epub"])]}
    (rel / "catalog.json").write_text(json.dumps(cat), encoding="utf-8")
    pub = tmp_path / "books" / "publishing.toml"
    assert [b["audioReady"] for b in export.site_manifest(rel)["books"]] == [False, False]
    pub.write_text(pub.read_text(encoding="utf-8") + "audio_ready = true\n", encoding="utf-8")
    assert [b["audioReady"] for b in export.site_manifest(rel)["books"]] == [True, False]
    pub.write_text(pub.read_text(encoding="utf-8")
                   + '\n["a/vol/modern"]\naudio_ready = true\n', encoding="utf-8")
    assert [b["audioReady"] for b in export.site_manifest(rel)["books"]] == [True, True]


def test_site_books_sends_each_paperback_as_a_book(vol, tmp_path):
    """publishing.toml site_books (Morning and Evening on books.freely.giving): each volume goes
    as a book of its own, its title, slug, year, set and edition_of; the edition of no volume
    (the one ebook) is not sent; a volume with no front image takes its cover's cut front."""
    rel = tmp_path / "rel"
    rel.mkdir()
    entry = lambda unit, edition, files: {
        "book": "a/me", "unit": unit, "edition": edition, "folder": "me", "title": "M and E",
        "author": "A", "version": "v1", "summary": "Both.", "files": [{"name": f} for f in files]}
    cat = {"release": "r", "books": [
        entry("a/me", "classic", ["me-v1.epub", "me-v1-daily.html", "me-v1-cover-vol-1.pdf",
                                  "me-v1-cover-vol-1-front.png", "me-v1-cover-vol-2.pdf",
                                  "me-v1-cover-vol-2-front.png"]),
        entry("a/me/modern", "modern", ["me-v1-modern.epub", "me-v1-cover-vol-1-modern.pdf",
                                        "me-v1-cover-vol-1-modern-front.webp"])]}
    (rel / "catalog.json").write_text(json.dumps(cat), encoding="utf-8")
    pub = tmp_path / "books" / "publishing.toml"
    pub.write_text(pub.read_text(encoding="utf-8") + '''
["a/me"]
year = 1866
description = "Both."
volume_descriptions = ["Mornings.", "Evenings."]
site_books = [
  { volume = 1, title = "Morning", slug = "morning", edition_of = "m-and-e" },
  { volume = 2, title = "Evening", slug = "evening", year = 1868 },
]

["a/me/modern"]
site_books = [{ volume = 1, title = "Morning (Modern English)", slug = "morning-modern", set = "morning" }]
''', encoding="utf-8")
    got = [b for b in export.site_manifest(rel)["books"] if b["book"] == "a/me"]
    assert [(b["title"], b["set"], b["year"], b["edition"], b.get("edition_of")) for b in got] == [
        ("Morning", "morning", 1866, "classic", "m-and-e"),
        ("Evening", "evening", 1868, "classic", None),
        ("Morning (Modern English)", "morning", 1866, "modern", None)]
    assert [b["summary"] for b in got] == ["Mornings.", "Evenings.", "Mornings."]
    eds = [b["editions"] for b in got]
    assert all(len(e) == 1 and e[0]["volume"] is None for e in eds)
    assert [e[0]["slug"] for e in eds] == ["morning", "evening", "morning-modern"]
    assert eds[0][0]["files"] == {"cover": "me-v1-cover-vol-1.pdf", "front": "me-v1-cover-vol-1-front.png"}
    assert eds[2][0]["files"]["front"] == "me-v1-cover-vol-1-modern-front.webp"
