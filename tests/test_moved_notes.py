"""A note anchored in a word the review writes over several tokens keeps its anchor (Gill, 2026-12-26: 32 notes marked
as moved to an anchor that was never written)."""
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
HEAD = """<?xml version="1.0" encoding="UTF-8"?>
<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader><fileDesc><titleStmt><title>A Trial</title><author>A. Writer</author></titleStmt>
<publicationStmt><p>none</p></publicationStmt><sourceDesc><p>none</p></sourceDesc></fileDesc></teiHeader>
<text><body><div type="chapter"><head>CHAP. I.</head><p>%s</p></div></body></text></TEI>
"""
EDITORIAL = '''def LAYOUT(root):
    T = "{http://www.tei-c.org/ns/1.0}"
    return [{"file": "one.typ", "title": "One", "parts": [root.find(f".//{T}body/{T}div")]}]
'''
NOTE = '<note place="foot" n="i">Apolog. c. 39.</note>'


@pytest.mark.parametrize("printed, review", [
    # an italic name with a roman 's
    (f'and the Christians in <hi rend="italic">Tertullian</hi>’s{NOTE} time. And so on.',
     "And the Christians in #emph[Tertullian]’s#footnote[Apolog. c. 39.] time. And so on."),
    # a word divided over a page
    (f'that is, as their com<g ref="char:EOLhyphen"/><fw type="catch" place="bottom">mentators</fw><pb n="2"/><cb n="1"/>mentators{NOTE} explain it.',
     "That is, as their commentators#footnote[Apolog. c. 39.] explain it."),
])
def test_anchor_kept(tmp_path, printed, review):
    src, typ = tmp_path / "source", tmp_path / "typ"
    src.mkdir()
    typ.mkdir()
    (src / "a.tcp.xml").write_text(HEAD % printed)
    (src / "editorial.py").write_text(EDITORIAL)
    run = lambda *a: subprocess.run([sys.executable, *map(str, a)], capture_output=True, text=True, check=True)
    tei = src / "a.tei.xml"
    build = (HERE / "build_tei.py", src / "a.tcp.xml", tei, "--editor", "The Press", "--report", tmp_path / "r.md")
    run(*build)
    run(HERE / "tei_extract.py", tei, typ, "--layer", "reg")
    assert review in (typ / "one.typ").read_text()
    run(*build, "--review", typ)
    t = tei.read_text()
    assert t.count('target="#rn') == t.count('xml:id="rn')
    run(HERE / "tei_extract.py", tei, tmp_path / "again", "--layer", "reg")
    assert (tmp_path / "again" / "one.typ").read_text() == (typ / "one.typ").read_text()
