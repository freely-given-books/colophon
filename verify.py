#!/usr/bin/env python3
"""
End-to-end check of a TEI edition. Run from the books repository's root
(or ./fgb check BOOK):

  python3 colophon/verify.py books/william-perkins/christian-economy \
      --tcp A09377.tcp.xml --tei christian-economy.tei.xml

What it checks
  1. Rebuilding the enriched TEI from the TCP file + chapters/typ gives the
     committed TEI (so the TEI and the reviewed chapters agree).
  2. Extracting the reg layer reproduces chapters/typ (ignoring // comment
     lines); lists any chapter that differs.
  3. The orig layer, with gaps shown, has exactly the words of the TCP file
     (as sources.load reads it: with its supplement's pages and corrections).
  4. The TEI validates against tei_all (needs java, jing and tei_all.rng:
     --jing path/to/jing.jar --schema path/to/tei_all.rng, or both found
     in ~/.cache/fgb-tei ($XDG_CACHE_HOME/fgb-tei), where the eebo-tcp-book
     skill puts them).
  5. The extracted chapters compile with Typst (if the `typst` Python
     package or CLI is installed).
  6. The rules every book keeps (rules.py: lessons from CLAUDE.md and the
     editor's standing decisions, as checks).

Exit code is 0 when 1, 2, 3, 6 (and 4/5 when run) pass. Step 2 is strict:
chapters/typ must be what the TEI gives back (// comment lines aside, and the
references as printed where REFSTYLE turns them at the end of the build), so
the print edition and the ebook, both made from the TEI, cannot drift apart.
"""

import argparse
import html
import os
import re
try:
    import cydifflib as difflib     # difflib compiled: the same matches, faster
except ImportError:
    import difflib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import layout
import sources
import reviewparse  # noqa: E402


def run(*args, env=None):
    r = subprocess.run([str(a) for a in args], capture_output=True, text=True, env=env)
    if r.returncode:
        sys.exit(f"command failed: {' '.join(map(str, args))}\n{r.stdout}{r.stderr}")
    return r.stdout + r.stderr


LAYOUT_FILES = None       # a book with a LAYOUT: its file list


def chapter_files(d):
    """The chapter files the TEI produces (other .typ files in chapters/typ,
    such as a modern foreword, are not part of the TEI and are ignored)."""
    if LAYOUT_FILES is not None:
        return LAYOUT_FILES
    d = Path(d)
    return (["dedication.typ"] if (d / "dedication.typ").exists() else []) + \
        sorted(p.name for p in d.glob("chapter-*.typ"))


def strip_comments(s):
    return "\n".join(l for l in s.split("\n") if not l.lstrip().startswith("//"))


def own_source(tei, jing, schema):
    """A master that is its own source (no transcription beside it: Jerome's
    commentaries, our own typing and translation): there is nothing to rebuild it
    from, so its schema and its links are what can be checked. True if it passes."""
    from lxml import etree
    root = etree.parse(str(tei)).getroot()
    ok = valid(tei, jing, schema, 1)
    ids = {e.get("{http://www.w3.org/XML/1998/namespace}id") for e in root.iter(etree.Element)}
    loose = [f"{k}={t}" for e in root.iter(etree.Element) for k in ("corresp", "resp", "target")
             for t in (e.get(k) or "").split() if t.startswith("#") and t[1:] not in ids]
    print(f"[2] every link inside it points at something: {not loose}")
    for x in loose[:10]:
        print("    ", x)
    return ok and not loose


