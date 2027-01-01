#!/usr/bin/env python3
"""
Render an (enriched) EEBO-TCP TEI file as XHTML: the ebook renderer.

  python3 tei_to_html.py EDITION.tei.xml OUT.html [--layer reg|orig] [options]

tei_epub.py uses this module to build the EPUB; run on its own it writes the
whole book as one XHTML file, handy for previewing in a browser.

The text comes from the same renderer as tei_extract.py (same --layer and
audit options), so the ebook and the Typst chapters read identically.
Each division becomes a <section> with an <h3> head and its own notes at
the end as EPUB 3 footnotes (noteref + aside), numbered through the book.
Greek and Hebrew runs get lang (and dir) so readers pick a font that has
them.

Options:
  --front FILE   XHTML fragment (title page, licence ...) placed before the text
  --title TEXT   <title> of the document (default: the TEI title)
  --css FILE     stylesheet to link; repeatable
  plus --layer, --expand, --mark-supplied, --only-auto, --show-gaps as in
  tei_extract.py
"""

import argparse
import copy
import html
import re
from pathlib import Path

from lxml import etree

from tei_extract import R, T, collapse, local, following_trailers, p_runs, RUN_ON, \
    epigraph_parts


def join_run_on(out):
    """A head the review runs on into the paragraph before it (head/@prev):
    its text ends that paragraph instead of making a heading."""
    res = []
    for h in out:
        if h.startswith(RUN_ON):
            k = next((i for i in range(len(res) - 1, -1, -1) if res[i].endswith("</p>")), None)
            if k is not None:
                res[k] = res[k][:-len("</p>")] + " " + h[len(RUN_ON):] + "</p>"
            else:
                res.append(f"<p>{h[len(RUN_ON):]}</p>")
            continue
        res.append(h)
    return res
import layout
import outline

GREEK = "Ͱ-Ͽἀ-῿"
HEBREW = "֐-׿"
MARKS = "̀-ͯ"
SCRIPT_RUNS = [
    (re.compile(f"[{GREEK}][{GREEK}{MARKS}]*(?:\\s+[{GREEK}][{GREEK}{MARKS}]*)*"),
     '<span lang="grc">{}</span>'),
    (re.compile(f"[{HEBREW}]+(?:\\s+[{HEBREW}]+)*"),
     '<span lang="he" dir="rtl">{}</span>'),
]
NOTEREF_GAP = re.compile(r'\s+(<a class="noteref")')
# two note references that touch are kept apart by a superscript comma, as
# the print template does (fgbooks 0.11.0)
NOTEREF_PAIR = re.compile(r'(role="doc-noteref"><sup>\d+</sup></a>)(<a class="noteref")')


def curl(markup):
    """Curl straight quotes in rendered XHTML the way Typst does (its
    SmartQuoter): within a paragraph it remembers which quotes are open; a
    single quote after a letter is an apostrophe unless a single quotation
    is open; a quote after a digit is a prime unless one of its kind is
    open; an open quote of the same kind closes unless the quote follows a
    space or an opening bracket; anything else opens a quotation. Works
    across tags ("<em>Simon</em>'s" closes), so it runs on whole paragraphs,
    headings and notes rather than on text fragments; a block tag (p, li,
    a heading ...) starts a new paragraph."""
    out, prev, i, stack = [], " ", 0, []
    while i < len(markup):
        c = markup[i]
        if c == "<":
            j = markup.index(">", i)
            tag = markup[i:j + 1]
            if BLOCK_TAG.match(tag):
                prev, stack = " ", []
            out.append(tag)
            i = j + 1
            continue
        if c == "&":
            j = markup.find(";", i)
            ent = markup[i:j + 1]
            out.append(ent)
            prev = html.unescape(ent)[-1:] or prev
            i = j + 1
            continue
        if c in "'\"":
            double = c == '"'
            opened = stack[-1] if stack else None
            if prev.isnumeric() and opened != double:
                c = "\u2033" if double else "\u2032"
            elif not double and opened is not False and prev.isalpha():
                c = "\u2019"
            elif opened == double and not prev.isspace() and prev not in "([{":
                stack.pop()
                c = "\u201d" if double else "\u2019"
            else:
                stack.append(double)
                c = "\u201c" if double else "\u2018"
        out.append(c)
        prev = c
        i += 1
    return "".join(out)


EM_JOIN = re.compile(r"</em>([ \t]*)<em>")
EM_NOTE = re.compile(r'((?:<a class="noteref"[^>]*><sup>\d+</sup></a>)+)</em>')


def indent_html(text, l):
    """A verse line indented as printed (l rend="indentN"): N em spaces before it, which
    HTML does not collapse."""
    m = re.fullmatch(r"indent(\d+)", l.get("rend") or "")
    return " " * int(m.group(1)) + text if text and m else text


def tidy_em(b):
    """Italics as one run where only spaces part them, and a note marker
    ending an italic run set after it (tei_extract.tidy_emph's rule)."""
    return EM_JOIN.sub(r"\1", EM_NOTE.sub(r"</em>\1", b))


def finish(blocks):
    """Rendered blocks with their quotes curled, each a paragraph or more."""
    return [curl(tidy_em(b)) for b in blocks]


BLOCK_TAG = re.compile(r"<(p|li|h[1-6]|blockquote|div|aside|section|td|th)[\s>/]")


# list/@rend (a Typst numbering pattern) as an HTML <ol type>
OL_TYPE = {"1.": "1", "1)": "1", "I.": "I", "i.": "i", "i)": "i",
           "A.": "A", "a.": "a", "a)": "a"}


