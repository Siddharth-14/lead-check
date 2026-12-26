"""A small open-weight model reads 20 passages and fills in the table. Usage: 03_extract.py SHARD SHARDS"""
import json, sys, time, os
import llama_cpp
from huggingface_hub import hf_hub_download, HfApi
from config import *
shard, shards = int(sys.argv[1]), int(sys.argv[2])
tasks, got, passages = (json.load(open(f"data/{n}.json")) for n in ("tasks", "retrieved", "passages"))
jobs = [(t, s) for t in tasks for s in ("keyword", "vector", "hybrid")][shard::shards]
llm = llama_cpp.Llama(hf_hub_download(LLM_REPO, LLM_FILE), n_ctx=8192, n_threads=os.cpu_count(), seed=SEED, verbose=False)
SYSTEM = "You fill in tables from passages. Use only the passages. Reply with JSON only."
def prompt(t, names):
    cols = ", ".join(f"{a['key']} ({a['label']})" for a in t["attrs"])
    docs = "\n\n".join(f"[{n}] {passages[n]['text']}" for n in names)
    return (f"Passages:\n\n{docs}\n\nTask: {t['question']}\nAdd one row for each passage that matches, and leave out passages that do not match. "
            f"Columns: name (copy the title in square brackets exactly), {cols}. "
            "Give one short value per cell, years as four digits, and an empty string if the passage does not say. /no_think")
out = []
for t, s in jobs:
    keys = ["name"] + [a["key"] for a in t["attrs"]]
    schema = {"type": "object", "properties": {"rows": {"type": "array", "maxItems": 30, "items": {"type": "object", "properties": {k: {"type": "string", "maxLength": 120} for k in keys}, "required": keys}}}, "required": ["rows"]}
    t0 = time.time()
    r = llm.create_chat_completion([{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt(t, got[t["id"]][s])}],
                                   temperature=0, max_tokens=2000, response_format={"type": "json_object", "schema": schema})
    raw = r["choices"][0]["message"]["content"]
    try: rows = json.loads(raw)["rows"]; ok = True
    except Exception: rows, ok = [], False
    out.append(dict(task=t["id"], setup=s, rows=rows, valid_json=ok, finish=r["choices"][0]["finish_reason"], raw=None if ok else raw))
    print(t["id"], s, len(rows), "of", t["rows"], ok, r["usage"], round(time.time() - t0), "s", flush=True)
os.makedirs("parts", exist_ok=True)
meta = dict(repo=LLM_REPO, file=LLM_FILE, revision=HfApi().model_info(LLM_REPO).sha, llama_cpp_python=llama_cpp.__version__, system=SYSTEM, template=prompt(dict(question="{question}", attrs=[dict(key="{column}", label="{label}")]), []))
json.dump(dict(meta=meta, outputs=out), open(f"parts/{shard}.json", "w"), ensure_ascii=False)
