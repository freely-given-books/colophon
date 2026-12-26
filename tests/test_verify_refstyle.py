"""verify.py on a master whose references are turned at the end of the build (REFSTYLE): chapters/typ keeps the
printed "John xii. 38.", the TEI reads "John 12:38", and the header credits the name the master was built with."""
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
TCP = """<?xml version="1.0" encoding="UTF-8"?>
<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader><fileDesc><titleStmt><title>A Trial</title><author>A. Writer</author></titleStmt>
<publicationStmt><p>none</p></publicationStmt><sourceDesc><p>none</p></sourceDesc></fileDesc></teiHeader>
<text><body><div type="chapter"><head>CHAP. I.</head><p>The report is believed, <hi rend="italic">John</hi> xii. 38. as it is said.</p></div></body></text></TEI>
"""
EDITORIAL = '''REFSTYLE = {"chains": True, "here": "Acts"}


def LAYOUT(root):
    T = "{http://www.tei-c.org/ns/1.0}"
    return [{"file": "one.typ", "title": "One", "parts": [root.find(f".//{T}body/{T}div")]}]
'''


def tool(*args, **env):
    r = subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True, env={**os.environ, **env})
    return r.returncode, r.stdout + r.stderr


def test_references_and_credit(tmp_path):
    src, typ = tmp_path / "book" / "source", tmp_path / "book" / "chapters" / "typ"
    src.mkdir(parents=True)
    typ.mkdir(parents=True)
    (src / "a.tcp.xml").write_text(TCP)
    (src / "editorial.py").write_text(EDITORIAL)
    tei = src / "a.tei.xml"
    build = (HERE / "build_tei.py", src / "a.tcp.xml", tei, "--editor", "The Press", "--report", tmp_path / "r.md")
    code, out = tool(*build, NO_REFSTYLE="1")
    assert not code, out
    code, out = tool(HERE / "tei_extract.py", tei, typ, "--layer", "reg")
    assert not code, out
    assert "xii. 38." in (typ / "one.typ").read_text()
    code, out = tool(*build, "--review", typ)
    assert not code, out
    assert "John 12:38" in tei.read_text()
    out = tool(HERE / "verify.py", tmp_path / "book")[1]
    assert "[1] rebuild matches committed TEI: True" in out, out
    assert "[2] reg extraction identical to chapters/typ: 1/1" in out, out
    (typ / "one.typ").write_text((typ / "one.typ").read_text().replace("believed", "beleeved"))
    # a chapter file changed after the build: the rebuild from it is no longer the committed TEI
    code, out = tool(HERE / "verify.py", tmp_path / "book")
    assert code and "[1] rebuild matches committed TEI: False" in out, out
