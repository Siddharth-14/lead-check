"""Draw 100 random gold cells and collect what the Wikipedia article says about each one."""
import json, random, re
from wiki import wikipedia
tasks, gold = json.load(open("data/tasks.json")), json.load(open("data/gold.json"))
cells = [(t["id"], a["key"], a["label"], r["name"], r["cells"][a["key"]]) for t in tasks for a in t["attrs"] for r in gold[t["id"]]]
sample = random.Random(100).sample(cells, 100)
names, pages = sorted({s[3] for s in sample}), {}
for i in range(0, len(names), 10):
    q = wikipedia(titles="|".join(names[i:i + 10]), prop="revisions", rvprop="content|ids", rvslots="main", redirects=1)["query"]
    back = {r["to"]: r["from"] for r in q.get("redirects", [])}
    for p in q["pages"]: pages[back.get(p["title"], p["title"])] = (p["revisions"][0]["slots"]["main"]["content"], p["revisions"][0]["revid"])
def clean(w):
    w = re.sub(r"<ref[^>/]*/>|<ref.*?</ref>|<!--.*?-->", "", w, flags=re.S); w = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", w)
    return re.sub(r"'{2,}", "", w)
FIELDS = {"birth_year": "birth_date", "release_year": "released|release_date|pub_date|published|publication", "lead_actor": "starring", "label": "label", "start_year": "term_start|office|order", "prize_year": "awards|prizes", "capital": "capital", "symbol": "symbol", "atomic_number": "number"}
out = []
for task, key, label, name, accepted in sample:
    w, rev = pages[name]; w = clean(w)
    box = [l.strip()[:400] for l in re.findall(r"^\s*\|\s*(?:%s)\d*\s*=.*(?:\n(?!\s*\|).*){0,8}" % FIELDS[key], w, flags=re.M)][:4]
    body = re.sub(r"\{\{[^{}]*\}\}", "", re.sub(r"\{\{[^{}]*\}\}", "", w)); start = body.find("'''"); text = re.sub(r"\s+", " ", body)
    hits = [text[max(0, m.start() - 90):m.end() + 60] for a in accepted[:12] for m in list(re.finditer(re.escape(a), text))[:2]][:5]
    lead = re.search(r"\n([A-Z\"'][^\n|{]{80,})", body)
    out.append(dict(task=task, column=label, name=name, wikidata=accepted[:12], infobox=box, lead=(lead.group(1)[:450] if lead else ""), mentions=hits, revid=rev))
json.dump(out, open("data/audit_evidence.json", "w"), ensure_ascii=False, indent=1); print(len(out), "cells")
