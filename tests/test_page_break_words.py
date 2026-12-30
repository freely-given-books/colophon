"""A <pb/> with letters on both sides: two words in a TCP text, one word broken
over the page in a ThML text (Augustine: "cha<pb/>ritatem" had become "cha ritatem")."""
import sys
from pathlib import Path

import pytest
from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from teitok import tokenize  # noqa: E402
from teibuild import decisions, machine, settings as S  # noqa: E402

NS = 'xmlns="http://www.tei-c.org/ns/1.0"'


def spaces(xml):
    toks = tokenize(etree.fromstring(f"<p {NS}>{xml}</p>"), {"macron": 0, "gap": 0})
    machine.page_break_spaces(toks)

    def count(ts):
        return sum((t.kind == "spacing") + count(t.children or []) for t in ts)
    return count(toks)


@pytest.mark.parametrize("kind, setting, want", [
    ("tcp", None, 1), ("thml", None, 0), ("tcp", True, 0), ("thml", False, 1)])
def test_letters_on_both_sides(monkeypatch, kind, setting, want):
    monkeypatch.setattr(S, "SOURCE_KIND", kind)
    monkeypatch.setattr(S, "PAGE_BREAK_IN_WORDS", setting)
    assert spaces('contra cha<pb n="2014"/>ritatem et') == want


@pytest.mark.parametrize("kind", ["tcp", "thml"])
def test_after_a_stop_the_next_word_is_another(monkeypatch, kind):
    monkeypatch.setattr(S, "SOURCE_KIND", kind)
    assert spaces('amas me?<pb n="2015"/>Et ille') == 1
    assert spaces('amas me? <pb n="2015"/>Et ille') == 0


def test_the_whole_word_in_the_review_is_no_decision(monkeypatch):
    def halves(kind):
        monkeypatch.setattr(S, "SOURCE_KIND", kind)
        monkeypatch.setattr(S, "MODERNIZE", False)
        toks = tokenize(etree.fromstring(f'<p {NS}>contra cha<pb n="2014"/>ritatem et</p>'), {"macron": 0, "gap": 0})
        machine.compute_auto(toks)
        return [t for t in toks if t.kind == "word"][1:3]
    assert decisions.broken_word(halves("thml"), ["charitatem"])
    assert not decisions.broken_word(halves("thml"), ["caritatem"])
    assert not decisions.broken_word(halves("tcp"), ["charitatem"])
