#!/usr/bin/env python3
"""
Extract Typst chapters from an (enriched) EEBO-TCP TEI file.

  python3 tei_extract.py EDITION.tei.xml OUTDIR --layer reg|orig [options]

--layer reg    the modern reading text: every <choice> gives its <reg>
               (or <expan>), editorial lists and headings are used.
--layer orig   the text as printed: every <choice> gives its <orig>
               (or <abbr>, with the macron shown), printed headings,
               printed list numerals.

Options:
  --expand            in the orig layer, show abbreviations expanded
                      (fro̅ -> from) instead of with the macron
  --mark-supplied     wrap reconstructed letters in ⟨ ⟩
  --only-auto         in the reg layer, ignore the editor's decisions and use
                      only the machine pass (for auditing the review)
  --show-gaps         in the orig layer, show illegible print as the TCP
                      transcribers marked it (•, 〈…〉) instead of the
                      reconstructed letters

Writes dedication.typ and chapter-NN.typ in OUTDIR (the layout used by
books/william-perkins/christian-economy in the books repository). Works on
the untouched TCP file too (it simply has no <choice> elements).
"""

import argparse
import copy
import re
from pathlib import Path

from lxml import etree

import sources

import layout

NS = "http://www.tei-c.org/ns/1.0"
T = "{%s}" % NS
ESC_RE = re.compile(r"([\\#\$\*_`<>@\[\]])")


def local(el):
    return etree.QName(el).localname if isinstance(el.tag, str) else None


def esc(s):
    return ESC_RE.sub(r"\\\1", s)


# Inline elements an lb can sit inside without leaving its block; a reading
# (orig/reg, abbr/expan, sic/corr) is one of a choice's alternatives, so its
# siblings are not text that follows it.
LB_INLINE = {"hi", "seg", "q", "foreign", "emph", "ref", "name", "persName",
             "placeName", "title", "said", "choice", "supplied"}
LB_READING = {"orig", "reg", "abbr", "expan", "sic", "corr"}
LB_EMPTY = {"lb", "pb", "milestone", "fw", "anchor"}


def trailing_lb(lb):
    """True when nothing but space follows this lb in its block (CCEL's
    <br/> before </p>): a line break there ends no line, and in Typst it
    would escape the closing bracket of #quote[...] ("thee. \\]")."""
    if (lb.tail or "").strip():
        return False
    x = lb
    while True:
        if local(x) not in LB_READING:
            for sib in x.itersiblings():
                if isinstance(sib.tag, str) and local(sib) not in LB_EMPTY:
                    return False
                if (sib.tail or "").strip():
                    return False
        p = x.getparent()
        if p is None or local(p) not in LB_INLINE | LB_READING:
            return True
        if local(p) not in LB_READING and (p.tail or "").strip():
            return False
        x = p


def block_start_escape(s, numerals=True):
    """Typst treats '1. ', '- ', '+ ', '= ' and '//' at the start of a
    block as markup; escape them. numerals=False leaves '3. ' alone, so a
    numbered paragraph is set as a numbered item (TYPST_NUMBERED_PARAGRAPHS)."""
    if numerals:
        s = re.sub(r"^(\d+)\.(\s)", r"\1\\.\2", s)
    s = re.sub(r"^([-+=])(\s)", r"\\\1\2", s)
    s = re.sub(r"^/(/)", r"\\/\1", s)
    return s


