"""A closer of words only, with no signature (Bunyan's "Amen." at the end of The Seventh-Day
Sabbath, Edwards's "AMEN."), is set as a paragraph of its own in the chapters and the ebook;
before, both dropped it.

  uv run --project colophon --group dev pytest colophon/tests
"""

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent

TEI = """<?xml version="1.0" encoding="UTF-8"?>
<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader><fileDesc><titleStmt><title>T</title>
</titleStmt><publicationStmt><p/></publicationStmt><sourceDesc><p/></sourceDesc></fileDesc>
</teiHeader><text><body>
<div type="chapter" n="1"><head>CHAP. I.</head>
<p>The last words of the treatise.</p>
<closer>Amen.</closer>
</div>
<div type="chapter" n="2"><head>CHAP. II.</head>
<p>A letter.</p>
<closer><signed>Thine to serve thee, Joh. Bunyan.</signed></closer>
</div>
</body></text></TEI>
"""


def test_text_only_closer_in_chapters(tmp_path):
    src = tmp_path / "t.tei.xml"
    src.write_text(TEI)
    out = tmp_path / "typ"
    subprocess.run([sys.executable, str(HERE / "tei_extract.py"), str(src), str(out),
                    "--layer", "reg"], check=True, capture_output=True)
    one = (out / "chapter-01.typ").read_text()
    assert one.rstrip().endswith("The last words of the treatise.\n\nAmen.")
    two = (out / "chapter-02.typ").read_text()
    assert "Joh. Bunyan." in two and two.count("Amen.") == 0


def test_text_only_closer_in_ebook(tmp_path):
    src = tmp_path / "t.tei.xml"
    src.write_text(TEI)
    html = tmp_path / "t.html"
    subprocess.run([sys.executable, str(HERE / "tei_to_html.py"), str(src), str(html)],
                   check=True, capture_output=True)
    t = html.read_text()
    assert ">Amen.</p>" in t
    assert t.index("The last words") < t.index(">Amen.</p>") < t.index("A letter.")
