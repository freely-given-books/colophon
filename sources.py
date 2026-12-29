"""
A book's source transcription, whatever form it came in, as TEI.

  source/<ID>.tcp.xml     EEBO-TCP transcription (TEI already)
  source/<id>.thml.xml    CCEL ThML, converted in memory (thml_to_tei.py)

The untouched file is the provenance; every tool that reads the source
(build_tei.py, tei_extract.py on the source, tcp_structure.py, verify.py)
goes through load(), so no converted copy has to be kept.
"""

import re
from pathlib import Path

from lxml import etree

PATTERNS = ("*.tcp.xml", "*.thml.xml")


def find(src_dir):
    """The source file in a book's source/ folder, or None."""
    for pat in PATTERNS:
        hit = next(iter(sorted(Path(src_dir).glob(pat))), None)
        if hit is not None:
            return hit
    return None


def kind(path):
    return "thml" if str(path).endswith(".thml.xml") else "tcp"


def load(path):
    """An lxml ElementTree of the source as TEI, with any supplement
    (<stem>.supplied.xml beside it) spliced in."""
    if kind(path) == "thml":
        import thml_to_tei
        tree = thml_to_tei.convert(path)
    else:
        tree = etree.parse(str(path))
    sup_path = supplement(path)
    if sup_path is not None:
        sup = etree.parse(str(sup_path))
        splice(tree, sup)
        correct(tree, sup)
        sections(tree, sup)
        add(tree, sup, sup_path.parent)
    return tree


# ---------------------------------------------------------------------------
# Supplements: text the transcription lacks (pages missing from the copy it
# was made from), transcribed from another copy, and words it misread or left
# out (corrections), kept in their own file, so the source file stays
# untouched.  See Gouge's A68107.supplied.xml and Perkins' A09377.supplied.xml.
# A supplement may also add whole divisions from other printings, each kept
# in its own TEI file beside it (<add src="FILE">, see add(); Rutherford's
# Letters: the 1675 Third Part and the letters first printed by Bonar).
# ---------------------------------------------------------------------------

T = "{http://www.tei-c.org/ns/1.0}"
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"


def supplement(path):
    p = Path(path)
    hit = p.with_name(p.name.split(".")[0] + ".supplied.xml")
    return hit if hit.exists() else None


def _page_after(el):
    """pb/@n of the first page break after el"""
    hit = el.xpath("following::t:pb[1]/@n", namespaces={"t": T[1:-1]})
    return hit[0] if hit else None


def _append_text(parent, text):
    if not text:
        return
    if len(parent):
        parent[-1].tail = (parent[-1].tail or "") + text
    else:
        parent.text = (parent.text or "") + text


def splice(tree, sup):
    """Put each supplement fill in at its gap (see the supplement's header):
    the gap's paragraph is split after the gap; a leading <seg> runs on in
    it, blocks follow it, divisions follow its division, and <rest/> takes
    the rest of the paragraph and the blocks after it.  Everything brought in
    carries @change pointing at a revisionDesc entry made from fill/desc."""
    root = tree.getroot()
    for fill in sup.getroot().iter(T + "fill"):
        cid = fill.get(XML_ID)
        gap = next((g for g in root.iter(T + "gap") if g.get("reason") == fill.get("gap")
                    and _page_after(g) == fill.get("pb")), None)
        if gap is None:
            raise SystemExit(f"supplement: no {fill.get('gap')} gap before page {fill.get('pb')}")
        para = gap.getparent()
        div = para.getparent()
        # the rest of the paragraph after the gap, and the blocks after it
        rest_text, gap.tail = gap.tail, None
        rest_nodes = []
        while gap.getnext() is not None:
            rest_nodes.append(gap.getnext())
            para.remove(gap.getnext())
        later = []
        while para.getnext() is not None:
            later.append(para.getnext())
            div.remove(para.getnext())
        rest = fill.find(".//" + T + "rest")
        block_at, div_at = para, div
        for el in [c for c in fill if isinstance(c.tag, str) and c.tag != T + "desc"]:
            el.set("change", "#" + cid)
            if el.tag == T + "seg":                  # runs on in the gap's paragraph
                gap.addnext(el)
            elif el.tag == T + "div":
                div_at.addnext(el)
                div_at = el
            else:
                block_at.addnext(el)
                block_at = el
        if rest is None:
            raise SystemExit("supplement: a fill needs <rest/>")
        holder = rest.getparent()
        before = rest.getprevious()
        tail = rest.tail
        holder.remove(rest)
        if before is not None:
            before.tail = (before.tail or "") + (rest_text or "")
        else:
            holder.text = (holder.text or "") + (rest_text or "")
        for n in rest_nodes:
            holder.append(n)
        _append_text(holder, tail)
        at = holder
        for b in later:
            at.addnext(b)
            at = b
        revision(root, cid, fill.findtext(T + "desc"))


