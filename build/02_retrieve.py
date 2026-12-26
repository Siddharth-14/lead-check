"""Three search setups over the same passages: keyword, vector, and both combined."""
import json, re
import numpy as np
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer
from config import *
tasks, pools, passages = (json.load(open(f"data/{n}.json")) for n in ("tasks", "pools", "passages"))
tok = lambda s: re.findall(r"\w+", s.lower())
model = SentenceTransformer(EMBEDDER)
out = {}
for t in tasks:
    names = pools[t["id"]]; docs = [f"{n}. {passages[n]['text']}" for n in names]
    query = t["question"] + " Give the " + " and ".join(a["label"] for a in t["attrs"]) + "."
    bm = BM25Okapi([tok(d) for d in docs]).get_scores(tok(query))
    emb = model.encode(docs + [query], normalize_embeddings=True, batch_size=64)
    ranks = {"keyword": np.argsort(-bm, kind="stable"), "vector": np.argsort(-(emb[:-1] @ emb[-1]), kind="stable")}
    fused = np.zeros(len(names))
    for r in ranks.values():
        for pos, i in enumerate(r): fused[i] += 1 / (RRF_K + pos + 1)
    ranks["hybrid"] = np.argsort(-fused, kind="stable")
    out[t["id"]] = {s: [names[i] for i in r[:TOP_K]] for s, r in ranks.items()}
json.dump(out, open("data/retrieved.json", "w"), ensure_ascii=False, indent=1)
gold = json.load(open("data/gold.json"))
for s in ("keyword", "vector", "hybrid"):
    print(s, "share of true rows in top", TOP_K, round(float(np.mean([len({g["name"] for g in gold[k]} & set(v[s])) / len(gold[k]) for k, v in out.items()])), 3))