class R:
    def __init__(self, layer, expand=False, mark_supplied=False, only_auto=False,
                 show_gaps=False):
        self.show_gaps = show_gaps
        self.layer = layer
        self.moved = {}             # anchor id -> note placed there by the review
        self.expand = expand
        self.mark = mark_supplied
        self.only_auto = only_auto
        self.root = None            # the document (index)

    def index(self, root):
        """Notes the review moved: note[@target] is shown at its anchor in
        the reg layer and where it was printed in the orig layer."""
        self.root = root
        for n in root.iter(T + "note"):
            tgt = n.get("target")
            if tgt and tgt.startswith("#"):
                self.moved[tgt[1:]] = n

    def note_shown(self, c):
        ana = c.get("ana")
        if self.layer == "reg":
            return ana != "#print-only" and not c.get("target")
        return ana != "#edition-only"

    # -- output format (Typst); tei_to_html.py overrides these ----------
    def esc(self, s):
        return esc(s)

    def after_call(self, prev):
        """Does prev end a Typst call (#emph[..], #footnote[..]), so that a
        following ( or [ would be read as more arguments?"""
        return prev.endswith("]") and not prev.endswith("\\]")

    def sup(self, inner):
        return f"#super[{inner}]"

    def emph(self, inner):
        return f"#emph[{block_start_escape(inner)}]"

    def footnote(self, body, mark=None):
        """mark: a note the edition sets with its printed mark (note/@rend
        "mark", Gouge's * references), not a number."""
        if mark:
            return f'#footnote(numbering: (..) => "{mark}")[{block_start_escape(body)}]'
        return f"#footnote[{block_start_escape(body)}]"

    def linebreak(self):
        """A line break of a modern source (CCEL <br/>), with VERSE_LINEBREAKS."""
        return " \\ "

    def section_mark(self, n):
        """A section number of the print's margin: no text, a mark the book's .typ draws
        (#show <secmark>)."""
        return f'#metadata("{n}")<secmark>'

    def smallcaps(self, inner):
        """seg[@rend="smallcaps"] (CCEL's small capitals), as SMALLCAPS says:
        "strong" sets it bold (for a font without small capitals),
        "smallcaps" as #smallcaps, None as plain text."""
        how = getattr(self, "settings", {}).get("SMALLCAPS")
        if how == "strong":
            return f"#strong[{block_start_escape(inner)}]"
        if how == "smallcaps":
            return f"#smallcaps[{block_start_escape(inner)}]"
        return inner

    # -- inline ----------------------------------------------------------
    def inline(self, el, in_numbered=False):
        kids = list(el)
        lead = el.text or ""
        if kids and noise(lead, None, kids[0], leading=True):
            lead = ""
        parts = [("t", self.esc(lead))]
        for i, c in enumerate(kids):
            parts.append(("n" if local(c) in ("note", "anchor") else "e",
                          self.node(c, in_numbered)))
            nxt = kids[i + 1] if i + 1 < len(kids) else None
            raw_tail = c.tail or ""
            if noise(raw_tail, c, nxt):
                raw_tail = ""
            parts.append(("t", self.esc(raw_tail)))
        out = []
        for i, (k, s) in enumerate(parts):
            if k != "n" and s and s[0] in "([;" and self.after_call("".join(out)):
                s = "\\" + s                 # "#emph[x](y)" would call emph again
            if k == "n" and s:
                before = "".join(out)
                after = "".join(x for _, x in parts[i + 1:])
                # footnote anchored between two words: keep the words apart
                if before[-1:].isspace() and after[:1].isalnum():
                    s += " "
            out.append(s)
        return "".join(out)

    def node(self, c, in_numbered=False):
        if not isinstance(c.tag, str):
            return ""                                    # comments
        n = local(c)
        if n == "choice":
            return self.choice(c)
        if n == "supplied":
            if self.show_gaps and self.layer == "orig":
                g = c.find(T + "gap")
                if g is not None:
                    return self.node(g)
            t = self.esc(c.text or "")
            return f"⟨{t}⟩" if self.mark else t
        if n == "gap":
            if c.get("reason") == "duplicate":
                return ""
            d = c.find(T + "desc")
            return self.esc(d.text if d is not None and d.text else "•")
        if n == "g":
            ref = c.get("ref")
            if ref in ("char:EOLhyphen", "char:EOLunhyphen"):
                return ""
            if ref == "char:abque":
                return "ꝗ"
            return self.esc(c.text or "")
        if n == "hi":
            inner = self.inline(c, in_numbered)
            if c.get("rend") == "sup":
                return self.sup(inner)
            ana = c.get("ana")
            if (ana == "#print-only" and self.layer == "reg") or \
                    (ana == "#edition-only" and self.layer == "orig"):
                return inner                 # italic in one layer only
            if not inner.strip():
                return inner
            lead = inner[:len(inner) - len(inner.lstrip())]
            trail = inner[len(inner.rstrip()):]
            return f"{lead}{self.emph(inner.strip())}{trail}"
        if n == "note":
            if not self.note_shown(c):
                return ""
            body = collapse(self.inline(c)).strip()
            return self.footnote(body, note_mark(c, self.layer)) if body else ""
        if n == "anchor":
            note = self.moved.get(c.get("{http://www.w3.org/XML/1998/namespace}id"))
            if self.layer != "reg" or note is None:
                return ""
            body = collapse(self.inline(note)).strip()
            return self.footnote(body, note_mark(note, self.layer)) if body else ""
        if n == "label":
            if self.layer == "reg" and in_numbered:
                return ""
            return self.inline(c)
        if n == "expan":                                   # TCP <expan><am/><ex/>
            if self.layer == "orig" and not self.expand:
                am = c.find(T + "am")
                return "".join(self.node(x) for x in am) if am is not None else ""
            ex = c.find(T + "ex")
            return self.esc(ex.text or "") if ex is not None else ""
        if n == "seg" and c.get("rend") == "smallcaps":
            inner = self.inline(c, in_numbered)
            if c.get("ana") == "#edition-only" and self.layer == "orig":
                return inner                 # this edition's small capitals
            if not inner.strip():
                return inner
            lead = inner[:len(inner) - len(inner.lstrip())]
            trail = inner[len(inner.rstrip()):]
            return f"{lead}{self.smallcaps(inner.strip())}{trail}"
        if n == "lb" and getattr(self, "settings", {}).get("VERSE_LINEBREAKS"):
            return "" if trailing_lb(c) else self.linebreak()
        if n == "milestone" and c.get("unit") == "section":
            # the margin's section number (sources.sections)
            skip = "print" if self.layer == "reg" else "edition"
            return "" if c.get("ed") == skip else self.section_mark(c.get("n"))
        if n in ("pb", "lb", "milestone", "fw"):
            return ""
        if n == "table" and self.layer == "reg":
            # read into its sentence, column by column (layout.table_reading)
            _mode, blocks = layout.table_reading(c)
            # a cell whose reading opens with punctuation (the review's
            # "exceed: in the necessity") follows the one before unspaced
            out = ""
            for cell in (cell for _m, cells in blocks for cell in cells):
                t = self.inline(cell)
                if not t.strip():
                    continue
                if out and re.match(r"\s*(?:#\w+\[|<[^>]+>)*[,.;:)]", t):
                    out = out.rstrip() + t.lstrip()
                else:
                    out += (" " if out else "") + t
            return out
        return self.inline(c, in_numbered)                 # seg, q, bibl, ...

    def choice(self, c):
        orig = c.find(T + "orig")
        regs = c.findall(T + "reg")
        reg = None
        if regs:
            ed = [x for x in regs if x.get("resp") == "#editor"]
            au = [x for x in regs if x.get("resp") == "#auto"]
            if self.only_auto:
                reg = au[0] if au else None
                if reg is None and orig is not None:
                    return self.inline(orig)
            else:
                reg = (ed or au or regs)[0]
        abbr, expan = c.find(T + "abbr"), c.find(T + "expan")
        if orig is not None and reg is not None:
            if self.layer == "reg":
                return self.inline(reg) if len(reg) else self.esc(reg.text or "")
            return self.inline(orig)
        if abbr is not None and expan is not None:
            if self.layer == "reg" or self.expand:
                if self.only_auto and expan.get("resp") and expan.get("resp") != "#auto":
                    return self.inline(abbr)
                return self.esc(expan.text or "")
            return self.inline(abbr)
        return self.inline(c)

    # -- blocks ----------------------------------------------------------
    def para(self, el):
        enum = getattr(self, "settings", {}).get("TYPST_NUMBERED_PARAGRAPHS") == "enum"
        return block_start_escape(collapse(self.inline(el)).strip(),
                                  numerals=not (enum and self.layer == "reg"))

    def list_block(self, lst, depth=0, lines=None):
        """A list; in the reg layer a numbering of the edition's own
        (list/@rend, a start in the first item's @n) is set in a #[ ... ]
        scope, and a paragraph inside an item is indented under it."""
        lines = [] if lines is None else lines
        numbered = lst.get("type") == "numbered"
        head = lst.find(T + "head")
        if head is not None and depth == 0:
            lines.append(f"#strong[{collapse(self.inline(head)).strip()}]")
            lines.append("")
        items = lst.findall(T + "item")
        ind = "  " * depth
        args = []
        if numbered and self.layer == "reg":
            if lst.get("rend"):
                args.append(f'numbering: "{lst.get("rend")}"')
            if items and items[0].get("n"):
                args.append(f"start: {items[0].get('n')}")
            if lst.get("style") == "indent":
                # set in under its point, its numbers past a paragraph's indent;
                # under a paragraph at an outline level, one level below it
                lvl = layout.list_level(lst)
                args.append(f"indent: {layout.level_em(lvl + 1):.1f}em" if lvl
                            else f"indent: {LIST_INDENT}")
        if args:
            lines += [ind + "#[", ind + f"#set enum({', '.join(args)})"]
        # a diagram (list/@rend="diagram", DIAGRAM_LISTS: a genealogy printed
        # as a tree) is one scope labelled <diagram>, which the template
        # draws as a tree, whole, never across pages (fgbooks 0.14.0)
        diagram = (self.layer == "reg" and depth == 0 and not numbered and
                   lst.get("rend") == "diagram")
        # diagram lists with nothing between them (two trees printed side
        # by side) are one illustration, in one scope
        if diagram and not joined_diagram(lst.getprevious(), lst):
            lines += ["#["]
        for item in items:
            body = etree.Element("item-body")
            body.text = item.text
            # an item the review carried on into the list before it from the
            # paragraph after (build_tei.merge_lists): printed as a paragraph
            carried = item.get("change") == "#review" and not item.get("rend")
            subs = []
            for c in item:
                if local(c) == "table" and self.layer == "orig" and carried:
                    subs.append(c)                 # row by row, as printed
                    continue
                if local(c) == "table" and self.layer == "reg" and \
                        layout.table_reading(c)[0] == "brace":
                    # a brace set as an item (Gouge's "4. Good will. Under
                    # which are comprised—"): its label is the item's text,
                    # its branches a list under it
                    for marker, cells in layout.table_reading(c)[1]:
                        if marker == "¶":
                            for cell in cells:
                                x = copy.deepcopy(cell)
                                x.tail = " "
                                body.append(x)
                    subs.append(c)
                    if c.tail:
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
            text_parts = [self.inline(body, numbered)]
            txt = collapse("".join(text_parts)).strip()
            if txt:
                if self.layer == "reg" and item.get("rend") == "paragraph":
                    if lines and lines[-1] != "":
                        lines.append("")       # not a run-on of the list before
                    lines += [block_start_escape(txt), ""]     # set as a paragraph
                elif numbered and self.layer == "reg":
                    lines.append("  " * depth + "+ " + txt)
                elif numbered and lst.get("subtype") != "printed":
                    # run-in in print: the numerals stay in the text
                    lines.append(block_start_escape(txt))
                    lines.append("")
                elif self.layer == "orig" and (lst.get("type") == "bulleted" or carried):
                    lines += [block_start_escape(txt), ""]     # the edition's list
                else:
                    lines.append("  " * depth + "- " + block_start_escape(txt))
            for s in subs:
                if local(s) == "list":
                    self.list_block(s, depth + 1, lines)
                    continue
                if local(s) == "table" and self.layer == "orig":
                    lines += table_lines(self, s)
                    continue
                if local(s) == "table":            # a brace's branches
                    for marker, cells in layout.table_reading(s)[1]:
                        t = collapse(" ".join(self.inline(c) for c in cells)).strip()
                        if marker in ("+", "-") and t:
                            lines.append("  " * (depth + 1) + marker + " " + t)
                    continue
                t = self.para(s)
                if not t:
                    continue
                if self.layer == "reg" and s.get("prev"):
                    # runs on from the item's text (or the block before it)
                    k = max(i for i, x in enumerate(lines) if x.strip())
                    lines[k] += ("" if s.get("rend") == "run-on" else " ") + t
                    continue
                if lines and lines[-1] != "":
                    lines.append("")
                if self.layer == "reg" and numbered:
                    lines += [ind + "  " + t, ""]
                else:
                    lines += [block_start_escape(t), ""]
        if diagram and not joined_diagram(lst, lst.getnext()):
            lines.append(ind + "] <diagram>")
        elif args:
            lines.append(ind + "]")
        return lines


