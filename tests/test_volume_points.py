"""A print volume's point versions (release.py; the editor's decision of
2026-12-09, Owen on Sin after its books' point sign-offs): allowed only when
the volume's print is the same, page for page, as its last whole version's.
`record` names its books' point versions, the record gate takes them, the tag
says what it was made from, and `make` takes all its print from its vN, named
vN. In a git repository made for the test (plain annotated tags, never signed).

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
import fgb  # noqa: E402
import release  # noqa: E402
from test_release_editions import commit, edit, tag  # noqa: E402
from test_volume_editions import make_library, sign_books  # noqa: E402


@pytest.fixture
def vol(tmp_path, monkeypatch):
    return make_library(tmp_path, monkeypatch)


def recorded(vol, summary=True):
    """The volume recorded from its books' newest sign-offs, summaries filled, committed."""
    release.record_volume(vol)
    if summary:
        p = vol / "RELEASE.toml"
        text = p.read_text(encoding="utf-8")
        text = text.replace('summary = ""', 'summary = "Vol."', 1)
        p.write_text(text.replace('summary = ""', 'summary = "Vol, modern."', 1),
                     encoding="utf-8")
    commit(vol.parents[2], "the record")


def test_record_names_the_books_point_versions(vol, capsys):
    repo = vol.parents[2]
    sign_books(repo, ("v3", "v3.1"), ("v1", "v1.1"))
    recorded(vol)
    rec = tomllib.loads((vol / "RELEASE.toml").read_text(encoding="utf-8"))
    assert rec["book"] == [{"book": "a/x", "version": "v3.1"},
                           {"book": "a/y", "version": "v3.1"}]
    assert rec["modern"]["book"][0] == {"book": "a/x", "version": "v1.1"}
    s = release.state(vol)
    assert [m["tag"] for m in s["made_from"]] == ["a/x/v3.1", "a/y/v3.1"]
    assert all(m["exists"] for m in s["made_from"])


def test_record_gate_takes_point_tags(vol):
    repo = vol.parents[2]
    sign_books(repo, ("v3",), ("v1",))
    recorded(vol)
    # a book's point version since: the volume must be recorded again
    tag(repo, "a/x/v3.1")
    s = release.state(vol)
    bad = release.gate_record(s, trial=True)
    assert len(bad) == 1 and "a/x: made from v3, but its newest sign-off is v3.1" in bad[0]
    recorded(vol, summary=False)
    s = release.state(vol)
    assert release.gate_record(s, trial=True) == []
    assert not s["problems"]


class Signing:
    """cmd_sign with the gates, the print at the last sign-off and the signing faked."""

    def __init__(self, monkeypatch, vol, diff=()):
        self.repo, self.tags, self.msgs = vol.parents[2], [], []
        monkeypatch.setattr(fgb, "find_book", lambda *a, **k: vol)
        monkeypatch.setattr(release, "run_gates", self.gates)
        monkeypatch.setattr(release, "print_at", lambda tag, out, edition=None: [])
        monkeypatch.setattr(release, "print_differences", lambda old, new, tmp: list(diff))
        monkeypatch.setattr(release, "signature", lambda t: (False, "not checked"))
        monkeypatch.setattr(release, "freeze_signed", self.freeze)
        self.frozen = None
        real_run = subprocess.run

        def fake_run(cmd, *a, **k):
            if "tag" in cmd and "-s" in cmd:
                t = cmd[cmd.index("-s") + 1]
                self.tags.append(t)
                self.msgs.append([cmd[i + 1] for i, x in enumerate(cmd) if x == "-m"])
                tag(self.repo, t)
                return SimpleNamespace(returncode=0)
            return real_run(cmd, *a, **k)
        monkeypatch.setattr(release.subprocess, "run", fake_run)

    def gates(self, s, outdir, **k):
        files = []
        for n in ("vol.pdf", "cover.pdf", "cover-front.png"):
            (outdir / n).write_text(n)
            files.append(outdir / n)
        return files, {"record": []}

    def freeze(self, s, tag, version, pending):
        self.frozen = sorted(p.name for p in pending.iterdir())


def sign(point=True, modern=False, version=None):
    return release.cmd_sign(SimpleNamespace(book="vol", note=None, point=point,
                                            modern=modern, version=version))


