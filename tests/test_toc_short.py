"""EPUB["toc_short"]: a heading's data-toc (the layout file's short title) names it in the contents."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import tei_epub  # noqa: E402


def test_heading_ids_prefers_data_toc():
    body, heads = tei_epub.heading_ids(
        '<h3 data-toc="Chapter XII: Rash Anger">Chapter XII</h3><h3>Plain</h3>', "p")
    assert [t for _, _, t in heads] == ["Chapter XII: Rash Anger", "Plain"]
    assert ">Chapter XII</h3>" in body          # the heading itself unchanged
