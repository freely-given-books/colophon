"""
Which parts of the TEI go into which chapter file.

A book with only a dedication and numbered chapters needs nothing here: each
of those divisions is one file (dedication.typ, chapter-NN.typ), as before.

Any other book defines LAYOUT in its source/editorial.py: a function taking
the TEI root element and returning a list of files, in reading order:

    {"file": "vol-1/01-serving.typ",      # path under chapters/typ
     "title": "Serving Each Other",        # the edition's heading for the file
     "short": None,                        # optional short (running-head) title
     "short_modern": None,                 # optional: the Modern English edition's own short
                                           # title (EPUB["toc_short"] contents)
     "subtitle": el,                       # optional: a printed head set under
                                           # (or a list of heads, one centred line each:
                                           # Calvin's salutation to Francis I)
                                           # the title, as a centred line
     "subtitle_rend": None,                # "inset": the subtitle is a printed
                                           # summary of the file (Owen's chapter
                                           # arguments), set off as a block indented
                                           # both sides, a size smaller, ragged
                                           # right, not centred
                                           # "smallcaps": a printed title in
                                           # capitals set in small capitals
                                           # (Calvin's chapter titles)
                                           # "strong": a printed chapter title,
                                           # bold in a narrower centred column,
                                           # space after (Watson)
     "part": None,                         # optional: a part heading before this
                                           # file (ebook only; print sets its own)
     "part_modern": None,                  # optional: the Modern English edition's own
                                           # words for it (Owen's "Communion with the
                                           # Holy Spirit" for the Classic's Holy Ghost)
     "epigraph": None,                     # optional: (reference, verse) printed
                                           # elements (heads: Edwards's 1 Pet 1:8 over
                                           # Part I) set as the file's scripture
                                           # epigraph, as an <epigraph> is; or a
                                           # list of such pairs, one epigraph each
                                           # (Spurgeon's Morning, July 12: three texts)
     "epigraph_after": False,              # optional: True sets each epigraph's
                                           # reference after its verse (the verse,
                                           # then "— Joshua 5:12"); with
                                           # TYPST_EPIGRAPH in editorial.py
                                           # ("#text-line[{verse}]\n\n#text-ref[{ref}]":
                                           # the fields in that order, each a block of
                                           # its own, the verse with its printed
                                           # italics) the print sets it with the
                                           # book's own macros
     "kicker": None,                      # optional: the file's place in the
                                           # work's own divisions ("The Fourth
                                           # Treatise · §§. 1–12"), a line under
                                           # its title (ebook; print: <kicker>)
     "parts": [el, el, ...]}               # TEI elements, in order

A part that is a <div> is set with its own heading (DIV_LEVELS gives the
heading level by div type; RUN_IN_DIVS are set as a bold run-in paragraph (RUN_IN_PLAIN: as a plain one)
instead) and everything in it, nested divisions included. Any other element
(a paragraph, an epigraph) is a loose block of a division, set as it stands.
The file title is the edition's, so it lives in the layout, not in the TEI;
a printed head of a division that is not itself a part (a treatise's title,
when its sections are cut into chapters) is left out of the edition.

check() lists text that no part covers, so nothing vanishes silently.
"""

import re
import runpy
import threading
from pathlib import Path

from lxml import etree

NS = "http://www.tei-c.org/ns/1.0"
T = "{%s}" % NS


def local(el):
    return etree.QName(el).localname if isinstance(el.tag, str) else None


# runpy.run_path swaps sys.argv[0] and a sys.modules entry while it runs a
# file (and fails if two runs overlap): a release builds several editions at a
# time (release.py make -j), so every run of a book's settings takes this lock
RUNPY = threading.RLock()


def run_path(path):
    """runpy.run_path(path), one at a time across threads."""
    with RUNPY:
        return runpy.run_path(str(path))


def settings(src_path):
    """The book's editorial.py (next to the TCP or TEI file), as a dict."""
    ed = Path(src_path).parent / "editorial.py"
    return run_path(ed) if ed.exists() else {}