def revision(root, cid, desc):
    """The revisionDesc entry an @change="#cid" points at."""
    hdr = root.find(T + "teiHeader")
    rd = hdr.find(T + "revisionDesc")
    if rd is None:
        rd = etree.SubElement(hdr, T + "revisionDesc")
    ch = etree.SubElement(rd, T + "change")
    ch.set(XML_ID, cid)
    ch.set("who", "#editor")
    ch.text = " ".join((desc or "").split())
    ch.tail = "\n"


def _page_texts(root, page):
    """(element, "text"|"tail") for every text node on printed page `page`:
    after <pb n=page> and before the next pb, notes included.  A page the
    print left unnumbered is named by its image instead (pb="tcp:3442:3")."""
    out, on = [], False
    for el in root.iter():
        element = isinstance(el.tag, str)
        if element and el.tag == T + "pb":
            on = page in (el.get("n"), el.get("facs"))
        elif on and element and el.text:
            out.append((el, "text"))
        if on and el.tail:
            out.append((el, "tail"))
    return out


def _flex(s):
    """s as a pattern in which any run of white space matches any other
    (the transcription breaks lines where the print did)."""
    return r"\s+".join(re.escape(w) for w in s.split()) if s.strip() else ""


def correct(tree, sup):
    """Apply the supplement's <corrections>: each <fix pb before tcp print
    after/> finds before+tcp+after in one text node of printed page pb (white
    space matching any white space; exactly once, or once as the whole of
    its text node, or with n="K" the Kth place on the page that is a whole text node)
    and sets the printed text
    there as <seg type="transcription" change="#id">, the transcription's
    reading kept in a comment inside it.  White space at either end of
    print stays outside the seg."""
    root = tree.getroot()
    for cs in sup.getroot().iter(T + "corrections"):
        cid = cs.get(XML_ID)
        for fix in cs.iter(T + "fix"):
            page, tcp, printed = fix.get("pb"), fix.get("tcp", ""), fix.get("print", "")
            before, after = fix.get("before", ""), fix.get("after", "")
            # the pieces in order, each a group: the white space between them
            # may be a line break in the transcription
            pat = "".join(f"({_flex(x)})" + (r"(\s*)" if i < 2 else "")
                          for i, x in enumerate((before, tcp, after)))
            hits = [(el, attr, m) for el, attr in _page_texts(root, page)
                    for m in re.finditer(pat, getattr(el, attr) or "")]
            # a letter or two can stand alone in its text node (a note's stray
            # "M" before a gap): the hit that is the whole node wins
            whole = [h for h in hits
                     if not (getattr(h[0], h[1]) or "").replace(h[2].group(0), "", 1).strip()]
            if fix.get("n"):
                # several such whole nodes on the page (" and " between two
                # gaps): the nth of them, in page order
                k = int(fix.get("n"))
                hits = whole[k - 1:k] if len(whole) >= k else []
            elif len(hits) > 1 and len(whole) == 1:
                hits = whole
            if len(hits) != 1:
                raise SystemExit(f"correction on p. {page}: {before!r} {tcp!r} {after!r} "
                                 f"found {len(hits)} times (needs exactly one)")
            el, attr, m = hits[0]
            text = getattr(el, attr)
            word = printed.strip()
            lead = printed[:len(printed) - len(printed.lstrip())]
            trail = printed[len(printed.rstrip()):]
            # an insertion takes the space the print sets around it; a
            # replacement keeps the transcription's spacing
            head = text[:m.start()] + m.group(1) + (m.group(2) if tcp else lead)
            tail = (m.group(4) if tcp else trail) + m.group(5) + text[m.end():]
            if not tcp and not trail and m.group(2):
                tail = m.group(2) + tail
            seg = etree.Element(T + "seg", type="transcription", change="#" + cid)
            seg.text = word
            c = etree.Comment(f" the transcription has {tcp!r}; " if tcp else
                              " not in the transcription; ")
            c.text += " ".join((fix.get("evidence") or "").split()) + " "
            seg.append(c)
            c.tail = None
            seg.tail = tail
            if attr == "text":
                el.text = head
                el.insert(0, seg)
            else:
                el.tail = head
                el.addnext(seg)
        if cs.find(T + "fix") is not None:
            revision(root, cid, cs.findtext(T + "desc"))
    return tree


BLOCKS = {T + n for n in ("p", "item", "head", "l", "cell")}
# a mark this many letters into its block still stands beside the block's second line
SECOND_LINE = 200


