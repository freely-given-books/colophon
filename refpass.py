"""refpass.py: the reference style as the build's last step (a book's editorial.py: REFSTYLE = {"chains": True, "here": "Isaiah"}).

Each reference is one choice: the orig is what is printed, whole ("<hi>Rom.</hi> x. 16."), the reg the modern form ("Rom 10:16;"),
type="reference". The review copy (chapters/typ) of such a book keeps the printed forms: corrections are made there as ever, and the
style is put on after them. refstyle.py reads the references; here its changes are carried from the text to the markup."""
import copy
import re

from lxml import etree

import refs
import refstyle

T = "{http://www.tei-c.org/ns/1.0}"
BLOCKS = {"p", "note", "item", "head", "cell", "l", "q", "quote"}
ZERO = {"g", "cb", "pb", "lb", "fw", "milestone", "anchor"}        # no letters of the text in them


def local(e):
    return etree.QName(e).localname if isinstance(e.tag, str) else ""


def italic(e):
    return local(e) == "hi" and e.get("rend", "italic") == "italic"


class Leaf:
    """A piece of a block in reading order: a text, a choice (read by its reg), or an element taken whole."""
    __slots__ = ("s", "el", "stack")

    def __init__(self, s, el, stack):
        self.s, self.el, self.stack = s, el, stack


def leaves(block):
    out = []

    def walk(e, stack):
        if e.text:
            out.append(Leaf(e.text, None, stack))
        for c in e:
            tag = local(c)
            if tag == "choice":
                out.append(Leaf(refstyle.layer_text(refstyle._side(c, refstyle.READING), refstyle.READING), c, stack))
            elif tag == "note":
                out.append(Leaf("\x06", c, stack))
            elif tag in ZERO or not tag:
                out.append(Leaf("", c, stack))
            elif tag == "foreign":
                out.append(Leaf("\x07", c, stack))
            else:
                walk(c, stack + (c,))
            if c.tail:
                out.append(Leaf(c.tail, None, stack))
    walk(block, ())
    return out


def line_of(ls, note):
    """The block as a line of the review copy, and for each of its characters (leaf, offset) or None for a mark."""
    line, at = [], []

    def put(s, where=None):
        for k, ch in enumerate(s):
            line.append(ch)
            at.append(None if where is None else (where[0], where[1] + k))
    if note:
        put("#footnote[")
    on = False
    for i, lf in enumerate(ls):
        if not lf.s:
            continue
        it = any(italic(e) for e in lf.stack)
        if it != on:
            put("#emph[" if it else "]")
            on = it
        if lf.s == "\x06" and lf.el is not None:
            put("#footnote[")
            put("\x06", (i, 0))
            put("]")
            continue
        for k, ch in enumerate(lf.s):
            if ch in "[]#":
                put("\\")
            put(" " if ch == "\n" else ch, (i, k))
    if on:
        put("]")
    if note:
        put("]")
    return "".join(line), at


PARTS = {"ꝟ", "ver", "vers", "verse", "verses", "v", "vv", "chap", "ch", "chapter", "and", "ult", "ad", "i", "ii", "iii", "th", "st", "nd", "rd"}
BARE = {n.split(" ", 1)[1] for n in refs.NAMES if re.match(r"[123] [a-z]", n)}
TOKEN = re.compile(r"#emph\[|#footnote\[\x06\]|\\.|\d+|[^\W\d_]+|\s+|.", re.S)


def is_book(w):
    return w[:1].isupper() and (w.lower() in refs.NAMES or w.lower() in BARE or w in refstyle.APOCRYPHA or w in refstyle.APOCRYPHA.values() or w in ("Song", "Hagg", "Jonas"))


def is_post(w):
    """An ordinary word: the same in both forms of the line, so that the references stand between two of them."""
    return w[:1].isalpha() and not is_book(w) and w.lower() not in PARTS and w not in ("of", "Solomon") \
        and not (w.islower() and refstyle.ROMAN_OK.fullmatch(w[:-2] if w.endswith("th") and len(w) > 2 else w)) or w == "\x06"


def tokens(s):
    out, at = [], 0
    for x in TOKEN.findall(s):
        out.append((x, at))
        at += len(x)
    return out


def items(toks, printed):
    """Where each reference begins in a stretch between two posts: at a book (its number and its italic with it), at "ver." or
    "ch.", or at a further chapter of the same book."""
    out, fresh = [], False         # fresh = a book or "ch." whose chapter is still to come
    for k, (w, at) in enumerate(toks):
        nxt = next((x for x, _ in toks[k + 1:] if x.strip()), "")
        if is_book(w):
            b = k
            while b and (toks[b - 1][0] == "#emph[" or toks[b - 1][0] == " " and b > 1 and re.fullmatch(r"[1-4]|II|III", toks[b - 2][0])
                         or re.fullmatch(r"[1-4]|II|III", toks[b - 1][0]) and toks[b][0] == " "):
                b -= 1
            out.append(toks[b][1])
            fresh = True
        elif w.lower() in PARTS and w.lower() not in ("and", "ult", "ad", "i", "ii", "iii", "th", "st", "nd", "rd") and not (printed and w == "v" and (fresh or nxt == ".")):
            if not fresh or not w.lower().startswith("v"):      # "Jude, ver. 14" is one reference
                out.append(at)
            fresh = w.lower().startswith("ch")
        elif printed and w.islower() and refstyle.ROMAN_OK.fullmatch(w) and w or not printed and w.isdigit() and nxt == ":":
            if not fresh:
                out.append(at)
            fresh = False
        elif w.isdigit():
            fresh = False
    return sorted(set(out))