def book_layout(root, cfg):
    """The book's files, or None for the classic dedication/chapter layout."""
    fn = cfg.get("LAYOUT")
    if fn is None:
        return None
    files = fn(root)
    for f in files:
        f.setdefault("short", None)
        f.setdefault("title", None)
        f.setdefault("subtitle", None)
        f.setdefault("subtitle_rend", None)
        f.setdefault("epigraph", None)
    return files


def summary_end(el):
    """Whether el ends a printed summary standing in the text, before the text
    itself (Calvin's chapter synopses): an <argument>, or the last of a run of
    paragraphs set off (p[@rend="inset"]) that opens its division (after its
    heads, or after a printed title standing as its first paragraph: Calvin's
    I.7). The edition sets a little space after it."""
    def block(e):
        return isinstance(e.tag, str) and local(e) not in ("head", "pb", "note")
    nxt = next((e for e in el.itersiblings() if block(e)), None)
    if nxt is None:
        return False
    if local(el) == "argument":
        return True
    def inset(e):
        return local(e) == "p" and e.get("rend") == "inset"
    if not inset(el) or inset(nxt) or local(el.getparent()) != "div":
        return False
    before = [e for e in el.itersiblings(preceding=True) if block(e)][::-1]
    if before and not inset(before[0]):
        before = before[1:]
    return all(inset(e) for e in before)


def epigraphs(f):
    """A file's scripture epigraphs as (reference, verse) pairs: its "epigraph"
    is one pair, or a list of pairs."""
    e = f.get("epigraph")
    if not e:
        return []
    if isinstance(e, list) and isinstance(e[0], (list, tuple)):
        return [tuple(p) for p in e]
    return [tuple(e)]


def epigraph_elements(f):
    """The epigraphs' printed elements in the order the edition sets them
    (each verse before its reference with "epigraph_after")."""
    out = []
    for ref, verse in epigraphs(f):
        out += [verse, ref] if f.get("epigraph_after") else [ref, verse]
    return out


def subtitles(f):
    """A file's subtitle heads as a list (the layout may give one element or several)."""
    s = f.get("subtitle")
    if s is None:
        return []
    return list(s) if isinstance(s, (list, tuple)) else [s]


def div_levels(cfg):
    return dict(cfg.get("DIV_LEVELS", {})), set(cfg.get("RUN_IN_DIVS", ()))


def words(el):
    return len("".join(el.itertext()).split())


def check(root, files, cfg):
    """Text-bearing elements of <text> outside every part (and outside
    SKIP_DIVISIONS): [(element, words)]. Heads of divisions that contain
    parts are the edition's to replace, and are not counted."""
    skip = set(cfg.get("SKIP_DIVISIONS", ()))
    # SKIP_BLOCKS(root): loose blocks this edition leaves out (kept in the
    # TEI as printed), e.g. most of a long dedication
    skip_blocks = set(cfg["SKIP_BLOCKS"](root)) if cfg.get("SKIP_BLOCKS") else set()
    covered = set()
    for f in files:
        for p in f["parts"] + subtitles(f) \
                + epigraph_elements(f):
            covered.add(p)
    missing = []

    def walk(el):
        for c in el:
            if not isinstance(c.tag, str):
                continue
            n = local(c)
            if c in covered or c in skip_blocks:
                continue
            if n in skip:
                continue
            if n == "div":
                if c.get("type") in skip:
                    continue
                walk(c)
            elif n in ("head", "pb", "milestone", "fw", "lb"):
                continue
            elif n in ("front", "body", "back", "group", "text", "floatingText"):
                walk(c)
            elif words(c):
                missing.append((c, words(c)))
    text = root.find(f".//{T}text")
    walk(text)
    return missing


_VERSE = {}


def verse_division(el):
    """Is el's division (el itself, if it is a div) a section made of verse,
    such as a verse preface? Its stanzas are then the text itself, set as
    plain stanzas, not as quotations standing out from prose."""
    div = el if local(el) == "div" else next(el.iterancestors(T + "div"), None)
    if div is None:
        return False
    if div not in _VERSE:
        total = words(div) - sum(words(h) for h in div.findall(T + "head"))
        verse = sum(words(x) for x in div.iter(T + "l"))
        _VERSE[div] = bool(total) and verse / total >= 0.8
    return _VERSE[div]


