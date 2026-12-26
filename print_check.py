#!/usr/bin/env python3
"""
print_check.py: a print PDF against Lulu's interior rules.

  python3 print_check.py BOOK.pdf [...]

Lulu (help.lulu.com, "Interior Formatting: The Basics"): text, page numbers
and running heads at least 0.5in from the trimmed edge; the inside (binding)
margin by page count:

  under 60 pages 0.5in, 61-150 0.625in, 151-400 1in, 401-600 1.125in,
  over 600 1.25in

Both are measured on the rendered pages (pdftotext -bbox-layout), not read
from the Typst source, so they hold whatever the template or the book set.
The inside margin is the median, over the pages, of each page's text edge
nearest the spine (rectos: page 1, 3, ...; the left edge), which a line of
hanging punctuation does not move. It also warns when a footnote's text is
set on another page than its marker (Typst's widow control can carry the
marker's line over after the note is placed). Exit code 1 when a rule is
broken. Page-fit faults (a heading left at a page's foot, a chapter ending on one
to four lines) are listed as warnings ("~"), outside the release gate for now.
"""

import re
import statistics
import subprocess
import sys

SAFETY = 0.5
TOLERANCE = 0.02                 # inches: rounding of glyph boxes
GUTTER = [(60, 0.5), (150, 0.625), (400, 1.0), (600, 1.125), (10 ** 9, 1.25)]


def lulu_inside(pages):
    return next(m for limit, m in GUTTER if pages <= limit)


def pages_of(pdf):
    """[(width, height, [(x0, y0, x1, y1)...])] in inches, one per page."""
    xml = subprocess.run(["pdftotext", "-bbox-layout", str(pdf), "-"],
                         capture_output=True, text=True, check=True).stdout
    out = []
    for m in re.finditer(r'<page width="([\d.]+)" height="([\d.]+)">(.*?)</page>', xml, re.S):
        w, h = float(m.group(1)) / 72, float(m.group(2)) / 72
        lines = [tuple(float(v) / 72 for v in g) for g in re.findall(
            r'<line xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)"',
            m.group(3))]
        out.append((w, h, lines))
    return out


def words_of(pdf):
    """[[[(text, x0, y0, x1, y1), ...] per line] per page], in points."""
    xml = subprocess.run(["pdftotext", "-bbox-layout", str(pdf), "-"],
                         capture_output=True, text=True, check=True).stdout
    out = []
    for m in re.finditer(r"<page [^>]*>(.*?)</page>", xml, re.S):
        page = []
        for ln in re.findall(r"<line [^>]*>(.*?)</line>", m.group(1), re.S):
            page.append([(t, float(a), float(b), float(c), float(d)) for a, b, c, d, t in
                         re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" '
                                    r'yMax="([\d.]+)">([^<]*)</word>', ln)])
        out.append(page)
    return out


def under_text(lines, body):
    """The lower bound of a page's notes area: the foot of its last line of text (a line in
    the text's type, not a page number alone), so small type set in the text with text under
    it (an inset argument, D-019: Owen's A Day of Sacred Rest p. 179) is not read as notes."""
    # (most of a line's words in the text's type: one tall Greek or Hebrew word in a note
    # does not make it text)
    text = [ln for ln in lines if ln and statistics.median(w[4] - w[2] for w in ln) >= 0.95 * body
            and not re.fullmatch(r"\d+|[ivxlc]+", " ".join(w[0] for w in ln))]
    return max((w[4] for ln in text for w in ln), default=0)