def _block(el):
    while el is not None and el.tag not in BLOCKS:
        el = el.getparent()
    return el


def _text_before(block, mark):
    """block's own text before mark (its notes and other marks left out)"""
    out = []

    def go(e):
        if e is mark:
            return True
        if isinstance(e.tag, str) and e.tag not in (T + "note", T + "label"):
            out.append(e.text or "")
            for c in e:
                if go(c):
                    return True
                out.append(c.tail or "")
        return False
    go(block)
    return " ".join("".join(out).split())


def _open_with(block, marks):
    """Put the empty elements `marks` at the very start of block."""
    k = 0
    while k < len(block) and block[k].tag == T + "milestone" and not (block.text or "").strip() \
            and not (block[k].tail or "").strip():
        k += 1                                   # after a mark that opens it already
    if k:
        marks[-1].tail, block[k - 1].tail = block[k - 1].tail, None
    else:
        marks[-1].tail, block.text = (block.text or "").lstrip(), None
    for i, m in enumerate(marks):
        block.insert(k + i, m)


def section_mark(n, printed=None):
    """The empty element(s) for section number n: one <milestone unit="section"/>, or, where
    the edition corrects the print's number, one for each (@ed "edition", "print"). A mark
    the print lacks is not made."""
    if printed is None or printed == n:
        return [etree.Element(T + "milestone", unit="section", n=n)]
    return [etree.Element(T + "milestone", unit="section", n=n, ed="edition"),
            etree.Element(T + "milestone", unit="section", n=printed, ed="print")]


def sections(tree, sup):
    """The print's section numbers in the margin (TCP <label type="milestone">, "§. 5", keyed
    in the middle of the line they stand beside), as the supplement's <sections> asks: each
    becomes an empty <milestone unit="section" n="5"/> that opens its paragraph, so that no
    sentence is broken by it.

    A mark stands beside the first or second line of its paragraph; one keyed at the very
    end of a longer paragraph belongs to the next.  Any other place must be named.

      <mark pb="8" tcp="6" n="7" evidence=".."/>        the print's (or the keyer's) 6 is read 7
          print="20"   what is printed, where the keyer misread it
          k="2"        the 2nd mark with that number on the page
          at="words"   it stands before these words (a place of its own)
          in="note"    keyed as the first words of the margin note below it
      <mark pb="4" n="6" at="Now Communion" evidence=".."/>   printed, not keyed"""
    cs = sup.getroot().find(T + "sections")
    if cs is None:
        return tree
    root = tree.getroot()
    cid = cs.get(XML_ID)
    found, page = {}, (None, None)
    for el in root.iter(T + "pb", T + "label"):
        if el.tag == T + "pb":
            page = (el.get("n"), el.get("facs"))
        elif el.get("type") == "milestone":
            n = re.search(r"\d+", "".join(el.itertext()))
            if n is None:
                raise SystemExit(f"section mark without a number on p. {page[0]}")
            found[el] = (page, n.group(0))
    asked, new, noted = {}, [], []
    for mk in cs.iter(T + "mark"):
        if mk.get("in") == "note":
            noted.append(mk)
            continue
        if mk.get("tcp") is None:
            new.append(mk)
            continue
        hits = [e for e, (p, n) in found.items() if mk.get("pb") in p and n == mk.get("tcp")]
        k = int(mk.get("k", 1))
        if len(hits) < k or (len(hits) > 1 and not mk.get("k")) or hits[k - 1] in asked:
            raise SystemExit(f"section mark {mk.get('tcp')} on p. {mk.get('pb')}: "
                             f"found {len(hits)} times")
        asked[hits[k - 1]] = mk

    def place_at(mk, marks):
        hits = [(el, attr, m) for el, attr in _page_texts(root, mk.get("pb"))
                for m in re.finditer(_flex(mk.get("at")), getattr(el, attr) or "")]
        if len(hits) != 1:
            raise SystemExit(f"section mark on p. {mk.get('pb')}: {mk.get('at')!r} "
                             f"found {len(hits)} times (needs exactly one)")
        el, attr, m = hits[0]
        text = getattr(el, attr)
        block = _block(el if attr == "text" else el.getparent())
        if attr == "text" and el is block and not text[:m.start()].strip():
            return _open_with(block, marks)
        setattr(el, attr, text[:m.start()])
        marks[-1].tail = text[m.start():]
        for i, x in enumerate(marks):
            if attr == "text":
                el.insert(i, x)
            else:
                (el if not i else marks[i - 1]).addnext(x)

    for el, (page, tcp) in found.items():
        mk = asked.get(el)
        n = (mk.get("n") if mk is not None else None) or tcp
        marks = section_mark(n, (mk.get("print") or tcp) if mk is not None else None)
        block, parent = _block(el), el.getparent()
        before = _text_before(block, el)
        rest = "".join(x for x in block.itertext())
        ends = not (el.tail or "").strip() and " ".join(rest.split()).endswith(
            " ".join("".join(el.itertext()).split()))
        # out of the line, its tail kept in place
        prev, tail = el.getprevious(), el.tail or ""
        if re.match(r"\s*[,;:.?!)]", tail):          # "Consolation §. 1; I come": no space left
            tail = tail.lstrip()
            if prev is not None:
                prev.tail = (prev.tail or "").rstrip()
            else:
                parent.text = (parent.text or "").rstrip()
        if prev is not None:
            prev.tail = (prev.tail or "") + tail
        else:
            parent.text = (parent.text or "") + tail
        el.tail = None
        parent.remove(el)
        if mk is not None and mk.get("at"):
            place_at(mk, marks)
            continue
        if ends and len(before) > SECOND_LINE // 2 + 40:
            block = next((b for b in block.xpath("following::*")
                          if b.tag in (T + "p", T + "item")), None)
        elif len(before) > SECOND_LINE or block is None:
            raise SystemExit(f"section mark {tcp} on p. {page[0]} ({page[1]}) stands {len(before)} letters "
                             "into its paragraph: give its place (at=)")
        _open_with(block, marks)
    for mk in noted:
        # (keyed= its own words, where the mark itself was misread: "9. 19." for "§. 19.")
        rx = re.compile(rf"\s*{re.escape(mk.get('keyed'))}\s*" if mk.get("keyed") else
                        rf"\s*§\s*\.?\s*{mk.get('tcp')}\s*\.?\s*")
        hits = [el for el, attr in _page_texts(root, mk.get("pb"))
                if attr == "text" and el.tag == T + "note" and rx.match(el.text)]
        if len(hits) != 1:
            raise SystemExit(f"section mark {mk.get('tcp')} in a note on p. {mk.get('pb')}: "
                             f"found {len(hits)} times")
        note = hits[0]
        note.text = rx.sub("", note.text, count=1)
        marks = section_mark(mk.get("n") or mk.get("tcp"), mk.get("tcp"))
        if mk.get("at"):
            place_at(mk, marks)
        elif len(_text_before(_block(note), note)) > SECOND_LINE:
            raise SystemExit(f"section mark {mk.get('tcp')} on p. {mk.get('pb')}: "
                             "give its place (at=)")
        else:
            _open_with(_block(note), marks)
        if not len(note) and not note.text:       # nothing else in it: no note
            prev, parent = note.getprevious(), note.getparent()
            if prev is not None:
                prev.tail = (prev.tail or "").rstrip() + (note.tail or "")
            else:
                parent.text = (parent.text or "").rstrip() + (note.tail or "")
            note.tail = None
            parent.remove(note)
    for mk in new:
        place_at(mk, section_mark(mk.get("n")))
    revision(root, cid, cs.findtext(T + "desc"))
    return tree


