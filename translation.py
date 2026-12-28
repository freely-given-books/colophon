#!/usr/bin/env python3
"""
A book in another language: ./fgb translation.

  ./fgb translation                     every translation and how far it is
  ./fgb translation new BOOK LANG --title "..." [--from modern|classic]
                                        start one: a folder with the English
                                        chapters to translate over, its print
                                        file, front page and settings
  ./fgb translation check [NAME]        nothing lost against the English (every
                                        file, paragraph, heading and note), what
                                        is still English, what changed in the
                                        English since (no NAME: all of them)
  ./fgb translation build NAME          its PDF and EPUB, into dist/translations/
  ./fgb translation follow NAME [FILE ...]
                                        the translation has taken in the changes
                                        made to the English: record it as following
                                        the chapters as they are now

LANG is the language's code (ISO 639, with a region or script if it matters:
xx, xx-YY). NAME is any part of translations/<lang>/<author>/<book>.

A translation lives in its own tree, translations/<lang>/<author>/<book>/,
not in the English book's folder, so that nothing done to it holds back a
signed English edition (release.py). It holds:

  translation.toml    settings: language, title, translator, the English
                      edition it follows, the template's words in its language,
                      and (written by `new` and `follow`) the SHA-256 of each
                      English chapter as it was translated
  chapters/*.typ      the text, the same files as the English edition's
  <book>.typ          the print edition (@local/fgbooks, lang and labels set)
  ebook-front.html    the ebook's front page
  cover.typ           optional: the cover; without one the ebook has none

The English edition's TEI gives the ebook its order of chapters, as it does
for the Modern English edition (tei_epub.py --chapters). The outline marks
(OUTLINE_MARKS) are not set in a translation: they are found by the English
words "First", "Secondly"; its points are set in by level instead.

Not yet: a book in volumes, a print volume or set, a book outside the TEI
pipeline; releases (a translation is built and checked, never signed or
published, and is left out of the `stable` branch).
"""

import concurrent.futures as cf
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import uuid
from pathlib import Path
from types import SimpleNamespace

import fgb
import library

REPO = library.ROOT
TREE = "translations"
SETTINGS = "translation.toml"
LANG = re.compile(r"[a-z]{2,3}(-[A-Z][a-z]{3})?(-([A-Z]{2}|\d{3}))?")
TEMPLATE = "0.16.0"         # the first @local/fgbooks that takes lang and labels
FOLLOWS = "[follows]"
# the ebook's own words (tei_epub.py --labels) and what they are called in translation.toml
EBOOK_LABELS = {"contents": "Contents", "cover": "Cover", "title_page": "Title Page",
                "start": "Start of Content"}


# -- where things are --------------------------------------------------------

def translations():
    return sorted(p.parent for p in REPO.glob(f"{TREE}/*/*/*/{SETTINGS}"))


def name_of(d):
    return d.relative_to(REPO / TREE).as_posix()


def find(name):
    found = translations()
    if name is None:
        cwd = Path.cwd().resolve()
        hit = [d for d in found if d == cwd or d in cwd.parents]
        if hit:
            return hit[0]
        sys.exit("which translation? give part of its name (./fgb translation)")
    hits = [d for d in found if name_of(d) == name.strip("/")] or \
        [d for d in found if name.lower() in name_of(d).lower()]
    if len(hits) == 1:
        return hits[0]
    if not hits:
        sys.exit(f"no translation matches '{name}' (./fgb translation)")
    sys.exit(f"'{name}' matches several: " + ", ".join(map(name_of, hits)))


def epub_settings(bk, edition):
    """The English edition's EPUB settings: the Classic's, or the Modern's over them."""
    e = bk.cfg.get("EPUB") or {}
    own = {k: x for k, x in e.items() if k != "modern"}
    return {**own, **e["modern"]} if edition == "modern" else own


def unsupported(bk):
    """Why a book cannot be translated here yet, or None."""
    if bk.volume:
        return "it is a print volume: translate its books"
    if not bk.tei.exists():
        return "it has no TEI"
    if not bk.cfg.get("EPUB"):
        return "it has no EPUB settings in source/editorial.py"
    if bk.cfg["EPUB"].get("volumes"):
        return "a book in volumes is not supported yet (translation.py)"
    return None