def stray_footnotes(pdf):
    """Footnotes whose text is set on another page than their marker: [(n,
    note page, marker page)]. A note is a line at the foot of the page that
    opens with its number; its marker, the same number after a word on its
    line. In a font without superscript figures (Liberation) the numbers are
    set small, as words of their own ("Suffield ¹"); in one with them
    (Libertinus) they are full-height digits joined to the word ("that40",
    "40Phil."), told apart by the notes' running order (one numbering
    through the book, as the template sets it)."""
    pages = words_of(pdf)
    heights = [w[4] - w[2] for pg in pages for ln in pg for w in ln if w[0].isalpha()]
    if not heights:
        return []
    body = statistics.median(heights)
    small = lambda w: w[4] - w[2] <= 0.8 * body
    out, expect = [], 1
    for i, pg in enumerate(pages):
        if not pg:
            continue
        foot = 0.6 * max(w[4] for l in pg for w in l)
        below = under_text(pg, body)
        for ln in pg:
            first = ln[0] if ln else None
            if not first or first[2] < foot or first[2] < below:
                continue                        # not at the foot of the page, under the text
            m = re.match(r"\d+", first[0])
            if not m or first[4] - first[2] >= 0.95 * body:
                continue                        # a note is set smaller than the text
            # the note expected next, or one of the few after it if a note
            # went unread (numbered paragraphs at the foot are not notes)
            n = next((str(k) for k in range(expect, expect + 4)
                      if (small(first) and first[0] == str(k)) or
                      (not small(first) and first[0].startswith(str(k)))), None)
            if n is None:
                continue
            expect = int(n) + 1
            # a marker follows a letter or a stop, never an opening bracket:
            # "(1 Cor 14:15" is a reference, not note 1
            glued = re.compile(r"[^\d\s(\[]" + n + r"[,.;:)\]’”]*$")

            def has_marker(k):
                if not (0 <= k < len(pages)) or not pages[k]:
                    return False
                fk = 0.6 * max(w[4] for l in pages[k] for w in l)
                # a glued marker opening a line low on the page ("the1 mind",
                # Gouge's Q. 11) counts when it is set above the note itself
                above = (lambda w: w[4] <= first[2]) if k == i else (lambda w: False)
                # the second of two touching markers ("wrath:236,237"): a word
                # of its own after the comma between them
                return any((w[0] == n and j > 0 and small(w)) or
                           (glued.search(w[0]) and (w[2] < fk or j > 0 or above(w))) or
                           (w[0] == n and j > 0 and l[j - 1][0] in (",", "\u00b7"))
                           for l in pages[k] for j, w in enumerate(l))
            if has_marker(i):
                continue
            for k in (i + 1, i - 1):
                if has_marker(k):
                    out.append((n, i + 1, k + 1))
                    break
    # notes set with a printed mark (note[@rend="mark"], "*"): as many marks
    # after a word as notes at the foot, page by page
    def stars(k):
        pg = pages[k]
        foot = 0.6 * max(w[4] for l in pg for w in l)
        notes = sum(1 for ln in pg if ln and ln[0][2] >= foot and ln[0][0].startswith("*")
                    and ln[0][4] - ln[0][2] < 0.95 * body)
        marks = sum(1 for ln in pg for j, w in enumerate(ln)
                    if (j > 0 and w[0] == "*") or re.search(r"[^\s*]\*", w[0]))
        return notes, marks
    for i, pg in enumerate(pages):
        if not pg:
            continue
        notes, marks = stars(i)
        if notes > marks:
            k = next((k for k in (i + 1, i - 1) if 0 <= k < len(pages) and pages[k]
                      and stars(k)[1] > stars(k)[0]), i)
            out.append(("*", i + 1, k + 1))
    return out


def split_footnotes(pdf):
    """Footnotes Typst breaks across pages: [(page, words)] for each page whose
    notes open with the end of a note from the page before (lines at the foot
    of the page, set small, above its first numbered note), as "in age." at the
    top of Gouge's vol 2 p. 20."""
    pages = words_of(pdf)
    heights = [w[4] - w[2] for pg in pages for ln in pg for w in ln if w[0].isalpha()]
    if not heights:
        return []
    body = statistics.median(heights)
    out = []
    for i, pg in enumerate(pages):
        lines = [ln for ln in pg if ln]
        if not lines:
            continue
        foot = 0.6 * max(w[4] for l in lines for w in l)
        below = under_text(lines, body)
        notes = [ln for ln in lines if ln[0][2] >= foot and ln[0][2] >= below and
                 max(w[4] - w[2] for w in ln) < 0.95 * body]
        if not notes:
            continue
        # a note opens with its number, or its printed mark (note[@rend="mark"]),
        # never with a verse ("4:10", the end of "Heb 4:10" carried to a line of its own),
        # which is read as a line of its own beside the note's first words
        stars = [ln[0] for ln in notes if [w[0] for w in ln] == ["*"]]
        notes = sorted((ln for ln in notes if [w[0] for w in ln] != ["*"]), key=lambda ln: ln[0][2])
        starred = {id(ln) for ln in notes
                   if any(abs(st[2] - ln[0][2]) < 3 and st[1] < ln[0][1] for st in stars)}
        first_num = next((k for k, ln in enumerate(notes) if id(ln) in starred or
                          re.match(r"(\d+|\*)[^\d:]", ln[0][0] + " ")
                          and not re.fullmatch(r"\d+", " ".join(w[0] for w in ln))), None)
        before = notes[:first_num] if first_num is not None else []
        # the page number alone is not a note; the lines must sit just above the
        # first note (no body text between)
        before = [ln for ln in before if not re.fullmatch(r"\d+", " ".join(w[0] for w in ln))]
        # a note runs on from the notes' left edge (its first line alone is indented); a
        # two-column table set small (the template's parallel, Owen's antithesis) has its
        # heads centred and a right column's last words alone over rows numbered "1.":
        # lines that start in from the edge are not the end of a note
        if first_num is not None:
            edge = min(ln[0][1] for ln in notes)
            before = [ln for ln in before if ln[0][1] - edge < 0.5 * body]
        if before and first_num is not None:
            gap = notes[first_num][0][2] - before[-1][0][4]
            if gap < body:
                out.append((i + 1, " ".join(w[0] for ln in before for w in ln)))
    return out


