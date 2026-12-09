"""spelling.py's u/v letterform search: a printed consonant v is never made u,
and the old u/v swaps it is for are still made."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from spelling import modernize_word_lower  # noqa: E402


# printed correctly with v: left alone (Bunyan's Seventh-Day Sabbath, TCP
# A30197, had "loveth" made "loueth"; the search took the root "lov" to "lou")
@pytest.mark.parametrize("word", [
    "loveth", "lovest", "inviteth", "diveth", "divest", "lieve",
    "loved", "liveth", "giveth", "moveth",
])
def test_correct_v_kept(word):
    assert modernize_word_lower(word) == word


# the old spellings the u/v rules and the search are for
@pytest.mark.parametrize("printed, modern", [
    ("loueth", "loveth"),          # u between vowels is v
    ("louest", "lovest"),
    ("loue", "love"),
    ("haue", "have"),
    ("obserue", "observe"),
    ("vnto", "unto"),              # initial v before a consonant is u
    ("vpon", "upon"),
    ("vse", "use"),
    ("vniuersall", "universal"),
    ("bvt", "but"),                # V for U in capitals, found by the search
    ("thov", "thou"),
    ("continve", "continue"),
    ("bouillon", "bouillon"),      # a v the u/v rule made is still searched back
    ("queues", "queues"),
])
def test_old_uv_spellings_fixed(printed, modern):
    assert modernize_word_lower(printed) == modern
