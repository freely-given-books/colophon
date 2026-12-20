"""Page-fit faults on a rendered PDF (print_check.page_layout_faults): a heading left at a
page's foot, a chapter ending on a few lines.

  uv run --project colophon --group dev pytest colophon/tests
"""

import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import typst  # noqa: E402
import print_check  # noqa: E402

# the checks read the rendered PDF with poppler's pdftohtml (not on every CI machine)
pytestmark = pytest.mark.skipif(shutil.which("pdftohtml") is None, reason="needs poppler's pdftohtml")

PARA = "This is an ordinary line of the book's text, long enough to fill the measure well. " * 3


def pdf(tmp_path, body):
    src = tmp_path / "t.typ"
    src.write_text('#set page(width: 5.5in, height: 8.5in, margin: 0.8in)\n'
                   '#set text(size: 11pt)\n'
                   '#show heading.where(level: 1): it => { pagebreak(weak: true); '
                   'align(center, text(size: 16pt, it.body)) }\n'
                   '#show heading.where(level: 2): it => block(text(weight: "bold", it.body))\n'
                   + body)
    out = tmp_path / "t.pdf"
    typst.compile(str(src), output=str(out))
    return out


def test_heading_at_foot(tmp_path):
    # chapter I fills its first page and leaves a level-2 heading at the very foot
    paras = "\n\n".join([PARA] * 7)
    f = pdf(tmp_path, f"= Chapter I\n\n{paras}\n\n#v(1fr)\n== A Heading Here\n#pagebreak()\n{PARA}\n\n= Chapter II\n\n{PARA}\n")
    faults = print_check.page_layout_faults(f)
    assert any("foot of page 1" in x and "A Heading Here" in x for x in faults), faults


def test_short_chapter_ending(tmp_path):
    paras = "\n\n".join([PARA] * 8)     # 31 lines on page 1, 3 on page 2
    f = pdf(tmp_path, f"= Chapter I\n\n{paras}\n\nAnd a last short line.\n\n= Chapter II\n\n{PARA}\n")
    faults = print_check.page_layout_faults(f)
    assert any(x.startswith("a chapter ends on page") for x in faults), faults


def test_short_last_chapter_ending(tmp_path):
    # the book's last chapter has no chapter after it: its last page is still checked
    # (Rutherford's Letters, 2026-12-19: Volume II ended on two lines and a footnote)
    paras = "\n\n".join([PARA] * 8)     # 31 lines on page 2, 3 on page 3
    f = pdf(tmp_path, f"= Chapter I\n\n{PARA}\n\n= Chapter II\n\n{paras}\n\nAnd a last short line.\n")
    faults = print_check.page_layout_faults(f)
    assert "a chapter ends on page 3 with 3 line(s)" in faults, faults


def test_short_ending_before_a_larger_title(tmp_path):
    # a preface opened by a larger title than the chapters' (the Letters: a 33pt file title
    # over 20pt letter heads) ends on a line or two; the page carries a running head
    paras = "\n\n".join([PARA] * 7)
    head = '#set page(header: context if counter(page).get().first() > 1 [#text(size: 8pt)[Running head]])\n'
    big = '#align(center, text(size: 24pt)[Ad Lectorem])\n'
    f = pdf(tmp_path, f"{head}#align(center, text(size: 24pt)[The Preface])\n\n{paras}\n\nA last line.\n#pagebreak()\n"
                      f"{big}\n{PARA}\n\n= Chapter I\n\n{PARA}\n\n= Chapter II\n\n{PARA}\n\n= Chapter III\n\n{PARA}\n")
    faults = print_check.page_layout_faults(f)
    assert any(x.startswith("a chapter ends on page 2 with") for x in faults), faults


def test_full_last_page(tmp_path):
    paras = "\n\n".join([PARA] * 4)
    f = pdf(tmp_path, f"= Chapter I\n\n{PARA}\n\n= Chapter II\n\n{paras}\n")
    assert print_check.page_layout_faults(f) == []


def test_clean_pages(tmp_path):
    f = pdf(tmp_path, f"= Chapter I\n\n{PARA}\n\n= Chapter II\n\n{PARA}\n")
    assert print_check.page_layout_faults(f) == []


ROW = "Christ died for all and every one of them, elect and reprobate, as they say."


def test_parallel_table_is_not_a_broken_note(tmp_path):
    # Owen's antithesis: a two-column table set small, centred heads over rows numbered
    # "1.", run over a page; the heads at a page's foot are no note's last words
    rows = ", ".join(f"[{i}. {ROW}], [{i}. {ROW}]" for i in range(1, 13))
    table = ('#text(size: 0.9em)[#grid(columns: (1fr, 1fr), column-gutter: 1.2em,'
             ' align(center)[Universalists.], align(center)[Scriptural Redemption.])]\n'
             f'#text(size: 0.9em)[#grid(columns: (1fr, 1fr), column-gutter: 1.2em, row-gutter: 0.75em, {rows})]\n')
    paras = "\n\n".join([PARA] * 8)     # the table starts low on page 1 and runs over
    f = pdf(tmp_path, f"{paras}\n\n{table}")
    assert print_check.split_footnotes(f) == []


