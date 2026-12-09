"""The -nesse -> -ness rule must not cut the e off Latin and names ("subesse" -> "subess")."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from spelling import modernize_word_lower  # noqa: E402


@pytest.mark.parametrize("word", [
    "subesse", "necesse", "prodesse", "adesse", "placuisse", "timuisse", "tenuisse",
    "manasse", "colosse", "naturale", "bannes",
])
def test_latin_and_names_kept(word):
    assert modernize_word_lower(word) == word


@pytest.mark.parametrize("printed, modern", [
    ("goodnesse", "goodness"), ("carelesse", "careless"), ("confesse", "confess"),
    ("distresse", "distress"), ("kisse", "kiss"), ("godlinesse", "godliness"),
])
def test_english_sse_still_modernized(printed, modern):
    assert modernize_word_lower(printed) == modern
