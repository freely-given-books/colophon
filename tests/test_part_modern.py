"""A layout file's "part_modern": the Modern English edition's own part title in its ebook."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tei_epub import own_part_title  # noqa: E402

PAGE = ['<section id="part-iii" class="part" data-modern="Part III: The Spirit &amp; the Son">',
        "<h2>Part III: The Ghost</h2>", "</section>"]


def test_modern_takes_its_own_title():
    head, lines = own_part_title("Part III: The Ghost", PAGE, True)
    assert head == "Part III: The Spirit & the Son"
    assert lines == ['<section id="part-iii" class="part">', "<h2>Part III: The Spirit &amp; the Son</h2>", "</section>"]


def test_classic_keeps_its_title():
    head, lines = own_part_title("Part III: The Ghost", PAGE, False)
    assert head == "Part III: The Ghost"
    assert lines == ['<section id="part-iii" class="part">', "<h2>Part III: The Ghost</h2>", "</section>"]


def test_a_part_page_without_one_is_untouched():
    page = ['<section id="p" class="part">', "<h2>P</h2>", "</section>"]
    assert own_part_title("P", page, True) == ("P", page)
