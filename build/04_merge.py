import glob, json
parts = [json.load(open(p)) for p in sorted(glob.glob("parts/**/*.json", recursive=True))]
outs = sorted((o for p in parts for o in p["outputs"]), key=lambda o: (o["task"], o["setup"]))
tasks = json.load(open("data/tasks.json"))
assert len({(o["task"], o["setup"]) for o in outs}) == len(outs) == 3 * len(tasks), len(outs)
json.dump(dict(model=parts[0]["meta"], outputs=outs), open("data/outputs.json", "w"), ensure_ascii=False, indent=1)
print(len(outs), "tables,", sum(not o["valid_json"] for o in outs), "not valid JSON")