class Translation:
    def __init__(self, d):
        self.dir = d
        self.name = name_of(d)
        self.cfg = tomllib.loads((d / SETTINGS).read_text(encoding="utf-8"))
        missing = [k for k in ("lang", "title", "author", "book", "edition") if not self.cfg.get(k)]
        if missing:
            sys.exit(f"{self.name}: {SETTINGS} has no {', '.join(missing)}")
        self.lang = self.cfg["lang"]
        self.edition = self.cfg["edition"]
        if not LANG.fullmatch(self.lang) or self.lang != d.parts[-3]:
            sys.exit(f"{self.name}: lang = \"{self.lang}\" is not its folder's language")
        if self.edition not in ("classic", "modern"):
            sys.exit(f"{self.name}: edition is \"classic\" or \"modern\"")
        src = REPO / "books" / self.cfg["book"]
        if not (src / "source").is_dir():
            sys.exit(f"{self.name}: no book books/{self.cfg['book']}")
        self.book = fgb.Book(src)
        self.chapters = d / "chapters"
        self.english = english_chapters(self.book, self.edition)
        self.follows = self.cfg.get("follows", {})


def english_chapters(bk, edition):
    if edition == "classic":
        return bk.chapters
    return bk.dir / epub_settings(bk, "modern").get("chapters", "chapters/modern")


def typ_files(folder):
    return {p.relative_to(folder).as_posix(): p for p in sorted(folder.rglob("*.typ"))}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


# -- the check ---------------------------------------------------------------

def paragraphs(text):
    """A chapter's blocks: what blank lines part, comments and imports left out."""
    text = re.sub(r"^[ \t]*(//|#import\b).*\n?", "", text, flags=re.M)
    return [p.strip() for p in re.split(r"\n[ \t]*\n", text) if p.strip()]


def headings(text):
    return [len(m) for m in re.findall(r"^(=+)[ \t]+\S", text, re.M)]


def notes(text):
    return len(re.findall(r"#footnote\b", text))


def is_words(block):
    """A block with words to translate (not a bare command, number or reference)."""
    bare = re.sub(r"#[A-Za-z.-]+(\([^()]*(\([^()]*\)[^()]*)*\))?", " ", block)
    return len(re.findall(r"[^\W\d_]{2,}", bare)) >= 3


def compare(english, translated):
    """One chapter against its English: (faults, blocks still English, blocks to translate)."""
    faults = []
    a, b = paragraphs(english), paragraphs(translated)
    if len(a) != len(b):
        faults.append(f"{len(b)} paragraphs, the English {len(a)}")
    if headings(english) != headings(translated):
        faults.append(f"headings {headings(translated)}, the English {headings(english)}")
    if notes(english) != notes(translated):
        faults.append(f"{notes(translated)} footnotes, the English {notes(english)}")
    todo = [p for p in a if is_words(p)]
    mine = set(b)
    return faults, [p for p in todo if p in mine], len(todo)


def examine(t):
    """The state of a translation: its faults, and per file what is left and what moved on."""
    eng, own = typ_files(t.english), typ_files(t.chapters)
    r = SimpleNamespace(faults=[], left={}, changed=[], total=0)
    r.faults += [f"chapters/{f}: missing" for f in eng if f not in own]
    r.faults += [f"chapters/{f}: no such chapter in the English" for f in own if f not in eng]
    for f in eng:
        if f not in own:
            continue
        faults, left, total = compare(eng[f].read_text(encoding="utf-8"),
                                      own[f].read_text(encoding="utf-8"))
        r.total += total
        if left:
            r.left[f] = left
        # a chapter whose English has moved on since is measured against words it has not seen:
        # its differences are to be brought in, not faults
        if t.follows.get(f) != sha(eng[f]):
            r.changed.append(f)
        else:
            r.faults += [f"chapters/{f}: {x}" for x in faults]
    return r


