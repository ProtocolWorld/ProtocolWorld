#!/usr/bin/env python3
"""Build crawlable static pages for Protocol World (run from the repo root).

Creates protocols/<slug>.html (full protocol text taken from the Word file, with schema.org JSON-LD),
protocols/index.html, sitemap.xml and robots.txt. Site address comes from data/site.json "site_url".
Usage: python3 tools/build_seo.py
"""
import json, os, re, html, datetime, math
from collections import Counter
from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
site = json.load(open("data/site.json"))
BASE = site.get("site_url", "https://protocolworld.org").rstrip("/")
SHOW_PPT = bool(site.get("show_powerpoint", False))
protos = json.load(open("data/protocols.json"))["protocols"]
AUTHOR = "Shahriar Rahman Shovon"  # author named on every protocol page and in cite.js
CITED = json.load(open("data/citations.json"))["protocols"] if os.path.exists("data/citations.json") else {}
esc = lambda s: html.escape(str(s or ""), quote=True)
def short_desc(t, n=155):
    t = re.sub(r"\s+", " ", str(t or "")).strip()
    if len(t) <= n: return t
    cut = t[:n]
    k = max(cut.rfind(". "), cut.rfind("; "))
    if k >= 80: return cut[:k + 1].rstrip(" ;")
    return cut[:cut.rfind(" ")].rstrip(" ,;:–-") + "…"
def page_title(t):
    for fmt in ("{t} Protocol – Step-by-Step Method | Protocol World", "{t} – Protocol | Protocol World", "{t} | Protocol World"):
        full = fmt.format(t=t)
        if len(full) <= 62: return full
    return t
ICONS = ('<link rel="icon" type="image/png" sizes="48x48" href="{b}/assets/favicon-48.png"><link rel="icon" type="image/png" sizes="192x192" href="{b}/assets/favicon-192.png">'
         '<link rel="apple-touch-icon" href="{b}/assets/apple-touch-icon.png"><meta name="theme-color" content="#7d1428">'
         '<meta name="robots" content="index,follow,max-snippet:-1,max-image-preview:large,max-video-preview:-1">')
def social(title, desc, url, typ="article"):
    return (f'<meta property="og:type" content="{typ}"><meta property="og:site_name" content="Protocol World"><meta property="og:locale" content="en_US">'
            f'<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:url" content="{url}">'
            f'<meta property="og:image" content="{BASE}/assets/og-image.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
            f'<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{esc(title)}"><meta name="twitter:description" content="{esc(desc)}"><meta name="twitter:image" content="{BASE}/assets/og-image.png">')
def crumbs(items):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": n, "item": u} for i, (n, u) in enumerate(items, 1)]}
slug_of = lambda p: os.path.splitext(os.path.basename(p["word_file"]))[0] if p.get("word_file") else None

def related_map(ps, n=6):
    """{slug: [related protocols]}: closest by title and keywords, with a small bonus for the same organism or field.
    Any protocol nobody links to is then added to its closest match, so every page can be reached from another one."""
    stop = set("a an and as at by for from in into of on or the to with using via protocol assay method analysis induced test".split())
    toks = lambda t: [w for w in re.findall(r"[a-z0-9]+", str(t or "").lower()) if w not in stop and len(w) > 1]
    vec = {slug_of(p): Counter(toks(p["title"]) * 3 + toks(p.get("keywords"))) for p in ps}
    df = Counter(w for v in vec.values() for w in v)
    for s, v in vec.items():
        w = {t: (1 + math.log(c)) * math.log(len(ps) / df[t] + 1) for t, c in v.items()}
        norm = math.sqrt(sum(x * x for x in w.values())) or 1
        vec[s] = {t: x / norm for t, x in w.items()}
    out, ranked = {}, {}
    for p in ps:
        a = vec[slug_of(p)]
        def score(q):
            b = vec[slug_of(q)]
            org = p.get("organism") and p.get("organism") == q.get("organism") and p["organism"] not in ("Other Organisms", "General Lab Methods")
            return sum(x * b.get(t, 0) for t, x in a.items()) + (0.06 if org else 0) + (0.05 if p.get("category") == q.get("category") else 0)
        ranked[slug_of(p)] = sorted((q for q in ps if q is not p), key=lambda q: (-score(q), q["title"]))
        out[slug_of(p)] = ranked[slug_of(p)][:n]
    linked = {slug_of(q) for v in out.values() for q in v}
    for p in ps:
        if slug_of(p) not in linked and ranked[slug_of(p)]:
            out[slug_of(ranked[slug_of(p)][0])].append(p)
    return out

