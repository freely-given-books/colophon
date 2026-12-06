"""release make takes a signed edition's downloads from the store, frozen at
its sign-off (release.Store, release.make_edition): a colophon release builds
none of them again; the web pages follow the tools that make them (web_key),
and are built again over the frozen files when those change.

  uv run --project colophon --group dev pytest colophon/tests
"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import release  # noqa: E402

D = Path("/nowhere/book")


def unit(name="a/book", tag="a/book/v2", commit="c0ffee"):
    return {"unit": name, "name": name, "dir": D, "signed": True, "build": None,
            "tag": {"tag": tag, "commit": commit, "version": tag.rsplit("/", 1)[-1]}}


def write(where, files):
    where.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (where / name).write_text(text)
    return [where / n for n in files]


class Fake:
    """make_edition's builds and gates, counted."""

    def __init__(self, monkeypatch, gates=None):
        self.builds, self.webs, self.gates = 0, 0, []
        self.pdf = "pdf"
        self.html = "reader 1"
        self.fail = gates or []
        monkeypatch.setattr(release, "run_gates", self.run_gates)
        monkeypatch.setattr(release, "show_gates", lambda res: None)
        monkeypatch.setattr(release, "commit_time", lambda rev: 1)
        monkeypatch.setattr(release.fgb, "Book", lambda d: SimpleNamespace(dir=d))
        monkeypatch.setattr(release.fgb, "build_web", self.build_web)
        monkeypatch.setattr(release, "entry",
                            lambda s, bk, files, carried=False, built_with=None:
                            {"unit": s["unit"], "files": files, "carried": carried,
                             "built_with": built_with,
                             "signed_off": {"tag": s["tag"]["tag"]}})

    def run_gates(self, s, outdir, trial=False, epoch=None, verify=True, build=True):
        self.gates.append({"verify": verify, "build": build})
        res = {"record": list(self.fail)}
        if not build or self.fail:
            return [], res
        self.builds += 1
        return write(outdir, {"book.pdf": self.pdf, "cover.pdf": "cover",
                              "cover-front.png": "front", "book.epub": "epub"}), res

    def build_web(self, bk, outdir, built, link=lambda n: n):
        self.webs += 1
        names = sorted(f.name for f in built)
        assert "book.epub" in names, names       # staged under the names they were built as
        assert link(next(f for f in built if f.name == "book.epub").name).startswith("book-v")
        return write(outdir, {"book-reader.html": self.html})


def make(tmp_path, s, colophon="0.70.0", use=True, write=True, carried=False):
    root = tmp_path / ("r" + str(len(list(tmp_path.glob("r*")))))
    root.mkdir()
    store = release.Store(tmp_path, use=use, write=write)
    a = SimpleNamespace(trial=True, full_gates=False)
    e = release.make_edition(s, a, store, root, {"colophon": colophon, "typst": "typst 0.15.1"},
                             carried=carried)
    return e, root


def shas(e, html=False):
    return {f["name"]: f["sha256"] for f in e["files"] if f["name"].endswith(".html") == html}


def test_a_colophon_release_reuses_the_downloads(tmp_path, monkeypatch):
    fake = Fake(monkeypatch)
    s = unit()
    e1, _ = make(tmp_path, s, "0.70.0")
    assert fake.builds == 1 and fake.webs == 1
    assert sorted(shas(e1)) == ["book-v2-cover-front.png", "book-v2-cover.pdf",
                                "book-v2.epub", "book-v2.pdf"]
    fake.pdf = "other pdf"                    # what a new colophon would build
    e2, root = make(tmp_path, s, "0.71.0")
    assert fake.builds == 1 and fake.webs == 1
    assert fake.gates[-1] == {"verify": False, "build": False}
    assert shas(e2) == shas(e1) and shas(e2, True) == shas(e1, True)
    assert (root / "book-v2.pdf").read_text() == "pdf"
    assert e2["built_with"]["colophon"] == "0.70.0"


def test_new_web_tools_rebuild_only_the_html(tmp_path, monkeypatch):
    fake = Fake(monkeypatch)
    s = unit()
    e1, _ = make(tmp_path, s)
    monkeypatch.setattr(release, "web_fingerprint", lambda here=None: "f" * 64)
    fake.html = "reader 2"
    e2, root = make(tmp_path, s, "0.71.0")
    assert fake.builds == 1 and fake.webs == 2
    assert shas(e2) == shas(e1)
    assert shas(e2, True) != shas(e1, True)
    assert (root / "book-v2-reader.html").read_text() == "reader 2"
    # and the old pages leave the store; every frozen file stays
    store = release.Store(tmp_path)
    left = {p.name for p in store.dir.iterdir() if p.is_file()} - {"index.json"}
    assert set(shas(e1).values()) <= left
    assert not set(shas(e1, True).values()) & left


def test_a_new_sign_off_keeps_the_old_frozen_files(tmp_path, monkeypatch):
    fake = Fake(monkeypatch)
    e1, _ = make(tmp_path, unit())
    fake.pdf = "v3 pdf"
    make(tmp_path, unit(tag="a/book/v3", commit="beef"))
    store = release.Store(tmp_path)
    assert set(store.frozen) == {"a/book@a/book/v2", "a/book@a/book/v3"}
    left = {p.name for p in store.dir.iterdir() if p.is_file()}
    assert set(shas(e1).values()) <= left