def progress(r):
    left = sum(map(len, r.left.values()))
    done = r.total - left
    s = f"{done} of {r.total} paragraphs translated"
    if r.changed:
        s += f"; the English of {len(r.changed)} chapter(s) has changed"
    if r.faults:
        s += f"; {len(r.faults)} fault(s)"
    return s


def compile_print(t, out):
    """Compile the print edition; the error text, or None."""
    src = t.dir / print_file(t)
    if not src.exists():
        return f"no print file {src.name}"
    r = subprocess.run(["typst", "compile", "--root", str(REPO), str(src), str(out)],
                       cwd=t.dir, capture_output=True, text=True)
    return None if r.returncode == 0 else f"{src.name} does not compile:\n{r.stderr.strip()}"


def print_file(t):
    return t.cfg.get("print") or t.dir.name + ".typ"


def check(t):
    """Check one translation: (it passes, its report)."""
    r, say = examine(t), []
    with tempfile.TemporaryDirectory() as tmp:
        bad = compile_print(t, Path(tmp) / "print.pdf")
    if bad:
        r.faults.append(bad)
    say.append(f"{t.name}: {progress(r)}")
    for f, left in r.left.items():
        say.append(f"  still English: chapters/{f}: {len(left)} paragraph(s), first: "
              f"{' '.join(left[0].split())[:70]}")
    base = t.cfg.get("commit")
    for f in r.changed:
        at = t.english.relative_to(REPO).as_posix() + "/" + f
        say.append(f"  the English has changed: {at}"
                   + (f"\n    see: git diff {base[:12]} -- {at}" if base else ""))
    if r.changed:
        say.append(f"  once they are brought in: ./fgb translation follow {t.name}")
    for x in r.faults:
        say.append(f"  FAULT {x}")
    return not r.faults, "\n".join(say)


# -- the settings file -------------------------------------------------------

def write_follows(t_dir, english, files, commit):
    """Record the English chapters `files` as they are now (translation.toml's last table, and
    the commit they were read at)."""
    path = t_dir / SETTINGS
    text = path.read_text(encoding="utf-8")
    old = tomllib.loads(text).get("follows", {})
    head = text.split("\n" + FOLLOWS, 1)[0].rstrip("\n")
    if commit:
        head = re.sub(r'(?m)^commit = ".*"$', f'commit = "{commit}"', head)
    now = typ_files(english)
    keep = {f: (sha(now[f]) if f in files else old[f]) for f in now if f in files or f in old}
    path.write_text(head + f"\n\n{FOLLOWS}\n" + "".join(
        f"{json.dumps(f)} = {json.dumps(h)}\n" for f, h in keep.items()), encoding="utf-8")