def valid(tei, jing, schema, step):
    if not (jing and schema and shutil.which("java")):
        print(f"[{step}] schema validation skipped (no java, jing or tei_all.rng; "
              "see --jing/--schema)")
        return True
    r = subprocess.run(["java", "-jar", jing, schema, str(tei)], capture_output=True, text=True)
    errs = [l for l in (r.stdout + r.stderr).splitlines() if "error" in l]
    if r.returncode and not errs:
        errs = [(r.stdout + r.stderr).strip() or f"jing exited {r.returncode}"]
    print(f"[{step}] valid against {Path(schema).name}: {not errs}")
    for e in errs[:10]:
        print("    ", e)
    return not errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("book", help="book folder, e.g. books/william-perkins/christian-economy")
    ap.add_argument("--tcp", default=None, help="TCP file name inside source/")
    ap.add_argument("--tei", default=None, help="enriched TEI file name inside source/")
    ap.add_argument("--jing")
    ap.add_argument("--schema")
    a = ap.parse_args()
    import library
    cache = library.cache("fgb-tei")
    if not a.jing:
        a.jing = next((str(p) for p in sorted(cache.glob("jing-*/bin/jing.jar"))), None)
    if not a.schema and (cache / "tei_all.rng").exists():
        a.schema = str(cache / "tei_all.rng")

    book = Path(a.book)
    src = book / "source"
    tcp = src / a.tcp if a.tcp else sources.find(src)
    tei = src / (a.tei or next(p.name for p in src.glob("*.tei.xml")))
    chapters = book / "chapters" / "typ"
    if tcp is None:
        ok = own_source(tei, a.jing, a.schema)
        print("OK" if ok else "FAILED")
        sys.exit(0 if ok else 1)
    global LAYOUT_FILES
    from lxml import etree
    files = layout.book_layout(etree.parse(str(tei)).getroot(), layout.settings(tei))
    if files is not None:
        LAYOUT_FILES = [f["file"] for f in files]
    ok = True
    tmp = Path(tempfile.mkdtemp(prefix="tei-verify-"))

    # 1. rebuild
    rebuilt = tmp / "rebuilt.tei.xml"
    a_txt = tei.read_text(encoding="utf-8")
    # the name the header credits is the book's own (Gill's masters: the press)
    credited = re.search(r'<name xml:id="editor">([^<]*)</name>', a_txt)
    build = [sys.executable, HERE / "build_tei.py", tcp]
    given = ["--review", chapters, "--report", tmp / "report.md",
             *(["--editor", html.unescape(credited.group(1))] if credited else [])]
    print(run(*build, rebuilt, *given).strip())
    b_txt = rebuilt.read_text(encoding="utf-8")
    # the revisionDesc date differs between runs; ignore that line
    norm = lambda s: "\n".join(l for l in s.split("\n") if 'xml:id="review"' not in l)
    same = norm(a_txt) == norm(b_txt)
    print(f"[1] rebuild matches committed TEI: {same}")
    ok &= same

    # 2. reg layer vs chapters/typ
    reg = tmp / "reg"
    # REFSTYLE puts the references in the modern style as the build's last step, over what
    # chapters/typ says ("John xii. 38."): the text to compare is the same build without it
    # ([1] has the committed TEI equal to the build with it)
    reviewed = tei
    if layout.settings(tei).get("REFSTYLE"):
        reviewed = tmp / "as-reviewed" / tei.name
        reviewed.parent.mkdir()
        shutil.copy(src / "editorial.py", reviewed.parent)     # its LAYOUT
        run(*build, reviewed, *given, env={**os.environ, "NO_REFSTYLE": "1"})
    run(sys.executable, HERE / "tei_extract.py", reviewed, reg, "--layer", "reg")
    differ, first = [], {}
    for f in chapter_files(chapters):
        mine = strip_comments((chapters / f).read_text()).replace("\n\n\n", "\n\n")
        got = (reg / f).read_text().replace("\n\n\n", "\n\n")
        if mine != got:
            differ.append(f)
            first[f] = next(((k, x, y) for k, (x, y) in enumerate(
                zip(mine.split("\n") + [""], got.split("\n") + [""]), 1) if x != y), None)
    print(f"[2] reg extraction identical to chapters/typ: "
          f"{len(chapter_files(chapters)) - len(differ)}/{len(chapter_files(chapters))}"
          + (f" (differs: {', '.join(differ)})" if differ else ""))
    for f in differ[:5]:
        if first[f]:
            k, x, y = first[f]      # not a, b: `a` is the parsed arguments
            print(f"    {f}:{k}\n      chapters/typ: {x[:100]!r}\n      from the TEI: {y[:100]!r}")
    ok &= not differ

    # 3. orig layer vs TCP words
    o1, o2 = tmp / "orig", tmp / "tcp"
    run(sys.executable, HERE / "tei_extract.py", tei, o1, "--layer", "orig", "--show-gaps")
    run(sys.executable, HERE / "tei_extract.py", tcp, o2, "--layer", "orig")
    words = lambda d: [w for f in chapter_files(d) for w in
                       reviewparse.TOKEN_RE.findall(
                           (d / f).read_text().replace("#quote[", " "))
                       if w not in ("#", "emph", "strong", "smallcaps", "[", "]", "\\")]
    wa, wb = words(o2), words(o1)
    ops = [] if wa == wb else [
        o for o in difflib.SequenceMatcher(None, wa, wb, autojunk=False).get_opcodes()
        if o[0] != "equal"]
    print(f"[3] orig layer has the source words exactly: {not ops}"
          + (f" ({len(ops)} differences)" if ops else ""))
    ok &= not ops

    # 4. schema
    ok &= valid(tei, a.jing, a.schema, 4)

    # 5. typst: the extracted chapters in a copy of the book folder, so
    # imports such as "../../common.typ" resolve
    bk = tmp / "book"
    (bk / "chapters").mkdir(parents=True)
    if reviewed != tei:         # what the TEI itself gives, its last step included
        reg = tmp / "reg-final"
        run(sys.executable, HERE / "tei_extract.py", tei, reg, "--layer", "reg")
    shutil.copytree(reg, bk / "chapters" / "typ")
    for f in book.glob("*.typ"):
        shutil.copy(f, bk / f.name)
    book_typ = bk / "verify-book.typ"
    book_typ.write_text("#set page(width: 6in, height: 9in, margin: 1in)\n"
                        + "".join(f'#include "chapters/typ/{f}"\n' for f in chapter_files(reg)))
    try:
        import typst
        # the imprint's templates (@local/fgbooks, imported by chapters that
        # use #speech or #stanza): typst-py does not read TYPST_PACKAGE_PATH
        pkg = os.environ.get("TYPST_PACKAGE_PATH")
        typst.compile(str(book_typ), output=str(bk / "book.pdf"),
                      **({"package_path": pkg} if pkg else {}))
        print("[5] extracted chapters compile with Typst: True")
    except ImportError:
        if shutil.which("typst"):
            run("typst", "compile", book_typ, bk / "book.pdf")
            print("[5] extracted chapters compile with Typst: True")
        else:
            print("[5] Typst not installed; compile check skipped")
    except Exception as e:  # compile error
        print(f"[5] Typst compile FAILED: {e}")
        ok = False

    # 6. the rules every book keeps (rules.py)
    import rules
    broken = [(r, p) for r, p in rules.book_rules(book, tei, bk / "book.pdf") if p]
    print(f"[6] rules kept (rules.py): {not broken}")
    for r, problems in broken:
        print(f"    {r}: {len(problems)}")
        for p in problems[:10]:
            print("      " + p)
    ok &= not broken

    shutil.rmtree(tmp, ignore_errors=True)
    print("OK" if ok else "FAILED")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