def test_missing_or_damaged_frozen_file_builds(tmp_path, monkeypatch):
    fake = Fake(monkeypatch)
    e1, _ = make(tmp_path, unit())
    p = tmp_path / ".built" / shas(e1)["book-v2.pdf"]
    p.unlink()
    p.write_text("PDF")                       # same size, other bytes
    make(tmp_path, unit())
    assert fake.builds == 2


def test_rebuild_and_trial_colophon(tmp_path, monkeypatch):
    fake = Fake(monkeypatch)
    make(tmp_path, unit(), write=False)       # a colophon that is not a release
    assert not (tmp_path / ".built").exists()
    make(tmp_path, unit())
    make(tmp_path, unit(), use=False)         # --rebuild
    assert fake.builds == 3


def test_a_failed_gate_gives_no_entry(tmp_path, monkeypatch):
    Fake(monkeypatch, gates=["bad"])
    e, _ = make(tmp_path, unit())
    assert e is None


def test_point_version_print_from_its_vN(tmp_path, monkeypatch):
    fake = Fake(monkeypatch)
    make(tmp_path, unit())                    # v2: everything frozen
    monkeypatch.setattr(release, "out", lambda *a: "c0ffee")
    monkeypatch.setattr(release, "print_at", lambda *a: pytest.fail("print built again"))
    fake.pdf = "point pdf"
    e, root = make(tmp_path, unit(tag="a/book/v2.1", commit="f00d"))
    assert fake.builds == 2
    names = sorted(shas(e))
    # the print is v2's, the EPUB v2.1's, one front cover (the EPUB build's)
    assert names == ["book-v2-cover-front.png", "book-v2-cover.pdf", "book-v2.1.epub",
                     "book-v2.pdf"]
    assert (root / "book-v2.pdf").read_text() == "pdf"
    store = release.Store(tmp_path)
    assert sorted(f["built_as"] for f in store.frozen["a/book@a/book/v2.1"]["files"]) == \
        ["book.epub", "cover-front.png"]
    assert e["built_with"]["print"]["colophon"] == "0.70.0"


def test_carried_from_the_store_needs_no_checkout(tmp_path, monkeypatch):
    fake = Fake(monkeypatch)
    make(tmp_path, unit())
    monkeypatch.setattr(release, "tag_tree", lambda tag: pytest.fail("checked out"))
    s = dict(unit(), signed=False)
    e, _ = make(tmp_path, s, "0.71.0", carried=True)
    assert e["carried"] is True and e["signed_off"]["signature_verified"] is False
    assert fake.builds == 1 and len(fake.gates) == 1     # no gates for a carried one


def test_old_index_is_migrated(tmp_path):
    built = tmp_path / ".built"
    files = {"book-v2.pdf": "pdf", "book-v2-cover.pdf": "cover", "book-v2.epub": "epub",
             "book-v2-modern.epub": "modern", "book-v2-reader.html": "reader"}
    recs = []
    for p in write(tmp_path / "rel", files):
        h = release.sha256(p)
        (built / h).parent.mkdir(exist_ok=True)
        (built / h).write_bytes(p.read_bytes())
        recs.append({"name": p.name, "sha256": h, "bytes": p.stat().st_size})
    (built / "index.json").write_text(json.dumps({"a/book": {
        "key": "a/book/v2 c0ffee | colophon 0.69.0 | typst 0.15.1", "files": recs,
        "entry": {"folder": "book", "version": "v2", "unit": "a/book"}}}))
    store = release.Store(tmp_path)
    r = store.downloads("a/book", "a/book/v2", "c0ffee")
    assert {f["name"]: f["built_as"] for f in r["files"]} == {
        "book-v2.pdf": "book.pdf", "book-v2-cover.pdf": "cover.pdf",
        "book-v2.epub": "book.epub", "book-v2-modern.epub": "book-modern.epub"}
    assert r["built_with"] == {"colophon": "0.69.0", "typst": "typst 0.15.1"}
    assert store.downloads("a/book", "a/book/v2", "other") is None
    store.save()
    left = {p.name for p in built.iterdir()} - {"index.json"}
    assert left == {f["sha256"] for f in r["files"]}       # the HTML is built again
    assert "frozen" in json.loads((built / "index.json").read_text())


def test_built_name():
    assert release.built_name("book", "v2.1", "book-v2.1.epub") == "book.epub"
    assert release.built_name("book", "v2.1", "book-v2.pdf") == "book.pdf"
    assert release.built_name("book", "v3", "book-v3-cover-front.png") == "cover-front.png"
    assert release.built_name("book", "v3", "book-v3-modern.pdf") == "book-modern.pdf"


def test_web_fingerprint_follows_the_imports():
    here = Path(release.__file__).resolve().parent
    names = {p.name for p in release.local_imports(release.WEB_TOOLS, here)}
    assert set(release.WEB_TOOLS) <= names
    assert "tei_to_html.py" in names or "tei_extract.py" in names
    assert "release.py" not in names
