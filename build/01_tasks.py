"""Build 40 list-finding tasks, gold tables and passage pools from Wikidata and Wikipedia."""
import json, random, re, time
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
from config import *
from wiki import sparql, resolve_titles, leads

NAME = re.compile(r"\{([A-Z][^{}?]*)\}")
all_queries = [c["gold"] for c in CANDIDATES] + [a["pattern"] for c in CANDIDATES for a in c["attrs"]] + [q for v in POOL_EXTRA.values() for q in v]
ids = resolve_titles({m for q in all_queries for m in NAME.findall(q)})
def fill(q):
    prev = None
    while q != prev:
        prev = q
        q = NAME.sub(lambda m: "wd:" + ids[m.group(1)], q)
    return q

def entities(where):
    rows = sparql("SELECT DISTINCT ?item ?title WHERE { %s ?page schema:about ?item; schema:isPartOf <https://en.wikipedia.org/>; schema:name ?title. }" % fill(where))
    return {r["item"].rsplit("/", 1)[1]: r["title"] for r in rows}

def values(qids, a):
    """Every value Wikidata lists for one attribute, with English names and aliases for text."""
    vals = " ".join("wd:" + q for q in qids); pat = fill(a["pattern"]); out = defaultdict(set)
    if a["kind"] == "text" and a["key"] != "symbol":
        q = "SELECT ?item ?n WHERE { VALUES ?item {%s} %s { ?v rdfs:label ?n. } UNION { ?v skos:altLabel ?n. } FILTER(LANG(?n)='en') }" % (vals, pat)
        for r in sparql(q): out[r["item"].rsplit("/", 1)[1]].add(r["n"])
    else:
        for r in sparql("SELECT ?item ?v WHERE { VALUES ?item {%s} %s }" % (vals, pat)):
            v = r["v"]
            if a["kind"] == "year":
                m = re.match(r"(-?\d{4})", v)
                if not m: continue
                v = str(int(m.group(1)))
            elif a["kind"] == "number": v = str(int(float(v)))
            out[r["item"].rsplit("/", 1)[1]].add(v)
        if a["key"] == "start_year": out = {q: {min(v, key=int)} for q, v in out.items()}      # the question asks for the first term
    return out

T0 = time.time()
def look(c):
    ents = entities(c["gold"])
    vals = {a["key"]: values(ents, a) for a in c["attrs"]} if 0 < len(ents) <= 80 else {}
    full = {q: t for q, t in ents.items() if vals and all(vals[a["key"]].get(q) for a in c["attrs"])}
    # A task is kept only when every true row has every cell, so nothing true is silently dropped.
    ok = MIN_ROWS <= len(ents) <= MAX_ROWS and len(full) == len(ents)
    line = dict(id=c["id"], rows=len(ents), complete=len(full), usable=ok, gaps=[t for q, t in ents.items() if q not in full][:5] if vals else [])
    print(round(time.time() - T0), line, flush=True)
    return line, (c, full, vals) if ok else None
with ThreadPoolExecutor(3) as ex: looked = list(ex.map(look, CANDIDATES))
log, kept = [l for l, _ in looked], [k for _, k in looked if k]

# Take tasks family by family in the listed order until there are 40. No score exists at this point.
byfam = defaultdict(list)
for k in kept: byfam[k[0]["family"]].append(k)
chosen = []
while len(chosen) < N_TASKS and any(byfam.values()):
    for f in list(byfam):
        if byfam[f] and len(chosen) < N_TASKS: chosen.append(byfam[f].pop(0))
print("chosen", len(chosen), "of", len(kept))

fam_pool = {}
for fam in {k[0]["family"] for k in chosen}:
    pool = {}
    for q in POOL_EXTRA[fam] + [c["gold"] for c in CANDIDATES if c["family"] == fam]: pool.update(entities(q))
    fam_pool[fam] = pool; print("pool", fam, len(pool), flush=True)
text = leads({t for p in fam_pool.values() for t in p.values()})

rng = random.Random(SEED); tasks, gold, pools, passages = [], {}, {}, {}
for c, full, vals in chosen:
    missing = [t for t in full.values() if t not in text]
    if missing: print("NO LEAD TEXT", c["id"], missing)
    others = sorted(t for q, t in fam_pool[c["family"]].items() if q not in full and t in text)
    rng.shuffle(others)
    pool = sorted([t for t in full.values() if t in text] + others[:max(0, POOL - len(full))])
    for t in pool: passages[t] = dict(text=text[t]["text"][:PASSAGE_CHARS].rsplit(" ", 1)[0] if len(text[t]["text"]) > PASSAGE_CHARS else text[t]["text"], revid=text[t]["revid"])
    tasks.append(dict(id=c["id"], family=c["family"], question=c["question"], attrs=[{k: a[k] for k in ("key", "label", "kind")} for a in c["attrs"]], rows=len(full), pool=len(pool)))
    gold[c["id"]] = [dict(name=t, qid=q, cells={a["key"]: sorted(vals[a["key"]][q]) for a in c["attrs"]}) for q, t in sorted(full.items(), key=lambda x: x[1])]
    pools[c["id"]] = pool
def dump(name, obj, **kw): json.dump(obj, open(f"data/{name}.json", "w"), ensure_ascii=False, **kw)
dump("tasks", tasks, indent=1); dump("gold", gold, indent=1); dump("pools", pools); dump("passages", passages); dump("task_log", dict(candidates=log, ids=ids), indent=1)
print("tasks", len(tasks), "rows", sum(t["rows"] for t in tasks), "passages", len(passages))