def english_commit(english):
    """The last commit that touched the English chapters: one that every clone has (a fork's own
    newest commit need not reach this repository)."""
    r = subprocess.run(["git", "-C", str(REPO), "log", "-1", "--format=%H", "--", str(english)],
                       capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def follow(t, files):
    names = [f.removeprefix("chapters/") for f in files] or list(typ_files(t.english))
    unknown = [f for f in names if f not in typ_files(t.english)]
    if unknown:
        sys.exit(f"no such chapter in the English: {', '.join(unknown)}")
    others = [f for f in examine(t).changed if f not in names]
    # the commit is the one every chapter was read at: it moves only when all of them do
    write_follows(t.dir, t.english, names, "" if others else english_commit(t.english))
    print(f"{t.name} follows the English of {len(names)} chapter(s) as it is now")


# -- a new one ---------------------------------------------------------------

def quoted(s):
    return json.dumps(s, ensure_ascii=False)


def new_settings(bk, lang, edition, title, english_title, author, translator, layout_words,
                 commit):
    labels = "".join(f"# {k} = {quoted(v)}\n" for k, v in EBOOK_LABELS.items())
    words = "".join(f"# {quoted(w)} = \"\"\n" for w in layout_words)
    return f"""# A translation: ./fgb translation (TRANSLATING.md). The English it follows is
# books/{bk.name}, its {edition} edition.
lang = {quoted(lang)}
title = {quoted(title)}          # {english_title}
author = {quoted(author)}
translator = {quoted(translator)}
book = {quoted(bk.name)}
edition = {quoted(edition)}
# the Bible its quotations are taken from, and that Bible's licence
scripture = ""
# the English commit it was made from (written by ./fgb translation)
commit = {quoted(commit)}

# The ebook's own words in this language: take out the # and translate the right-hand side.
[labels]
{labels}
# Words the English edition's layout sets, which are in no chapter file (part pages, lines
# over a chapter's title, short titles in the contents): the English = this language's.
[layout]
{words or '# (this book has none)' + chr(10)}
"""


def layout_words(bk):
    """The words of the book's own layout that reach the ebook without being in a chapter file."""
    import layout
    from lxml import etree
    files = layout.book_layout(etree.parse(str(bk.tei)).getroot(), bk.cfg)
    keys = ["part", "kicker"] + (["short"] if bk.cfg.get("EPUB", {}).get("toc_short") else [])
    out = []
    for f in files or []:
        for k in keys:
            if isinstance(f.get(k), str) and f[k] not in out:
                out.append(f[k])
    return out


def new_print(bk, edition, lang, title, author, english_title, order):
    base, *rest = lang.split("-")
    region = next((x for x in rest if re.fullmatch(r"[A-Z]{2}", x)), None)
    return f"""// {title}: the print edition. The words in [brackets] are to be translated;
// what stays commented out is set in English until it is.
#import "@local/fgbooks:{TEMPLATE}": *

#show: book.with(
  title: [{title}],   // {english_title}
  // subtitle: [],
  author: {quoted(author)},
  lang: {quoted(base)},{f'{chr(10)}  region: {quoted(region)},' if region else ''}
  labels: (
    // contents: [Chapters],
    // foreword: [Foreword],
    // part: number => [PART #number],
  ),
  publishing-info: publisher-page(words: (
    // motto: [Christian classics, freely given.],
    // licence: [This edition is published by Common Weal Press and dedicated to the
    //   public domain under the Creative Commons CC0 1.0 Universal Public Domain
    //   Dedication. You are free to copy, distribute, modify and use it for any
    //   purpose, without asking.],
    // verse: [_Freely you have received; freely give._ — Matthew 10:8],
    // printing: [Printed copies are sold at the cost of printing: no revenue or royalty
    //   is made from them.],
    // downloads: [Free ebooks, PDFs and at-cost printed copies:],
    // contact: [Corrections and questions:],
  )),
)

""" + "\n".join({"file": '#include "chapters/{}"\n', "part": "= {}\n", "mark": "{}"}[kind].format(x)
                   for kind, x in order)


def reading_order(bk, edition, english):
    """The chapters in the order the English print edition includes them, with the part titles
    it sets between them and the marks before a chapter (its short title for the running
    heads, <short>; its place in the work, <kicker>): [("file", name) | ("part", title) |
    ("mark", line)]."""
    have, order = typ_files(english), []
    for p in bk.cfg.get("PRINT") or [bk.dir.name + ".typ"]:
        if fgb.modern_name(p) != (edition == "modern") or not (bk.dir / p).exists():
            continue
        text = re.sub(r"^[ \t]*//.*$", "", (bk.dir / p).read_text(encoding="utf-8"), flags=re.M)
        inside = english.relative_to(bk.dir).as_posix() + "/"
        for m in re.finditer(r'include\s+"([^"]+)"|^=[ \t]+(\S.*?)[ \t]*$'
                             r'|^#heading\(level: 1\)\[(.+)\]'
                             r'|^[ \t]*(#metadata\b.*<(?:short|kicker)>)', text, re.M):
            f = m.group(1)
            if m.group(4):
                order.append(("mark", m.group(4)))
            elif f is None:
                order.append(("part", m.group(2) or m.group(3)))
            elif f.startswith(inside) and f[len(inside):] in have:
                order.append(("file", f[len(inside):]))
    files = [x for x in order if x[0] == "file"]
    if len(files) != len(set(files)):       # a book printed in two forms: the chapters once
        order = list(dict.fromkeys(files))
    return order + [("file", f) for f in have if ("file", f) not in order]


def own_imports(path, was_in):
    """A chapter's imports of the English book's own helper files (Morning and Evening's
    reading.typ), relative to where the chapter was, named from the repository's root."""
    text = path.read_text(encoding="utf-8")
    path.write_text(re.sub(
        r'(?m)^(#import\s+")(\.\.?/[^"]+)"',
        lambda m: m.group(1) + "/" + Path(os.path.normpath(was_in / m.group(2)))
        .relative_to(REPO).as_posix() + '"', text), encoding="utf-8")


def new(name, lang, edition, title, translator):
    if not LANG.fullmatch(lang):
        sys.exit(f"'{lang}' is not a language code: ISO 639, small letters, with a script or "
                 "region if it matters (xx, xx-Latn, xx-YY)")
    bk = fgb.Book(fgb.find_book(name, volumes_too=True))
    why = unsupported(bk)
    if why:
        sys.exit(f"{bk.name}: {why}")
    has_modern = bool(bk.cfg["EPUB"].get("modern"))
    if edition == "modern" and not has_modern:
        sys.exit(f"{bk.name} has no Modern English edition: --from classic")
    edition = edition or ("modern" if has_modern else "classic")
    english = english_chapters(bk, edition)
    e = epub_settings(bk, edition)
    d = REPO / TREE / lang / bk.name
    if d.exists():
        sys.exit(f"{d.relative_to(REPO)} is there already")
    shutil.copytree(english, d / "chapters", ignore=lambda folder, names: [
        n for n in names if not (Path(folder) / n).is_dir() and not n.endswith(".typ")])
    for f, p in typ_files(d / "chapters").items():
        own_imports(p, (english / f).parent)
    author = e.get("author", "")
    (d / SETTINGS).write_text(new_settings(bk, lang, edition, title, e["title"], author,
                                           translator, layout_words(bk), english_commit(english)),
                               encoding="utf-8")
    write_follows(d, english, list(typ_files(english)), "")
    (d / (d.name + ".typ")).write_text(
        new_print(bk, edition, lang, title, author, e["title"], reading_order(bk, edition, english)),
        encoding="utf-8")
    if e.get("front"):
        front = bk.dir / e["front"]
        text = front.read_text(encoding="utf-8")
        (d / "ebook-front.html").write_text(text, encoding="utf-8")
        import tei_epub
        for src, path in tei_epub.local_images(text, front.parent):
            (d / src).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, d / src)
    print(f"{d.relative_to(REPO)}: {len(typ_files(english))} chapter file(s) from the "
          f"{'Modern English' if edition == 'modern' else 'Classic'} edition")
    extra = e.get("before", []) + e.get("after", [])
    if extra:
        print(f"note: the English ebook's extra pages are not in it: {', '.join(extra)}")
    print(f"translate chapters/, {d.name}.typ, ebook-front.html and {SETTINGS}, then:\n"
          f"  ./fgb translation check {name_of(d)}\n  ./fgb translation build {name_of(d)}")