def body_from_docx(path, title, keep_refs=False):
    """Full protocol text from the Word file: headings, numbered steps, bullet lists, tables.
    The Word 'References' section is dropped unless keep_refs (the page prints a linked Sources list instead)."""
    d = Document(path); out = []; kind = None
    def close():
        nonlocal kind
        if kind: out.append(f"</{kind}>"); kind = None
    for el in d.element.body.iterchildren():
        tag = el.tag.split('}')[1]
        if tag == "p":
            p = Paragraph(el, d); t = p.text.strip()
            if not t: continue
            st = (p.style.name or "").lower()
            if st == "title" or t == title or t.startswith("Estimated time:"): continue
            if st.startswith("heading"):
                close()
                if not keep_refs and t.lower() == "references": break
                out.append(f"<h2>{esc(t)}</h2>" if st.startswith("heading 1") else f"<h3>{esc(t)}</h3>")
            elif "list number" in st or "list bullet" in st or "list" in st:
                want = "ol" if "number" in st else "ul"
                if kind != want: close(); out.append(f"<{want}>"); kind = want
                out.append(f"<li>{esc(t)}</li>")
            else:
                close(); out.append(f"<p>{esc(t)}</p>")
        elif tag == "tbl":
            close()
            t = Table(el, d); rows = []
            for i, r in enumerate(t.rows):
                c = "th" if i == 0 else "td"
                rows.append("<tr>" + "".join(f"<{c}>{esc(x.text.strip())}</{c}>" for x in r.cells) + "</tr>")
            out.append('<div class="tw"><table>' + "".join(rows) + "</table></div>")
    close()
    return "\n".join(out)

CSS = ("@import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@600;700&family=Inter:wght@400;500;600&display=swap');"
 ":root{--crimson:#7d1428;--crimson-d:#450a16;--gold:#c9983a;--gold-d:#8a6118;--ink:#1b1416;--muted:#6b5f62;--paper:#fbf8f3;--line:#eadfce}"
 "*{box-sizing:border-box}body{margin:0;font:16.5px/1.7 Inter,system-ui,sans-serif;color:var(--ink);background:var(--paper)}"
 ".top{position:sticky;top:0;background:rgba(251,248,243,.92);backdrop-filter:blur(10px);border-bottom:1px solid var(--line);padding:12px 5vw;display:flex;gap:18px;flex-wrap:wrap;align-items:center}"
 ".top a{color:var(--crimson-d);font-weight:600;text-decoration:none}.top a:hover{color:var(--crimson)}"
 "main{max-width:860px;margin:0 auto;padding:34px 5vw 70px}"
 "h1{font:700 clamp(2rem,5vw,3rem)/1.1 'Cormorant Garamond',Georgia,serif;color:var(--crimson-d);margin:8px 0 10px}"
 "h2{font:700 1.7rem/1.2 'Cormorant Garamond',Georgia,serif;color:var(--crimson);margin:2.2rem 0 .6rem;padding-bottom:.25rem;border-bottom:2px solid var(--line)}"
 "h3{font-size:1.1rem;color:var(--crimson-d);margin:1.4rem 0 .4rem}"
 "a{color:var(--crimson)}p{margin:.6rem 0}li{margin:.45rem 0}ol,ul{padding-left:1.4rem}"
 "ol li::marker{color:var(--crimson);font-weight:700}"
 ".meta{color:var(--muted);margin:0 0 6px}.sum{font-size:1.1rem;color:#3a2f32}"
 ".tags span{display:inline-block;background:#f6ecd8;color:var(--gold-d);font-size:.74rem;font-weight:600;letter-spacing:.08em;text-transform:uppercase;padding:3px 10px;border-radius:999px;margin-right:6px}"
 ".dl{margin:18px 0 6px}.dl a,.dl button{display:inline-block;margin:0 8px 8px 0;padding:.55rem 1rem;border:1px solid var(--crimson);border-radius:10px;text-decoration:none;font:600 .92rem Inter,sans-serif;color:var(--crimson);background:#fff;cursor:pointer}"
 ".dl a:hover,.dl button:hover{background:var(--crimson);color:#fff}"
 ".tw{overflow-x:auto;margin:.8rem 0}table{border-collapse:collapse;width:100%;font-size:.95rem;background:#fff}"
 "th{background:var(--crimson);color:#fff;text-align:left}td,th{border:1px solid var(--line);padding:8px 10px;vertical-align:top}tr:nth-child(even) td{background:#faf3f4}"
 ".crumb{font-size:.85rem;color:var(--muted)}.src li{word-break:break-word}@media print{.top,.dl{display:none}body{background:#fff}}")