# a valediction that ends in the signer's name in capitals: "... Devotion. THOMAS WATSON."
SIGNATURE_NAME = re.compile(r"^(.*?[.,;:])\s+([A-Z][A-Z.'’]+(?:\s+[A-Z][A-Z.'’]+)*\.?)$", re.S)
# a valediction signed by several, their names in initials ("Your Servants in the Gospel,
# T. Prince, W. Cooper."): with SIGNATURE_NAME_LINE the valediction and each name a line
SIGNATORIES = re.compile(r"^(.*?,)\s+((?:[A-Z]\.\s*)+[A-Z][a-z]+(?:,\s+(?:[A-Z]\.\s*)+[A-Z][a-z]+)+\.?)$", re.S)


def signature_lines(t, settings):
    """A signature's lines in the edition: one, or with SIGNATURE_NAME_LINE several signatories
    in one signed line set a line each (the names keep their commas)."""
    if not (settings or {}).get("SIGNATURE_NAME_LINE"):
        return [t]
    m = SIGNATORIES.match(t)
    if not m:
        return [t]
    names = re.split(r"(?<=,)\s+", m.group(2))
    return [m.group(1)] + names


def closer_lines(closer, layer="reg"):
    """A closer with a place and date (dateline) or several signatories (a
    list in signed), as one block per line: in the edition the signatories,
    one to a line, then the dateline; in the orig layer as printed. None for
    any other closer (a single signature is set as before)."""
    signed = closer.find(T + "signed")
    lst = signed.find(T + "list") if signed is not None else None
    dates = closer.findall(T + "dateline")
    if lst is None and not dates or \
            any(local(c) not in ("dateline", "signed") for c in closer if local(c)) or \
            (lst is not None and any(local(c) not in ("list",) for c in signed if local(c))):
        return None
    names = lst.findall(T + "item") if lst is not None else \
        ([signed] if signed is not None else [])
    if layer == "reg":
        return names + dates
    return [c for c in closer.iter(T + "dateline", T + "item", T + "signed")
            if c in names or c in dates]


def top_divs(root):
    """Direct <div> children of front, body and back, in order: the numbering
    quod.lib.umich.edu uses in its 1:N URLs (1-based)."""
    text = root.find(f".//{T}text")
    out = []
    for part in ("front", "body", "back"):
        el = text.find(T + part)
        if el is not None:
            out += el.findall(T + "div")
    return out


def sections(div, first=1, last=None):
    """Parts for a run of a division's sub-divisions, cut by ordinal position
    (1-based, inclusive): the sub-divisions, any loose blocks between them,
    and, when the run starts at the first one, whatever stands before it
    (e.g. a scripture epigraph). The division's own head is not included."""
    out, seen = [], 0
    for c in div:
        if not isinstance(c.tag, str):
            continue
        n = local(c)
        # page furniture standing loose between the blocks (a catchword's <fw>,
        # a milestone) is no part: it carries no reading text (check() skips it too)
        if n in ("head", "pb", "milestone", "fw", "lb"):
            continue
        if n == "div":
            seen += 1
            if first <= seen and (last is None or seen <= last):
                out.append(c)
        elif seen == 0:
            if first == 1:
                out.append(c)
        elif first <= seen and (last is None or seen <= last):
            out.append(c)
    return out


# ---------------------------------------------------------------------------
# Tables: early printed "tables" are brace diagrams, not grids
# ---------------------------------------------------------------------------

def _cell_span(cell):
    return int(cell.get("rows") or 1), int(cell.get("cols") or 1)


