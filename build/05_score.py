"""Score every table, bootstrap every gap. Writes data/scores.json, the only file the page reads."""
import json, os, re, unicodedata
import numpy as np
SETUPS = ["keyword", "vector", "hybrid"]; B = 2000; SEED = 7
tasks, gold = json.load(open("data/tasks.json")), json.load(open("data/gold.json"))
run = json.load(open("data/outputs.json")); outs = {(o["task"], o["setup"]): o for o in run["outputs"]}
got = json.load(open("data/retrieved.json"))

def norm(s):
    s = unicodedata.normalize("NFKD", str(s)); s = "".join(c for c in s if not unicodedata.combining(c)).lower().replace("&", " and ")
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", s)).strip()
def name_forms(title): return {norm(title), norm(re.sub(r"\s*\([^)]*\)$", "", title))}
def num(s):
    m = re.fullmatch(r"-?\d+", str(s).replace(",", "").strip()); return int(m.group()) if m else None
def near(a, b):
    """True when two strings are at most one insert, delete or swap of a character apart."""
    if abs(len(a) - len(b)) > 1: return False
    if len(a) > len(b): a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]: i += 1
    return a[i:] == b[i + 1:] or a[i + 1:] == b[i + 1:]
FORGIVE = False     # the main scores keep this off, see "forgiving" in scores.json
def text(s): return re.sub(r" (records|recordings)$", "", norm(s)) if FORGIVE else norm(s)
def title(s):
    m = re.match(r"\[([^\]]+)\]", s) if FORGIVE else None
    return norm(m[1] if m else s)
def cell(pred, accepted, kind):
    """1 for right, 0.5 for near, 0 for wrong."""
    if not str(pred).strip(): return 0
    if kind in ("year", "number"):
        p = num(pred)
        if p is None: return 0
        d = min(abs(p - int(a)) for a in accepted); return 1 if d == 0 else .5 if d == 1 else 0
    p = text(pred); acc = {text(a) for a in accepted}
    if p in acc: return 1
    return .5 if len(p) >= 4 and any(near(p, a) for a in acc) else 0
f1 = lambda tp, p, g: 2 * tp / (p + g) if p + g else 0.0

def grade(task, rows):
    g = gold[task["id"]]; left = dict(enumerate(g)); strict = found = item = 0; lenient = 0.0; pred_cells = 0; seen = set(); n = 0
    for r in rows:
        nm = title(r.get("name", ""))
        key = tuple(norm(v) for v in r.values())
        if not nm or key in seen: continue       # an exact repeat of a row is dropped, not punished
        seen.add(key); n += 1; pred_cells += 1 + sum(bool(str(r.get(a["key"], "")).strip()) for a in task["attrs"])
        hit = next((i for i, x in left.items() if nm in name_forms(x["name"])), None); name_score = 1
        if hit is None:
            hit = next((i for i, x in left.items() if len(nm) >= 4 and any(near(nm, f) for f in name_forms(x["name"]))), None); name_score = .5
        if hit is None: continue
        c = [cell(r.get(a["key"], ""), left[hit]["cells"][a["key"]], a["kind"]) for a in task["attrs"]]
        lenient += (name_score + sum(c)) / (1 + len(c))
        if name_score == 1: found += 1; item += 1 + sum(x == 1 for x in c); strict += all(x == 1 for x in c)
        del left[hit]
    G, A = len(g), len(task["attrs"])
    return dict(row=f1(strict, n, G), discovery=f1(found, n, G), item=f1(item, pred_cells, G * (1 + A)), lenient=f1(lenient, n, G), n_pred=n, n_right=strict, n_found=found)

per = {s: [grade(t, outs[t["id"], s]["rows"]) for t in tasks] for s in SETUPS}
def mulberry32(a):
    """Same generator as site/stats.js, so the page and this file draw the same tasks."""
    M = 0xFFFFFFFF
    while True:
        a = (a + 0x6D2B79F5) & M; t = ((a ^ a >> 15) * (1 | a)) & M
        t = ((t + ((t ^ t >> 7) * (61 | t) & M)) & M) ^ t; yield ((t ^ t >> 14) & M) / 4294967296
rng = mulberry32(SEED); n = len(tasks); idx = np.array([[int(next(rng) * n) for _ in range(n)] for _ in range(B)])
col = lambda s, m: np.array([p[m] for p in per[s]])
def compare(a, b, m):
    d = col(a, m) - col(b, m); boot = d[idx].mean(1); lo, hi = np.percentile(boot, [2.5, 97.5]); gap = d.mean()
    if gap < 0: return compare(b, a, m)
    return dict(leader=a, other=b, gap=gap, lo=lo, hi=hi, flip=float(np.mean(boot < -1e-12) + np.mean(abs(boot) <= 1e-12) / 2), sd=float(d.std(ddof=1)), differ=float(np.mean(abs(d) > 1e-12)), separate=bool(lo > 0))
