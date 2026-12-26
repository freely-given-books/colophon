"""A release laid out for the books.freely.giving site: everything the site's
owner needs in one folder, to zip and send, and an IMPORT.md telling his
Claude (in the books-freelygiv-ing repository) how to bring it in.

  ./fgb export DIR                    # the newest release in dist/release/
  ./fgb export DIR --release FOLDER   # another release folder
  ./fgb export DIR --lulu FOLDER      # Lulu's print-ready ZIPs, for books
                                      # whose covers are not built here
  ./fgb export --site-json [--release FOLDER]
                                      # only site.json, into the release
                                      # folder (release make writes it too)

DIR gets:
  IMPORT.md             the import, step by step, for Claude in the site repo
  site.json             per book: slug, title, author, version, summary, year,
                        description, tags, page counts, Lulu links, files, a
                        note for the import; print-only volumes apart
  catalog.json          the release's full record (as `release make` wrote it)
  <author>/<book>/      the print PDFs and covers, EPUBs, front covers, and a
                        print-ready ZIP (interior and cover) per print PDF

Lulu links, notes and each book's year, description and tags come from
books/publishing.toml in the books repository (outside the book folders, so
editing it never holds a signed-off book back).

A book whose cover is made outside the repository (no cover*.typ, so the
release has no cover files) still gets its front cover: the image its EPUB
uses (EPUB["cover"] in editorial.py). Its print-ready ZIP is Lulu's own, from
--lulu: the ZIP Lulu gives for download, named <product id>_print-ready.zip,
the id from the book's Lulu link (".../product-dy7vjp4.html").
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from pathlib import Path

import fgb
import library

REPO = library.ROOT
PUBLISHING = REPO / "books" / "publishing.toml"

IMPORT = """\
# Importing release {release} into books.freely.giving

For Claude working in the `books-freelygiv-ing` repository. This folder is one
release of Freely Given Books (the editions prepared by {editor}),
laid out by `<author>/<book>/`. Read this file, `site.json`, and the site's
`CLAUDE.md` and `docs/BOOK-FILES.md`, then bring each book in as below. Show
the owner the plan (which books change, which are new) before writing.

## What is here