# a list/@style="indent" is set in two first-line indents, under its point
LIST_INDENT = "24pt"


def joined_diagram(a, b):
    """Two diagram lists side by side: b straight after a, nothing between."""
    return (a is not None and b is not None and isinstance(a.tag, str) and
            isinstance(b.tag, str) and local(a) == local(b) == "list" and
            a.get("rend") == b.get("rend") == "diagram" and not (a.tail or "").strip())


def collapse(s):
    return re.sub(r"\s+", " ", s)


def bracket_end(s, i):
    """The index of the "]" closing the "[" at s[i] (escapes and nesting
    respected), or None."""
    depth = 0
    k = i
    while k < len(s):
        ch = s[k]
        if ch == "\\":
            k += 2
            continue
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                return k
        k += 1
    return None


EMPH = "#emph["
NOTE_RE = re.compile(r'#footnote(\(numbering: \(\.\.\) => "[^"]*"\))?\[')


def note_mark(note, layer):
    """The printed mark a note[@rend="mark"] is set with in the edition (its
    @n), else None; the orig layer numbers every note, as the TCP is read."""
    return note.get("n") if layer == "reg" and note.get("rend") == "mark" else None


def trailing_notes(inner):
    """Split the footnotes that end an italic run off it: (text, notes)."""
    notes = ""
    while inner.endswith("]"):
        at = next((m.start() for m in NOTE_RE.finditer(inner)
                   if bracket_end(inner, m.end() - 1) == len(inner) - 1), None)
        if at is None or not inner[:at].strip():
            break
        notes = inner[at:] + notes
        inner = inner[:at]
    return inner, notes


