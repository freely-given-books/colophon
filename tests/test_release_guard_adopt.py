"""A published name keeps its bytes: release make's immutability guard
(release.guard, against origin/stable's catalog.json), the wrap images frozen
with their cover (release.Store.wrap), and `./fgb release adopt URL`, which
freezes what the files Worker serves (release.cmd_adopt; HTTP mocked here).

  uv run --project colophon --group dev pytest colophon/tests
"""

import hashlib
import io
import sys
import urllib.error
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import release  # noqa: E402
from test_release_reuse import Fake, make, unit  # noqa: E402

URL = "https://files.example"


def h(text):
    return hashlib.sha256(text.encode()).hexdigest()


def rec(name, text, **more):
    return {"name": name, "sha256": h(text), "bytes": len(text), **more}


# -- the guard ----------------------------------------------------------------

def published(monkeypatch, books):
    monkeypatch.setattr(release, "published",
                        lambda ref=None: None if books is None else
                        {"release": "2026.12.05", "books": books})


def test_guard_lists_a_published_name_with_other_bytes(monkeypatch, capsys):
    published(monkeypatch, [{"files": [rec("b-v2.pdf", "pdf"), rec("b-v2.epub", "epub"),
                                       rec("b-v2-reader.html", "old page"),
                                       rec("b-v2-cover-front.png", "f1"),
                                       rec("b-v2-cover-front.png", "f2")]}])
    new = [{"files": [rec("b-v2.pdf", "pdf"), rec("b-v2.epub", "other epub"),
                      rec("b-v2-reader.html", "new page"),     # pages may change
                      rec("b-v2-cover-front.png", "f2"),        # one of the listed bytes
                      rec("b-v3.pdf", "new")]}]                 # a new name
    assert [c[0] for c in release.changed_bytes(new)] == ["b-v2.epub"]
    with pytest.raises(SystemExit) as err:
        release.guard(new)
    assert "--accept-changed-bytes" in str(err.value)
    assert "b-v2.epub" in capsys.readouterr().out
    release.guard(new, accept=True)                             # accepted: goes on
    assert "accepted" in capsys.readouterr().out


def test_guard_passes_same_bytes_and_a_first_release(monkeypatch):
    published(monkeypatch, [{"files": [rec("b-v2.pdf", "pdf")]}])
    release.guard([{"files": [rec("b-v2.pdf", "pdf")]}])
    published(monkeypatch, None)
    assert release.changed_bytes([{"files": [rec("b-v2.pdf", "x")]}]) is None
    release.guard([{"files": [rec("b-v2.pdf", "x")]}])


# -- wrap images frozen with their cover ---------------------------------------

def test_wrap_images_are_cut_once_per_cover(tmp_path, monkeypatch):
    cuts = []

    def cut(cover, W, H, tw, th, spine, out):
        cuts.append(cover.name)
        stem = cover.name[:-4]
        names = {p: f"{stem}-{p}.webp" for p in ("back", "spine", "front")}
        for p, n in names.items():
            (out / n).write_text(f"{p} {len(cuts)}")    # a new libwebp: new bytes
        return names, "#123456"
    monkeypatch.setattr(release.printfacts, "wrap_images", cut)
    root = tmp_path / "r"
    root.mkdir()
    (root / "b-v2-cover.pdf").write_text("cover")
    store = release.Store(tmp_path)
    names, colour = store.wrap(root / "b-v2-cover.pdf", 1, 1, 1, 1, 1, root)
    assert len(cuts) == 1 and colour == "#123456"
    first = (root / names["front"]).read_text()
    store = release.Store(tmp_path)                     # a later make
    names2, colour2 = store.wrap(root / "b-v2-cover.pdf", 1, 1, 1, 1, 1, root)
    assert len(cuts) == 1 and names2 == names and colour2 == colour
    assert (root / names["front"]).read_text() == first
    (root / "b-v3-cover.pdf").write_text("new cover")   # a new cover is cut
    store.wrap(root / "b-v3-cover.pdf", 1, 1, 1, 1, 1, root)
    assert len(cuts) == 2
    # a store not written (a trial colophon) cuts and keeps nothing
    store = release.Store(tmp_path / "t", write=False)
    store.wrap(root / "b-v2-cover.pdf", 1, 1, 1, 1, 1, root)
    assert len(cuts) == 3 and not (tmp_path / "t" / ".built").exists()


