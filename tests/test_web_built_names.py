"""The Institutes lost their web pages in releases 2026.12.07 and .2: the store staged their EPUBs
as <folder>-institutes-vol-1.epub (a release name turned back into a build name), build_web looked
for institutes-vol-1.epub, made nothing, and the empty set was kept and reused."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fgb  # noqa: E402
import release  # noqa: E402


def test_build_web_finds_a_file_under_its_folder_name(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(fgb, "run", lambda *a, **k: calls.append([str(x) for x in a]))
    monkeypatch.setattr(fgb, "build_daily", lambda *a, **k: [])
    d = tmp_path / "the-book"
    d.mkdir()
    bk = SimpleNamespace(dir=d, one_book=False, tei=d / "t.xml", env=lambda: {},
                         cfg={"EPUB": {"volumes": [{"file": "vol-1.epub", "files": ["v1/"]}]}})
    built = [tmp_path / "the-book-vol-1.epub", tmp_path / "the-book-vol-1.pdf"]
    out = fgb.build_web(bk, tmp_path / "web", built, link=lambda n: "R-" + n)
    assert [p.name for p in out] == ["vol-1-reader.html", "vol-1-compare.html"]
    reader = calls[0]
    assert reader[2].endswith("the-book-vol-1.epub")
    assert "R-the-book-vol-1.pdf" in reader


def test_an_empty_page_set_is_not_reused(tmp_path):
    (tmp_path / ".built").mkdir()
    (tmp_path / ".built" / "index.json").write_text(json.dumps(
        {"frozen": {}, "derived": {}, "web": {"a/b": {"key": "k", "files": []}}}))
    assert release.Store(tmp_path).pages("a/b", "k") is None
