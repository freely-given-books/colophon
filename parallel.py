"""A book's parallel page: the author's own texts beside the English, section by section.

    python parallel.py BOOK_DIR VOLUME OUT.html [--title T] [--reader URL]

For a book with a `parallel/` folder (first: Calvin's Institutes, the editor 2026-11-22/24):
`parallel/<lang>/<volume>/<file>.md` holds the text in another language for the English chapter
`chapters/typ/<volume>/<file>.typ` (Latin "la", French "fr"), and `parallel/sources.json` gives each
column's label: {"la": {"name": "Latin", "label": "..."}, "fr": {"name": "French", "label": "...",
"by_volume": {"vol-3": "..."}}, "en": {"label": "..."}, "fr_sections": {"vol-1/book-1-chapter-05":
{"11": [11, 12]}}}.

The page has one row per section: the Latin, the French and the English side by side, aligned by
section number (a paragraph opening "12." in the Markdown, "12\\." in the Typst). A French section
another edition numbers differently is placed by `fr_sections`; otherwise French section n stands
in row n, and one past the English's last stands in the last row. The reader turns any column on
or off (Latin and English at first; the choice is kept in the browser where it can be). The
editors' notes of a Latin file ("### Apparatus") are shown under its chapter, folded; the
transcription notes stay in the files.
"""

import argparse
import html
import json
import re
from pathlib import Path

ESC = html.escape


# -- the Markdown texts --------------------------------------------------------------------------

def md_parts(text):
    """(paragraphs of the text, apparatus lines) of one parallel file."""
    # a leading description comment, and any part's own
    text = re.sub(r"<!--(?!\s*(?:col|p\.))(.*?)-->", "", text, flags=re.S)
    m = re.search(r"\n###? (?:Apparatus|Notes|Unsettled)|\n## Notes on the transcription", text)
    body = text[:m.start()] if m else text
    app = []
    for am in re.finditer(r"\n### Apparatus[^\n]*\n(.*?)(?=\n##|\Z)", text, flags=re.S):
        app += [l.strip()[2:] if l.strip().startswith("- ") else l.strip()
                for l in am.group(1).splitlines() if l.strip() and not l.strip().startswith("<!--")]
    paras = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
    return paras, app


def inline_md(s):
    s = re.sub(r"<!--\s*(?:col|p\.)[^>]*-->", "", s)
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = ESC(s.strip())
    s = re.sub(r"\[(\d+)-(\d+)\]", r'<sup class="app">\2</sup>', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"\*(.+?)\*", r"<i>\1</i>", s)
    return s


def block_md(p):
    """One Markdown paragraph as HTML ("" for one that holds only markers)."""
    if not inline_md(p):
        return ""
    lines = [l for l in p.splitlines() if inline_md(l) or not l.strip()]
    if all(l.startswith(">") for l in lines if l.strip()):
        return "<blockquote>" + "<br>".join(inline_md(l.lstrip("> ")) for l in lines) + "</blockquote>"
    if len(lines) > 1 and not re.match(r"\s*(?:<!--.*?-->\s*)*\d+\.", lines[0]):
        return "<p>" + "<br>".join(inline_md(l) for l in lines) + "</p>"
    return "<p>" + inline_md(" ".join(lines)) + "</p>"


SEC = re.compile(r"^\s*(?:<!--[^>]*-->\s*)*(\d+)\.\s")


def md_sections(text):
    """({0: heading HTML, n: section HTML}, apparatus) of one parallel file."""
    paras, app = md_parts(text)
    secs, cur, head = {}, 0, []
    for p in paras:
        m = SEC.match(p)
        if m:
            cur = int(m.group(1))
            p = p[:m.start(1)] + p[m.end(1) + 1:]
            secs[cur] = [f'<span class="n">{cur}.</span> ' + block_md(p)[3:]]
        elif cur == 0:
            if p.startswith("## "):
                continue
            head.append(block_md(p))
        else:
            secs[cur].append(block_md(p))
    out = {n: "".join(v) for n, v in secs.items()}
    if head:
        out[0] = "".join(head)
    return out, app


# -- the English (Typst chapters) ----------------------------------------------------------------

def bracket(s, i):
    """The index just past the ] closing the [ at s[i]."""
    depth = 0
    while i < len(s):
        c = s[i]
        if c == "\\":
            i += 2
            continue
        if c == "[":
            depth += 1
        elif c == "]":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return i


