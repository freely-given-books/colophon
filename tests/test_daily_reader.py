"""daily_reader.py: a book of daily readings (Morning and Evening) as one page."""
import json
import re
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import daily_reader  # noqa: E402
import export  # noqa: E402

OPF = ('<package><metadata><dc:title>Morning and Evening</dc:title>'
       '<dc:creator>Charles Spurgeon</dc:creator></metadata></package>')
LENGTHS = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]


def page(mm, dd, half, modern):
    verse = (f'<p><em>“Verse {mm}{dd}{half}.”</em> <span style="display: inline-block">— John 3:16</span></p>'
             if modern else
             f'<div class="epigraph"><p class="epigraph-text">“Verse {mm}{dd}{half}.”</p>'
             '<p class="epigraph-ref">John 3:16</p></div>')
    return (f'<html><body><section id="readings-{mm}{dd}-{half}"><h3>Day</h3>{verse}'
            f'<p>The <span class="smallcaps">Lord</span> is near.</p></section></body></html>')


def epub(path, modern=False, days=True):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("OEBPS/content.opf", OPF)
        for m, n in enumerate(LENGTHS if days else [3]):
            for d in range(1, n + 1):
                for half in ("morning", "evening"):
                    z.writestr(f"OEBPS/readings-{m + 1:02}{d:02}-{half}.xhtml",
                               page(f"{m + 1:02}", f"{d:02}", half, modern))
        z.writestr("OEBPS/front-preface-morning.xhtml",
                   '<section><h3 id="x">Preface to <i>Morning by Morning</i></h3><p>Words.</p></section>')
    return path


def data(html):
    return json.loads(re.search(r"const DATA = (.*?);\nconst TITLE", html, re.S)[1].replace("<\\/", "</"))


def test_is_daily(tmp_path):
    assert daily_reader.is_daily(epub(tmp_path / "a.epub"))
    assert not daily_reader.is_daily(epub(tmp_path / "b.epub", days=False))


def test_page_both_forms(tmp_path):
    for modern in (False, True):
        out = tmp_path / f"out-{modern}.html"
        daily_reader.main(epub(tmp_path / f"m-{modern}.epub", modern), out, "book-reader.html",
                          "Modern English" if modern else None)
        html = out.read_text(encoding="utf-8")
        d = data(html)
        assert len(d["days"]) == 366                      # 29 February kept
        r = d["days"][59]["pm"]                           # 29 February, evening
        assert r["h"] == [{"t": "“Verse 0229evening.”", "r": "John 3:16"}]
        assert r["b"] == [["p", 'The <span class="sc">lord</span> is near.']]
        assert d["prefaces"]["am"]["h"] == "Preface to <i>Morning by Morning</i>"
        assert "pm" not in d["prefaces"]
        assert 'href="book-reader.html"' in html
        assert ("Morning and Evening · Modern English" if modern
                else "Morning and Evening · Charles Spurgeon") in html
        assert "%NAME%" not in html and "<!--MORE-->" not in html
        # share: in the bar and under the reading, the reading's own link
        assert 'id="sharebtn"' in html and 'id="share2"' in html and "navigator.share" in html
        # the share panel: copy that works over plain http and on iOS, email, the share sheet
        for s in ('id="sharepanel"', 'id="copylink"', 'id="copyverse"', 'id="sharemail"', 'execCommand("copy")', "const IOS"):
            assert s in html, s


def test_kind():
    assert export.kind("morning-and-evening-v1-daily.html") == "daily"
    assert export.kind("morning-and-evening-v1-reader.html") == "reader"