def tidy_emph(s):
    """Italics as a person types them. The TEI marks italics word by word,
    so the renderer gives "#emph[We] #emph[ought]" and "#emph[Cor]#emph[.]":
    runs separated only by spaces are one run ("#emph[We ought]"), and a
    footnote that ends a run is set after it ("#emph[forsaken]#footnote[..]"),
    so its marker is not italic."""
    out, i = [], 0
    while i < len(s):
        if s.startswith(EMPH, i):
            j = bracket_end(s, i + len(EMPH) - 1)
            if j is None:
                out.append(s[i:])
                break
            inner = tidy_emph(s[i + len(EMPH):j])
            k = j + 1
            inner, notes = trailing_notes(inner)
            while not notes:
                ws = re.match(r"[ \t]*", s[k:]).group(0)
                if not s.startswith(EMPH, k + len(ws)):
                    break
                j2 = bracket_end(s, k + len(ws) + len(EMPH) - 1)
                if j2 is None:
                    break
                inner, notes = trailing_notes(inner + ws + tidy_emph(s[k + len(ws) + len(EMPH):j2]))
                k = j2 + 1
            out.append(EMPH + inner + "]" + notes)
            i = k
        elif s[i] == "\\":
            out.append(s[i:i + 2])
            i += 2
        else:
            out.append(s[i])
            i += 1
    return "".join(out)


def noise(text, prev, nxt, leading=False):
    """XML indentation that is not a real space: whitespace-only text with a
    newline between two g/gap elements (or before a first g/gap child).
    Only matters for raw TCP files; the enriched file has none inside words."""
    if not text or text.strip() or "\n" not in text:
        return False
    j = ("g", "gap", "supplied")
    if leading:
        return nxt is not None and local(nxt) in j
    return prev is not None and nxt is not None and local(prev) in j and local(nxt) in j


def summary_space(r):
    """SUMMARY_SPACE (editorial.py): the space set after a printed summary in
    the text (layout.summary_end), as "0.8em"; None for none."""
    return getattr(r, "settings", {}).get("SUMMARY_SPACE") if r.layer == "reg" else None


def div_blocks(r, div, level=2, lines=None):
    """Render the non-heading content of a division as Typst lines (added to
    `lines` when given, so a block can run on into the one before it)."""
    lines = [] if lines is None else lines
    enum_set = False
    prev = None
    for c in div:
        if not isinstance(c.tag, str):
            continue
        n = local(c)
        if n in ("head", "pb", "speaker"):
            continue
        if summary_space(r) and prev is not None and layout.summary_end(prev):
            # a little space before the text; #v is layout, which the review drops
            lines += [f"#v({summary_space(r)})", ""]
        prev = c
        if n == "sp":
            lines += sp_lines(r, c, level)
            continue
        if n == "note":
            # a margin note standing loose between blocks (beside a head):
            # its marker ends the block before
            t = r.node(c)
            if t and len(lines) >= 2 and lines[-1] == "" and lines[-2]:
                lines[-2] += t
            elif t:
                lines += [t, ""]
            continue
        if n == "p" and layout.p_blocks(c, r.layer == "reg"):
            lines += split_p_lines(r, c)
        elif n == "p" or \
                (n == "q" and c.get("rend") in ("quote", "inset") and c.find(T + "p") is None):
            t = r.para(c)
            if t and r.layer == "reg" and c.get("rend") == "quote":
                t = f"#quote[{t}]"
            if t and r.layer == "reg" and c.get("rend") == "inset":
                t = f"#block(inset: (x: 1em))[{t}]"      # set off, both sides
            if t and r.layer == "reg" and layout.para_level(c):
                t = f"{layout.pad(layout.para_level(c))}{t}{layout.PAD_END}"     # its outline level
            elif t and r.layer == "reg" and not c.get("rend") and layout.after_level(c):
                # back at the top level after set-in paragraphs: a paragraph
                # after a block keeps no indent of its own, so give it one
                t = f"{layout.PAR_INDENT}[{t}]"
            if t and r.layer == "reg" and c.get("rend") == "center" and not \
                    (c.get("prev") and c.get("prev")[1:] not in r.__dict__.get("empty_blocks", ())):
                t = f"#align(center)[{t}]"      # centered in the source (CCEL)
            if t and r.layer == "reg" and c.get("rend") == "epigraph":
                lines += epigraph_block(*epigraph_parts(t))
                continue
            add_block(r, lines, c, t)
        elif n == "list" and r.layer == "reg" and c.get("rend") == "inline":
            add_block(r, lines, c, collapse(r.inline(c)).strip())   # in the sentence
        elif n == "list":
            enum = getattr(r, "settings", {}).get("TYPST_ENUM", "I.")
            if c.get("type") == "numbered" and r.layer == "reg" and not enum_set and enum:
                lines += [f'#set enum(numbering: "{enum}")', ""]
                enum_set = True
            lines += r.list_block(c)
            lines.append("")
        elif n == "lg" and r.layer == "reg" and c.get("rend") == "paragraphs":
            for x in c:                 # verse set a line to a paragraph
                if isinstance(x.tag, str) and local(x) == "l":
                    add_block(r, lines, x, r.para(x))
        elif n in ("closer", "opener") and getattr(r, "settings", {}).get("CLOSER_PLAIN"):
            sig = [True]
            for x in c:                 # salute ...: plain paragraphs; signature: set right
                if isinstance(x.tag, str) and local(x) not in ("pb",):
                    if local(x) == "signed":
                        signature_block(r, lines, x, r.para(x), sig)
                    else:
                        add_block(r, lines, x, r.para(x))
        elif n == "closer" and layout.closer_lines(c, r.layer) is not None:
            sig = [True]
            for x in layout.closer_lines(c, r.layer):
                if local(x) in ("signed", "item"):      # a signatory
                    signature_block(r, lines, x, r.para(x), sig)
                else:
                    add_block(r, lines, x, r.para(x))
        elif n == "closer":
            signed = c.find(T + "signed")
            if signed is None:
                # a closer of words only, no signature (Bunyan's "Amen.", Edwards's
                # "AMEN."): a paragraph of its own, as printed
                add_block(r, lines, c, r.para(c))
                continue
            his = [x for x in signed if local(x) == "hi"]
            if his and r.layer != "reg":
                last = his[-1]
                before = etree.Element("x")
                before.text = signed.text
                for x in signed:
                    if x is last:
                        break
                    before.append(copy.deepcopy(x))
                left = collapse(r.inline(before)).strip()
                right = collapse(r.node(last)).strip()
                lines += ["#linebreak()", "#linebreak()", "",
                          f"#align(left)[{left}]", "", f"#align(right)[{right}]", ""]
            elif his:
                # the valediction and the name, each a line set right
                last = his[-1]
                before = etree.Element("x")
                before.text = signed.text
                for x in signed:
                    if x is last:
                        break
                    before.append(copy.deepcopy(x))
                sig = [True]
                signature_block(r, lines, None, collapse(r.inline(before)).strip(), sig)
                signature_block(r, lines, None, collapse(r.node(last)).strip(), sig)
            elif r.layer == "reg" and getattr(r, "settings", {}).get("SIGNATURE_NAME_LINE") and \
                    (m := layout.SIGNATURE_NAME.match(r.para(signed))):
                # SIGNATURE_NAME_LINE: a valediction ending in the name in capitals
                # ("... Devotion. THOMAS WATSON."): the name a line of its own
                sig = [True]
                signature_block(r, lines, None, m.group(1), sig)
                signature_block(r, lines, None, m.group(2), sig)
            elif r.layer == "reg":
                signature_block(r, lines, signed, r.para(signed), [True])
            else:
                lines += [f"#align(right)[{r.para(signed)}]", ""]
        elif n == "signed":             # a signature standing in the division
            signature_block(r, lines, c, r.para(c), [True])
        elif n == "trailer":
            lines += trailer_lines(r, c)
        elif n == "label" and c.get("type") == "head":
            # a heading the edition adds: not in the printed text
            if r.layer == "reg":
                lines += [f"{'=' * int(c.get('n', '3'))} {collapse(r.inline(c)).strip()}", ""]
        elif n == "epigraph":
            lines += epigraph_lines(r, c)
        elif n == "quote":
            lines += quote_lines(r, c)
        elif n == "div" and getattr(r, "levels", None) is not None:
            lines += div_lines(r, c, r.levels.get(c.get("type"), level + 1))
        elif n in ("div", "argument") or (n == "q" and c.find(T + "p") is not None):
            lines += div_blocks(r, c)       # a quotation made of paragraphs too
        else:
            add_block(r, lines, c, r.para(c))
    return lines