def typ_html(s):
    """The Typst markup of the Institutes chapters as HTML."""
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s):
            out.append(ESC(s[i + 1]))
            i += 2
            continue
        if c == "#":
            m = re.match(r"#([a-z]+)(\([^)]*\))?(\[)?", s[i:])
            if m:
                name, args = m.group(1), m.group(2) or ""
                if not m.group(3):
                    i += m.end()          # #v(...) and the like: layout only
                    continue
                j = i + m.end() - 1
                k = bracket(s, j)
                inner = typ_html(s[j + 1:k - 1])
                if name == "emph":
                    out.append(f"<i>{inner}</i>")
                elif name == "smallcaps":
                    out.append(f'<span class="sc">{inner}</span>')
                elif name == "footnote":
                    out.append(f'<span class="fn">{inner}</span>')
                elif name == "quote":
                    out.append(f"<q class=\"bq\">{inner}</q>")
                else:                      # block, align, strong...
                    out.append(inner)
                i = k
                continue
        if c == "_":
            j = s.find("_", i + 1)
            if j > i:
                out.append(f"<i>{typ_html(s[i + 1:j])}</i>")
                i = j + 1
                continue
        out.append(ESC(c))
        i += 1
    return "".join(out)


def typ_sections(text):
    """({0: title HTML, n: section HTML}) of one English chapter."""
    secs, cur, title = {}, None, ""
    for p in re.split(r"\n\s*\n", text):
        p = p.strip()
        if not p or p.startswith("//"):
            continue
        if p.startswith("="):
            title = title or ESC(p.lstrip("= ").strip())
            continue
        m = re.match(r"^(\d+)\\\.\s*(.*)", p, re.S)
        if m:
            cur = int(m.group(1))
            secs[cur] = [f'<p><span class="n">{cur}.</span> {typ_html(m.group(2))}</p>']
        elif cur is not None:
            secs[cur].append(f"<p>{typ_html(p)}</p>")
        elif p.startswith("#align"):
            secs.setdefault(0, []).append(f'<p class="sub">{typ_html(p)}</p>')
        elif not secs or cur is None:
            # Beveridge's synopsis blocks before section 1: not Calvin's, left out here
            if not p.startswith("#block"):
                secs.setdefault(0, []).append(f"<p>{typ_html(p)}</p>") if typ_html(p).strip() else None
    out = {n: "".join(v) for n, v in secs.items()}
    if not any(n for n in out):
        # a text without sections (a preface): one block
        out = {0: "".join(f"<p>{typ_html(p.strip())}</p>" for p in re.split(r"\n\s*\n", text)
                          if p.strip() and not p.strip().startswith(("=", "//")))}
    return title, out


# -- the page -----------------------------------------------------------------------------------

def chapter_rows(name, la, fr, en, frmap):
    rows = []
    keys = sorted(set(en) | set(la)) or [0]
    if any(keys) and set(la) <= {0} and set(fr) <= {0}:
        # Latin and French without sections: the whole text against the whole English
        whole = lambda d: "".join(d[n] for n in sorted(d))
        return [(None, whole(la), whole(fr), whole(en))]
    last = max(keys)
    place = {}
    for n in fr:
        for row in frmap.get(str(n), [n]):
            row = row if row in keys else (last if row > last else 0)
            place.setdefault(row, []).append(n)
    used = set()
    for n in keys:
        frs = [x for x in place.get(n, []) if x not in used]
        used.update(frs)
        rows.append((n, la.get(n, ""), "".join(fr[x] for x in frs), en.get(n, "")))
    return rows