pairs = [("keyword", "vector"), ("keyword", "hybrid"), ("vector", "hybrid")]
boards = {m: sorted((dict(setup=s, mean=float(col(s, m).mean()), median=float(np.median(col(s, m)))) for s in SETUPS), key=lambda x: -x["mean"]) for m in ("row", "discovery", "item", "lenient")}
gaps = {m: [compare(a, b, m) for a, b in pairs] for m in boards}
recall = {s: float(np.mean([len({x["name"] for x in gold[t["id"]]} & set(got[t["id"]][s])) / t["rows"] for t in tasks])) for s in SETUPS}
r = lambda o: {k: r(v) for k, v in o.items()} if isinstance(o, dict) else [r(v) for v in o] if isinstance(o, list) else round(float(o), 5) if isinstance(o, (float, np.floating)) else o
# The same answers again, forgiving two quirks: a missing "Records" in a label, and extra text after a bracketed title.
strict_row = {s: col(s, "row").mean() for s in SETUPS}; calls = [(g["leader"], g["separate"]) for g in gaps["row"]]
FORGIVE = True; kept = per; per = {s: [grade(t, outs[t["id"], s]["rows"]) for t in tasks] for s in SETUPS}
again = [compare(a, b, "row") for a, b in pairs]
forgiving = dict(row={s: float(col(s, "row").mean()) for s in SETUPS}, largest_rise=float(max(col(s, "row").mean() - strict_row[s] for s in SETUPS)), calls_changed=sum((g["leader"], g["separate"]) != c for g, c in zip(again, calls)))
FORGIVE = False; per = kept
def given(o):
    """Rows whose name was not among the 20 passages, so the model added them from memory."""
    seen = set().union(*(name_forms(x) for x in got[o["task"]][o["setup"]])); strip = lambda x: (re.match(r"\[([^\]]+)\]", x) or [x, x])[1]
    return sum(norm(strip(x["name"])) not in seen for x in o["rows"])
res = r(dict(forgiving=forgiving, rows_model=sum(len(o["rows"]) for o in run["outputs"]), rows_from_memory=sum(given(o) for o in run["outputs"]),n_tasks=n, resamples=B, seed=SEED, setups=SETUPS, boards=boards, gaps=gaps, recall_at_20=recall, model=run["model"]["repo"], model_file=run["model"]["file"],
    invalid=sum(not o["valid_json"] for o in run["outputs"]), rows_gold=sum(t["rows"] for t in tasks),
    tasks=[dict(id=t["id"], family=t["family"], question=t["question"], rows=t["rows"], scores={s: {k: per[s][i][k] for k in per[s][i]} for s in SETUPS}) for i, t in enumerate(tasks)]))
# One real task where two setups tie on row F1 (above zero) and differ most on entity F1.
ties = [(abs(per[a][i]["discovery"] - per[b][i]["discovery"]), -i, a, b) for a, b in pairs for i in range(n) if abs(per[a][i]["row"] - per[b][i]["row"]) < 1e-9 and per[a][i]["row"] > 0]
if ties and max(ties)[0] > 0:
    _, i, a, b = max(ties); i = -i
    if per[a][i]["discovery"] < per[b][i]["discovery"]: a, b = b, a
    x, y = per[a][i], per[b][i]
    res["case"] = r(dict(id=tasks[i]["id"], question=tasks[i]["question"], rows=tasks[i]["rows"], a=a, b=b, row=x["row"], discovery_a=x["discovery"], discovery_b=y["discovery"], found_a=x["n_found"], found_b=y["n_found"], pred_a=x["n_pred"], pred_b=y["n_pred"]))
if os.path.exists("data/audit.json"): res["audit"] = json.load(open("data/audit.json"))["summary"]
assert "NaN" not in json.dumps(res) and "null" not in json.dumps(res)
json.dump(res, open("data/scores.json", "w"), ensure_ascii=False, indent=1)
for m in boards: print(m, [(x["setup"], round(x["mean"], 3)) for x in boards[m]], [(g["leader"], g["other"], *(round(g[k], 3) for k in ("gap", "lo", "hi", "flip"))) for g in gaps[m]])
print("recall", recall)