# -- adopt ----------------------------------------------------------------------

class Worker:
    """urllib.request.urlopen against a files Worker: name -> bytes."""

    def __init__(self, monkeypatch, files):
        self.files, self.got = files, []
        monkeypatch.setattr(urllib.request, "urlopen", self.urlopen)

    def urlopen(self, req, timeout=None):
        url = req.full_url
        assert url.startswith(URL + "/") and req.get_method() == "GET"
        name = url[len(URL) + 1:]
        self.got.append(name)
        if name not in self.files:
            raise urllib.error.HTTPError(url, 404, "Not found", {}, None)
        return io.BytesIO(self.files[name].encode())


def catalog():
    """b v2 (a cover with wrap images) and c v3.1 (a point version: its
    print is v3's)."""
    wrap = {"spine": 0.2, "color": "#aabbcc", "back": "b-v2-cover-back.webp",
            "spine_image": "b-v2-cover-spine.webp", "front": "b-v2-cover-front.webp"}
    return [
        {"unit": "a/b", "folder": "b", "version": "v2",
         "signed_off": {"tag": "a/b/v2", "commit": "c0ffee"},
         "files": [rec("b-v2.pdf", "pdf"), rec("b-v2-cover.pdf", "cover", wrap=wrap),
                   rec("b-v2.epub", "rebuilt epub"), rec("b-v2-cover-front.png", "png"),
                   rec("b-v2-reader.html", "page"), rec("b-v2-cover-back.webp", "back"),
                   rec("b-v2-cover-spine.webp", "spine"),
                   rec("b-v2-cover-front.webp", "front")]},
        {"unit": "a/c", "folder": "c", "version": "v3.1",
         "signed_off": {"tag": "a/c/v3.1", "commit": "f00d"},
         "files": [rec("c-v3.pdf", "c pdf"), rec("c-v3-cover.pdf", "c cover"),
                   rec("c-v3.1.epub", "c epub"), rec("c-v3-cover-front.png", "c png")]}]


SERVED = {"b-v2.pdf": "pdf", "b-v2-cover.pdf": "cover", "b-v2.epub": "epub",
          "b-v2-cover-front.png": "png", "b-v2-cover-back.webp": "back",
          "b-v2-cover-spine.webp": "spine", "b-v2-cover-front.webp": "front",
          "c-v3.pdf": "c pdf", "c-v3-cover.pdf": "c cover", "c-v3.1.epub": "c epub",
          "c-v3-cover-front.png": "c png"}


def adopt(tmp_path, monkeypatch, served, books=None):
    published(monkeypatch, books or catalog())
    real = release.git
    monkeypatch.setattr(release, "git", lambda *a, check=True:
                        SimpleNamespace(returncode=0, stdout="beef\n")
                        if a[:1] == ("rev-list",) else real(*a, check=check))
    worker = Worker(monkeypatch, served)
    code = release.cmd_adopt(SimpleNamespace(book=URL + "/", out=str(tmp_path)))
    return worker, code


def test_adopt_freezes_what_the_worker_serves(tmp_path, monkeypatch, capsys):
    worker, code = adopt(tmp_path, monkeypatch, SERVED)
    assert code is None
    assert "b-v2-reader.html" not in worker.got                 # no web pages
    out = capsys.readouterr().out
    # the EPUB the catalog lists was never uploaded: the Worker's is frozen
    assert "1 file(s) on the Worker differ" in out and "b-v2.epub: served" in out
    store = release.Store(tmp_path)
    b = store.frozen["a/b@a/b/v2"]
    assert b["built_with"] == release.ADOPTED and b["commit"] == "c0ffee"
    assert {f["name"]: f["built_as"] for f in b["files"]} == {
        "b-v2.pdf": "b.pdf", "b-v2-cover.pdf": "cover.pdf", "b-v2.epub": "b.epub",
        "b-v2-cover-front.png": "cover-front.png"}
    assert {f["name"]: f["sha256"] for f in b["files"]}["b-v2.epub"] == h("epub")
    # a point version: EPUB and front cover under itself, the print under its vN
    assert sorted(f["name"] for f in store.frozen["a/c@a/c/v3.1"]["files"]) == \
        ["c-v3-cover-front.png", "c-v3.1.epub"]
    v3 = store.frozen["a/c@a/c/v3"]
    assert v3["commit"] == "beef" and sorted(f["built_as"] for f in v3["files"]) == \
        ["c.pdf", "cover.pdf"]
    # the wrap images, by the cover's bytes
    d = store.derived[h("cover")]
    assert d["color"] == "#aabbcc" and d["files"]["spine"]["sha256"] == h("spine")
    assert all(map(store.intact, d["files"].values()))