def table_grid(table):
    """[(cell, row, col, rowspan, colspan)] in document order, honouring
    rowspan and colspan; empty unspanned cells (the compositor's spacers)
    are dropped so each branch stays under its own head."""
    placements, occupied = [], {}
    for row_i, row in enumerate(table.findall(T + "row")):
        cells = [c for c in row.findall(T + "cell")
                 if "".join(c.itertext()).strip() or _cell_span(c) != (1, 1)]
        col = 0
        for cell in cells:
            rowspan, colspan = _cell_span(cell)
            while occupied.get(col, 0) > 0:
                col += 1
            placements.append((cell, row_i, col, rowspan, colspan))
            for c in range(col, col + colspan):
                occupied[c] = rowspan
            col += colspan
        occupied = {c: n - 1 for c, n in occupied.items() if n > 1}
    return placements


def text_follows(p, node):
    """Is there text after `node` inside `p` (the block interrupts a sentence)?"""
    seen = False
    for child in p:
        if child is node:
            seen = True
            continue
        # a block after it (the second of a parallel pair) is not text
        if seen and ((child.tail or "").strip() or
                     local(child) not in BLOCK_IN_P and "".join(child.itertext()).strip()):
            return True
    return bool((node.tail or "").strip())


BLOCK_IN_P = ("table", "list")


def edition_empty(el):
    """Whether the edition (the reg layer) leaves nothing of el: every word
    of it is a reading the review emptied (margin matter moved to a note)."""
    found = []

    def walk(e):
        if not isinstance(e.tag, str):
            return
        n = local(e)
        if n in ("note", "pb", "lb", "orig", "abbr", "sic"):
            return
        if n == "choice":
            r = next((c for c in e if isinstance(c.tag, str) and local(c) in
                      ("reg", "expan", "corr")), None)
            if r is not None:
                found.append(r.get("resp") == "#editor" and not "".join(r.itertext()).strip())
                if "".join(r.itertext()).strip():
                    found.append(False)
            return
        if (e.text or "").strip():
            found.append(False)
        for c in e:
            walk(c)
            if (c.tail or "").strip():
                found.append(False)
    walk(el)
    return bool(found) and all(found)


def p_blocks(p, edition=True):
    """The block children (tables, lists) a paragraph is split around, or []
    when it is set whole: no blocks, or a table interrupting its sentence
    (that one is read inline, column by column). In the edition a list the
    review emptied is no block: the paragraph runs on past it."""
    blocks = [c for c in p if isinstance(c.tag, str) and local(c) in BLOCK_IN_P
              and not (edition and c.get("rend") == "inline")    # in the sentence
              and not (edition and local(c) == "list" and edition_empty(c))]
    if any(local(b) == "table" and text_follows(p, b) for b in blocks):
        return []
    return blocks


NUMBER_CELL = r"\d{1,2}[.)]?"

# A paragraph's place in the author's numbered outline (Watson's "1. ... 1. ...
# 1. ..."): p[@rend="levelN"], set in level_em(N) em in print (the
# review's #pad(left: 4.0em)[...]) and the ebook (p.levelN).
PARA_STEP = 2.0
# below the third level a smaller step, so a deep outline (Owen's five levels) stays on the
# page: 2, 4, 6, then 7, 8 em
DEEP_FROM, DEEP_STEP = 3, 1.0
LEVEL_RE = re.compile(r"level([1-9])")


def level_em(level):
    """How far a paragraph (or a list) at an outline level is set in, in em."""
    return PARA_STEP * min(level, DEEP_FROM) + DEEP_STEP * max(0, level - DEEP_FROM)


def em_level(em):
    """The outline level a set-in distance stands for (level_em's inverse)."""
    return min(range(10), key=lambda k: abs(level_em(k) - em))


def para_level(el):
    """The outline level a paragraph is set at (p[@rend="levelN"]), or 0."""
    m = LEVEL_RE.fullmatch(el.get("rend") or "")
    return int(m.group(1)) if m else 0


def list_level(lst):
    """The outline level of the paragraph a list belongs to: the one it is
    printed in, or else the paragraph just before it."""
    par = lst.getparent()
    if par is not None and local(par) == "p":
        return para_level(par)
    prev = lst.getprevious()
    while prev is not None and not isinstance(prev.tag, str):
        prev = prev.getprevious()
    return para_level(prev) if prev is not None and local(prev) == "p" else 0


