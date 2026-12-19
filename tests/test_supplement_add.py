"""A supplement's <add src>: the body divisions of another printing's transcription are appended
to the source, each marked @change, with a revisionDesc entry (Rutherford's Letters: the 1675
Third Part and Bonar's later letters added to the 1664 TCP).

  uv run --project colophon --group dev pytest colophon/tests
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import sources  # noqa: E402

NS = 'xmlns="http://www.tei-c.org/ns/1.0"'
T = "{http://www.tei-c.org/ns/1.0}"


def test_add_appends_divisions(tmp_path):
    (tmp_path / "A1.tcp.xml").write_text(
        f'<TEI {NS}><teiHeader/><text><body><div type="part" n="1"><p>one</p></div></body></text></TEI>')
    (tmp_path / "B.xml").write_text(
        f'<TEI {NS}><teiHeader/><text><body><div type="part" n="3"><p>three</p></div>'
        f'<div type="later"><p>four</p></div></body></text></TEI>')
    (tmp_path / "A1.supplied.xml").write_text(
        f'<TEI {NS}><add src="B.xml" xml:id="add-b"><desc>Part three from B.</desc></add></TEI>')
    root = sources.load(tmp_path / "A1.tcp.xml").getroot()
    divs = root.findall(f".//{T}body/{T}div")
    assert [d.get("n") or d.get("type") for d in divs] == ["1", "3", "later"]
    assert divs[1].get("change") == "#add-b" and divs[0].get("change") is None
    ch = root.find(f".//{T}revisionDesc/{T}change")
    assert ch.text == "Part three from B."
    assert sources.added_files(tmp_path / "A1.tcp.xml") == [tmp_path / "B.xml"]