def test_broken_note_still_found(tmp_path):
    long_note = " ".join(["A long note that runs on and on over the foot of its page."] * 14)
    paras = "\n\n".join([PARA] * 7)
    f = pdf(tmp_path, f"{paras} Marked here.#footnote[{long_note}] And more.\n\n{PARA}\n\n"
                      f"Second.#footnote[A short note.]\n\n{PARA}\n")
    assert print_check.split_footnotes(f), "a note broken over a page is still reported"


def boxes(monkeypatch, pages):
    """Word boxes as words_of gives them: (text, x0, y0, x1, y1)."""
    monkeypatch.setattr(print_check, "words_of", lambda pdf: pages)


def body_line(y, *words, x=40.0):
    out = []
    for w in words:
        out.append((w, x, y, x + 6 * len(w), y + 10))
        x += 6 * len(w) + 3
    return out


def note_line(y, *words):
    return [(w, 40.0 + 20 * j, y, 56.0 + 20 * j, y + 7) for j, w in enumerate(words)]


def test_marker_opening_a_low_line_above_its_note(monkeypatch):
    # The Sabbath's Sanctification p. 15: "the1" opens a line in the page's lower part,
    # its note under it; p. 16 holds "(1 Cor 14:15", a reference, not the marker
    p15 = [body_line(60 + 12 * r, "plain", "words", "of", "the", "text") for r in range(20)]
    p15 += [body_line(320, "the1", "mind", "be", "fixed"), note_line(400, "1", "Of", "people's", "uttering")]
    p16 = [body_line(60 + 12 * r, "plain", "words", "of", "the", "text") for r in range(20)]
    p16 += [body_line(320, "pray", "(1", "Cor", "14:15)")]
    boxes(monkeypatch, [p15, p16])
    assert print_check.stray_footnotes("x.pdf") == []


def test_marker_on_the_next_page_still_found(monkeypatch):
    p1 = [body_line(60 + 12 * r, "plain", "words", "of", "the", "text") for r in range(20)]
    p1 += [note_line(400, "1", "A", "note", "here")]
    p2 = [body_line(60 + 12 * r, "plain", "words", "of", "the", "text") for r in range(20)]
    p2 += [body_line(100, "carried", "over1", "here")]
    boxes(monkeypatch, [p1, p2])
    assert print_check.stray_footnotes("x.pdf") == [("1", 1, 2)]


def inset_line(y, *words):
    return [(w, 52.0 + 20 * j, y, 68.0 + 20 * j, y + 7) for j, w in enumerate(words)]


def test_small_inset_text_in_the_body_is_not_a_note(monkeypatch):
    # A Day of Sacred Rest p. 179: Exercitation IV's argument (D-019), set small and inset,
    # low on the page with the text going on under it; its line opening "34:21." is no
    # note's number, and the lines over it no note's end
    p = [body_line(60 + 12 * r, "plain", "words", "of", "the", "text") for r in range(16)]
    p += [inset_line(300, "the", "command", "of", "the", "Sabbath,", "Exod", "31:12,", "13."),
          inset_line(309, "(14)", "Appropriations", "made", "of", "the", "Sabbath"),
          inset_line(318, "34:21.", "New", "additions", "made", "to", "it.", "(16)"),
          inset_line(327, "whole", "matter", "stated,", "Deut", "5:15.", "(18)")]
    p += [body_line(345 + 12 * r, "plain", "words", "of", "the", "text") for r in range(8)]
    boxes(monkeypatch, [p])
    assert print_check.split_footnotes("x.pdf") == []
    assert print_check.stray_footnotes("x.pdf") == []


def test_broken_note_under_the_text_still_found(monkeypatch):
    # the same lines at the page's foot, under the last line of text, are a note's
    p = [body_line(60 + 12 * r, "plain", "words", "of", "the", "text") for r in range(24)]
    p += [note_line(360, "the", "command", "of", "the", "Sabbath,", "Exod"),
          note_line(369, "1", "Another", "note", "begins", "here")]
    boxes(monkeypatch, [p])
    assert print_check.split_footnotes("x.pdf") == [(1, "the command of the Sabbath, Exod")]


def test_a_verse_opening_a_line_is_no_note_number(monkeypatch):
    # A Day of Sacred Rest, Modern p. 211: Exercitation V's argument set small down to the
    # page's foot (a chapter opening, no text under it); a line opening "4:10" (Heb 4:10
    # carried over) is no note's number, and the lines over it no note's end
    # (the type sizes measured over the book: a page of text before it)
    text = [body_line(60 + 12 * r, "plain", "words", "of", "the", "text") for r in range(24)]
    p = [body_line(60 + 12 * r, "plain", "words", "of", "the", "text") for r in range(4)]
    p += [note_line(330 + 9 * r, "and", "its", "rest.", "(18)", "The", "church") for r in range(3)]
    p += [note_line(357, "4:10", "(21)", "This", "further", "proved"),
          note_line(366, "works", "were", "by", "which", "the", "church")]
    boxes(monkeypatch, [text, p])
    assert print_check.split_footnotes("x.pdf") == []