def regions(old, new):
    """[(a, b, c, d)]: old[a:b] became new[c:d], one for each reference where they can be told apart; None when the ordinary
    words of the two do not agree."""
    A, B = tokens(old), tokens(new)
    pa, pb = [k for k, (w, _) in enumerate(A) if is_post(w)], [k for k, (w, _) in enumerate(B) if is_post(w)]
    if [A[k][0] for k in pa] != [B[k][0] for k in pb]:
        return None
    out = []
    ends = lambda X, P, s: [(x + 1, y) for x, y in zip([-1] + P, P + [len(X)])]
    for (a0, a1), (b0, b1) in zip(ends(A, pa, old), ends(B, pb, new)):
        a, b = (A[a0][1] if a0 < len(A) else len(old)), (A[a1][1] if a1 < len(A) else len(old))
        c, d = (B[b0][1] if b0 < len(B) else len(new)), (B[b1][1] if b1 < len(B) else len(new))
        if old[a:b] == new[c:d]:
            continue
        x, y = items(A[a0:a1], True), items(B[b0:b1], False)
        x, y = ([a] + x + [b], [c] + y + [d]) if len(x) == len(y) else ([a, b], [c, d])
        for a, b, c, d in zip(x, x[1:], y, y[1:]):
            o, n = old[a:b], new[c:d]
            if o == n:
                continue
            t = 0                       # what stands after it in both: " and ", a space
            while t < min(len(o), len(n)) and o[-1 - t] == n[-1 - t] and not o[-1 - t].isdigit():
                t += 1
            h = 0
            while h < min(len(o), len(n)) - t and o[h] == n[h] and not o[h].isalnum() and o[h] != "#":
                h += 1
            out.append([a + h, b - t, c + h, d - t])
    # a change with no letters printed under it goes with its neighbour
    k = 0
    while k < len(out):
        r = out[k]
        if len(out) > 1 and not re.search(r"\w", old[r[0]:r[1]].replace("#emph[", "")) and re.search(r"\w", new[r[2]:r[3]].replace("#emph[", "")):
            o = k + 1 if k == 0 else k - 1
            q = out[o]
            out[min(k, o)] = [min(r[0], q[0]), max(r[1], q[1]), min(r[2], q[2]), max(r[3], q[3])]
            del out[max(k, o)]
            k = min(k, o)
            continue
        k += 1
    return out


def rebuild(block, ls):
    """The block's children again, from its leaves; an element that a reference cut in two goes on in a copy."""
    tail = block.tail
    for c in list(block):
        block.remove(c)
    block.text = None
    block.tail = tail
    open_, seen = [], set()

    def add_text(parent, s):
        if len(parent):
            parent[-1].tail = (parent[-1].tail or "") + s
        else:
            parent.text = (parent.text or "") + s
    for lf in ls:
        k = 0
        while k < len(open_) and k < len(lf.stack) and open_[k][0] is lf.stack[k]:
            k += 1
        del open_[k:]
        for e in lf.stack[k:]:
            new = etree.SubElement(open_[-1][1] if open_ else block, e.tag, dict(e.attrib))
            if id(e) in seen:
                for a in ("n", "{http://www.w3.org/XML/1998/namespace}id"):
                    new.attrib.pop(a, None)
            seen.add(id(e))
            open_.append((e, new))
        parent = open_[-1][1] if open_ else block
        if lf.el is None:
            add_text(parent, lf.s)
        else:
            lf.el.tail = None
            parent.append(lf.el)