def epigraph_lines(r, ep):
    """A scripture epigraph: in the reg layer centred, the reference small
    and bold, the verses italic (text(style:) rather than #emph, since the
    italics are the edition's setting, not the printed text's), or as a
    #quote when the edition sets it as one (@rend="quote"); in the orig
    layer as a paragraph, as printed."""
    if r.layer != "reg":
        t = r.para(ep)
        return [t, ""] if t else []
    ref = " ".join(collapse(r.inline(b)).strip() for b in ep.findall(T + "bibl"))
    body = " ".join(collapse(r.inline(q)).strip() for q in ep if local(q) in ("q", "p"))
    if not (ref or body):
        return []
    if ep.get("rend") == "quote":      # the edition sets it as a quotation
        return [f"#quote[{' '.join(x for x in (ref, body) if x)}]", ""]
    after = False
    if not ref:                        # a reference within the verse's text
        ref, body, after = epigraph_parts(body)
    return epigraph_block(ref, body, after)


# a printed paragraph the edition sets as an epigraph (p[@rend="epigraph"]):
# its reference ("EPHES. 6. 7.", in the modern style "Eph 6:7.") is split off its verse
EPIGRAPH_REF = re.compile(r"^((?:[1-3] )?[A-Z][A-Za-z]*(?:\.\s*\d+\.(?:\s*\d+(?:,\s*\d+)*\.)?"
                          r"| \d+:\d+(?:[-–,]\s*\d+)*\.?))\s+(.*)$", re.S)


# or a reference the edition gives after it ("... openly. — Matthew 6:6")
EPIGRAPH_REF_AFTER = re.compile(r"^(.*?\S)\s+(—\s*(?:[1-3] )?[A-Z][a-z]+\.? \d+(?::\d+(?:[-–,]\s*\d+)*)?\.?)$", re.S)


def epigraph_parts(t):
    """(reference, verse, reference comes after the verse) of a paragraph
    set as an epigraph."""
    m = EPIGRAPH_REF.match(t)
    if m:
        return m.group(1), m.group(2), False
    m = EPIGRAPH_REF_AFTER.match(t)
    if m:
        return m.group(2), m.group(1), True
    return "", t, False


def whole_emph(body):
    """The verse without an #emph[...] that covers all of it: the epigraph
    is set in italics already, and #emph inside would toggle back to roman."""
    body = tidy_emph(body)
    if body.startswith(EMPH) and bracket_end(body, len(EMPH) - 1) == len(body) - 1:
        return body[len(EMPH):-1]
    return body


def epigraph_block(ref, body, after=False):
    # never split across pages: with its heading (sticky) it moves on whole
    lines = ["#align(center)[", "  #block(width: 85%, breakable: false)[",
             "    #set par(justify: false)"]
    ref_line = [f"    #text(size: 0.9em, weight: 600)[{ref}]"] if ref else []
    if ref and not after:
        lines += ref_line + [""]
    if body:
        # a verse opening with its number ("23. Christ is ...") is not a list
        lines.append(f'    #text(style: "italic")[{block_start_escape(whole_emph(body))}]')
    if ref and after:
        lines += [""] + ref_line
    return lines + ["  ]", "]", "", "#v(0.8em)", ""]


def p_runs(p, edition=True):
    """A paragraph split around its block children (layout.p_blocks):
    [("text", element holding a run of inline content) | ("block", element)].
    The runs are copies, so the paragraph itself is not changed."""
    blocks = layout.p_blocks(p, edition)
    idx = {i for i, c in enumerate(p) if c in blocks}
    src = copy.deepcopy(p)
    out = []
    run = etree.Element(src.tag)
    run.text = src.text
    for i, child in enumerate(list(src)):
        if i not in idx:
            run.append(child)                 # moves it, tail and all
            continue
        out.append(("text", run))
        tail, child.tail = child.tail, None
        out.append(("block", child))
        run = etree.Element(src.tag)
        run.text = tail
    out.append(("text", run))
    return out