# OUTLINE_MARKS: a paragraph's opening ordinal (after any inline tags) and its marks by level
# the print's section number a point may be run in after ("§. 16 First, ..."): the mark goes
# after it, before the point it names (outline.SECTION)
POINT_SECTION = re.compile(rf"(?:<[^>]+>)*{outline.SECTION}(?:</span>\s*)?")
POINT_OPENING = re.compile(r"((?:<[^>]+>)*)([A-Za-z]+)(?:</[^>]+>)*[,.:;]")
POINT_MARKS = ["{n}.", "({n}.)", "[{n}.]", "{n}{s}.", "({n}{s}.)"]
# a printed figure opening a point: 1. (1.) [1.] 1st. (1st.)
POINT_FIGURE = re.compile(r"((?:<[^>]+>)*)(?P<open>[(\[])?(?P<n>\d{1,2})(?P<sfx>st|nd|rd|th|d)?\."
                          r"(?P<close>[)\]])?(?=\s|,|$|<)")


def point_mark(k, n):
    sfx = "th" if n % 100 in (11, 12, 13) else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return POINT_MARKS[k].format(n=n, s=sfx)


def mark_point(lvl, t, counts):
    """OUTLINE_MARKS: the class and text of a reg paragraph at outline level lvl, its
    outline level set full width, and a numbered point marked by its level (POINT_MARKS: 1. (1.) [1.] 1st.
    (1st.), as Goold marked Owen), with a little space before it (point{k}):
      - an ordinal word ("First,", "Secondly,"): the mark before it, in grey, the
        word in small capitals at the top level;
      - a printed figure: at a set-in level a plain "1." restyled to the level's shape
        (Watson's figures, the same at every depth); otherwise the level its shape
        names (Goold's own marks, as CCEL keys them).
    The print sets the same (scripts/outline_marks.typ in the books repository).
    counts: the points numbered so far at each level (the book's, kept between
    calls). The Modern English ebook (tei_epub.typst_page) marks its points here too.
    A point run in after the print's section number ("§. 16 First, ...") is marked after it."""
    sec = POINT_SECTION.match(t)
    if sec:
        cls, rest = mark_point(lvl, t[sec.end():], counts)
        return (cls, t[:sec.end()] + rest) if cls else (None, t)
    m = POINT_OPENING.match(t)
    key = m.group(2).lower() if m else None
    if key in outline.ORDINAL_WORDS or key == "lastly":
        k = min(lvl, len(POINT_MARKS) - 1)
        if key == "lastly" and not counts[k]:
            # a "Lastly" with no point counted before it at its level closes a run the print does
            # not number (Owen's §§ 2-6 of controversies, A Day of Sacred Rest I §6): never "1."
            return None, t
        n = counts[k] + 1 if key == "lastly" else outline.ORDINAL_WORDS[key]
        counts[k:] = [n] + [0] * (len(counts) - k - 1)
        # small capitals at the top level, unless the print's own already hold the word (Owen's "Eighthly")
        small = lvl == 0 and 'class="smallcaps' not in m.group(1)
        word = f'<span class="smallcaps">{m.group(2)}</span>' if small else m.group(2)
        return (f"point point{k}", f'<span class="omark">{point_mark(k, n)}</span> '
                f"{m.group(1)}{word}{t[m.end(2):]}")
    f = POINT_FIGURE.match(t)
    if not f:
        return None, t
    shaped = bool(f.group("open") or f.group("sfx"))
    if lvl and not shaped:
        k = min(lvl, len(POINT_MARKS) - 1)
        n = int(f.group("n"))
        return f"point point{k}", f"{f.group(1)}{point_mark(k, n)}{t[f.end():]}"
    k = (4 if f.group("open") == "(" else 3) if f.group("sfx") else \
        {"(": 1, "[": 2}.get(f.group("open"), 0)
    return f"point point{k}", t


def outline_para(t, lvl, counts=None):
    """A reg paragraph at outline level lvl as the ebook sets it: with OUTLINE_MARKS
    (counts, mark_point's) its point marked and its level kept for the reader's outline
    (data-level: the set-in level, which headings start again, not the mark's); else
    p.levelN when it is set in. Classic (tei_to_html) and Modern English
    (tei_epub.typst_page) both, so they cannot drift."""
    if counts is not None:
        cls, t = mark_point(lvl, t, counts)
        lv = f' data-level="{lvl}"'
        return f'<p class="{cls}"{lv}>{t}</p>' if cls else f"<p{lv}>{t}</p>"
    return f'<p class="level{lvl}">{t}</p>' if lvl else f"<p>{t}</p>"


def epigraph_html(ref, body, after=False):
    """An epigraph: its reference (before or after the verse) and the
    verse, italic already (so an <em> around all of it is dropped)."""
    body = tidy_em(body)
    if re.fullmatch(r"<em>((?:(?!</?em>).)*)</em>", body, re.S):
        body = body[4:-5]
    ref_p = f'<p class="epigraph-ref">{ref}</p>' if ref else ""
    text_p = f'<p class="epigraph-text">{body}</p>' if body else ""
    return '<div class="epigraph">' + (text_p + ref_p if after else ref_p + text_p) + "</div>"