def styled_lines(pdf):
    """[[{top, left, right, size, bold, text}, ...] per page]: the rendered lines with their
    type size and weight (pdftohtml -xml), in reading order, in points."""
    xml = subprocess.run(["pdftohtml", "-xml", "-i", "-stdout", "-q", str(pdf)],
                         capture_output=True, text=True, check=True).stdout
    fonts = {m.group(1): (float(m.group(2)), bool(re.search(r"Bold|Semibold", m.group(3))))
             for m in re.finditer(r'<fontspec id="(\d+)" size="([\d.]+)" family="([^"]*)"', xml)}
    pages = []
    for m in re.finditer(r"<page [^>]*>(.*?)</page>", xml, re.S):
        spans = []
        for t in re.finditer(r'<text top="(\d+)" left="(\d+)" width="(\d+)" height="(\d+)" '
                             r'font="(\d+)">(.*?)</text>', m.group(1), re.S):
            text = re.sub(r"<[^>]+>", "", t.group(6)).strip()
            if text:
                size, bold = fonts.get(t.group(5), (0, False))
                spans.append((int(t.group(1)), int(t.group(2)), int(t.group(2)) + int(t.group(3)),
                              size, bold, text))
        lines = []
        for sp in sorted(spans):
            if lines and abs(lines[-1]["top"] - sp[0]) <= 3:
                ln = lines[-1]
                ln["left"], ln["right"] = min(ln["left"], sp[1]), max(ln["right"], sp[2])
                ln["size"] = max(ln["size"], sp[3])
                ln["bold"] = ln["bold"] and (sp[4] or not re.search(r"\w", sp[5]))
                ln["text"] += " " + sp[5]
            else:
                lines.append({"top": sp[0], "left": sp[1], "right": sp[2], "size": sp[3],
                              "bold": sp[4], "text": sp[5]})
        pages.append(sorted(lines, key=lambda l: (l["top"], l["left"])))
    return pages


def page_layout_faults(pdf):
    """Page-fit faults a reader notices, which the template's rules do not always prevent:
    a heading left at the foot of a page (alone, or with one line of its text under it), and
    a chapter whose last page holds only one to four lines (the book's last chapter too, whose
    end is the last page with text). [message, ...]."""
    pages = styled_lines(pdf)
    sizes = {}
    for pg in pages:
        for ln in pg:
            sizes[ln["size"]] = sizes.get(ln["size"], 0) + len(ln["text"])
    if not sizes:
        return []
    body = max(sizes, key=sizes.get)
    widths = sorted(ln["right"] - ln["left"] for pg in pages for ln in pg if abs(ln["size"] - body) < 0.5)
    measure = widths[int(len(widths) * 0.9)] if widths else 0     # a full line

    def kind(ln, pg):
        if ln is pg[0] and ln["size"] < body - 0.5 or re.fullmatch(r"\d+|[ivxlc]+", ln["text"]):
            return "furniture"                  # running head, page number
        if ln["size"] < body - 0.5:
            return "note"
        if ln["size"] > body + 1 or ln["bold"] and ln["right"] - ln["left"] < 0.8 * measure:
            return "heading"                    # (a full line in bold is text set bold)
        return "text"

    marked = [[(kind(ln, pg), ln) for ln in pg] for pg in pages]
    # a chapter opens with a heading at the top of its page, in the size that most often
    # opens a page (the title page's larger type is only once)
    tops = {}
    for pg in marked:
        for k, ln in pg[:3]:
            if k == "heading" and ln["size"] > body + 1:
                tops[ln["size"]] = tops.get(ln["size"], 0) + 1
    if not tops:
        return []
    chapter = max(tops, key=lambda z: (tops[z], z))
    starts = [i for i, pg in enumerate(marked)
              if any(k == "heading" and abs(ln["size"] - chapter) < 0.5 for k, ln in pg[:3])]
    out = []
    for i, pg in enumerate(marked):
        if not starts or i < starts[0]:
            continue                            # the front matter: title page, contents
        content = [(k, ln) for k, ln in pg if k in ("text", "heading")]
        if not content or all(k == "heading" for k, _ in content):
            continue                            # a part page, a title page
        tail = [k for k, _ in content[-2:]]
        if tail[-1] == "heading" or tail == ["heading", "text"] and len(content) > 2:
            head = next(ln for k, ln in reversed(content) if k == "heading")
            out.append(f"a heading is left at the foot of page {i + 1}: “{head['text'][:50]}”")
    for s in starts:
        p = s - 1
        while p >= 0 and not any(k == "text" for k, _ in marked[p]):
            p -= 1
        if p < 0 or p in starts or p < starts[0]:
            continue
        n = sum(1 for k, _ in marked[p] if k == "text")
        if 1 <= n <= 4:
            out.append(f"a chapter ends on page {p + 1} with {n} line(s)")
    # a piece opened by a larger title than the chapters' (a preface or Ad Lectorem in the
    # front matter, over a book whose chapters are its letters' heads) ends on the page before
    # it; that page is the book's own only if it carries a running head (not the publisher's
    # page or the contents)
    big = [i for i, pg in enumerate(marked) if i not in starts
           and any(k == "heading" and ln["size"] > chapter + 0.5 for k, ln in pg[:3])]
    for s in big:
        p = s - 1
        while p >= 0 and not any(k == "text" for k, _ in marked[p]):
            p -= 1
        if p < 0 or p in starts or p in big or not marked[p] or marked[p][0][0] != "furniture" \
                or not re.search(r"[^\W\d]", marked[p][0][1]["text"]):
            continue
        n = sum(1 for k, _ in marked[p] if k == "text")
        if 1 <= n <= 4:
            out.append(f"a chapter ends on page {p + 1} with {n} line(s)")
    # the last chapter has no chapter after it: its end is the last page with text (a
    # volume's lonely last page; a back page with its own chapter heading is a start)
    last = max((i for i, pg in enumerate(marked) if any(k == "text" for k, _ in pg)), default=-1)
    if starts and last > starts[-1] and last not in big:
        n = sum(1 for k, _ in marked[last] if k == "text")
        if 1 <= n <= 4:
            out.append(f"a chapter ends on page {last + 1} with {n} line(s)")
    return out