def table_lines(r, table):
    """A table as the edition sets it: in the reg layer a brace's labels as
    lines and its branches as a list (layout.table_reading); in the orig
    layer row by row, as printed."""
    lines = []
    # a parallel pair (table/@rend="parallel") is one #[ ... ] <parallel>
    # scope: the template sets the two as columns, item against item
    place = layout.parallel_place(table) if r.layer == "reg" else None
    if place == 0:
        lines += ["#["]
    if r.layer == "reg":
        _mode, blocks = layout.table_reading(table)
        # branches set one step in (table/@style="indent"), as a list is
        indent, scope = table.get("style") == "indent", False
        for marker, cells in blocks:
            t = collapse(" ".join(r.inline(c) for c in cells)).strip()
            if not t:
                continue
            if marker in ("+", "-"):         # "-": branches printed unnumbered
                nested = cells[0].get("rend") == "nested"
                if indent and marker == "+" and not scope:
                    lines += ["#[", f"#set enum(indent: {LIST_INDENT})"]
                    scope = True
                lines.append(("  " if nested else "") + marker + " " + t)
            else:
                if scope:
                    lines.append("]")
                    scope = False
                if lines and lines[-1] != "":
                    lines.append("")
                lines += [block_start_escape(t), ""]
        if scope:
            lines.append("]")
    else:
        for row in table.findall(T + "row"):
            t = collapse(" ".join(r.inline(c) for c in row.findall(T + "cell"))).strip()
            if t:
                lines += [block_start_escape(t), ""]
    if lines and lines[-1] != "":
        lines.append("")
    if place == 1:
        while lines and lines[-1] == "":
            lines.pop()
        lines += ["] <parallel>", ""]
    return lines


def split_p_lines(r, p):
    lines = []
    for kind, el in p_runs(p, r.layer == "reg"):
        if kind == "text":
            t = r.para(el)
            if t and r.layer == "reg" and layout.para_level(p):
                t = f"{layout.pad(layout.para_level(p))}{t}{layout.PAD_END}"     # its outline level
            if t:
                lines += [t, ""]
        elif local(el) == "table":
            lines += table_lines(r, el)
        else:
            lines += r.list_block(el) + [""]
    return lines


RUN_ON = "\x00run-on "


def join_run_on(lines):
    """A head the review runs on into the paragraph before it (head/@prev):
    its text ends that paragraph instead of making a heading line."""
    out = []
    for ln in lines:
        if ln.startswith(RUN_ON):
            while out and out[-1] == "":
                out.pop()
            if out:
                out[-1] += " " + ln[len(RUN_ON):]
            else:
                out.append(ln[len(RUN_ON):])
            continue
        out.append(ln)
    return out


def div_lines(r, div, level):
    """Layout mode: a division with its heads (a heading line at `level`, or
    a bold run-in paragraph for RUN_IN_DIVS) and all it contains."""
    lines = []
    for h in div.findall(T + "head"):
        lines += head_lines(r, h, div, level)
    if r.layer == "reg" and any(h.get("next") for h in div.findall(T + "head")):
        return div_blocks(r, div, level, lines)     # its paragraph runs on (add_block)
    return lines + div_blocks(r, div, level)


def head_lines(r, h, div, level):
    """A division's printed head: a heading line at `level`, or a bold
    run-in paragraph for RUN_IN_DIVS."""
    t = collapse(r.inline(h)).strip()
    if not t:
        return []
    if r.layer == "reg" and h.get("prev"):
        return [RUN_ON + t, ""]             # the review runs it on (join_run_on)
    if r.layer == "reg" and h.get("next"):
        return [block_start_escape(t), ""]  # its paragraph runs on (add_block)
    if div.get("type") in r.run_in:
        enum = getattr(r, "settings", {}).get("TYPST_NUMBERED_PARAGRAPHS") == "enum"
        t = block_start_escape(t, numerals=not enum)
        if r.layer == "reg" and div.get("type") in \
                getattr(r, "settings", {}).get("RUN_IN_PLAIN", ()):
            return [t, ""]                  # set as the paragraph it was printed as
        return [f"#strong[{t}]", ""]
    return [f"{'=' * level} {t}", ""]


INLINE_START = re.compile(r"#(footnote|emph|strong|smallcaps|super)\[")


def sp_lines(r, sp, level):
    """A speech: the speaker ("Christian:") opens its first paragraph; any
    further paragraphs or verse follow as blocks of their own. With
    SPEECH_BLOCKS (reg layer) that paragraph is #speech[...] (the template
    hangs it) and the name is in small capitals: #smallcaps[Christian]:."""
    lines = div_blocks(r, sp, level)
    spk = sp.find(T + "speaker")
    name = collapse(r.inline(spk)).strip() if spk is not None else ""
    if not name:
        return lines
    k = next((i for i, x in enumerate(lines) if x), None)
    # a first line opening with a block (#quote, #align, ...) stands on its
    # own; one opening with inline markup (a note before the first word, an
    # italic word) is the speech's paragraph
    block = k is None or (lines[k].startswith("#") and not INLINE_START.match(lines[k]))
    if speech_blocks(r):
        m = re.fullmatch(r"(.*?)(\W*)", name, re.S)
        name = f"#smallcaps[{m.group(1)}]{m.group(2)}"
        if block:
            lines[k or 0:k or 0] = [f"#speech[{name}]", ""]
        else:
            lines[k] = f"#speech[{name} {lines[k]}]"
        return lines
    if block:
        lines[k or 0:k or 0] = [block_start_escape(name), ""]
    else:
        lines[k] = name + " " + lines[k]
    return lines


def speech_blocks(r):
    return r.layer == "reg" and getattr(r, "settings", {}).get("SPEECH_BLOCKS")


def part_lines(r, el, level, lines):
    """Layout mode: one part of a file, a division or a loose block, added to
    the file's `lines` (a loose block may run on from the one before it). A
    division's head given as a part of its own (a file that starts inside
    the division) is set as the division would set it."""
    if local(el) == "div":
        lines += div_lines(r, el, r.levels.get(el.get("type"), level))
    elif local(el) == "head":
        div = el.getparent()
        lines += head_lines(r, el, div, r.levels.get(div.get("type"), level))
    else:
        div_blocks(r, _Loose(el), level, lines)


class _Loose:
    """Iterates as a division holding one element, without moving it."""

    def __init__(self, el):
        self.el = el

    def __iter__(self):
        return iter([self.el])


LEVEL_WRAP = re.compile(r"(#pad\(left: [\d.]+em\)\[)?#par\(first-line-indent: [^\[\]]*\)\[")


def level_wrap(line):
    """An outline level's wrapper opening `line` (`#pad(left: ..)[#par(..)[`
    or `#par(..)[`) and closing it: (length of the opening, the closing
    brackets), or None."""
    m = LEVEL_WRAP.match(line)
    close = "]]" if m and m.group(1) else "]"
    return (m.end(), close) if m and line.endswith(close) else None