class HtmlR(R):
    """R with XHTML output. Notes are collected per division by the caller."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.notes = []          # (number, body) for the current division
        self.note_no = 0
        self.mark_no = 0
        self.marks = {}           # note id -> printed mark (note/@rend="mark")

    def esc(self, s):
        s = html.escape(s, quote=False)
        for rx, wrap in SCRIPT_RUNS:
            s = rx.sub(lambda m: wrap.format(m.group(0)), s)
        return s

    def after_call(self, prev):
        return False

    def sup(self, inner):
        return f"<sup>{inner}</sup>"

    def emph(self, inner):
        return f"<em>{inner}</em>"

    def linebreak(self):
        return "<br/>"

    def summary_space(self):
        """SUMMARY_SPACE: a space after a printed summary in the text (as tei_extract)."""
        return self.layer == "reg" and getattr(self, "settings", {}).get("SUMMARY_SPACE")

    def section_mark(self, n):
        """A section number of the print's margin, set small before its paragraph's words."""
        return f'<span class="secmark">§ {n}</span> '

    def smallcaps(self, inner):
        how = getattr(self, "settings", {}).get("SMALLCAPS")
        if how == "strong":
            return f"<strong>{inner}</strong>"
        if how == "smallcaps":
            return f'<span class="smallcaps">{inner}</span>'
        return inner

    def footnote(self, body, mark=None):
        if mark:
            # set with its printed mark: an id of its own, the numbers go on
            self.mark_no += 1
            n = f"m{self.mark_no}"
            self.marks[n] = html.escape(mark)
        else:
            self.note_no += 1
            n = self.note_no
        self.notes.append((n, body))
        return (f'<a class="noteref" id="nr-{n}" href="#fn-{n}" '
                f'epub:type="noteref" role="doc-noteref"><sup>{self.marks.get(n, n)}</sup></a>')

    def text(self, el):
        """Inline XHTML of el; quotes stay straight until the block it goes
        into is finished (finish()), since a run-on block joins another."""
        return NOTEREF_PAIR.sub(r"\1<sup>,</sup>\2",
                                NOTEREF_GAP.sub(r"\1", collapse(self.inline(el)).strip()))

    def signature(self, out, c, t, first):
        """A signature line: in the edition set right, the first of a closer
        a line below the paragraph before (house style; ebook.css
        p.signature, p.signature-first); in the orig layer a plain block.
        One the review runs on into the text (@prev) stays in it."""
        if not t:
            return
        if self.layer != "reg" or (c is not None and c.get("prev")):
            self.add_block(out, c if c is not None else etree.Element("x"), f"<p>{t}</p>")
            return
        for line in layout.signature_lines(t, getattr(self, "settings", {})):
            cls = "signature signature-first" if first[0] else "signature"
            first[0] = False
            out.append(f'<p class="{cls}">{line}</p>')

    def para(self, el, cls=None):
        t = self.text(el)
        if not t:
            return []
        attr = f' class="{cls}"' if cls else ""
        return [f"<p{attr}>{t}</p>"]

    def list_html(self, lst, depth=0):
        numbered = lst.get("type") == "numbered"
        out = []
        head = lst.find(T + "head")
        if head is not None and depth == 0:
            out.append(f"<p class=\"list-head\"><strong>{self.text(head)}</strong></p>")
        items = []

        def flush_items():
            out.extend(self._ol(lst, items))
            items.clear()
        for item in lst.findall(T + "item"):
            body = etree.Element("item-body")
            body.text = item.text
            subs = []
            # an item the review carried on into the list before it from the
            # paragraph after (build_tei.merge_lists): printed as a paragraph
            carried = item.get("change") == "#review" and not item.get("rend")
            for c in item:
                if local(c) == "table" and (self.layer == "orig" and carried or
                                            self.layer == "reg" and
                                            layout.table_reading(c)[0] == "brace"):
                    # a brace set as an item: its label the item's text, its
                    # branches a list under it (orig layer: rows as printed)
                    if self.layer == "reg":
                        for marker, cells in layout.table_reading(c)[1]:
                            if marker == "¶":
                                for cell in cells:
                                    x = copy.deepcopy(cell)
                                    x.tail = " "
                                    body.append(x)
                    subs.append(c)
                    if c.tail and len(body):
                        body[-1].tail = (body[-1].tail or "") + c.tail
                    continue
                if local(c) in ("list", "p"):
                    subs.append(c)
                    if c.tail:
                        prev = body[-1] if len(body) else None
                        if prev is not None:
                            prev.tail = (prev.tail or "") + c.tail
                        else:
                            body.text = (body.text or "") + c.tail
                else:
                    body.append(copy.deepcopy(c))
            txt = NOTEREF_GAP.sub(r"\1", collapse(self.inline(body, numbered)).strip())

            def sub_html(s):            # a list or a paragraph inside the item
                if local(s) == "list":
                    return self.list_html(s, depth + 1)
                if local(s) == "table" and self.layer == "orig":
                    return self.table_html(s)
                if local(s) == "table":     # a brace's branches
                    bs = [(m, self.text_of(cells)) for m, cells in
                          layout.table_reading(s)[1] if m in ("+", "-")]
                    bs = [(m, t) for m, t in bs if t]
                    if not bs:
                        return []
                    tag = "ol" if bs[0][0] == "+" else 'ul class="plain"'
                    return [f"<{tag}>{''.join(f'<li>{t}</li>' for _m, t in bs)}</{tag[:2]}>"]
                t = self.text(s)
                return [f"<p>{t}</p>"] if t else []
            if self.layer == "orig" and (numbered and lst.get("subtype") != "printed" or
                                         lst.get("type") == "bulleted" or carried):
                # printed numerals stay in the text, as run-in paragraphs
                flush_items()
                if txt:
                    out.append(f"<p>{txt}</p>")
                for s in subs:
                    out += sub_html(s)
                continue
            pieces = []
            for s in subs:
                if self.layer == "reg" and local(s) == "p" and s.get("prev"):
                    t = self.text(s)        # runs on from the text before it
                    sp = "" if s.get("rend") == "run-on" else " "
                    if pieces and pieces[-1].endswith("</p>"):
                        pieces[-1] = pieces[-1][:-len("</p>")] + sp + t + "</p>"
                    elif t:
                        txt = (txt + sp + t).strip()
                    continue
                pieces += sub_html(s)
            inner = "".join(pieces)
            if not txt and inner and items:
                # a text-less item holding a sub-list: the TCP's way of hanging
                # a branch of a genealogy under the item before it
                items[-1] = items[-1][:-len("</li>")] + inner + "</li>"
            elif self.layer == "reg" and item.get("rend") == "paragraph":
                flush_items()                   # a printed item set as a paragraph
                out.append(f"<p>{txt}</p>")
                out.extend([inner] if inner else [])
            elif txt or inner:
                items.append(f"<li>{txt}{inner}</li>")
        flush_items()
        return out

    def _ol(self, lst, items):
        """The <ol>/<ul> for a run of rendered items."""
        out = []
        numbered = lst.get("type") == "numbered"
        if items:
            if numbered and self.layer == "orig":
                numbered = False                 # printed list: numerals are text
            tag = "ol" if numbered else "ul"
            cls = ' class="roman"' if numbered and self.enum == "I." and \
                not lst.get("rend") else ""
            if numbered and lst.get("rend"):       # the edition's own numbering
                cls = f' type="{OL_TYPE.get(lst.get("rend"), "1")}"'
            if not numbered and lst.get("rend") == "diagram" and self.layer == "reg":
                cls = ' class="diagram"'           # kept whole (ebook.css)
            if lst.get("style") == "indent" and self.layer == "reg":
                lvl = layout.list_level(lst)
                c = f"level{lvl + 1}" if lvl else "indent"    # one level below its paragraph
                cls = (cls.replace('class="', f'class="{c} ') if 'class="' in cls
                       else cls + f' class="{c}"')    # set one step in (ebook.css)
            first = lst.find(T + "item")
            if numbered and first is not None and first.get("n"):
                cls += f' start="{first.get("n")}"'
            out.append(f"<{tag}{cls}>" + "".join(items) + f"</{tag}>")
        return out

    def add_block(self, out, c, html_):
        """Like tei_extract.add_block: a block with @prev (the review ran it
        on from the block before) joins that paragraph in the reg layer."""
        empty = self.__dict__.setdefault("empty_blocks", set())
        if not html_:
            if c.get("{http://www.w3.org/XML/1998/namespace}id"):
                empty.add(c.get("{http://www.w3.org/XML/1998/namespace}id"))     # nothing to run on into
            return
        if c.get("prev") and c.get("prev")[1:] in empty:
            out.append(html_)
        elif self.layer == "reg" and c.get("prev") and out and \
                re.search(r"</li></[ou]l>$", out[-1]):
            # runs on into the last item of the list before
            inner = re.sub(r"^(<blockquote>)?<p[^>]*>|</p>(</blockquote>)?$", "", html_)
            k = out[-1].rindex("</li>")
            sp = "" if c.get("rend") == "run-on" else " "
            out[-1] = out[-1][:k] + sp + inner + out[-1][k:]
        elif self.layer == "reg" and c.get("prev") and out and \
                out[-1].endswith(("</p>", "</p></blockquote>")):
            inner = re.sub(r"^(<blockquote>)?<p[^>]*>|</p>(</blockquote>)?$", "", html_)
            end = "</p></blockquote>" if out[-1].endswith("</blockquote>") else "</p>"
            sp = "" if c.get("rend") == "run-on" else " "
            out[-1] = out[-1][:-len(end)] + sp + inner + end
        else:
            out.append(html_)

    def epigraph_div(self, ref, body, after=False):
        return epigraph_html(ref, body, after)

    def trailer(self, c):
        if self.layer == "orig":
            return self.para(c, "trailer")
        if c.get("ana") == "#in-edition":
            return self.para(c)
        return []

    def split_p(self, p):
        """A paragraph with block lists or tables: text, block, text."""
        out = []
        for kind, el in p_runs(p, self.layer == "reg"):
            if kind == "text":
                lvl = layout.para_level(p) if self.layer == "reg" else 0
                out += [s.replace("<p>", f'<p class="level{lvl}">', 1) if lvl else s
                        for s in self.para(el)]
            elif local(el) == "table":
                out += self.table_html(el)
            else:
                out += self.list_html(el)
        return out

    def table_html(self, table):
        """As tei_extract.table_lines: labels as paragraphs, branches as a
        list (reg layer); rows as printed (orig layer)."""
        place = layout.parallel_place(table) if self.layer == "reg" else None
        partner = layout.parallel_partner(table, self.root) if place is not None else None
        if partner is not None and place == 1:
            return []                     # set with the first of its pair
        if partner is not None:
            return self.parallel_html(table, partner)
        out, items = [], []
        tag = ["ol"]

        def flush():
            if items:
                # "-": branches the print does not number, a plain list
                op, sub_op = (('<ol class="brace">', "<ol>") if tag[0] == "ol" else
                              ('<ul class="brace plain">', '<ul class="plain">'))
                if table.get("style") == "indent" and tag[0] == "ol":
                    op = '<ol class="brace indent">'     # set one step in
                out.append(op + "".join(
                    f"<li>{t}" + (f"{sub_op}{''.join(f'<li>{x}</li>' for x in sub)}</{tag[0]}>"
                                  if sub else "") + "</li>" for t, sub in items) + f"</{tag[0]}>")
                items.clear()
        if self.layer == "reg":
            for marker, cells in layout.table_reading(table)[1]:
                t = self.text_of(cells)
                if not t:
                    continue
                if marker in ("+", "-"):
                    tag[0] = "ol" if marker == "+" else "ul"
                if marker in ("+", "-") and cells[0].get("rend") == "nested" and items:
                    items[-1][1].append(t)        # under the branch before
                elif marker in ("+", "-"):
                    items.append((t, []))
                else:
                    flush()
                    out.append(f"<p>{t}</p>")
        else:
            for row in table.findall(T + "row"):
                t = self.text_of(row.findall(T + "cell"))
                if t:
                    out.append(f"<p>{t}</p>")
        flush()
        return out

    def parallel_html(self, a, b):
        """A parallel pair (table/@rend="parallel") as one table: the two
        heads side by side, then item n against item n."""
        halves = []
        for table in (a, b):
            heads, items = [], []
            for marker, cells in layout.table_reading(table)[1]:
                t = self.text_of(cells)
                if t:
                    (items if marker in ("+", "-") else heads).append(t)
            halves.append((heads, items))
        (ha, ia), (hb, ib) = halves
        rows = ['<tr class="head">' + "".join(
            "<td>" + "".join(f"<p>{x}</p>" for x in h) + "</td>" for h in (ha, hb)) + "</tr>"]
        for k in range(max(len(ia), len(ib))):
            rows.append("<tr>" + "".join(
                f'<td><span class="num">{k + 1}.</span> {xs[k]}</td>' if k < len(xs)
                else "<td></td>" for xs in (ia, ib)) + "</tr>")
        return ['<table class="parallel">' + "".join(rows) + "</table>"]

    def text_of(self, els):
        return NOTEREF_GAP.sub(r"\1", collapse(
            " ".join(self.inline(e) for e in els)).strip())

    levels = None             # layout mode: {div type: heading level}
    enum = "I."               # TYPST_ENUM: numbering of lists the review made
    verse_linebreaks = False   # VERSE_LINEBREAKS: verse lines broken as printed
    quote_block = False       # QUOTE_BLOCK: the print template sets #quote as a
                              # block (no marks); else as an inline quotation
    outline_marks = False     # OUTLINE_MARKS: outline levels set full width, each
                              # numbered point marked by its level (mark_point)
    run_in = set()

    def mark_point(self, el, t):
        """OUTLINE_MARKS: a reg paragraph's class and text (mark_point)."""
        return mark_point(layout.para_level(el) or 0, t, self.point_counts)

    def div_html(self, div, level):
        """Layout mode: a division's heads (h{level+1}, or a bold run-in
        paragraph for RUN_IN_DIVS) and its content."""
        out = []
        for h in div.findall(T + "head"):
            out += self.head_html(h, div, level)
        if self.layer == "reg" and any(h.get("next") for h in div.findall(T + "head")):
            self.blocks(div, level, out)      # its paragraph runs on from the head
            return finish(out)
        return out + self.blocks(div, level)

    def head_html(self, h, div, level):
        """A division's printed head: h{level+1}, or a bold run-in paragraph
        for RUN_IN_DIVS."""
        t = self.text(h)
        if not t:
            return []
        if self.layer == "reg" and h.get("prev"):
            return [RUN_ON + t]             # the review runs it on (join_run_on)
        if self.layer == "reg" and h.get("next"):
            return [f"<p>{t}</p>"]          # its paragraph runs on
        if div.get("type") in self.run_in:
            if self.layer == "reg" and div.get("type") in \
                    getattr(self, "settings", {}).get("RUN_IN_PLAIN", ()):
                return [f"<p>{t}</p>"]      # set as the paragraph it was printed as
            return [f'<p class="runin"><strong>{t}</strong></p>']
        return [f"<h{min(level + 1, 6)}>{t}</h{min(level + 1, 6)}>"]

    def layout_file(self, f, ident):
        """Layout mode: one file of the layout as a section, like division()."""
        self.notes = []
        title = f["title"]
        out = [f'<section id="{ident}">']
        if title:
            # EPUB["toc_short"] (0.83.0): the ebook's contents name the file by its short title
            # ("Chapter XII: Rash Anger"), as the print's contents do, the heading itself unchanged
            short = f.get("short") if getattr(self, "settings", {}).get("TOC_SHORT") else None
            attr = f' data-toc="{html.escape(short)}"' if short and short != title else ""
            # a layout file's "short_modern": the Modern English edition's own short title
            if short and f.get("short_modern"):
                attr += f' data-toc-modern="{html.escape(f["short_modern"])}"'
            out.append(f"<h3{attr}>{html.escape(title, quote=False)}</h3>")
        if f.get("kicker"):
            out.append(f'<p class="kicker">{html.escape(f["kicker"], quote=False)}</p>')
        subs = layout.subtitles(f)
        if subs:
            t = self.text(subs[0])
            if t and self.layer == "reg" and f.get("subtitle_rend") == "inset":
                out.append(f'<p class="inset summary">{t}</p>')      # a printed summary
            elif t and self.layer == "reg" and f.get("subtitle_rend") == "strong":
                out.append(f'<p class="subtitle strong">{t}</p>')    # bold, set off
            elif t and self.layer == "reg" and f.get("subtitle_rend") == "smallcaps":
                out.append(f'<p class="subtitle"><span class="smallcaps all">{t}</span></p>')
            elif t:
                out.append(f'<p class="subtitle">{t}</p>')
            for extra in subs[1:]:
                t = self.text(extra)
                if t:
                    out.append(f'<p class="subtitle">{t}</p>')
        after = bool(f.get("epigraph_after"))
        for pair in layout.epigraphs(f):
            ref, verse = (self.text(e) for e in pair)
            out.append(self.epigraph_div(ref, verse, after) if self.layer == "reg"
                       else f"<p>{verse}</p><p>{ref}</p>" if after
                       else f"<p>{ref}</p><p>{verse}</p>")
        for el in f["parts"]:
            if local(el) == "div":
                out += self.div_html(el, self.levels.get(el.get("type"), 2))
            elif local(el) == "head":       # a file starting inside a division
                div = el.getparent()
                out += self.head_html(el, div, self.levels.get(div.get("type"), 2))
            else:
                self.blocks([el], 2, out)      # may run on from the block before
            if self.summary_space() and layout.summary_end(el):
                out.append('<div class="space"></div>')     # as tei_extract
        out = finish(join_run_on(out))
        heads = [re.sub(r"<[^>]+>", "", x) for x in out if re.match(r"<h[1-6]>", x)]
        self.title = title or (heads[0] if heads else ident)
        out += self.notes_section()
        out.append("</section>")
        return out

    def notes_section(self):
        if not self.notes:
            return []
        out = ['<section class="notes">']
        for n, body in self.notes:
            body = curl(NOTEREF_GAP.sub(r"\1", body))
            out.append(f'<aside id="fn-{n}" class="note" epub:type="footnote" '
                       f'role="doc-footnote"><p><a href="#nr-{n}" '
                       f'role="doc-backlink">{self.marks.get(n, f"{n}.")}</a> {body}</p></aside>')
        out.append("</section>")
        return out

    def blocks(self, div, level=2, out=None):
        """HTML of a division's blocks: finished (quotes curled) when
        returned, or added unfinished to `out` when given, for the caller to
        finish once every block that may run on has joined."""
        if out is None:
            return finish(self.blocks(div, level, []))
        prev = None
        for c in div:
            if not isinstance(c.tag, str):
                continue
            n = local(c)
            if n in ("head", "pb", "speaker"):
                continue
            if self.summary_space() and prev is not None and layout.summary_end(prev):
                out.append('<div class="space"></div>')     # as tei_extract
            prev = c
            if n == "sp":
                # the speaker ("Christian:") opens the speech's first paragraph
                inner = self.blocks(c, level)
                spk = c.find(T + "speaker")
                name = self.text(spk) if spk is not None else ""
                k = next((i for i, x in enumerate(inner) if x.startswith("<p")), None)
                speech = self.layer == "reg" and getattr(self, "settings", {}).get("SPEECH_BLOCKS")
                if name and speech:
                    # SPEECH_BLOCKS: p.speech (hung, ebook.css), the name in small caps
                    m = re.fullmatch(r"(.*?)(\W*)", name, re.S)
                    name = f'<span class="smallcaps">{m.group(1)}</span>{m.group(2)}'
                if name and k is not None and inner[k].startswith(("<p>", '<p class="')):
                    j = inner[k].index(">") + 1
                    if speech and inner[k].startswith("<p>"):
                        inner[k] = '<p class="speech">' + name + " " + inner[k][j:]
                    else:
                        inner[k] = inner[k][:j] + name + " " + inner[k][j:]
                elif name:
                    inner.insert(0, f"<p>{name}</p>")
                out += inner
                continue
            if n == "note":
                # a margin note standing loose between blocks (beside a
                # head): its marker ends the block before
                t = self.node(c)
                if t and out and out[-1].endswith("</p>"):
                    out[-1] = out[-1][:-4] + t + "</p>"
                elif t and out and re.match(r"<h[1-6]>", out[-1]):
                    out[-1] = out[-1][:-5] + t + out[-1][-5:]
                elif t:
                    out.append(f"<p>{t}</p>")
                continue
            if n == "label" and c.get("type") == "head":
                if self.layer == "reg":       # a heading the edition adds
                    h = min(int(c.get("n", "3")) + 1, 6)
                    out.append(f"<h{h}>{self.text(c)}</h{h}>")
                continue
            if n == "epigraph" and self.layer == "reg":
                ref = self.text_of(c.findall(T + "bibl"))
                body = self.text_of([q for q in c if local(q) in ("q", "p")])
                if c.get("rend") == "quote":      # set as a quotation
                    t = " ".join(x for x in (ref, body) if x)
                    if t and self.quote_block:
                        out.append(f"<blockquote><p>{t}</p></blockquote>")
                    elif t:
                        out.append(f'<p class="quote">\u201c{t}\u201d</p>')
                    continue
                after = False
                if not ref:                # a reference within the verse's text
                    ref, body, after = epigraph_parts(body)
                out.append(self.epigraph_div(ref, body, after))
                continue
            if n == "p" and c.get("rend") == "epigraph" and self.layer == "reg":
                out.append(self.epigraph_div(*epigraph_parts(self.text(c))))
                continue
            if n == "p" and layout.p_blocks(c, self.layer == "reg"):
                out += self.split_p(c)
                continue
            if n == "p" or \
                    (n == "q" and c.get("rend") in ("quote", "inset") and c.find(T + "p") is None):
                t = self.text(c)
                if t and self.layer == "reg" and c.get("rend") == "quote":
                    if self.quote_block:
                        self.add_block(out, c, f"<blockquote><p>{t}</p></blockquote>")
                    else:
                        t = f"\u201c{t}\u201d"      # as Typst sets #quote[...]
                        self.add_block(out, c, f'<p class="quote">{t}</p>')
                elif t and self.layer == "reg" and c.get("rend") in ("center", "inset"):
                    self.add_block(out, c, f'<p class="{c.get("rend")}">{t}</p>')
                elif t and self.layer == "reg" and (self.outline_marks or layout.para_level(c)):
                    self.add_block(out, c, outline_para(
                        t, layout.para_level(c) or 0, self.point_counts if self.outline_marks else None))
                elif t:
                    self.add_block(out, c, f"<p>{t}</p>")
                else:
                    self.add_block(out, c, "")      # remembered as empty
                continue
            if n == "list" and self.layer == "reg" and c.get("rend") == "inline":
                self.add_block(out, c, f"<p>{self.text(c)}</p>")   # in the sentence
            elif n == "list":
                out += self.list_html(c)
            elif n == "quote":
                # a quotation block of the source: one paragraph, as Typst sets
                # #quote[...] with its lines run together
                # (VERSE_LINEBREAKS: verse lines broken as printed; in a
                # section made of verse a stanza is a plain paragraph)
                parts = []
                br = "<br/>" if self.verse_linebreaks else " "
                for x in c:
                    if not isinstance(x.tag, str):
                        continue
                    if local(x) == "lg":
                        # a line indented as printed (l rend="indentN"): N em spaces
                        lines = [indent_html(self.text(l), l) for l in x if isinstance(l.tag, str)]
                        parts.append(br.join(l_ for l_ in lines if l_))
                    else:
                        parts.append(self.text(x))
                t = " ".join(p_ for p_ in parts if p_)
                if t and layout.verse_division(c):
                    out.append(f'<p class="verse">{t}</p>')
                elif t:
                    out.append(f"<blockquote><p>{t}</p></blockquote>")
            elif n == "lg" and self.layer == "reg" and c.get("rend") == "paragraphs":
                for x in c:             # verse set a line to a paragraph
                    if isinstance(x.tag, str) and local(x) == "l":
                        for h in self.para(x):
                            self.add_block(out, x, h)
            elif n in ("closer", "opener") and getattr(self, "settings", {}).get("CLOSER_PLAIN"):
                sig = [True]
                for x in c:             # salute ...: plain paragraphs; signature: set right
                    if isinstance(x.tag, str) and local(x) != "pb":
                        if local(x) == "signed":
                            self.signature(out, x, self.text(x), sig)
                            continue
                        for h in self.para(x):
                            self.add_block(out, x, h)
            elif n == "closer" and layout.closer_lines(c, self.layer) is not None:
                sig = [True]
                for x in layout.closer_lines(c, self.layer):
                    if local(x) in ("signed", "item"):      # a signatory
                        self.signature(out, x, self.text(x), sig)
                        continue
                    for h in self.para(x):
                        self.add_block(out, x, h)
            elif n == "closer":
                signed = c.find(T + "signed")
                if signed is None:
                    # a closer of words only, no signature: a paragraph of its own
                    for h in self.para(c):
                        self.add_block(out, c, h)
                    continue
                his = [x for x in signed if local(x) == "hi"]
                if his:
                    last = his[-1]
                    before = etree.Element("x")
                    before.text = signed.text
                    for x in signed:
                        if x is last:
                            break
                        before.append(copy.deepcopy(x))
                    right = collapse(self.node(last)).strip()
                    if self.layer == "reg":
                        sig = [True]
                        self.signature(out, None, self.text(before), sig)
                        self.signature(out, None, right, sig)
                    else:
                        out.append(f'<p class="closer">{self.text(before)}</p>')
                        out.append(f'<p class="signature">{right}</p>')
                elif self.layer == "reg" and getattr(self, "settings", {}).get("SIGNATURE_NAME_LINE") and \
                        (m := layout.SIGNATURE_NAME.match(self.text(signed))):
                    sig = [True]       # the name in capitals a line of its own
                    self.signature(out, None, m.group(1), sig)
                    self.signature(out, None, m.group(2), sig)
                elif self.layer == "reg":
                    self.signature(out, signed, self.text(signed), [True])
                else:
                    out += self.para(signed, "signature")
            elif n == "signed":         # a signature standing in the division
                self.signature(out, c, self.text(c), [True])
            elif n == "trailer":
                out += self.trailer(c)
            elif n == "div" and self.levels is not None:
                out += self.div_html(c, self.levels.get(c.get("type"), level + 1))
            elif n in ("div", "argument") or (n == "q" and c.find(T + "p") is not None):
                out += self.blocks(c)
            else:
                for h in self.para(c) or [""]:
                    self.add_block(out, c, h)
        return out

    def heading(self, div):
        heads = div.findall(T + "head")
        ed = next((h for h in heads if h.get("type") == "edition"), None)
        if div.get("type") == "chapter" and self.layer == "reg" and ed is not None:
            return [f"<h3>{self.text(ed)}</h3>"]
        if div.get("type") == "chapter":
            sub = next((h for h in heads if h.get("type") == "sub"), None)
            first = next((h for h in heads if h.get("type") is None), None)
            if self.layer == "reg" and sub is None and first is not None:
                return [f"<h3>{self.text(first)}</h3>"]     # a single plain head
            if self.layer == "reg":
                t = self.text(sub).rstrip(".") if sub is not None else ""
                return [f"<h3>{div.get('n')}. {t}</h3>"]
            out = [f"<h3>{self.text(first)}</h3>"] if first is not None else []
            if sub is not None:
                out.append(f'<p class="subhead"><em>{self.text(sub)}</em></p>')
            return out
        ed = next((h for h in heads if h.get("type") == "edition"), None)
        printed = next((h for h in heads if h.get("type") is None), None)
        h = ed if (self.layer == "reg" and ed is not None) else printed
        return [f"<h3>{self.text(h)}</h3>"] if h is not None else []

    def division(self, div, ident):
        """Lines for one division, its notes at the end as EPUB 3 footnotes:
        readers that support it show a note as a pop-up and hide the aside,
        the rest show the notes after the chapter."""
        self.notes = []
        head = finish(self.heading(div))
        self.title = re.sub(r"<[^>]+>", "", head[0]) if head else ident
        out = [f'<section id="{ident}">'] + head + self.blocks(div)
        for tr in following_trailers(div):
            out += finish(self.trailer(tr))
        if self.notes:
            out.append('<section class="notes">')
            for n, body in self.notes:
                body = curl(NOTEREF_GAP.sub(r"\1", body))
                out.append(f'<aside id="fn-{n}" class="note" epub:type="footnote" '
                           f'role="doc-footnote"><p><a href="#nr-{n}" '
                           f'role="doc-backlink">{self.marks.get(n, f"{n}.")}</a> {body}</p></aside>')
            out.append("</section>")
        out.append("</section>")
        return out