# -- the build ---------------------------------------------------------------

def build(t, kinds, out=None):
    outdir = (Path(out).resolve() if out else REPO / "dist") / TREE / t.name
    outdir.mkdir(parents=True, exist_ok=True)
    r = examine(t)
    print(f"{t.name}: {progress(r)}")
    covers = sorted(p.name for p in t.dir.glob("cover*.typ"))
    files = []
    if "pdf" in kinds:
        bk = SimpleNamespace(name=t.name, dir=t.dir, env=lambda: None,
                             cfg={"PRINT": [print_file(t)], "COVERS": covers})
        files += fgb.build_pdf(bk, outdir, covers=bool(covers))
    if "epub" in kinds:
        files.append(build_epub(t, outdir, covers))
    for f in files:
        print(f"  built  {f}")


def build_epub(t, outdir, covers):
    e = epub_settings(t.book, t.edition)
    out = outdir / (t.dir.name + f"-{t.lang}.epub")
    title, author = t.cfg["title"], t.cfg["author"]
    with tempfile.TemporaryDirectory() as tmp:
        labels = Path(tmp) / "labels.json"
        labels.write_text(json.dumps({"labels": t.cfg.get("labels", {}),
                                      "layout": t.cfg.get("layout", {})}), encoding="utf-8")
        args = [fgb.PY, fgb.HERE / "tei_epub.py", t.book.tei, out, "--title", title,
                "--author", author, "--lang", t.lang, "--labels", labels,
                "--chapters", t.chapters, "--typst-root", REPO,
                "--identifier", "urn:uuid:" + str(uuid.uuid5(
                    uuid.NAMESPACE_URL, f"{title}|{author}|{t.lang}"))]
        if t.cfg.get("translator"):
            args += ["--translator", t.cfg["translator"]]
        if (t.dir / "ebook-front.html").exists():
            args += ["--front", t.dir / "ebook-front.html"]
        if "cover.typ" in covers:
            bk = SimpleNamespace(dir=t.dir, env=lambda: None)
            args += ["--cover", fgb.render_front(bk, t.dir / "cover.typ", outdir)]
        for f in e.get("css", []):
            args += ["--css", f]
        if e.get("toc_depth"):
            args += ["--toc-depth", e["toc_depth"]]
        fgb.run(*args, cwd=t.book.dir)
    if shutil.which("epubcheck"):
        r = subprocess.run(["epubcheck", str(out)], capture_output=True, text=True)
        print("epubcheck: " + next((x for x in (r.stdout + r.stderr).splitlines()
                                    if x.startswith("Messages")), "failed to run"))
        if r.returncode:
            sys.exit(r.stdout[-2000:] + r.stderr[-2000:] + f"\n{t.name}: epubcheck failed")
    else:
        print("epubcheck: not installed, EPUB not checked")
    return out