def add_block(r, lines, c, t):
    """A paragraph-like block; in the reg layer one with @prev (the review
    ran it on from the block before) joins that block's paragraph."""
    empty = r.__dict__.setdefault("empty_blocks", set())
    if not t:
        if c.get("{http://www.w3.org/XML/1998/namespace}id"):
            empty.add(c.get("{http://www.w3.org/XML/1998/namespace}id"))     # nothing to run on into
        return
    if r.layer == "reg" and c.get("prev") and c.get("prev")[1:] not in empty and \
            len(lines) >= 2 and lines[-1] == "":
        sp = "" if c.get("rend") == "run-on" else " "
        while len(lines) >= 3 and lines[-2] == "":
            lines.pop()             # blank lines of blocks the review emptied
        wrap = next((w for w in ("#quote[", "#align(center)[", "#block(inset: (x: 1em))[", "#speech[")
                     if lines[-2].startswith(w) and lines[-2].endswith("]")), None)
        if wrap:
            # runs on inside the block (a set-off block's own wrapper dropped:
            # Calvin's chapter summaries, one item run on into the one before;
            # the rest of a speaker's sentence CCEL keyed as a paragraph after
            # the speech, Pilgrim's Standfast)
            if t.startswith(wrap) and t.endswith("]"):
                t = t[len(wrap):-1]
            lines[-2] = lines[-2][:-1] + sp + t + "]"
        elif (w := level_wrap(lines[-2])):
            # runs on inside an outline level's #pad/#par wrapper (Owen's
            # "viz. 1. To endear, 2. cleanse," with "3. To Melt" keyed as the
            # next paragraph at a page turn): its own wrapper dropped
            if (v := level_wrap(t)):
                t = t[v[0]:-len(v[1])]
            lines[-2] = lines[-2][:-len(w[1])] + sp + t + w[1]
        else:
            lines[-2] += sp + t
    else:
        lines += [t, ""]


def signature_block(r, lines, c, t, first):
    """A signature (a signed line, a signatory): in the edition set right,
    the first of a closer a line below the paragraph before (house style,
    every book); in the orig layer a plain block, as printed. One the review
    runs on into the text (@prev) stays in it. `first` is a one-item list,
    cleared after the first line."""
    if not t:
        return
    if r.layer != "reg" or (c is not None and c.get("prev")):
        add_block(r, lines, c if c is not None else etree.Element("x"), t)
        return
    if first[0]:
        lines += ["#v(1em)", ""]
        first[0] = False
    for line in layout.signature_lines(t, getattr(r, "settings", {})):
        lines += [f"#align(right)[{line}]", ""]


def indent_line(text, l):
    """A verse line indented as printed (l rend="indentN"): #h(Nem) before it, the
    review's layout (a call without content is not text); a ( [ ; after it escaped."""
    m = re.fullmatch(r"indent(\d+)", l.get("rend") or "")
    if not text or not m:
        return text
    return f"#h({m.group(1)}em)" + ("\\" if text[0] in "([;" else "") + text


def quote_lines(r, q):
    """A quotation block of the source (a CCEL blockquote or verse), in both
    layers as #quote[...]: its paragraphs, or its verse lines one to a line.
    With VERSE_LINEBREAKS the lines end in Typst line breaks (" \\"), else
    they run together; in a section made of verse (layout.verse_division) a
    stanza is a plain paragraph, not a quotation."""
    br = " \\\n" if getattr(r, "settings", {}).get("VERSE_LINEBREAKS") else "\n"
    parts = []
    for c in q:
        if not isinstance(c.tag, str):
            continue
        if local(c) == "lg":
            lines = [indent_line(r.para(l), l) for l in c
                     if isinstance(l.tag, str) and local(l) == "l"]
            parts.append(br.join(x for x in lines if x))
        else:
            parts.append(r.para(c))
    text = "\n".join(x for x in parts if x)
    if not text:
        return []
    if layout.verse_division(q):
        # STANZA_BLOCKS (reg layer): #stanza[...], unindented, set apart
        if r.layer == "reg" and getattr(r, "settings", {}).get("STANZA_BLOCKS"):
            return [f"#stanza[{text}]", ""]
        return [text, ""]
    return [f"#quote[{text}]", ""]


def trailer_lines(r, c):
    """FINIS and the like: printed centred in the orig layer; in the reg
    layer only if the review kept it (ana="#in-edition")."""
    if r.layer == "orig":
        return [f"#align(center)[{r.para(c)}]", ""]
    if c.get("ana") == "#in-edition":
        return [r.para(c), ""]
    return []


def following_trailers(div):
    out, sib = [], div.getnext()
    while sib is not None and local(sib) == "trailer":
        out.append(sib)
        sib = sib.getnext()
    return out


def book_settings(tei_path):
    """Optional Typst settings from the book's source/editorial.py (next to
    the TEI): TYPST_PREAMBLE, a line put at the top of every chapter file,
    and TYPST_HEADING, a format string for chapter headings in the reg layer
    with {n}, {title} (head type=edition) and {short} (head type=short)."""
    import runpy
    ed = Path(tei_path).parent / "editorial.py"
    ns = runpy.run_path(str(ed)) if ed.exists() else {}
    return {k: ns[k] for k in ("TYPST_PREAMBLE", "TYPST_HEADING", "TYPST_ENUM",
                               "TYPST_NUMBERED_PARAGRAPHS", "VERSE_LINEBREAKS", "SMALLCAPS",
                               "CLOSER_PLAIN", "SPEECH_BLOCKS", "STANZA_BLOCKS", "SIGNATURE_NAME_LINE",
                               "RUN_IN_PLAIN", "SUMMARY_SPACE")
            if k in ns}


