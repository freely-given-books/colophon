"""refstyle.py reads a reference the print set with a bare space or with its verse
straight before a note: "1 Sam 14 27." and "1 Cor 7.30#footnote[...]" (Watson, 1663).

  uv run --project colophon --group dev pytest colophon/tests
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import refs  # noqa: E402
import refstyle  # noqa: E402

CONV = refstyle.Converter(refs.load("kjv"))


def test_bare_space_before_the_verse():
    assert "1 Sam 14:27." in CONV.line("his eyes were enlightened, 1 Sam 14 27. Why", "t")
    assert "Ps 37:8." in CONV.line("puts us upon sin, Ps 37 8. Fret not", "t")


def test_verse_before_a_note():
    out = CONV.line("as if we loved not, 1 Cor 7.30#footnote[Non jubet.]", "t")
    assert "1 Cor 7:30#footnote[Non jubet.]" in out


def test_numbers_in_prose_stay():
    # a number after the chapter is a verse only before a stop, comma or note
    for s in ("read Ps 23 5 times over", "Gen 1 and 2 tell it", "Ps 119 9 ways"):
        assert ":" not in CONV.line(s, "t")


def test_further_chapters_without_a_book_to_check():
    # "ch." of a book named earlier, and the Apocrypha: the second chapter's numerals follow the first's
    conv = refstyle.Converter(refs.load("kjv"), chains=True)
    assert "ch. 1:1, 28 and 8:3, 5" in conv.line("jealousy, and others, ch. i. 1, 28. and viii. 3, 5. So Daniel", "t")
    assert "1 Macc 1:1 and 8:5" in conv.line("called king of Cittim, 1 Macc. i. 1. and viii. 5. so", "t")
    assert "1 Macc 1:1 and 5:7" in conv.line("see 1 Macc. i. 1. and v. 7. so", "t")
    # whole chapters one after another, without "and"
    assert "ch. 37, 38, 39" in conv.line("of which in ch. xxxvii. xxxviii. xxxix. In this chapter", "t")
    assert "xii" not in conv.line("see ch. xi. xii. and xiii. of this", "t")


def test_one_heading_over_several_chapters():
    assert refstyle.chapters_head("CHAP. XVIII, XIX, XX, XXI.") == "18–21"
    assert refstyle.chapters_head("CHAP. IX. and X.") == "9–10"
    assert refstyle.chapters_head("CHAP. IX.") is None
    assert refstyle.chapters_head("CHAP. IX. and XII.") is None