- `site.json`: one entry per book edition: `book` (`<author>/<book>`), `unit`
  and `edition` (a Modern English edition is an entry of its own, `unit`
  `<author>/<book>/modern`, `edition` `modern`: its own paperback, version,
  Lulu link and files, all named `-modern`), `slug` (the site's book slug;
  `<book>-modern` for a Modern English edition unless publishing.toml says), `title`, `author`, `version`, `summary`, `year` (first
  published), `description` (a sentence or two for readers; a book in volumes may also give each
  edition its own `description`, what that volume holds), `tags` ("classic", or
  "modernized" for a Modern English edition), `audioReady` (`true` only when the
  editor has called this edition's wording final, ready to be recorded, or has locked
  it; `false` until then), `pages` (each
  print PDF's page count), `lulu` (the paperback's Lulu page; a list, one per
  volume, for a book in volumes; `""` = none yet), `note` (anything particular
  to this book's import: follow it), `files`. `print_volumes`: paperbacks that
  bind other books together (Owen on Sin), with their books and Lulu link;
  each of those books has its own entry with its ebook. A volume's Modern English
  edition is a print volume of its own (`unit` `<author>/<book>/modern`, `edition`
  `modern`, files named `-modern`), made from its books' Modern English editions.
  A print volume that is one book (A Surprising Work of God) is a `books` entry
  like any other, with its own ebooks; its books have no entries of their own.
- `catalog.json`: the full release record (sign-offs, sources, witnesses,
  fidelity counts). Reference only.
- `<author>/<book>/`:
  - `<book>-vN.pdf`: the print interior; `<book>-vN-cover.pdf`: the Lulu cover
  - `<book>-vN.epub`, or `vN.M`: an ebook improved since print revision N
    (its PDF is still revision N's, which is what Lulu sells)
  - `<book>-vN-cover-front.png` (or `.jpg`): the front cover
  - `print-ready.zip` (`print-ready-vol-N.zip`): interior and cover for Lulu
    (for a few books, Lulu's own download of them, with its file names)

## Each book

1. Copy into `data/src/books/<slug>/content/`, renamed to the site's stable
   names so the R2 URLs do not change: `<slug>.pdf`, `<slug>.epub`,
   `print-ready.zip`, and the front cover as `cover.jpg` (convert a PNG;
   keep its full size). Leave other files there alone unless the book's
   `note` says otherwise.
2. In `book.yaml`: set `pages` from `site.json` (the current editions' counts
   replace the site's); make sure `mediaTypes` has `eBook`, `pdfBook` and,
   with a print-ready ZIP, `printReady` entries pointing at
   `https://files.books.freelygiv.ing/<slug>/<file>`; with a `lulu` link, a
   `printBook` entry (label `Book`, source name `Lulu`). Keep the title,
   description, tags, dates and credits; add `- person: courtney-hicks` /
   `prepared: true` to `credits` if missing.
3. The owner uploads: `npm run upload -- <slug> --force` (`--force`: the files
   replace ones already in R2). Claude does not run the upload or need the
   R2 keys.

## New books

Books not yet on the site (no `data/src/books/<slug>/`): scaffold them as
`add-book.js` would (one-element YAML array, `path`, `cover: cover.jpg`,
`license: CC0`, `addedDate` today, `sortTitle`), with `year`,
`description` and `tags` from `site.json` (`summary` if it has no
description); ask the owner for anything else. A new author also needs
`data/src/<person-slug>/person.yaml` and a photo (ask the owner).

A book in volumes (`pages` lists several PDFs) is best one site book per
volume, as the Institutes are (`<slug>-volume-1`, ...), each with its own
files and its own `lulu` link.

## Afterwards

`npm run build` must pass; commit the YAML, the covers and the regenerated
OG cards (`npm run og`), as the site's `CLAUDE.md` says.
"""


def newest_release():
    """The newest release folder under dist/release/ (one with a catalog)."""
    found = sorted((p for p in (REPO / "dist" / "release").glob("*/catalog.json")),
                   key=lambda p: p.stat().st_mtime)
    if not found:
        sys.exit("no release in dist/release/: make one (./fgb release make) "
                 "or give --release")
    return found[-1].parent


def page_count(pdf):
    out = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True,
                         check=True).stdout
    return int(out.split("Pages:")[1].split()[0])


def product_id(url):
    """Lulu's product id from a shop link: .../product-dy7vjp4.html -> dy7vjp4."""
    m = re.search(r"/product-([a-z0-9]+)", url or "")
    return m.group(1) if m else None


def lulu_front(z, png, dpi=200):
    """The front panel of the cover in Lulu's print-ready ZIP, as a PNG: the
    right-hand trim of the wrap, the trim size read from the interior (whose
    pages Lulu sets with 0.125in bleed). False if the ZIP is not Lulu's shape."""
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(z) as zf:
        names = zf.namelist()
        cover = next((n for n in names if n.endswith("_cover.pdf")), None)
        inner = next((n for n in names if n.endswith("_interior.pdf")), None)
        if not (cover and inner):
            return False
        zf.extract(cover, tmp)
        zf.extract(inner, tmp)
        size = lambda f: [float(x) for x in subprocess.run(
            ["pdfinfo", str(Path(tmp) / f)], capture_output=True, text=True,
            check=True).stdout.split("Page size:")[1].split("pts")[0].split(" x ")]
        (iw, ih), (cw, ch) = size(inner), size(cover)
        bleed = 9                                   # 0.125in, in points
        w, h = iw - 2 * bleed, ih - 2 * bleed       # the trim
        scale = dpi / 72
        subprocess.run(["pdftoppm", "-r", str(dpi), "-png", "-singlefile",
                        "-x", str(round((cw - bleed - w) * scale)), "-y", str(round(bleed * scale)),
                        "-W", str(round(w * scale)), "-H", str(round(h * scale)),
                        str(Path(tmp) / cover), str(png.with_suffix(""))], check=True)
    return True


def own_covers(b, d, lulu_dir, links):
    """For a book whose covers are made outside the repository: the EPUB's
    front cover image, and Lulu's print-ready ZIP(s) from lulu_dir. The
    names of the files added; what is missing, said."""
    added = []
    links = links if isinstance(links, list) else [links]
    zips = [lulu_dir / f"{product_id(u)}_print-ready.zip" if lulu_dir and product_id(u)
            else None for u in links]
    bk = fgb.Book(REPO / "books" / b["book"])
    e = bk.cfg.get("EPUB", {})
    images = [v.get("cover") for v in e.get("volumes", [])] or [e.get("cover")]
    for n, img in enumerate(images, 1):
        if not img or img.endswith(".typ") or not (bk.dir / img).exists():
            print(f"    no front cover image for {b['book']}")
            continue
        vol = f"-vol-{n}" if len(images) > 1 else ""
        z = zips[n - 1] if n <= len(zips) else None
        # Lulu's cover holds the front at print resolution; the EPUB's image
        # is often small (384px), so it is the fallback
        png = d / f"{b['folder']}-{b['version']}-cover{vol}-front.png"
        if z and z.exists() and lulu_front(z, png):
            added.append(png.name)
            continue
        name = f"{b['folder']}-{b['version']}-cover{vol}-front{Path(img).suffix}"
        shutil.copy2(bk.dir / img, d / name)
        added.append(name)
    for n, (url, z) in enumerate(zip(links, zips), 1):
        pid = product_id(url)
        name = f"print-ready-vol-{n}.zip" if len(links) > 1 else "print-ready.zip"
        if z and z.exists():
            shutil.copy2(z, d / name)
            added.append(name)
        else:
            print(f"    no print cover for {b['book']}: Lulu's "
                  f"{pid + '_print-ready.zip' if pid else 'ZIP'} "
                  + ("is not in --lulu" if lulu_dir else "(give --lulu)"))
    return added


# Where a release's files are downloaded from: the files Worker (books
# cloudflare/files/), which serves R2, where ./release sends them, at
# /r/<tag>/<name> (it resolves the name through that release's SHA256SUMS);
# the GitHub release keeps only its record (catalog.json, CATALOG.md,
# site.json, SHA256SUMS). FILES_URL in the environment overrides it.
FILES_URL = "https://commonweal-files.commonweal-cf.workers.dev"


def files_url():
    return (os.environ.get("FILES_URL") or FILES_URL).rstrip("/")


def kind(name):
    """What a release file is for the site: pdf (the print interior), cover
    (the Lulu cover), front (the front cover image), epub, reader (Read
    Online), daily (a book of daily readings' page for today), compare (What's New); None for anything else."""
    if name.endswith("-reader.html"):
        return "reader"
    if name.endswith("-daily.html"):
        return "daily"
    if name.endswith("-compare.html"):
        return "compare"
    if name.endswith(".epub"):
        return "epub"
    if re.search(r"-front\.(png|jpe?g)$", name):
        return "front"
    if re.search(r"-cover(-vol-\d+)?(-modern)?\.pdf$", name):
        return "cover"
    if name.endswith(".pdf"):
        return "pdf"
    return None


def site_books(b, p, editions, modern):
    """A book whose paperbacks are books of their own on books.freely.giving (publishing.toml
    `site_books`, one table per volume: `volume`, `title`, `slug`, and optional `year`, `set` and
    `edition_of`):
    each volume goes as a book with one edition, under its own title and slug, and the
    editions of no volume (the one ebook) are not sent. Morning and Evening (the editor,
    2026-12-07): Morning by Morning and Evening by Evening there, as two books; the site's own
    Morning and Evening (Michael's) stays its copy, so ours, the whole year in one ebook, is
    ours alone. The Classic and Modern of one volume share a `set` (the sync's wording switch;
    default the entry's slug). A volume with no front cover image (a Modern's: its EPUB is the
    whole book's) takes the front its cover's wrap was cut into (`<cover>-front.webp`).
    `edition_of` names the site's own book these are another edition of (Michael's idea, the
    editor 2026-12-08: separate editions of one book, as on a shelf), for the site to group
    them by when it lists editions; the sync takes them as books until then."""
    names = [f["name"] for f in b["files"]]
    out = []
    for sb in p["site_books"]:
        ed = next((e for e in editions if e["volume"] == sb["volume"]), None)
        if ed is None:
            continue
        files = dict(ed["files"])
        if "front" not in files and "cover" in files:
            webp = files["cover"][:-len(".pdf")] + "-front.webp"
            if webp in names:
                files["front"] = webp
        desc = ed.get("description") or p.get("description", "")
        out.append({"book": b["book"], "unit": b.get("unit", b["book"]),
                    "edition": b.get("edition", "classic"),
                    "set": sb.get("set", sb["slug"]),
                    **({"edition_of": sb["edition_of"]} if sb.get("edition_of") else {}),
                    "title": sb["title"], "author": b["author"],
                    "version": b["version"], "summary": desc,
                    "year": sb.get("year", p.get("year")), "description": desc,
                    "tags": p.get("tags", ["modernized" if modern else "classic"]),
                    "audioReady": audio_ready(p),
                    "note": p.get("note", ""),
                    "editions": [{**{k: v for k, v in ed.items() if k != "description"},
                                  "slug": sb["slug"], "volume": None, "files": files}]})
    return out


def audio_ready(p):
    """A unit's audioReady: the editor's audio_ready = true, or the edition
    locked (printed, its wording settled until a reprint; the editor,
    2026-12-10: "a good time too then to get Michael's ready for audio")."""
    return p.get("audio_ready") is True or bool(p.get("locked"))


def site_manifest(rel):
    """site.json for a release folder: what books.freely.giving needs to pull
    the release (its sync-freely-given script). Each file is at download + its
    name, download being the files Worker's /r/<tag>/ (files_url()), which
    finds the file by the release's SHA256SUMS. The record (site.json,
    SHA256SUMS) stays on the GitHub release. Per book
    one edition per site page (one per volume for a book in volumes), each
    with the site's slug, its Lulu link, its page count and its files by kind,
    and per book the year first published, a reader's description and tags
    (default ["classic"]), so the site's sync needs no hand edits. Lulu links,
    slugs, notes and those come from books/publishing.toml. A print volume (no
    ebook: Owen on Sin) is not an edition the site can list, so it goes under
    print_volumes, with its books and Lulu link, not under books. A print set
    (volume.toml texts) is left out: it has neither an ebook nor such books."""
    cat = json.loads((rel / "catalog.json").read_text(encoding="utf-8"))
    pub = tomllib.loads(PUBLISHING.read_text(encoding="utf-8")) if PUBLISHING.exists() else {}
    books, print_volumes = [], []
    # the books of a one-book volume (volume.toml one_book) are not site books of their
    # own: the volume is, as a book (its ebooks make it an edition the site lists)
    parts = set()
    for v in fgb.volumes():
        if fgb.Book(v).one_book:
            parts.update(fgb.Book(v).parts())
    for b in cat["books"]:
        if b["book"] in parts:
            continue
        # a Modern English edition is an entry of its own (its own version, Lulu
        # link and files): books/publishing.toml's ["<author>/<book>/modern"]
        p = pub.get(b.get("unit", b["book"]), {})
        modern = b.get("edition") == "modern"
        if modern:
            # the book's year, description and volume descriptions, unless its own
            # table says (not its tags: a Modern English edition is "modernized")
            p = {**{k: v for k, v in pub.get(b["book"], {}).items()
                    if k in ("year", "description", "volume_descriptions")}, **p}
        if b.get("set"):
            # a print set (Gill's Exposition): no ebook, and no book of theirs to list it under
            continue
        if not any(kind(f["name"]) == "epub" for f in b["files"]):
            # a print volume: its books are editions of their own, with their ebooks
            volume = REPO / "books" / b["book"] / "volume.toml"
            members = tomllib.loads(volume.read_text(encoding="utf-8")).get("books", []) \
                if volume.exists() else []
            v = {"book": b["book"], "title": b["title"], "author": b["author"],
                 "version": b["version"], "books": members,
                 "lulu": p.get("lulu", ""), "note": p.get("note", "")}
            if modern:
                # the volume's Modern English edition: its own paperback, made from
                # its books' Modern English editions (their entries' unit .../modern)
                v.update(unit=b["unit"], edition="modern")
            print_volumes.append(v)
            continue
        slug = p.get("slug", b["folder"] + ("-modern" if modern else ""))
        vols = {}
        for f in dict.fromkeys(f["name"] for f in b["files"]):
            k = kind(f)
            if not k:
                continue
            m = re.search(r"-vol-(\d+)", f)
            vols.setdefault(int(m.group(1)) if m else None, {})[k] = f
        links = p.get("lulu", "")
        # one description per volume (volume_descriptions), so a book in volumes can
        # have a page per volume that says what that volume holds
        vdesc = p.get("volume_descriptions") or []
        editions = []
        for n in sorted(vols, key=lambda n: n or 0):
            files = vols[n]
            lulu = (links[n - 1] if n and n <= len(links) else "") \
                if isinstance(links, list) else links
            ed = {
                "slug": f"{slug}-volume-{n}" if n else slug, "volume": n,
                "lulu": lulu,
                "pages": page_count(rel / files["pdf"]) if "pdf" in files else None,
                "files": files}
            if n and n <= len(vdesc):
                ed["description"] = vdesc[n - 1]
            editions.append(ed)
        if p.get("site_books"):
            books += site_books(b, p, editions, modern)
            continue
        books.append({"book": b["book"], "unit": b.get("unit", b["book"]),
                      "edition": b.get("edition", "classic"),
                      "title": b["title"], "author": b["author"],
                      "version": b["version"], "summary": b["summary"],
                      "year": p.get("year"), "description": p.get("description", ""),
                      # the site's tags: "classic", or "modernized" for a classic
                      # in modern English (the site owner, 2026-11-24)
                      "tags": p.get("tags", ["modernized" if modern else "classic"]),
                      # books.freely.giving records an audiobook only of a book marked
                      # ready for audio: publishing.toml's audio_ready, set by the editor
                      # when the wording is final (card #236, 2026-12-07); every book says
                      # so, false until then. Its own unit's: a Modern English edition does
                      # not take its book's (another wording, recorded on its own). A locked
                      # edition (release.py's lock, 2026-12-10) is ready too
                      "audioReady": audio_ready(p),
                      "note": p.get("note", ""), "editions": editions})
    data = {"schema": 1, "release": cat["release"],
            "download": f"{files_url()}/r/{cat['release']}/",
            "books": books, "print_volumes": print_volumes}
    (rel / "site.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n",
                                   encoding="utf-8")
    return data


def export(rel, out, lulu_dir=None):
    cat = json.loads((rel / "catalog.json").read_text(encoding="utf-8"))
    pub = tomllib.loads(PUBLISHING.read_text(encoding="utf-8")) if PUBLISHING.exists() else {}
    site = []
    for b in cat["books"]:
        d = out / b.get("unit", b["book"])
        d.mkdir(parents=True, exist_ok=True)
        keep = [f["name"] for f in b["files"]
                if f["name"].endswith((".pdf", ".epub", "-front.png"))]
        for n in keep:
            shutil.copy2(rel / n, d / n)
        interiors = sorted(n for n in keep if n.endswith(".pdf") and "-cover" not in n)
        covers = [n for n in keep if n.endswith(".pdf") and "-cover" in n]
        zips = []
        for i in interiors:
            vol = i[:-4].rsplit("-vol-", 1)[1] if "-vol-" in i else None
            c = [x for x in covers if x.endswith(f"-vol-{vol}.pdf")] if vol else covers
            if c:
                z = d / (f"print-ready-vol-{vol}.zip" if vol else "print-ready.zip")
                with zipfile.ZipFile(z, "w", zipfile.ZIP_STORED) as zf:
                    zf.write(rel / i, i)
                    zf.write(rel / c[0], c[0])
                zips.append(z.name)
        p = pub.get(b.get("unit", b["book"]), {})
        if not covers:
            zips += own_covers(b, d, lulu_dir, p.get("lulu", ""))
        site.append({"book": b["book"], "unit": b.get("unit", b["book"]),
                     "edition": b.get("edition", "classic"),
                     "slug": p.get("slug", b["folder"] + ("-modern" if b.get("edition") == "modern"
                                                         else "")),
                     "title": b["title"], "author": b["author"],
                     "version": b["version"], "summary": b["summary"],
                     "pages": {n: page_count(rel / n) for n in interiors},
                     "lulu": p.get("lulu", ""), "note": p.get("note", ""),
                     "files": sorted(keep + zips)})
        print(f"  {b.get('unit', b['book'])} {b['version']}: {len(keep) + len(zips)} file(s)")
    shutil.copy2(rel / "catalog.json", out / "catalog.json")
    (out / "site.json").write_text(json.dumps(site, indent=2, ensure_ascii=False) + "\n",
                                   encoding="utf-8")
    cfg = library.settings()
    editor = cfg.get("editor_short") or cfg.get("editor") or "the editor"
    (out / "IMPORT.md").write_text(IMPORT.format(release=cat["release"], editor=editor),
                                   encoding="utf-8")
    missing = [s["unit"] for s in site
               if not s["lulu"] or (isinstance(s["lulu"], list) and not all(s["lulu"]))]
    if missing:
        print(f"no Lulu link (books/publishing.toml): {', '.join(missing)}")


def main(a):
    rel = Path(a.release).resolve() if a.release else newest_release()
    if a.site_json:
        d = site_manifest(rel)
        n = sum(len(b["editions"]) for b in d["books"])
        print(f"{rel / 'site.json'}: {len(d['books'])} book(s), {n} site page(s)")
        return
    if not a.dir:
        sys.exit("export: give DIR (or --site-json)")
    out = Path(a.dir).expanduser().resolve()
    if out.exists() and any(out.iterdir()):
        # only an earlier export is ever replaced, never any other folder
        if not (out / "site.json").exists():
            sys.exit(f"{out} is not empty and is not an export: give a new folder")
        if not a.force:
            sys.exit(f"{out} holds an earlier export (--force to replace it)")
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)
    print(f"export of {rel.name} into {out}")
    export(rel, out, Path(a.lulu).expanduser().resolve() if a.lulu else None)