def heading_lines(r, div):
    heads = div.findall(T + "head")
    ed = next((h for h in heads if h.get("type") == "edition"), None)
    tpl = getattr(r, "settings", {}).get("TYPST_HEADING")
    if div.get("type") == "chapter" and r.layer == "reg" and ed is not None and tpl:
        short = next((h for h in heads if h.get("type") == "short"), None)
        title = collapse(r.inline(ed)).strip()
        return [tpl.format(n=div.get("n"), title=title,
                           short=collapse(r.inline(short)).strip() if short is not None
                           else title), ""]
    if div.get("type") == "chapter":
        sub = next((h for h in heads if h.get("type") == "sub"), None)
        first = next((h for h in heads if h.get("type") is None), None)
        if r.layer == "reg" and sub is None and first is not None:
            # a single plain head (a CCEL chapter): it is the title, unless
            # the edition retitled it
            t = collapse(r.inline(ed if ed is not None else first)).strip()
            return [tpl.format(n=div.get("n"), title=t, short=t) if tpl
                    else f"== {t}", ""]
        if r.layer == "reg":
            t = collapse(r.inline(sub)).strip().rstrip(".") if sub is not None else ""
            return [f"== {div.get('n')}. {t}", ""]
        out = []
        if first is not None:
            out.append(f"== {collapse(r.inline(first)).strip()}")
        if sub is not None:
            out.append(f"#emph[{collapse(r.inline(sub)).strip()}]")
        return out + [""]
    ed = next((h for h in heads if h.get("type") == "edition"), None)
    printed = next((h for h in heads if h.get("type") is None), None)
    h = ed if (r.layer == "reg" and ed is not None) else printed
    return [f"== {collapse(r.inline(h)).strip()}", ""] if h is not None else []


def layout_file_lines(r, f, cfg, pre):
    """Layout mode: the Typst lines of one file (its title, then its parts)."""
    r.levels, run_in = layout.div_levels(cfg)
    r.run_in = run_in
    tpl = cfg.get("TYPST_HEADING")
    lines = list(pre)
    if f["title"]:
        title = esc(f["title"])
        short = esc(f["short"]) if f["short"] else title
        lines += [tpl.format(n="", title=title, short=short) if tpl
                  else f"== {title}", ""]
    subs = layout.subtitles(f)
    # several heads (a list): the first as a single subtitle is set, the rest one centred line each
    if subs:
        t = collapse(r.inline(subs[0])).strip()
        if t and r.layer == "reg" and f.get("subtitle_rend") == "inset":
            # a printed summary: set off, a size smaller, ragged right (its long
            # runs of dash-joined phrases leave justification few breaks)
            lines += ["#block(inset: (x: 1em))[", "  #set par(justify: false)",
                      f"  #text(size: 0.9em)[{t}]", "]", ""]
        elif t and r.layer == "reg" and f.get("subtitle_rend") == "strong":
            # a printed chapter title under the edition's heading (Watson's
            # "Showing that ..."): bold, in a narrower centred column, set off
            # from the text below; #v is layout, which the review drops
            lines += ["#align(center)[#block(width: 85%)[", "  #set par(justify: false)",
                      f"  #strong[{t}]", "]]", "", "#v(0.9em)", ""]
        elif t and r.layer == "reg" and f.get("subtitle_rend") == "smallcaps":
            # a printed title in capitals (Calvin's chapter titles), in small capitals
            lines += [f"#align(center)[#smallcaps(all: true)[{t}]]", ""]
        elif t:
            lines += [f"#align(center)[{t}]" if r.layer == "reg" else t, ""]
        for extra in subs[1:]:
            t = collapse(r.inline(extra)).strip()
            if t:
                lines += [f"#align(center)[{t}]" if r.layer == "reg" else t, ""]
    after = bool(f.get("epigraph_after"))
    for ref, verse in layout.epigraphs(f):
        ref_t, verse_t = (collapse(r.inline(e)).strip() for e in (ref, verse))
        if r.layer == "reg" and cfg.get("TYPST_EPIGRAPH"):
            # the book's own macros, the verse (its italics as printed) and the reference each
            # a block of its own, so the review aligns them with their printed paragraphs
            # (Spurgeon's verse line: "#text-line[{verse}]\n\n#text-ref[{ref}]")
            lines += [cfg["TYPST_EPIGRAPH"].format(
                ref=ref_t, verse=block_start_escape(verse_t)), ""]
        elif r.layer == "reg":
            lines += epigraph_block(ref_t, verse_t, after)
        else:
            lines += [verse_t, "", ref_t, ""] if after else [ref_t, "", verse_t, ""]
    for el in f["parts"]:
        part_lines(r, el, 3, lines)
        if summary_space(r) and layout.summary_end(el):
            lines += [f"#v({summary_space(r)})", ""]   # layout, which the review drops
    lines = join_run_on(lines)
    while lines and lines[-1] == "":
        lines.pop()
    return lines


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tei")
    ap.add_argument("outdir")
    ap.add_argument("--layer", choices=["reg", "orig"], default="reg")
    ap.add_argument("--expand", action="store_true")
    ap.add_argument("--mark-supplied", action="store_true")
    ap.add_argument("--only-auto", action="store_true")
    ap.add_argument("--show-gaps", action="store_true")
    a = ap.parse_args()
    r = R(a.layer, a.expand, a.mark_supplied, a.only_auto, a.show_gaps)
    root = sources.load(a.tei).getroot()
    r.index(root)
    r.settings = book_settings(a.tei)
    pre = [r.settings["TYPST_PREAMBLE"], ""] if "TYPST_PREAMBLE" in r.settings else []
    out = Path(a.outdir)
    out.mkdir(parents=True, exist_ok=True)
    cfg = layout.settings(a.tei)
    files = layout.book_layout(root, cfg)
    if files is not None:
        for f in files:
            path = out / f["file"]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(tidy_emph("\n".join(layout_file_lines(r, f, cfg, pre))) + "\n",
                            encoding="utf-8")
        print(f"wrote {len(files)} files to {out} ({a.layer} layer)")
        return
    n = 0
    for div in root.iter(T + "div"):
        typ = div.get("type")
        if typ == "dedication":
            name = "dedication.typ"
        elif typ == "chapter":
            name = f"chapter-{int(div.get('n')):02d}.typ"
        else:
            continue
        lines = pre + heading_lines(r, div) + div_blocks(r, div)
        for tr in following_trailers(div):
            lines += trailer_lines(r, tr)
        while lines and lines[-1] == "":
            lines.pop()
        (out / name).write_text(tidy_emph("\n".join(lines)) + "\n", encoding="utf-8")
        n += 1
    print(f"wrote {n} files to {out} ({a.layer} layer)")


if __name__ == "__main__":
    main()