def after_level(p):
    """Does a paragraph come straight after one set in by its outline level?"""
    prev = p.getprevious()
    while prev is not None and (not isinstance(prev.tag, str) or local(prev) in ("pb", "milestone", "fw", "lb")):
        prev = prev.getprevious()
    return prev is not None and local(prev) == "p" and para_level(prev) > 0


def pad(level):
    """The review's and the print's opening for a paragraph at that level: set
    in, with the first-line indent every paragraph has (closed by PAD_END)."""
    return f"#pad(left: {level_em(level):.1f}em)[{PAR_INDENT}["


# a paragraph alone in its #pad is the first in it, which Typst does not indent
PAR_INDENT = "#par(first-line-indent: (amount: 12pt, all: true))"
PAD_END = "]]"


def printed_text(el):
    """An element's text as printed: readings, expansions and notes left out."""
    out = [el.text or ""]
    for k in el:
        if isinstance(k.tag, str) and local(k) not in ("reg", "expan", "note"):
            out.append(printed_text(k))
        out.append(k.tail or "")
    return "".join(out)


def printed_number(cell):
    """Whether a cell opens with a printed number ("1. Cheerfulnesse")."""
    import re
    return re.match(r"\s*\d{1,2}\s*[.)]", printed_text(cell)) is not None


def table_reading(table):
    """How the edition reads a table: (mode, [(marker, [cells])]).

    "brace" (a cell spans rows): column by column, as a brace groups; a
    column of one cell is a label (marker "¶"), a column of several is the
    branches (one "+" item each, or "-" when the print does not number
    them: Gouge's "Obey / Serve"). "rows": row by row; a row of one cell is a
    heading line ("¶"), any other row is one "+" item (its leading number
    cell is left out by the machine pass). "inline" (the table interrupts a
    sentence): all cells column by column, no markers."""
    grid = table_grid(table)
    if not grid:
        return "rows", []
    p = table.getparent()
    if table.get("rend") == "inline" or \
            p is not None and local(p) == "p" and text_follows(p, table):
        cells = [c for c, *_ in sorted(grid, key=lambda g: (g[2], g[1]))]
        return "inline", [("", cells)]
    if any(g[3] > 1 for g in grid):
        cols = {}
        for cell, row, col, _rs, _cs in grid:
            cols.setdefault(col, []).append((row, cell))
        out = []
        for col in sorted(cols):
            cells = [c for _r, c in sorted(cols[col]) if "".join(c.itertext()).strip()]
            if len(cells) == 1:
                out.append(("¶", cells))
            else:
                mark = "+" if printed_number(cells[0]) else "-"
                out += [(mark, [c]) for c in cells]
        return "brace", out
    rows = {}
    for cell, row, col, _rs, _cs in grid:
        rows.setdefault(row, []).append((col, cell))
    out = []
    for row in sorted(rows):
        cells = [c for _col, c in sorted(rows[row])]
        if not any("".join(c.itertext()).strip() for c in cells):
            continue
        out.append(("¶" if len(cells) == 1 else "+", cells))
    return "rows", out


def parallel_place(table):
    """A table of a parallel pair (table/@rend="parallel", PARALLEL_TABLES):
    0 for the first of its pair, 1 for the second (its @n), None for any
    other table."""
    if table.get("rend") != "parallel":
        return None
    return int(table.get("n")) - 1


def parallel_partner(table, root):
    """The other table of table's parallel pair in the document root (table
    may be a copy, as a paragraph's blocks are), or None."""
    if root is None:
        return None
    tables = [t for t in root.iter(T + "table") if t.get("rend") == "parallel"]
    me = etree.tostring(table, with_tail=False)
    k = next((i for i, t in enumerate(tables)
              if etree.tostring(t, with_tail=False) == me), None)
    if k is None:
        return None
    j = k + 1 if table.get("n") == "1" else k - 1
    if 0 <= j < len(tables) and tables[j].get("n") != table.get("n"):
        return tables[j]
    return None