def build(book, vol, out, title=None, reader=None):
    book = Path(book)
    cfg = json.loads((book / "parallel" / "sources.json").read_text(encoding="utf-8"))
    typdir = book / "chapters" / "typ" / vol
    langs = [l for l in ("la", "fr") if (book / "parallel" / l / vol).is_dir()]
    label = {l: (cfg.get(l, {}).get("by_volume", {}).get(vol) or cfg.get(l, {}).get("label", ""))
             for l in langs + ["en"]}
    lname = {l: cfg.get(l, {}).get("name", l) for l in langs}
    lname["en"] = cfg.get("en", {}).get("name", "English")
    chapters, nav = [], []
    for typ in sorted(typdir.glob("*.typ")):
        texts = {l: (book / "parallel" / l / vol / f"{typ.stem}.md") for l in langs}
        if not any(p.exists() for p in texts.values()):
            continue
        t, en = typ_sections(typ.read_text(encoding="utf-8"))
        parsed = {l: md_sections(p.read_text(encoding="utf-8")) if p.exists() else ({}, [])
                  for l, p in texts.items()}
        la, app = parsed.get("la", ({}, []))
        fr = parsed.get("fr", ({}, []))[0]
        rows = chapter_rows(typ.stem, la, fr, en, cfg.get("fr_sections", {}).get(f"{vol}/{typ.stem}", {}))
        anchor = typ.stem
        m = re.match(r"book-(\d)-chapter-(\d+)$", typ.stem)
        if m:
            t = f"Book {'I II III IV'.split()[int(m.group(1)) - 1]}, Chapter {int(m.group(2))}"
        nav.append(f'<li><a href="#{anchor}">{t}</a></li>')
        body = []
        for n, l, f, e in rows:
            sid = f' id="{anchor}-{n}"' if n else ""
            body.append(f'<div class="prow"{sid}>'
                        + (f'<div class="pc la" lang="la">{l}</div>' if "la" in langs else "")
                        + (f'<div class="pc fr" lang="fr">{f or "<p class=dim>—</p>"}</div>' if "fr" in langs else "")
                        + f'<div class="pc en" lang="en">{e}</div></div>')
        appx = ("<details class=\"appx\"><summary>Notes of the 1869 editors</summary><ol>"
                + "".join(f"<li>{inline_md(re.sub(r'^\[\d+-(\d+)\]\s*', '', a))}</li>" for a in app)
                + "</ol></details>") if app else ""
        chapters.append(f'<section class="ch" id="{anchor}"><h2>{t}</h2>{"".join(body)}{appx}</section>')
    title = title or book.name
    heads = "".join(f'<div class="pc {l}"><b>{ESC(lname[l])}</b> <span>{ESC(label[l])}</span></div>'
                    for l in langs + ["en"])
    toggles = "".join(f'<button data-col="{l}" aria-pressed="false">{ESC(lname[l])}</button>'
                      for l in langs + ["en"])
    # the reader's page (epub_reader.py): its type, colours, bar, contents and settings,
    # with the columns' own layout and a switch for each language in the settings
    import epub_reader as er
    link = (f'<a class="btn" href="{ESC(reader)}" title="The English reader: contents, search, notes"><span class="w">English reader</span><span class="nw">Reader</span></a>'
            if reader else "")
    page = (TEMPLATE.replace("%TITLE%", ESC(title)).replace("%LINK%", link)
            .replace("%READER_CSS%", er.CSS).replace("%READER_JS%", er.JS)
            .replace("%TOGGLES%", toggles).replace("%NAV%", f"<ol>{''.join(nav)}</ol>")
            .replace("%HEADS%", heads).replace("%BODY%", "\n".join(chapters))
            .replace("%BOOK%", json.dumps(title + " parallel")))
    Path(out).write_text(page, encoding="utf-8")
    return out


TEMPLATE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>%TITLE% · Latin, French, English</title>
<meta name="generator" content="colophon parallel.py">
<style>%READER_CSS%</style>
<style>
/* the columns, in the reader's page */
main{max-width:min(96vw,92rem);padding-top:4.2rem}
html{scroll-padding-top:7rem}
.pheads,.prow{display:grid;grid-template-columns:repeat(var(--cols,2),minmax(0,1fr));gap:2.2rem}
.pheads{position:sticky;top:2.55rem;z-index:5;background:var(--bg);font:13px/1.35 system-ui,sans-serif;
 color:var(--muted);padding:.7rem 0;border-bottom:1px solid var(--rule)}
