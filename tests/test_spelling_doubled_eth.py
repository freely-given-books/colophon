"""-eth/-est after a doubled consonant: "committeth" is right as printed ("commiteth" is not a word);
a doubled consonant where the modern root ends in e is still Early Modern ("commeth" -> "cometh")."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import spelling  # noqa: E402
from spelling import modernize_word_lower  # noqa: E402


@pytest.fixture(autouse=True)
def _on(monkeypatch):
    monkeypatch.setattr(spelling, "KEEP_DOUBLED_ETH", True)


@pytest.mark.parametrize("word", [
    "committeth", "blotteth", "shutteth", "stirreth", "beginneth", "beginnest", "forgetteth", "admitteth",
    "deferreth", "excelleth", "compelleth", "apparelleth", "sitteth", "runneth", "calleth", "confesseth",
    "dreadfullest", "untie", "joses", "proselytess",
])
def test_kept(word):
    assert modernize_word_lower(word) == word


@pytest.mark.parametrize("printed, modern", [
    ("commeth", "cometh"), ("becommeth", "becometh"), ("yeeldeth", "yieldeth"),
    ("loueth", "loveth"), ("generall", "general"),
    ("cruellest", "cruelest"), ("loyallest", "loyalest"),
])
def test_still_modernized(printed, modern):
    assert modernize_word_lower(printed) == modern


def test_off_by_default_for_released_books(monkeypatch):
    monkeypatch.setattr(spelling, "KEEP_DOUBLED_ETH", False)
    assert modernize_word_lower("committeth") == "commiteth"
