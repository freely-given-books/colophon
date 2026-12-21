"""Two-column print (Gill): furniture between the blocks, and words broken
at a line-end hyphen over a column or a page."""
import sys
from pathlib import Path

from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import layout  # noqa: E402
from teitok import tokenize  # noqa: E402
from teibuild import decisions, words as tw  # noqa: E402

NS = 'xmlns="http://www.tei-c.org/ns/1.0"'
HY = '<g ref="char:EOLhyphen"/>'


def words(xml):
    p = etree.fromstring(f"<p {NS}>{xml}</p>")
    return [t for t in tokenize(p, {"macron": 0, "gap": 0}) if t.kind == "word"]


def test_sections_leave_out_loose_furniture():
    div = etree.fromstring(f'<div {NS}><pb n="1"/><fw type="head">626 III. JOHN.</fw>'
                           '<head>Jude</head><p>That</p></div>')
    assert [etree.QName(e).localname for e in layout.sections(div)] == ["p"]


def test_column_break_inside_a_word_keeps_one_word():
    ws = words(f'in hu{HY}<cb n="2"/>mility, and')
    assert ["".join(x for x in w.pieces if isinstance(x, str)) for w in ws] == \
        ["in", "humility", "and"]


def test_running_quote_mark_inside_a_word_keeps_one_word():
    ws = words(f'shall al{HY}<fw type="quote">“</fw>ways be')
    assert ["".join(x for x in w.pieces if isinstance(x, str)) for w in ws] == \
        ["shall", "always", "be"]
    tw.word_strings(ws[1])
    assert (ws[1].orig, ws[1].expanded) == ("always", "always")


def test_column_break_between_words_still_splits():
    assert len(words('in<cb n="2"/>humility')) == 2


def test_word_broken_over_a_page_is_no_decision():
    ws = words(f'keep{HY}<fw type="catch">ing</fw><pb n="2"/><cb n="1"/>ing of')
    for w in ws:
        w.reg = "".join(x for x in w.pieces if isinstance(x, str))
    keep, ing = ws[0], ws[1]
    assert decisions.broken_word([keep, ing], ["keeping"])
    assert not decisions.broken_word([keep, ing], ["keepings"])
    assert not decisions.broken_word([ing, keep], ["ingkeep"])