def check(pdf, inside_margin=None, numbered=True):
    """(problems, summary) for one PDF. inside_margin: the margin the book
    chose, where it is wider than Lulu's for its pages (a set whose volumes
    share one). numbered: False for a book whose notes are not numbered through
    it (lettered afresh on each page: Gill's), so the checks that follow the
    numbers do not apply; its print file says where its notes are (fgb.py
    note_faults)."""
    pages = pages_of(pdf)
    n = len(pages)
    problems, edges = [], {"top": [], "bottom": [], "outside": []}
    inside = []
    for i, (w, h, lines) in enumerate(pages, start=1):
        if not lines:
            continue
        x0 = min(l[0] for l in lines)
        x1 = max(l[2] for l in lines)
        y0 = min(l[1] for l in lines)
        y1 = max(l[3] for l in lines)
        recto = i % 2 == 1
        inside.append(x0 if recto else w - x1)
        near = {"top": y0, "bottom": h - y1, "outside": (w - x1) if recto else x0}
        for k, v in near.items():
            edges[k].append((v, i))
    for k, vals in edges.items():
        bad = [(v, i) for v, i in vals if v < SAFETY - TOLERANCE]
        if bad:
            v, i = min(bad)
            problems.append(f"{len(bad)} page(s) print within {SAFETY}in of the {k} "
                            f"edge (closest {v:.2f}in, page {i})")
    got = statistics.median(inside) if inside else 0
    want = max(lulu_inside(n), inside_margin or 0)
    if abs(got - want) > TOLERANCE:
        problems.append(f"inside margin {got:.3f}in; " +
                        (f"Lulu's for {n} pages is {want}in" if want == lulu_inside(n)
                         else f"the book's own is {want}in"))
    for num, at, mark in stray_footnotes(pdf) if numbered else []:
        problems.append(f"footnote {num} is set on page {at}, its marker on page {mark}")
    for at, words in split_footnotes(pdf) if numbered else []:
        problems.append(f"a footnote is broken over to page {at}: “{words[:50]}”")
    closest = {k: min(v for v, _ in vals) for k, vals in edges.items() if vals}
    summary = (f"{n} pages, inside {got:.3f}in (Lulu {lulu_inside(n)}in); closest to the trim: " +
               ", ".join(f"{k} {v:.2f}in" for k, v in closest.items()))
    return problems, summary


def main():
    bad = False
    for pdf in sys.argv[1:]:
        problems, summary = check(pdf)
        print(f"{pdf}: {summary}")
        for p in problems:
            print(f"  ! {p}")
        for p in page_layout_faults(pdf):
            print(f"  ~ {p}")
        bad |= bool(problems)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