def add_text_args(ap):
    """The text options shared with tei_extract.py."""
    ap.add_argument("--layer", choices=["reg", "orig"], default="reg")
    ap.add_argument("--expand", action="store_true")
    ap.add_argument("--mark-supplied", action="store_true")
    ap.add_argument("--only-auto", action="store_true")
    ap.add_argument("--show-gaps", action="store_true")


def renderer(a, root=None):
    r = HtmlR(a.layer, a.expand, a.mark_supplied, a.only_auto, a.show_gaps)
    if root is not None:
        r.index(root)
    return r


def tei_title(root):
    t = root.find(f"{T}teiHeader/{T}fileDesc/{T}titleStmt/{T}title")
    return collapse("".join(t.itertext())).strip() if t is not None else ""


def file_ident(name):
    """An XHTML id / file stem for a layout file (vol-1/01-x.typ -> vol-1-01-x)."""
    return re.sub(r"[^A-Za-z0-9]+", "-", re.sub(r"\.typ$", "", name)).strip("-")


def divisions(root, r, cfg=None, only=None):
    """(id, heading text, lines) for the dedication and each chapter, or for
    each file of the book's LAYOUT (cfg: the book's editorial.py settings);
    only: path prefixes of the layout files to include (one volume)."""
    files = layout.book_layout(root, cfg or {})
    if files is not None and only:
        files = [f for f in files if f["file"].startswith(tuple(only))]
    r.enum = (cfg or {}).get("TYPST_ENUM", "I.")
    r.quote_block = (cfg or {}).get("QUOTE_BLOCK", False)
    r.outline_marks = (cfg or {}).get("OUTLINE_MARKS", False)
    r.point_counts = [0] * len(POINT_MARKS)
    r.verse_linebreaks = (cfg or {}).get("VERSE_LINEBREAKS", False)
    if (cfg or {}).get("SMALLCAPS"):
        r.settings = dict(getattr(r, "settings", {}), SMALLCAPS=cfg["SMALLCAPS"])
    if (cfg or {}).get("CLOSER_PLAIN"):
        r.settings = dict(getattr(r, "settings", {}), CLOSER_PLAIN=True)
    if (cfg or {}).get("SIGNATURE_NAME_LINE"):
        r.settings = dict(getattr(r, "settings", {}), SIGNATURE_NAME_LINE=True)
    if (cfg or {}).get("SPEECH_BLOCKS"):
        r.settings = dict(getattr(r, "settings", {}), SPEECH_BLOCKS=True)
    if (cfg or {}).get("SUMMARY_SPACE"):
        r.settings = dict(getattr(r, "settings", {}), SUMMARY_SPACE=cfg["SUMMARY_SPACE"])
    if (cfg or {}).get("RUN_IN_PLAIN"):
        r.settings = dict(getattr(r, "settings", {}), RUN_IN_PLAIN=set(cfg["RUN_IN_PLAIN"]))
    if (cfg.get("EPUB") or {}).get("toc_short"):
        r.settings = dict(getattr(r, "settings", {}), TOC_SHORT=True)
    if files is not None:
        r.levels, r.run_in = layout.div_levels(cfg)
        for f in files:
            if f.get("part"):
                # a part page before the file (its title an h2; the files
                # after it nest under it in the contents)
                pid = "part-" + re.sub(r"[^a-z0-9]+", "-", f["part"].lower()).strip("-")
                title = html.escape(f["part"], quote=False)
                # the Modern English edition's own part title, which tei_epub.py sets or takes out
                own = f' data-modern="{html.escape(f["part_modern"])}"' if f.get("part_modern") else ""
                yield pid, f["part"], [f'<section id="{pid}" class="part"{own}>',
                                       f"<h2>{title}</h2>", "</section>"]
            ident = file_ident(f["file"])
            lines = r.layout_file(f, ident)
            yield ident, html.unescape(r.title), lines
        return
    for div in root.iter(T + "div"):
        typ = div.get("type")
        if typ == "dedication":
            ident = "dedication"
        elif typ == "chapter":
            ident = f"chapter-{int(div.get('n')):02d}"
        else:
            continue
        lines = r.division(div, ident)
        yield ident, html.unescape(r.title), lines