.pheads b{color:var(--fg);display:block}
.prow{padding:.7rem 0;border-bottom:1px solid color-mix(in srgb,var(--rule) 45%,transparent)}
.pc{font-size:.92rem;line-height:1.6}.pc p{margin:0 0 .7em;hyphens:auto;text-indent:0}
.pc.fr{font-size:.9rem}
body:not(.single) main h2{margin:3rem 0 1rem;font-size:1.3rem;text-align:center}
.n{font:600 .8em system-ui,sans-serif;color:var(--muted)}
.sc{font-variant:small-caps}.fn{display:block;font-size:.85em;color:var(--muted);margin:.3em 0 .3em 1em}
.fn::before{content:"Note: ";font-style:italic}
blockquote{margin:.4em 0 .6em 1em}.sub{font-style:italic}
sup.app{font:600 .65em system-ui,sans-serif;color:var(--accent)}
details.appx{font-size:.88em;color:var(--muted);margin:.8rem 0}details.appx summary{cursor:pointer;font:13px system-ui,sans-serif}
.dim{color:var(--muted)}
body.no-la .la,body.no-fr .fr,body.no-en .en{display:none}
@media (max-width:760px){.pheads,.prow{grid-template-columns:1fr}.pheads{display:none}
 .pc.la::before,.pc.fr::before,.pc.en::before{display:block;font:600 11px system-ui,sans-serif;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
 .pc.la::before{content:"Latin"}.pc.fr::before{content:"French"}.pc.en::before{content:"English"}}
/* one language: the English reader's own page, its measure, type and paragraphs */
body.single main{max-width:var(--measure);padding:4.5rem 1.25rem 6rem}
body.single .pheads{display:none}
body.single .prow{display:block;padding:0;border:0}
body.single .pc,body.single .pc.fr{font-size:1rem;line-height:inherit}
body.single .pc p{margin:0 0 .9em;text-align:justify;hyphens:auto}
body.single .pc::before{display:none!important}
body.single .fn{font-size:.85em}
@media (max-width:480px){body.single .pc p{text-align:left}}
/* the language switches, in the bar where they can be seen */
#bar .langsel{display:flex;flex:none;margin-left:auto;border:1px solid var(--rule);border-radius:8px;overflow:hidden}
#bar .langsel button{border:0;border-radius:0;padding:.3rem .65rem;font-size:.92em}
#bar .langsel button+button{border-left:1px solid var(--rule)}
#bar .langsel button[aria-pressed="true"]{background:var(--fg);color:var(--bg)}
#bar .t{flex:1}#bar .t+.langsel{margin-left:0}
#bar .links{margin-left:.2rem}
#bar .nw{display:none}
@media (max-width:640px){#bar .w{display:none}#bar .nw{display:inline}#bar .langsel button{padding:.3rem .45rem;font-size:.85em}#bar{gap:.25rem;padding:.45rem .5rem}}
@media print{.pheads{position:static}}
</style></head><body class="no-fr">
<div id="progress"></div>
<header id="bar">
<button id="open-toc" aria-label="Contents">&#9776;<span class="w"> Contents</span></button>
<div class="t"><b>%TITLE%</b> &middot; <span id="langs">Latin, French and English</span></div>
<div class="langsel" role="group" aria-label="Languages shown">%TOGGLES%</div>
<span class="links">%LINK%</span>
<button id="open-settings" aria-label="Reading settings">Aa</button>
</header>
<nav id="toc" aria-label="Contents"><h2>Contents <button id="close-toc" aria-label="Close">&times;</button></h2>%NAV%</nav>
<div id="settings" role="dialog" aria-label="Reading settings">
<div class="lab">Text size</div>
<div class="row"><div class="seg" style="flex:1"><button id="smaller" aria-label="Smaller">A&minus;</button><button id="bigger" aria-label="Larger">A+</button></div></div>
<div class="lab">Page</div>
<div class="row"><div class="seg" style="flex:1"><button data-theme-btn="auto">Auto</button><button data-theme-btn="light">Light</button><button data-theme-btn="dark">Dark</button></div></div>
</div>
<div id="veil"></div>
<main><div class="pheads">%HEADS%</div>
%BODY%
</main>
<div id="card" role="dialog" aria-label="Note"></div>
<button id="top">&uarr; Top</button>
<script>const BOOK = %BOOK%;%READER_JS%</script>
<script>
(function(){
  var KEY="parallel-cols", on={la:true,fr:false,en:true};
  try{var s=JSON.parse(localStorage.getItem(KEY)||"null");if(s)on=s;}catch(e){}
  var boxes=document.querySelectorAll("button[data-col]");
  function apply(){
    var n=0,names=[],NAME={la:"Latin",fr:"French",en:"English"};
    ["la","fr","en"].forEach(function(l){document.body.classList.toggle("no-"+l,!on[l]);if(on[l]&&document.querySelector(".pc."+l)){n++;names.push(NAME[l]);}});
    document.documentElement.style.setProperty("--cols",Math.max(n,1));
    // one language reads as the reader does: one measure, its type, no column heads
    document.body.classList.toggle("single",n===1);
    var t=document.getElementById("langs");
    if(t)t.textContent=names.length>1?names.slice(0,-1).join(", ")+" and "+names[names.length-1]:names[0]||"";
    boxes.forEach(function(b){b.setAttribute("aria-pressed",String(!!on[b.dataset.col]));});
  }
  boxes.forEach(function(b){b.addEventListener("click",function(){
    var l=b.dataset.col, was=on[l];
    on[l]=!was;
    if(!on.la&&!on.fr&&!on.en){on[l]=true;}
    try{localStorage.setItem(KEY,JSON.stringify(on));}catch(e){}
    apply();});});
  apply();
})();
</script>
</body></html>"""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("book")
    ap.add_argument("volume", help='the volume folder, e.g. "vol-1"')
    ap.add_argument("out")
    ap.add_argument("--title")
    ap.add_argument("--reader")
    a = ap.parse_args(argv)
    build(a.book, a.volume.rstrip("/"), a.out, a.title, a.reader)


if __name__ == "__main__":
    main()