def style(block, conv, log):
    ls = leaves(block)
    old, at = line_of(ls, local(block) == "note")
    new = conv.line(old, "")
    if new == old:
        return 0
    n, before = 0, len(log)
    parts = regions(old, new)
    if parts is None:
        pa, pb = ([w for w, _ in tokens(x) if is_post(w)] for x in (old, new))
        k = next((k for k, (x, y) in enumerate(zip(pa, pb)) if x != y), min(len(pa), len(pb)))
        log.append(("CHECK", "ordinary words differ", " ".join(pa[max(0, k - 3):k + 3]) + " / " + " ".join(pb[max(0, k - 3):k + 3])))
        return 0
    for a, b, c, d in reversed(parts):
        # to the edges of what is taken whole
        while True:
            k = next((x for x in range(a, b) if at[x]), None)
            j = next((x for x in range(b - 1, a - 1, -1) if at[x]), None)
            if k is None:
                break
            (i0, o0), (i1, o1) = at[k], at[j]
            left = o0 if ls[i0].el is not None else 0
            right = len(ls[i1].s) - 1 - o1 if ls[i1].el is not None else 0
            if not left and not right:
                break
            if left and old[k - left:a] == new[c - (a - k + left):c] or not left:
                c -= (a - k + left) if left else 0
                a = k - left if left else a
            else:
                k = None
                break
            if right:
                e = j + 1 + right
                if old[b:e] != new[d:d + e - b]:
                    k = None
                    break
                d += e - b
                b = e
        if k is None and not re.search(r"\w", (old[a:b] + new[c:d]).replace("#emph[", "")):
            continue            # an italic's edge, moved with the reference beside it
        if k is None or any(ls[i].s == "\x06" and ls[i].el is not None for i in range(i0, i1 + 1)):
            log.append(("left as printed", old[a:b], new[c:d]))
            continue
        # white space at the edges stays outside
        while a < k and old[a] == " " and new[c:c + 1] == " ":
            a, c = a + 1, c + 1
        inside, after, head, rest = [], [], None, None
        for i in range(i0, i1 + 1):
            lf = ls[i]
            if lf.el is not None:
                (after if local(lf.el) in ("cb", "pb", "fw") and lf.el.get("type") != "quote" else inside).append(lf)
                continue
            x, y = o0 if i == i0 else 0, o1 + 1 if i == i1 else len(lf.s)
            if i == i0 and x:
                head = Leaf(lf.s[:x], None, lf.stack)
            if i == i1 and y < len(lf.s):
                rest = Leaf(lf.s[y:], None, lf.stack)
            inside.append(Leaf(lf.s[x:y], None, lf.stack))
        word, marks = new[c:d], old[a:b] + new[c:d]
        one = all(x.stack == inside[0].stack for x in inside) and not re.search(r"#emph\[|(?<!\\)\]", marks)
        base = inside[0].stack if one else tuple(e for e in inside[0].stack[:next(
            (z for z in range(len(inside[0].stack)) if italic(inside[0].stack[z])), len(inside[0].stack))])
        # a space printed at an edge is the sentence's, not the reference's
        lead = re.match(r"\s*", inside[0].s).group(0) if inside[0].el is None else ""
        ch = etree.Element(T + "choice")
        orig = etree.SubElement(ch, T + "orig")
        rebuild(orig, [Leaf(x.s, x.el, x.stack[len(base):]) for x in inside])
        reg = etree.SubElement(ch, T + "reg", resp="#auto", type="reference")
        it = False      # is the line in italic where the modern form begins?
        for x in re.findall(r"#emph\[|#footnote\[|(?<!\\)\]", new[:c]):
            it = True if x == "#emph[" else False if x == "]" else it
        it = it and not one
        for piece in re.split(r"(#emph\[|(?<!\\)\])", word):
            if piece == "#emph[":
                it = True
            elif piece == "]":
                it = False
            elif piece:
                piece = re.sub(r"\\(.)", r"\1", piece)
                if it and piece.strip():
                    h = etree.SubElement(reg, T + "hi", rend="italic")
                    h.text = piece
                elif len(reg):
                    reg[-1].tail = (reg[-1].tail or "") + piece
                else:
                    reg.text = (reg.text or "") + piece
        ls[i0:i1 + 1] = ([head] if head else []) + [Leaf(word, ch, base)] + after + ([rest] if rest else [])
        n += 1
    if n:
        rebuild(block, ls)
        got = "".join(x.s for x in leaves(block) if x.s not in ("\x06", "\x07"))
        want = re.sub(r"\\(.)", r"\1", re.sub(r"#emph\[|#footnote\[|(?<!\\)\]|[\x06\x07]", "", new))
        if words(got) != words(want) and not any(x[0] == "left as printed" for x in log[before:]):
            log.append(("CHECK", words(want)[:0], next((" ".join(w) for w in [[a, b] for a, b in zip(words(want), words(got)) if a != b][:1]), "length")))
    return n


def words(s):
    return re.findall(r"\w+", s)


def apply(text, setting):
    conv = refstyle.Converter(refs.load("kjv"), setting.get("stops", False), setting.get("chains", False), setting.get("here"))
    n, log = 0, []
    blocks = [e for e in text.iter() if local(e) in BLOCKS]
    # a note stands inside a paragraph, and moves with it: the notes first
    for e in sorted(blocks, key=lambda e: local(e) != "note"):
        if local(e) == "head":
            m = re.fullmatch(r"\s*C\s?H\s?A\s?P\s?\.?\s*([IVXLC]+)\s*\.?\s*", "".join(e.itertext()))
            word, number = "Chapter", None
            both = refstyle.chapters_head("".join(e.itertext()))      # one comment on several chapters
            if both:
                m, word, number = True, "Chapters", both
            elif not m:
                m, word = refstyle.PSALM_HEAD.fullmatch("".join(e.itertext())), "Psalm"
            if m and not len(e):
                printed, e.text = e.text, None
                c = etree.SubElement(e, T + "choice")
                etree.SubElement(c, T + "orig").text = printed
                r = etree.SubElement(c, T + "reg", resp="#auto", type="reference")
                r.text = f"{word} {number or refs.roman(m.group(1))}"
                n += 1
            continue
        n += style(e, conv, log)
    return n, [x for x in conv.log if x[1] == "missing"], log
