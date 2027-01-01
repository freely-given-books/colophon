"""An ordinal word in italics opens a point whether the comma is inside the italics or after them."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tei_to_html import mark_point  # noqa: E402


def test_comma_after_the_italics():
    assert mark_point(0, "<em>First</em>, we love.", [0] * 5) == (
        "point point0", '<span class="omark">1.</span> <em><span class="smallcaps">First</span></em>, we love.')


def test_comma_inside_the_italics():
    assert mark_point(1, "<em>Secondly,</em> we love.", [0] * 5) == (
        "point point1", '<span class="omark">(2.)</span> <em>Secondly,</em> we love.')


def test_small_capitals_are_not_doubled():
    _, t = mark_point(0, '<em><span class="smallcaps">Eighthly</span>,</em> Use', [0] * 5)
    assert t == '<span class="omark">8.</span> <em><span class="smallcaps">Eighthly</span>,</em> Use'


def test_an_italic_word_that_is_no_ordinal():
    assert mark_point(0, "<em>Love</em>, he says", [0] * 5) == (None, "<em>Love</em>, he says")
