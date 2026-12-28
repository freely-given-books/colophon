#!/usr/bin/env python3
"""
Rules every book keeps: lessons from CLAUDE.md and the editor's standing
decisions, as checks. verify.py runs them as its step [6]; each returns the
places that break it (empty: kept).

  spelling_archaisms  colophon lesson 5: grammatical archaisms (hath, thou,
                      -eth) are not spellings; spelling.py never modernizes
                      them, only the editor does (reg[@type="grammar"])
  god_capitalized     the editor's rule (2026-11-01): God is always
                      capitalized; the machine never lowercases a printed
                      "God" (the editor may, for a false god)
  holy_name_capitalized  the editor's rule (2026-11-13): the divine name
                      "Holy Ghost" / "Holy Spirit" keeps its capital in the
                      reading text (a book's noun list lowercases "holy");
                      "holy" after his/thy/that/my/our/your/her/and is the
                      KJV's adjective (his holy Spirit) and stays as printed
  sweep_clean         books lesson 3 (thin spaces keyed as full ones) and
                      colophon lesson 12 (#emph[..]; swallows the ";"):
                      sweep.py's spacing and semicolon hits in chapters/typ
  quotes_curled       colophon lesson 15: no closing quotation mark set as
                      an opening one (a straight ' inside a single quotation
                      closes it), in the ebook's text and, when pdftotext is
                      installed, in the compiled chapters
  note_references     a note that cites another ("see note 89 above") names
                      it by the book's own number: print and ebook number the
                      notes through the book (2026-12-17: Wyclif's and Hus's
                      On Simony cited notes by their number in the chapter,
                      or by the Czech editor's, and pointed at the wrong ones)

  python3 rules.py BOOK_DIR      the book rules on their own
"""

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from lxml import etree  # noqa: E402

import layout  # noqa: E402
import sweep  # noqa: E402
from teitok import T  # noqa: E402

# a word, then an opening quotation mark where a closing one belongs
WRONG_CLOSE = re.compile(r"\w[‘“](?=[\s,.;:!?)\]]|$)", re.M)


def context(text, m, before=40, after=25):
    return "…" + " ".join(text[max(0, m.start() - before):m.end() + after].split()) + "…"


# breaks of a rule kept until a signed book that relies on them is revised
# (changing them rewrites its TEI): entry -> why
KNOWN = {}


def spelling_archaisms():
    import spelling
    from teibuild.decisions import ARCHAIC
    out = []
    for table in ("MANUAL", "NAMES"):
        for k, v in getattr(spelling, table).items():
            word = k.lower()
            if word in KNOWN:
                continue
            if word in ARCHAIC and v.lower() != word:
                out.append(f"spelling.{table}: {k} -> {v} (a grammatical archaism)")
            elif word.endswith("eth") and v.lower().endswith("s"):
                # -eth made -s (approueth -> approves) is grammar; moneth ->
                # month is spelling
                out.append(f"spelling.{table}: {k} -> {v} (an archaic ending)")
    return out


def god_capitalized(tei):
    out = []
    for choice in etree.parse(str(tei)).getroot().iter(T + "choice"):
        orig = choice.find(T + "orig")
        if orig is None or not re.search(r"\bG(?:od|OD)\b", "".join(orig.itertext())):
            continue
        for reg in choice.findall(T + "reg"):
            if reg.get("resp") == "#auto" and re.search(r"\bgod\b", "".join(reg.itertext())):
                out.append(f"the machine lowercases a printed God: "
                           f"{''.join(orig.itertext())!r} -> {''.join(reg.itertext())!r}")
    return out


# "holy" lowercased in the divine name, not as the adjective after a possessive, "that", "this"
# or "and", nor in "holy Father, holy Son, holy Spirit" (Gill on Joshua 24:19)
HOLY_NAME = re.compile(r"(?<!\b[Hh]is )(?<!\b[Tt]hy )(?<!\b[Tt]hat )(?<!\b[Tt]his )(?<!\b[Mm]y )(?<!\b[Oo]ur )"
                       r"(?<!\b[Yy]our )(?<!\b[Hh]er )(?<!\band )(?<!\bholy Son, )\bholy (?:Ghost\b|Spirit\b)|\bholy Ghost\b")


def holy_name_capitalized(book):
    out = []
    for f in sorted((book / "chapters" / "typ").rglob("*.typ")):
        flat = sweep.prose(f.read_text(encoding="utf-8"))
        for m in HOLY_NAME.finditer(flat):
            out.append(f"{f.relative_to(book)}: {context(flat, m)}")
    return out


def sweep_clean(book):
    kinds = {k: re.compile(p) for k, p in sweep.CHECKS if k in ("spacing", "semicolon")}
    out = []
    for f in sorted((book / "chapters" / "typ").rglob("*.typ")):
        flat = sweep.prose(f.read_text(encoding="utf-8"))
        for kind, pat in kinds.items():
            for m in pat.finditer(flat):
                out.append(f"{f.relative_to(book)}: {kind} {context(flat, m)}")
    return out