os.makedirs("protocols", exist_ok=True)
urls = [(BASE + "/", datetime.date.today().isoformat()), (BASE + "/protocols/", datetime.date.today().isoformat())]
items = []
RELATED = related_map([p for p in protos if slug_of(p) and os.path.exists(p["word_file"])])
for p in protos:
    slug = slug_of(p)
    if not slug or not os.path.exists(p["word_file"]): continue
    url = f"{BASE}/protocols/{slug}.html"
    desc = p.get("summary", "")
    srcs = [s for s in p.get("sources", []) if s.get("citation")]
    pdesc = short_desc(desc)
    org = {"@type": "Organization", "name": "Protocol World", "url": BASE + "/", "logo": {"@type": "ImageObject", "url": BASE + "/assets/favicon-192.png"}}
    ld = {"@context": "https://schema.org", "@type": "TechArticle", "headline": p["title"][:110], "name": p["title"], "description": desc,
          "abstract": desc, "datePublished": p.get("date", ""), "dateModified": p.get("date", ""), "keywords": p.get("keywords", ""), "url": url,
          "mainEntityOfPage": {"@type": "WebPage", "@id": url}, "inLanguage": "en", "isAccessibleForFree": True,
          "image": BASE + "/assets/og-image.png", "articleSection": p.get("category", ""), "about": p.get("organism", ""),
          "author": {"@type": "Person", "name": AUTHOR, "affiliation": {"@type": "Organization", "name": "The University of Texas at Austin"}}, "publisher": org,
          "encoding": [{"@type": "MediaObject", "contentUrl": f"{BASE}/{p['word_file']}", "encodingFormat": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"},
                       ] + ([{"@type": "MediaObject", "contentUrl": f"{BASE}/{p['pptx_file']}", "encodingFormat": "application/vnd.openxmlformats-officedocument.presentationml.presentation"}] if SHOW_PPT and p.get("pptx_file") else []),
          "citation": [s["citation"] for s in srcs]}
    ld = {k: v for k, v in ld.items() if v}
    bc = crumbs([("Protocol World", BASE + "/"), ("All protocols", BASE + "/protocols/"), (p["title"], url)])
    refs = "".join(f"<li>{esc(s['citation'])}" + (f' <a href="{esc(s["link"])}" rel="noopener">{esc(s["link"])}</a>' if s.get("link") else "") + "</li>" for s in srcs)
    rel = "".join(f'<li><a href="{esc(slug_of(q))}.html">{esc(q["title"])}</a></li>' for q in RELATED[slug])
    cd = f'data-slug="{esc(slug)}" data-title="{esc(p["title"])}" data-date="{esc(p.get("date"))}"'
    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(page_title(p['title']))}</title>