def test_adopt_again_fetches_nothing(tmp_path, monkeypatch, capsys):
    adopt(tmp_path, monkeypatch, SERVED)
    worker, code = adopt(tmp_path, monkeypatch, SERVED)
    assert worker.got == [] and code is None
    assert "0 to fetch" in capsys.readouterr().out
    assert release.Store(tmp_path).frozen["a/b@a/b/v2"]["built_with"] == release.ADOPTED


def test_adopt_replaces_other_bytes_and_marks_same_ones(tmp_path, monkeypatch, capsys):
    store = release.Store(tmp_path)
    store.dir.mkdir(parents=True)
    # built here before: v2 with other EPUB bytes; c v3.1 with the bytes served
    for key, commit, files in (("a/b@a/b/v2", "c0ffee", {"b-v2.epub": "rebuilt epub"}),
                               ("a/c@a/c/v3.1", "f00d", {"c-v3.1.epub": "c epub",
                                                         "c-v3-cover-front.png": "c png"})):
        recs = []
        for n, text in files.items():
            (tmp_path / n).write_text(text)
            recs.append(dict(store.put(tmp_path / n), name=n, built_as=n))
        store.frozen[key] = {"commit": commit, "files": recs,
                             "built_with": {"colophon": "0.70.0"}}
    store.save()
    adopt(tmp_path, monkeypatch, SERVED)
    out = capsys.readouterr().out
    assert "1 replaced by the Worker's bytes" in out and "1 already so" in out
    store = release.Store(tmp_path)
    assert store.frozen["a/b@a/b/v2"]["built_with"] == release.ADOPTED
    c = store.frozen["a/c@a/c/v3.1"]
    assert c["built_with"] == {"colophon": "0.70.0"} and c["adopted"]


def test_adopt_leaves_an_edition_it_cannot_fetch_whole(tmp_path, monkeypatch, capsys):
    served = dict(SERVED)
    del served["c-v3.1.epub"]
    _, code = adopt(tmp_path, monkeypatch, served)
    out = capsys.readouterr().out
    assert "c-v3.1.epub: not fetched (HTTP 404)" in out and "make builds it" in out
    store = release.Store(tmp_path)
    assert "a/c@a/c/v3.1" not in store.frozen and "a/c@a/c/v3" in store.frozen
    assert code is None                     # a 404 is reported, not retried


def test_make_after_adopt_builds_no_downloads(tmp_path, monkeypatch):
    books = [{"unit": "a/book", "folder": "book", "version": "v2",
              "signed_off": {"tag": "a/book/v2", "commit": "c0ffee"},
              "files": [rec("book-v2.pdf", "pdf"), rec("book-v2-cover.pdf", "cover"),
                        rec("book-v2.epub", "epub"),
                        rec("book-v2-cover-front.png", "front")]}]
    served = {"book-v2.pdf": "served pdf", "book-v2-cover.pdf": "cover",
              "book-v2.epub": "epub", "book-v2-cover-front.png": "front"}
    adopt(tmp_path, monkeypatch, served, books)
    fake = Fake(monkeypatch)
    e, root = make(tmp_path, unit())
    assert fake.builds == 0 and fake.webs == 1   # the pages over the adopted files
    assert (root / "book-v2.pdf").read_text() == "served pdf"
    assert e["built_with"] == release.ADOPTED
    # the catalog had the bytes never uploaded: the guard lists them, once
    assert [c[0] for c in release.changed_bytes([e])] == ["book-v2.pdf"]
    published(monkeypatch, [e])                  # the next release, after it
    assert release.changed_bytes([e]) == []
