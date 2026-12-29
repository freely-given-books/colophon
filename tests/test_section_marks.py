"""A print's section numbers in the margin (TCP <label type="milestone">, keyed in the middle of
a line) open their paragraphs as empty marks, corrected and completed by the supplement's
<sections> (Owen's Communion with God, 1657).

  uv run --project colophon --group dev pytest colophon/tests
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import outline  # noqa: E402
import reviewparse  # noqa: E402
import sources  # noqa: E402
import tei_extract  # noqa: E402
import tei_to_html  # noqa: E402

NS = 'xmlns="http://www.tei-c.org/ns/1.0"'
T = "{http://www.tei-c.org/ns/1.0}"


def label(n):
    return f'<label type="milestone"><seg type="milestoneunit">§. </seg>{n}</label>'


def load(tmp_path, body, marks=""):
    (tmp_path / "A1.tcp.xml").write_text(
        f'<TEI {NS}><teiHeader/><text><body><div type="chapter" n="1"><pb n="1"/>{body}'
        '</div></body></text></TEI>')
    (tmp_path / "A1.supplied.xml").write_text(
        f'<TEI {NS}><sections xml:id="s"><desc>Marks.</desc>{marks}</sections></TEI>')
    return sources.load(tmp_path / "A1.tcp.xml").getroot()


def marks(root):
    return [(m.get("n"), m.get("ed"), m.getparent().get("n"))
            for m in root.iter(T + "milestone") if m.get("unit") == "section"]


def test_a_mark_opens_its_paragraph(tmp_path):
    root = load(tmp_path, f'<p n="a">By nature no man hath any {label(4)} communion with God.</p>')
    p = root.find(f".//{T}p")
    assert p[0].tag == T + "milestone" and not (p.text or "").strip()
    assert " ".join("".join(p.itertext()).split()) == "By nature no man hath any communion with God."
    assert root.find(f".//{T}label") is None


def test_a_mark_at_the_end_of_a_long_paragraph_belongs_to_the_next(tmp_path):
    root = load(tmp_path, f'<p n="a">{"word " * 40}{label(15)}</p><p n="b">1. Temptations.</p>')
    assert marks(root) == [("15", None, "b")]


def test_far_into_a_paragraph_it_must_be_placed(tmp_path):
    body = f'<p n="a">{"word " * 60}. Here is more {label(2)} of it.</p>'
    with pytest.raises(SystemExit):
        load(tmp_path, body)
    root = load(tmp_path, body, '<mark pb="1" tcp="2" at="Here is more"/>')
    assert root.find(f".//{T}milestone").tail.startswith("Here is more")


def test_corrected_missing_and_swallowed_marks(tmp_path):
    root = load(tmp_path,
                f'<p n="a">One is {label(6)} here.</p><p n="b">Two is <note>§. 8. Luther.</note> here.</p>'
                '<p n="c">Three is <note>9. 19.</note> here.</p><p n="d">Four.</p>',
                '<mark pb="1" tcp="6" n="7"/><mark pb="1" tcp="8" in="note"/>'
                '<mark pb="1" tcp="19" keyed="9. 19." in="note"/><mark pb="1" n="20" at="Four"/>')
    assert marks(root) == [("7", "edition", "a"), ("6", "print", "a"), ("8", None, "b"),
                           ("19", None, "c"), ("20", None, "d")]
    assert [n.text for n in root.iter(T + "note")] == ["Luther."]


def test_layers_and_readers(tmp_path):
    root = load(tmp_path, f'<p n="a">1. One is {label(6)} here.</p>', '<mark pb="1" tcp="6" n="7"/>')
    p = root.find(f".//{T}p")
    reg, orig = (tei_extract.R(layer=x).inline(p) for x in ("reg", "orig"))
    assert reg.startswith('#metadata("7")<secmark>1. One') and '#metadata("6")' in orig
    assert outline.number(reg)[:2] == ("digit", 1)
    review = reviewparse.parse_review("= A\n\n" + reg)
    assert [w[0] for w in review.body][-3:] == ["is", "here", "."]
    cls, text = tei_to_html.mark_point(1, '<span class="secmark">§ 7</span> First, this.', [0] * 5)
    assert cls == "point point1" and text.index("secmark") < text.index("omark") < text.index("First")
