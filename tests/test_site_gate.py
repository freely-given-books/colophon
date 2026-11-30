"""The site gate (release.gate_site): every edition carries the year and the
description books.freely.giving needs, in books/publishing.toml, before it is
signed off or released; a Modern English edition takes its book's; a book in
volumes may give one description per volume. And export.site_manifest sends
them, with the "modernized" tag for a Modern English edition.

  uv run --project colophon --group dev pytest colophon/tests
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import release  # noqa: E402

EDITORIAL = '''EPUB = {"title": "B", "author": "A", "file": "b.epub",
        "volumes": [{"files": ["vol-1/a.typ"], "modern": {"chapters": "chapters/modern"}}, {"files": ["vol-2/a.typ"]}]}
'''


def book(tmp_path):
    d = tmp_path / "books" / "a" / "b"
    (d / "source").mkdir(parents=True, exist_ok=True)
    (d / "source" / "editorial.py").write_text(EDITORIAL)
    (d / "source" / "A00001.tcp.xml").write_text("<TEI/>")
    return d


def gate(tmp_path, monkeypatch, toml, edition=release.CLASSIC):
    pub = tmp_path / "publishing.toml"
    pub.write_text(toml)
    monkeypatch.setattr(release, "PUBLISHING", pub)
    unit = "a/b" + ("/modern" if edition == release.MODERN else "")
    return release.gate_site({"dir": book(tmp_path), "unit": unit, "edition": edition})


def test_missing(tmp_path, monkeypatch):
    bad = gate(tmp_path, monkeypatch, "")
    assert any("no year" in p for p in bad) and any("no description" in p for p in bad)


def test_complete(tmp_path, monkeypatch):
    assert gate(tmp_path, monkeypatch, '["a/b"]\nyear = 1681\ndescription = "Words."\n') == []


def test_year_must_be_a_number(tmp_path, monkeypatch):
    bad = gate(tmp_path, monkeypatch, '["a/b"]\nyear = "1681"\ndescription = "Words."\n')
    assert any("no year" in p for p in bad)


def test_modern_takes_its_books(tmp_path, monkeypatch):
    toml = '["a/b"]\nyear = 1681\ndescription = "Words."\n'
    assert gate(tmp_path, monkeypatch, toml, release.MODERN) == []


def test_volume_descriptions_count(tmp_path, monkeypatch):
    base = '["a/b"]\nyear = 1559\ndescription = "Words."\n'
    assert gate(tmp_path, monkeypatch, base + 'volume_descriptions = ["One.", "Two."]\n') == []
    bad = gate(tmp_path, monkeypatch, base + 'volume_descriptions = ["One."]\n')
    assert any("1 given, the edition has volume 2" in p for p in bad)
    # the Modern English edition has volume 1 so far: the book's two cover it, or one of its own
    toml = base + 'volume_descriptions = ["One.", "Two."]\n'
    assert gate(tmp_path, monkeypatch, toml, release.MODERN) == []
    toml += '["a/b/modern"]\nvolume_descriptions = ["One, modern."]\n'
    assert gate(tmp_path, monkeypatch, toml, release.MODERN) == []


def test_print_volume_needs_none(tmp_path, monkeypatch):
    pub = tmp_path / "publishing.toml"
    pub.write_text("")
    monkeypatch.setattr(release, "PUBLISHING", pub)
    assert release.gate_site({"dir": tmp_path, "unit": "a/v", "edition": "classic",
                              "volume": True}) == []