# -- the command -------------------------------------------------------------

def add_parser(sub):
    p = sub.add_parser("translation", help="a book in another language: start, check, build "
                       "(translation.py)")
    s = p.add_subparsers(dest="action")
    q = s.add_parser("new", help="start a translation from an English edition")
    q.add_argument("book")
    q.add_argument("lang", metavar="LANG", help="the language's code (ISO 639)")
    q.add_argument("--title", required=True, help="the book's title in that language")
    q.add_argument("--from", dest="edition", choices=("modern", "classic"),
                   help="the English edition to follow (default: modern, if the book has one)")
    q.add_argument("--translator", default="", help="the name to credit")
    q = s.add_parser("check", help="nothing lost against the English; what is left to do")
    q.add_argument("name", nargs="?")
    q = s.add_parser("build", help="its PDF and EPUB into dist/translations/")
    q.add_argument("name", nargs="?")
    q.add_argument("--pdf", action="store_true", help="only the PDF")
    q.add_argument("--epub", action="store_true", help="only the EPUB")
    q.add_argument("--out", help="output folder (default: dist/ at the repo root)")
    q = s.add_parser("follow", help="record that the English's changes have been brought in")
    q.add_argument("name")
    q.add_argument("files", nargs="*", metavar="FILE", help="only these chapters")
    p.set_defaults(fn=main)


def main(a):
    if a.action == "new":
        return new(a.book, a.lang, a.edition, a.title, a.translator)
    if a.action == "check":
        todo = [find(a.name)] if a.name else translations()
        ok = []
        with cf.ThreadPoolExecutor(min(8, os.cpu_count() or 1)) as ex:
            for good, report in ex.map(check, [Translation(d) for d in todo]):
                print(report, flush=True)
                ok.append(good)
        print(f"{sum(ok)} of {len(ok)} translations pass")
        sys.exit(0 if all(ok) else 1)
    if a.action == "build":
        kinds = [k for k in ("pdf", "epub") if getattr(a, k)] or ["pdf", "epub"]
        return build(Translation(find(a.name)), kinds, a.out)
    if a.action == "follow":
        return follow(Translation(find(a.name)), a.files)
    for d in translations():
        t = Translation(d)
        print(f"{t.name:60} {t.cfg['title']}: {progress(examine(t))}")
    if not translations():
        print("no translations yet (./fgb translation new BOOK LANG --title \"...\")")
