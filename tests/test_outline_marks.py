"""OUTLINE_MARKS in the ebook (tei_to_html.mark_point): outline levels set full width, each
numbered point marked by its level, the counts carried through "Lastly".

  uv run --project colophon --group dev pytest colophon/tests
"""

import sys
from pathlib import Path

from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import tei_to_html  # noqa: E402

T = "{http://www.tei-c.org/ns/1.0}"


def marked(paras):
    r = tei_to_html.HtmlR.__new__(tei_to_html.HtmlR)
    r.point_counts = [0] * len(tei_to_html.POINT_MARKS)
    out = []
    for level, text in paras:
        p = etree.Element(T + "p")
        if level:
            p.set("rend", f"level{level}")
        out.append(tei_to_html.HtmlR.mark_point(r, p, text))
    return out


def test_marks_by_level():
    got = marked([(0, "First, The will."), (1, "First, That which."), (1, "<em>Secondly,</em> More."),
                  (2, "First, Deeper."), (0, "Secondly, Again."), (1, "First, Under it."),
                  (1, "Lastly, An end.")])
    assert [c for c, _ in got] == ["point point0", "point point1", "point point1", "point point2",
                                   "point point0", "point point1", "point point1"]
    marks = [t.split("</span>")[0].split(">")[-1] for _, t in got]
    assert marks == ["1.", "(1.)", "(2.)", "[1.]", "2.", "(1.)", "(2.)"]
    assert '<span class="smallcaps">First</span>,' in got[0][1]
    assert got[2][1].endswith("<em>Secondly,</em> More.")


def test_unnumbered_paragraphs_full_width():
    assert marked([(2, "And this is one way."), (0, "Thus it is.")]) == [
        (None, "And this is one way."), (None, "Thus it is.")]


def test_figures():
    # Watson's plain figures at a set-in level take the level's shape; Goold's marks name
    # their own level; a top-level figure keeps its form
    got = marked([(0, "1. The first."), (1, "1. A sub-point."), (2, "<em>2.</em> Deeper."),
                  (0, "(1.) Goold's second level."), (0, "[2.] His third.")])
    assert got[0] == ("point point0", "1. The first.")
    assert got[1] == ("point point1", "(1.) A sub-point.")
    assert got[3] == ("point point1", "(1.) Goold's second level.")
    assert got[4] == ("point point2", "[2.] His third.")


def test_point_after_a_section_label():
    # the mark goes after the print's section number, before the point it names
    got = marked([(0, "§. 16 First, He considers."), (1, "§. 19 First, The Apostle."),
                  (1, "§. 53 2. That one day."), (0, "§. 20 The foundation.")])
    assert got[0] == ("point point0", '§. 16 <span class="omark">1.</span> '
                      '<span class="smallcaps">First</span>, He considers.')
    assert got[1] == ("point point1", '§. 19 <span class="omark">(1.)</span> First, The Apostle.')
    assert got[2] == ("point point1", "§. 53 (2.) That one day.")
    assert got[3] == (None, "§. 20 The foundation.")


def test_lastly_alone_is_unmarked():
    # a "Lastly" with no point counted before it at its level closes the paragraphs before it,
    # it is not a list's first item (A Day of Sacred Rest I §6; the editor, 2026-12-09)
    got = marked([(0, "First, The will."), (1, "Lastly, An end.")])
    assert got[1][0] is None