def added_files(path):
    """The files a source's supplement adds (<add src>), as paths."""
    sup = supplement(path)
    if sup is None:
        return []
    root = etree.parse(str(sup)).getroot()
    return [sup.parent / a.get("src") for a in root.iter(T + "add")]


def add(tree, sup, folder):
    """Append to the source's <body> the body divisions of each file a
    supplement names in <add src="FILE" xml:id="ID"><desc>...</desc></add>:
    a transcription of another printing (TEI, untouched like the source),
    for letters or parts the base printing lacks.  The divisions come after
    the base text's, in the file's order (a book's LAYOUT may set them
    anywhere); each carries @change="#ID", explained by a revisionDesc entry
    made from desc.  Appending keeps every index the base text's gaps and
    abbreviations are counted by (GAP_FIXES)."""
    root = tree.getroot()
    body = root.find(f".//{T}text/{T}body")
    for a in sup.getroot().iter(T + "add"):
        cid = a.get(XML_ID)
        src = Path(folder) / a.get("src")
        if not src.exists():
            raise SystemExit(f"supplement: no file {src} to add")
        other = etree.parse(str(src)).getroot().find(f".//{T}text/{T}body")
        if other is None:
            raise SystemExit(f"supplement: {src} has no <text><body>")
        last = body[-1] if len(body) else None
        if last is not None and not (last.tail or "").strip():
            last.tail = "\n"
        for div in [c for c in other if isinstance(c.tag, str) and c.tag == T + "div"]:
            div.set("change", "#" + cid)
            div.tail = "\n"
            body.append(div)
        revision(root, cid, a.findtext(T + "desc"))
    return tree