# languages read from right to left (their pages say so; the ebook turns its pages that way)
RTL = {"ar", "arc", "ckb", "dv", "fa", "he", "ku-Arab", "ps", "sd", "syr", "ug", "ur", "yi"}


def is_rtl(lang):
    return lang in RTL or lang.split("-")[0] in RTL or "-Arab" in lang


def xhtml(title, body, css=(), lang="en"):
    """A complete XHTML document; raises if it is not well-formed."""
    links = "".join(f'<link rel="stylesheet" type="text/css" href="{html.escape(c)}"/>'
                    for c in css)
    doc = ("<?xml version=\"1.0\" encoding=\"utf-8\"?>\n<!DOCTYPE html>\n"
           '<html xmlns="http://www.w3.org/1999/xhtml" '
           f'xmlns:epub="http://www.idpf.org/2007/ops" lang="{lang}" xml:lang="{lang}"{' dir="rtl"' if is_rtl(lang) else ''}>\n'
           f'<head><meta charset="utf-8"/><title>{html.escape(title)}</title>{links}</head>\n'
           "<body>\n" + "\n".join(body) + "\n</body>\n</html>\n")
    etree.fromstring(doc.encode("utf-8"))
    return doc


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tei")
    ap.add_argument("out")
    add_text_args(ap)
    ap.add_argument("--front")
    ap.add_argument("--title")
    ap.add_argument("--css", action="append", default=[])
    a = ap.parse_args()
    root = etree.parse(a.tei).getroot()
    r = renderer(a, root)
    body = []
    if a.front:
        body.append(Path(a.front).read_text(encoding="utf-8").strip())
    for _, _, lines in divisions(root, r, layout.settings(a.tei)):
        body += lines
    Path(a.out).write_text(xhtml(a.title or tei_title(root), body, a.css),
                           encoding="utf-8")
    print(f"wrote {a.out}: {r.note_no} notes ({a.layer} layer)")


if __name__ == "__main__":
    main()