def quotes_curled(tei, pdf=None):
    out = []
    with tempfile.TemporaryDirectory(prefix="fgb-rules-") as t:
        html = Path(t) / "book.html"
        r = subprocess.run([sys.executable, str(HERE / "tei_to_html.py"), str(tei), str(html)],
                           capture_output=True, text=True)
        if r.returncode:
            return [f"tei_to_html.py failed: {(r.stdout + r.stderr)[-500:]}"]
        text = re.sub(r"<[^>]+>", "", html.read_text(encoding="utf-8"))
        out += [f"ebook: closing quote set as opening {context(text, m)}"
                for m in WRONG_CLOSE.finditer(text)]
    if pdf is not None and Path(pdf).exists() and shutil.which("pdftotext"):
        text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"],
                              capture_output=True, text=True).stdout
        out += [f"print: closing quote set as opening {context(text, m)}"
                for m in WRONG_CLOSE.finditer(text)]
    return out


# "note 89", "notes 12", "note 256 above"; the number and, if given, which way
NOTE_REF = re.compile(r"\b[Nn]otes? (\d+)(?: (above|below)\b)?")
# a numbered note; one with a mark of its own (#footnote(numbering: ...)) takes no number
FOOTNOTE = re.compile(r"#footnote\[")
INCLUDE = re.compile(r'^[ \t]*#include\s+"([^"]+)"', re.M)
# words that say nothing of what a note is about
COMMON = set("""about above after again against also another because before being below
between chapter compare edition editors following further gives itself letter likewise
notes other print printed reading source their there these those though through under
where which while within without words would""".split())


def _closing(text, i):
    """The index just past the ] closing the [ before i."""
    depth = 1
    while depth and i < len(text):
        depth += (text[i] == "[") - (text[i] == "]")
        i += 1
    return i


def _topic(text):
    """The words a passage is about: names (a capital inside a sentence), and words
    of seven letters or more, these by their first six letters (presented,
    presents; provision, provisione)."""
    words = set()
    text = re.sub(r"#\w+", " ", text)
    for m in re.finditer(r"[^\W\d_][\w’'-]*", text):
        w = m.group().rstrip("’'s").rstrip("’'")
        low = w.lower()
        if low in COMMON:
            continue
        if len(w) >= 7:
            words.add(low[:6])
        elif w[:1].isupper() and len(w) > 2 and \
                not re.search(r"(^|[.!?:;“‘\[(]|\n\n)\s*$", text[max(0, m.start() - 4):m.start()]):
            words.add(low)
    return words


def note_references(book):
    """Each print file's notes, numbered as it sets them; a note citing "note N"
    must name one that exists, on the side it says (above, below), and about
    the same thing (a name or longer word in common with N or the text it
    hangs on). A note of another book ("Orat. ii. 70, note 1") is not ours to
    number: the book's editorial.py names such works in OUTSIDE_NOTES, a list of
    regexes looked for from 80 characters before the
    citation to 40 after it."""
    cfg = layout.settings(Path(book) / "source" / "editorial.py")
    outside = [re.compile(p) for p in cfg.get("OUTSIDE_NOTES", ())]
    out = []
    for pf in sorted(Path(book).glob("*.typ")):
        notes = []   # (file, number, the text it hangs on, the note)
        for inc in INCLUDE.findall(pf.read_text(encoding="utf-8")):
            f = (pf.parent / inc).resolve()
            if not f.exists():
                continue
            text = f.read_text(encoding="utf-8")
            end = 0
            for m in FOOTNOTE.finditer(text):
                # the text it hangs on: back to the note before, at most 300 characters
                before = text[max(end, m.start() - 300):m.start()]
                end = _closing(text, m.end())
                notes.append((f, len(notes) + 1, before, text[m.end():end - 1]))
        # a word in many of the book's notes (the source's editor, "Latin") says
        # nothing of which note is meant
        topics = [_topic(body + " " + before[-150:]) for _, _, before, body in notes]
        seen = {}
        for words in topics:
            for w in words:
                seen[w] = seen.get(w, 0) + 1
        often = {w for w, c in seen.items() if c > max(3, len(notes) // 10)}
        for f, n, before, body in notes:
            for m in NOTE_REF.finditer(body):
                k, way = int(m.group(1)), m.group(2)
                near = body[max(0, m.start() - 80):m.end() + 40]
                if any(p.search(near) for p in outside):
                    continue
                where = f"{pf.name}: note {n} ({f.name}) cites note {k}"
                if not 1 <= k <= len(notes) or k == n:
                    out.append(f"{where}, but the book's notes run 1-{len(notes)}"
                               if k != n else f"{where}, itself")
                    continue
                if (way == "above" and k > n) or (way == "below" and k < n):
                    out.append(f"{where} {way}, but it is {'below' if k > n else 'above'}")
                    continue
                t_body = notes[k - 1][3]
                if not (topics[n - 1] & topics[k - 1]) - often:
                    out.append(f"{where}, which shares nothing with it: "
                               f"“{' '.join(t_body.split())[:60]}”")
    return out


def book_rules(book, tei, pdf=None):
    """[(rule, problems)] for one book."""
    return [("spelling_archaisms", spelling_archaisms()),
            ("god_capitalized", god_capitalized(tei)),
            ("holy_name_capitalized", holy_name_capitalized(book)),
            ("sweep_clean", sweep_clean(book)),
            ("quotes_curled", quotes_curled(tei, pdf)),
            ("note_references", note_references(book))]


if __name__ == "__main__":
    book = Path(sys.argv[1])
    tei = next((book / "source").glob("*.tei.xml"))
    bad = False
    for rule, problems in book_rules(book, tei):
        print(f"{rule}: {'kept' if not problems else f'{len(problems)} problem(s)'}")
        for p in problems[:20]:
            print("    " + p)
        bad |= bool(problems)
    sys.exit(1 if bad else 0)