def test_point_volume_with_the_same_print(vol, monkeypatch, capsys):
    repo = vol.parents[2]
    sign_books(repo, ("v3",), ("v1",))
    recorded(vol)
    tag(repo, "a/vol/v2")
    for b in ("x", "y"):
        edit(vol.parent / b, "source/b.tei.xml", "<TEI>loveth</TEI>\n")
        tag(repo, f"a/{b}/v3.1")
    assert release.state(vol)["changed"]           # held back until recorded again
    recorded(vol, summary=False)
    sg = Signing(monkeypatch, vol)
    sign()
    assert sg.tags == ["a/vol/v2.1"]
    assert sg.msgs[0] == ["Vol, v2.1",
                          "Made from: Book v3.1 (a/x/v3.1); Book v3.1 (a/y/v3.1).",
                          "Print: the same as v2, page for page (Lulu revision 2)."]
    assert "Print: the same as v2, page for page (Lulu revision 2)." in capsys.readouterr().out
    # nothing of its own to freeze: all its print is v2's
    assert sg.frozen == []
    s = release.state(vol)
    assert s["holds"] and s["tag"]["version"] == "v2.1"


def test_point_volume_refused_when_its_print_changed(vol, monkeypatch):
    repo = vol.parents[2]
    sign_books(repo, ("v3",), ("v1",))
    recorded(vol)
    tag(repo, "a/vol/v2")
    tag(repo, "a/x/v3.1")
    recorded(vol, summary=False)
    sg = Signing(monkeypatch, vol, diff=["vol.pdf: 2 page(s) differ: 4, 5"])
    with pytest.raises(SystemExit) as e:
        sign()
    assert "a print change needs a whole version" in str(e.value)
    assert "vol.pdf: 2 page(s) differ: 4, 5" in str(e.value)
    assert sg.tags == []
    # a whole version is still signed as before
    sign(point=False)
    assert sg.tags == ["a/vol/v3"]


def test_modern_point_volume(vol, monkeypatch):
    repo = vol.parents[2]
    sign_books(repo, ("v3",), ("v1",))
    recorded(vol)
    tag(repo, "a/vol/modern/v1")
    tag(repo, "a/x/modern/v1.1")
    recorded(vol, summary=False)
    sg = Signing(monkeypatch, vol)
    sign(modern=True)
    assert sg.tags == ["a/vol/modern/v1.1"]
    assert sg.msgs[0][1] == ("Made from: Book (Modern English) v1.1 (a/x/modern/v1.1); "
                             "Book (Modern English) v1 (a/y/modern/v1).")
    assert sg.msgs[0][2] == "Print: the same as v1, page for page (Lulu revision 1)."


def test_one_book_point_versions_unchanged(vol):
    """A book's point version keeps its EPUBs and front covers; a print volume's nothing."""
    book = {"volume": False}
    volume = {"volume": True, "one_book": False}
    whole = {"volume": True, "one_book": True}
    for f in ("b.epub", "cover-front.png"):
        assert release.point_keeps(book, Path(f)) and release.point_keeps(whole, Path(f))
        assert not release.point_keeps(volume, Path(f))
    assert not release.point_keeps(book, Path("b.pdf"))


# -- make: a point volume's print is all its vN's -----------------------------

def write(where, files):
    where.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (where / name).write_text(text)
    return [where / n for n in files]


def test_make_point_volume_from_its_vN(tmp_path, monkeypatch):
    d = Path("/nowhere/vol")
    builds = []

    def gates(s, outdir, trial=False, epoch=None, verify=True, build=True):
        if not build:
            return [], {"record": []}
        builds.append(s["tag"]["tag"])
        return write(outdir, {"vol.pdf": "pdf", "cover.pdf": "cover",
                              "cover-front.png": "front"}), {"record": []}
    monkeypatch.setattr(release, "run_gates", gates)
    monkeypatch.setattr(release, "show_gates", lambda res: None)
    monkeypatch.setattr(release, "commit_time", lambda rev: 1)
    monkeypatch.setattr(release.fgb, "Book", lambda d: SimpleNamespace(dir=d))
    monkeypatch.setattr(release.fgb, "build_web", lambda bk, out, built, link=None: [])
    monkeypatch.setattr(release, "entry",
                        lambda s, bk, files, carried=False, built_with=None:
                        {"unit": s["unit"], "files": files, "built_with": built_with})

    def unit(t, c):
        return {"unit": "a/vol", "name": "a/vol", "dir": d, "signed": True, "build": None,
                "volume": True, "one_book": False,
                "tag": {"tag": t, "commit": c, "version": t.rsplit("/", 1)[-1]}}

    def make(s):
        root = tmp_path / ("r" + str(len(list(tmp_path.glob("r*")))))
        root.mkdir()
        store = release.Store(tmp_path)
        a = SimpleNamespace(trial=True, full_gates=False)
        return release.make_edition(s, a, store, root, {"colophon": "0.78.0", "typst": "t"}), root

    make(unit("a/vol/v2", "c0ffee"))                       # v2: its print frozen
    assert builds == ["a/vol/v2"]
    monkeypatch.setattr(release, "out", lambda *a: "c0ffee")
    monkeypatch.setattr(release, "print_at", lambda *a: pytest.fail("print built again"))
    e, root = make(unit("a/vol/v2.1", "f00d"))
    assert builds == ["a/vol/v2"]                          # nothing built for v2.1
    names = sorted(f["name"] for f in e["files"])
    assert names == ["vol-v2-cover-front.png", "vol-v2-cover.pdf", "vol-v2.pdf"]
    assert e["built_with"]["colophon"] == "0.78.0"
    store = release.Store(tmp_path)
    assert "a/vol@a/vol/v2.1" not in store.frozen


