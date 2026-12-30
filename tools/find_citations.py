#!/usr/bin/env python3
"""Find papers that cite Protocol World and record them in data/citations.json.

Searches Europe PMC full text for the site address, then reads each open full text to see which protocol was cited
(by its page address, or by its title in a reference that also names Protocol World).
Entries are only added, so ones typed in by hand are kept. Hits whose protocol can't be told go in "unmatched".
"""
import datetime, json, os, re, sys, urllib.error, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://www.ebi.ac.uk/europepmc/webservices/rest/"
QUERY = '"protocolworld.org" OR "protocolworld.github.io"'
OUT = os.path.join(ROOT, "data", "citations.json")
norm = lambda s: re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()
PAGE = re.compile(r"protocolworld\.(?:org|github\.io/protocolworld)/protocols/([a-z0-9][a-z0-9_-]*)", re.I)

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "ProtocolWorld-citations (contact@protocolworld.org)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()

def search():
    hits, cur = [], "*"
    while True:
        q = urllib.parse.urlencode({"query": QUERY, "format": "json", "resultType": "lite", "pageSize": 100, "cursorMark": cur})
        d = json.loads(get(API + "search?" + q))
        page = d["resultList"]["result"]
        hits += page
        nxt = d.get("nextCursorMark")
        if not page or not nxt or nxt == cur: return hits
        cur = nxt

def full_text(h):
    ident = h.get("pmcid") or (h["id"] if h.get("source") == "PPR" else None)
    if not ident: return None
    try: return get(f"{API}{ident}/fullTextXML")
    except urllib.error.HTTPError as e:
        if e.code in (400, 403, 404): return None
        raise

def cited(xml, titles):
    """Slugs cited in one paper. titles: {slug: title}"""
    root = ET.fromstring(xml)
    blob = " ".join([re.sub(r"\s+", "", "".join(root.itertext()))] + [v for el in root.iter() for v in el.attrib.values()])
    lower = {s.lower(): s for s in titles}
    found = set()
    for m in PAGE.finditer(blob):
        # Spaces were removed, so text can run on after the address: take the longest known slug that starts it.
        run = m.group(1).lower()
        best = max((s for s in lower if run.startswith(s)), key=len, default=None)
        if best: found.add(lower[best])
    for ref in root.iter("ref"):
        t = f" {norm(' '.join(ref.itertext()))} "
        if " protocol world " in t or " protocolworld " in t:
            hit = [s for s, name in titles.items() if f" {norm(name)} " in t]
            if hit: found.add(max(hit, key=lambda s: len(titles[s])))
    return found

def key(e):
    return (e.get("doi") or e.get("url") or e.get("title", "")).lower()

def main():
    protos = json.load(open(os.path.join(ROOT, "data", "protocols.json"), encoding="utf-8"))["protocols"]
    titles = {os.path.splitext(os.path.basename(p["word_file"]))[0]: p["title"] for p in protos if p.get("word_file")}
    data = json.load(open(OUT, encoding="utf-8"))
    before = json.dumps(data, sort_keys=True)
    unmatched = []
    hits = search()
    for h in hits:
        doi = h.get("doi", "")
        e = {"title": re.sub(r"<[^>]+>", "", h.get("title", "")), "authors": h.get("authorString", ""), "journal": h.get("journalTitle", "") or ("Preprint" if h.get("source") == "PPR" else ""),
             "year": h.get("pubYear", ""), "doi": doi, "url": f"https://doi.org/{doi}" if doi else f"https://europepmc.org/article/{h['source']}/{h['id']}"}
        xml = full_text(h)
        slugs = cited(xml, titles) if xml else set()
        for s in slugs:
            have = data["protocols"].setdefault(s, [])
            if key(e) not in map(key, have): have.append(e)
        if not slugs and not any(key(e) == key(x) for v in data["protocols"].values() for x in v): unmatched.append(e)
    data["unmatched"] = unmatched
    for v in data["protocols"].values(): v.sort(key=lambda x: str(x.get("year", "")), reverse=True)
    print(f"{len(hits)} papers mention the site; {sum(map(len, data['protocols'].values()))} citations recorded; {len(unmatched)} unmatched")
    for u in unmatched: print("::warning::Mentions the site but the protocol is unclear:", u["title"], u["url"])
    if json.dumps(data, sort_keys=True) != before:
        data["updated"] = datetime.date.today().isoformat()
        with open(OUT, "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, indent=1); f.write("\n")

if __name__ == "__main__": sys.exit(main())
