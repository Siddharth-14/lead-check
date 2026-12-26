"""Small read-only clients for Wikidata and Wikipedia, with retries."""
import json, re, time, urllib.parse, urllib.request
from config import UA

def get(url, params=None, data=None, tries=6):
    if params: url += "?" + urllib.parse.urlencode(params)
    body = urllib.parse.urlencode(data).encode() if data else None
    for n in range(tries):
        try:
            req = urllib.request.Request(url, data=body, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=65) as r:
                return json.load(r)
        except Exception as e:
            code = getattr(e, "code", None)
            if n == tries - 1 or code == 400:
                raise RuntimeError(f"{url[:90]} failed: {e} {e.read()[:400] if code else ''}")
            wait = int(e.headers.get("Retry-After") or 0) if code and (e.headers.get("Retry-After") or "").isdigit() else 0
            print(f"  retry {n + 1} after {code or type(e).__name__}, server asks {wait}s: {url[:50]}", flush=True)
            time.sleep(min(90, max(wait, 3 * 2 ** n)))

def sparql(query):
    out = get("https://query.wikidata.org/sparql", data={"query": query, "format": "json"})
    time.sleep(1)
    return [{k: v["value"] for k, v in b.items()} for b in out["results"]["bindings"]]

def wikipedia(**params):
    params.update(action="query", format="json", formatversion=2)
    out = get("https://en.wikipedia.org/w/api.php", params=params)
    time.sleep(0.15)
    return out

def resolve_titles(names):
    """English Wikipedia page title to Wikidata id, following redirects."""
    found, names = {}, sorted(names)
    for i in range(0, len(names), 40):
        q = wikipedia(titles="|".join(names[i:i + 40]), prop="pageprops", ppprop="wikibase_item", redirects=1)["query"]
        hop = {r["from"]: r["to"] for r in q.get("normalized", []) + q.get("redirects", [])}
        ids = {p["title"]: p.get("pageprops", {}).get("wikibase_item") for p in q["pages"]}
        for n in names[i:i + 40]:
            t = n
            for _ in range(4): t = hop.get(t, t)
            if not ids.get(t): raise SystemExit(f"No Wikidata id for page: {n}")
            found[n] = ids[t]
    return found

def leads(titles):
    """Plain-text lead section for each title."""
    out, titles = {}, sorted(titles)
    for i in range(0, len(titles), 20):
        q = wikipedia(titles="|".join(titles[i:i + 20]), prop="extracts|info", exintro=1, explaintext=1, exlimit=20, redirects=1)["query"]
        back = {r["to"]: r["from"] for r in q.get("redirects", [])}
        for p in q["pages"]:
            text = re.sub(r"\s+", " ", p.get("extract", "")).strip()
            if text: out[back.get(p["title"], p["title"])] = dict(text=text, revid=p.get("lastrevid"))
    return out