def test_make_point_volume_builds_its_vN_when_not_frozen(tmp_path, monkeypatch):
    d = Path("/nowhere/vol")
    monkeypatch.setattr(release, "run_gates",
                        lambda s, outdir, build=True, **k: (
                            pytest.fail("built") if build else [], {"record": []}))
    monkeypatch.setattr(release, "show_gates", lambda res: None)
    monkeypatch.setattr(release, "commit_time", lambda rev: 1)
    monkeypatch.setattr(release, "out", lambda *a: "c0ffee")
    monkeypatch.setattr(release.fgb, "Book", lambda d: SimpleNamespace(dir=d))
    monkeypatch.setattr(release.fgb, "build_web", lambda bk, out, built, link=None: [])
    monkeypatch.setattr(release, "entry",
                        lambda s, bk, files, carried=False, built_with=None: {"files": files})
    at = []
    monkeypatch.setattr(release, "print_at", lambda tag, out, edition=None: at.append(tag) or
                        write(out, {"vol.pdf": "pdf", "cover.pdf": "c", "cover-front.png": "f"}))
    s = {"unit": "a/vol", "name": "a/vol", "dir": d, "signed": True, "build": None,
         "volume": True, "one_book": False,
         "tag": {"tag": "a/vol/v2.1", "commit": "f00d", "version": "v2.1"}}
    root = tmp_path / "r"
    root.mkdir()
    e = release.make_edition(s, SimpleNamespace(trial=True, full_gates=False),
                             release.Store(tmp_path), root, {"colophon": "x", "typst": "t"})
    assert at == ["a/vol/v2"]
    assert sorted(f["name"] for f in e["files"]) == [
        "vol-v2-cover-front.png", "vol-v2-cover.pdf", "vol-v2.pdf"]


def test_adopt_plan_point_volume_under_its_vN(monkeypatch):
    monkeypatch.setattr(release, "git", lambda *a, check=True: SimpleNamespace(
        returncode=0, stdout="c0ffee\n"))
    cat = {"books": [{"unit": "a/vol", "version": "v2.1", "folder": "vol",
                      "signed_off": {"tag": "a/vol/v2.1", "commit": "f00d"},
                      "made_from": [{"book": "a/x", "version": "v3.1", "tag": "a/x/v3.1"}],
                      "files": [{"name": n} for n in ("vol-v2.pdf", "vol-v2-cover.pdf",
                                                      "vol-v2-cover-front.png")]}]}
    groups, _, problems = release.adopt_plan(cat)
    assert not problems and list(groups) == ["a/vol@a/vol/v2"]
    assert len(groups["a/vol@a/vol/v2"]["names"]) == 3


def test_catalog_says_a_point_volume_keeps_its_print():
    e = {"book": "a/vol", "unit": "a/vol", "edition": "classic", "folder": "vol",
         "title": "Vol", "author": "A", "version": "v2.1", "lulu_revision": 2,
         "summary": "", "carried": False, "template": None, "sources": [],
         "witnesses": [], "coverage": None, "files": [],
         "made_from": [{"book": "a/x", "version": "v3.1", "tag": "a/x/v3.1"}],
         "signed_off": {"tag": "a/vol/v2.1", "commit": "f00d", "date": "2026-12-09",
                        "signer": "E", "note": "", "signature_verified": True}}
    md, data = release.catalog("2026.12.09", [e], "0.78.0")
    assert "an improved ebook" not in md
    assert ("- a point version of a print volume: made from newer sign-offs of its books, "
            "its print the same as Lulu revision 2's, page for page (the print PDFs are "
            "v2's, built from its tag)") in md
    assert json.loads(data)["books"][0]["version"] == "v2.1"
