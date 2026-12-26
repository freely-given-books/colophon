"""refpass.py: Gill's references in the modern style, each one choice in the TEI."""
import re
import sys
from pathlib import Path

import pytest
from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import refpass  # noqa: E402
import refs  # noqa: E402
import refstyle  # noqa: E402

I = '<hi rend="italic">%s</hi>'


def both(xml, here="Acts"):
    p = etree.fromstring(f'<p xmlns="http://www.tei-c.org/ns/1.0">{xml}</p>')
    printed = "".join(p.itertext())
    log = []
    refpass.style(p, refstyle.Converter(refs.load("kjv"), chains=True, here=here), log)
    assert not log
    assert refstyle.layer_text(p, refstyle.PRINTED) == printed      # the print is never touched
    return refstyle.layer_text(p, refstyle.READING)


@pytest.mark.parametrize("printed, modern", [
    (f"applied, {I % 'John'} xii. 38. {I % 'Rom.'} x. 16. the {I % 'Jews'}", "applied, John 12:38; Rom 10:16; the Jews"),
    (f"in {I % 'Matt.'} xxvi. 3, 57. and xxvii. 1. {I % 'Mark'} xiv. 53. and xv. 1.", "in Matthew 26:3, 57 and 27:1; Mark 14:53 and 15:1."),
    ("are described, ꝟ. 1, 2, 3. the numerous increase", "are described, vv. 1, 2, 3; the numerous increase"),
    ("see the note on ch. iii. 4. 2 " + I % "Kings" + " xix. 35.", "see the note on ch. 3:4; 2 Kgs 19:35."),
    (f"see {I % 'Is.'} xii. 3. {I % 'John'} vii. 38. and so", "see Isa 12:3; John 7:38, and so"),
    (f"teachers, {I % 'Jude'}, ver. 14. who", "teachers, Jude 14, who"),
    ("in 1 " + I % "Maccab." + " xii. 20, 21. it is", "in 1 Macc 12:20, 21; it is"),
    ("appears by the cxixth " + I % "Psalm" + ", and the iid list; both the first", "appears by the 119th Psalm, and the iid list; both the first"),
    ("Phormio, Act. 4. Sc. 4. introit; Equites, Act. 1. \u017fc. 3. p. 307. &amp; Act. 4. Sc. 1.", "Phormio, Act. 4. Sc. 4. introit; Equites, Act. 1. \u017fc. 3. p. 307. & Act. 4. Sc. 1."),
    ("Hecyra, Act 3. Scen. 4. and Acts iii. 4.", "Hecyra, Act 3. Scen. 4. and Acts 3:4."),
    (f"or Christ, {I % 'chap.'} iv. 13. and viii. 10. the means", "or Christ, ch. 4:13 and 8:10; the means"),
    (f"see {I % 'chap.'} xvi. 24.", "see ch. 16:24."),
    (f"{I % 'the offspring of David, Rev.'} v. 5. and", "the offspring of David, Rev 5:5, and"),
    (f"half tribe of {I % 'Manasseh, Deut'}. iii. 12, 13. and being", "half tribe of Manasseh, Deut 3:12, 13, and being"),
    (f"a type of Christ, {I % 'Gen'}.xlix.10. {I % 'John'} iii. 26.", "a type of Christ, Gen 49:10; John 3:26."),
    (f"to {I % 'chap.'}v. 1. from", "to ch. 5:1 from"),
    ("out of prison, see ch xxxvii. 2. and xli. 46. but", "out of prison, see ch. 37:2 and 41:46, but"),
    (f"his sister, ch, xxx. 1. giving", "his sister, ch. 30:1, giving"),
    (f"see 2 {I % 'Sam.'} viii. 1 {I % 'Kings'} iv. 24. which", "see 2 Sam 8; 1 Kgs 4:24, which"),
    (f"as in 1 {I % 'Cor.'} xv. 1 {I % 'Thess.'} iv. the righteous", "as in 1 Corinthians 15; 1 Thess 4; the righteous"),
])
def test_both_layers(printed, modern):
    assert both(printed) == modern


def test_heading():
    t = etree.fromstring('<text xmlns="http://www.tei-c.org/ns/1.0"><div><head>CHAP. LIII.</head></div></text>')
    refpass.apply(t, {"chains": True, "here": "Isaiah"})
    assert refstyle.layer_text(t, refstyle.READING) == "Chapter 53" and refstyle.layer_text(t, refstyle.PRINTED) == "CHAP. LIII."


@pytest.mark.parametrize("printed, modern", [("PSALM XC.", "Psalm 90"), ("PSAL. LXXIV.", "Psalm 74"), ("PSALM I,", "Psalm 1")])
def test_psalm_heading(printed, modern):
    t = etree.fromstring(f'<text xmlns="http://www.tei-c.org/ns/1.0"><div><head>{printed}</head></div></text>')
    refpass.apply(t, {"chains": True, "here": "Psalms"})
    assert refstyle.layer_text(t, refstyle.READING) == modern and refstyle.layer_text(t, refstyle.PRINTED) == printed