<meta name="description" content="{esc(pdesc)}">
<link rel="canonical" href="{url}">
<meta name="citation_title" content="{esc(p['title'])}"><meta name="citation_author" content="Shovon, Shahriar Rahman"><meta name="citation_publication_date" content="{esc(p.get('date','')).replace('-','/')}"><meta name="citation_publisher" content="Protocol World"><meta name="citation_public_url" content="{url}">
{ICONS.format(b=BASE)}
{social(page_title(p['title']), pdesc, url)}
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script><script type="application/ld+json">{json.dumps(bc, ensure_ascii=False)}</script><style>{CSS}</style></head><body>
<div class="top"><a href="../">← Protocol World</a><a href="../#library">Library</a><a href="./">All protocols</a></div>
<main><nav class="crumb" aria-label="Breadcrumb"><a href="../">Home</a> › <a href="./">Protocols</a> › {esc(p["title"])}</nav><p class="tags"><span>{esc(p.get('category',''))}</span><span>{esc(p.get('organism',''))}</span></p>
<h1>{esc(p['title'])}</h1>
<p class="meta">By {AUTHOR}</p>
<p class="meta">{esc(p.get('duration',''))} · {esc(p.get('date',''))}</p>
<p class="sum">{esc(desc)}</p>
<p class="dl"><a href="../{esc(p['word_file'])}" download>⬇ Word (.docx)</a>{f'<a href="../{esc(p["pptx_file"])}" download>⬇ PowerPoint (.pptx)</a>' if SHOW_PPT and p.get("pptx_file") else ""}<button onclick="window.print()">Print</button></p>
<div class="pwc-row"><button type="button" class="pwc-cite" {cd}>Cite</button><button type="button" class="pwc-by" {cd}>Cited by <b>{len(CITED.get(slug, []))}</b></button></div>
{body_from_docx(p['word_file'], p['title'], keep_refs=not srcs)}
{('<h2>References</h2><ol class="src">' + refs + '</ol>') if srcs else ''}
{('<h2>Related protocols</h2><ul class="rel">' + rel + '</ul>') if rel else ''}</main><script src="../cite.js?v=2"></script></body></html>"""
    open(f"protocols/{slug}.html", "w", encoding="utf-8").write(page)
    urls.append((url, p.get("date") or datetime.date.today().isoformat()))
    items.append((p["title"], slug, desc))

li = "".join(f'<li><a href="{s}.html">{esc(t)}</a> – {esc(short_desc(d, 140))}</li>' for t, s, d in sorted(items))
idx_title = "All Experimental Biology Protocols | Protocol World"
idx_desc = f"Browse {len(items)} fully cited experimental biology protocols with step-by-step methods and downloadable Word files" + (" and PowerPoint decks." if SHOW_PPT else ".")
idx_ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": "All protocols", "url": BASE + "/protocols/", "description": idx_desc,
          "isPartOf": {"@type": "WebSite", "name": "Protocol World", "url": BASE + "/"},
          "mainEntity": {"@type": "ItemList", "numberOfItems": len(items), "itemListElement": [
              {"@type": "ListItem", "position": i, "url": f"{BASE}/protocols/{sl}.html", "name": t} for i, (t, sl, _) in enumerate(sorted(items), 1)]}}
open("protocols/index.html", "w", encoding="utf-8").write(f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{idx_title}</title>
<meta name="description" content="{esc(idx_desc)}">
<link rel="canonical" href="{BASE}/protocols/">
{ICONS.format(b=BASE)}
{social(idx_title, idx_desc, BASE + "/protocols/", "website")}
<script type="application/ld+json">{json.dumps(idx_ld, ensure_ascii=False)}</script><script type="application/ld+json">{json.dumps(crumbs([("Protocol World", BASE + "/"), ("All protocols", BASE + "/protocols/")]), ensure_ascii=False)}</script><style>{CSS}</style></head><body><div class="top"><a href="../">← Protocol World</a><a href="../#library">Library</a></div><main><h1>All protocols</h1><p class="meta">{len(items)} protocols, each with {"Word and PowerPoint downloads" if SHOW_PPT else "a Word download"} and cited sources.</p><ul>{li}</ul></main></body></html>""")
open("404.html", "w", encoding="utf-8").write(f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Page not found | Protocol World</title><meta name="robots" content="noindex">
<link rel="icon" type="image/png" href="{BASE}/assets/favicon-48.png"><style>{CSS}</style></head><body><div class="top"><a href="{BASE}/">← Protocol World</a><a href="{BASE}/protocols/">All protocols</a></div><main><h1>Page not found</h1><p>That page does not exist. Try the <a href="{BASE}/protocols/">list of all protocols</a> or go back to the <a href="{BASE}/">home page</a>.</p></main></body></html>""")
open("sitemap.xml", "w").write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
    "".join(f"<url><loc>{u}</loc><lastmod>{d}</lastmod></url>\n" for u, d in urls) + "</urlset>\n")
open("robots.txt", "w").write(f"User-agent: *\nAllow: /\n" + ("" if SHOW_PPT else "Disallow: /*.pptx$\n") + f"Sitemap: {BASE}/sitemap.xml\n")
print(f"built {len(items)} protocol pages; base {BASE}")
