# Lead Check

Would a benchmark lead survive a different set of tasks?

Live page: https://siddharth-14.github.io/lead-check/

A leaderboard gives you one number per system. Run the same benchmark on a fresh batch of tasks and those numbers move, sometimes far enough to swap first and second place. Lead Check estimates how often that swap happens and how many tasks you'd need before a gap means something.

The question came from the Exa 3.0 launch, where three of the five published leads were under 2 points. Lead Check doesn't test Exa. It's a 40-task toy that shows how to ask the question.

## What the page does

1. A leaderboard for three search setups, with a 95% interval and a flip rate on every gap.
2. A task-count slider that shows the smallest gap a benchmark of that size can separate.
3. The five published Exa 3.0 margins, with the assumptions that decide whether each one holds up. You can edit all of them.
4. A strict and a lenient grader over the same answers, so you can compare a grading change with sampling noise.
5. A box for your own per-task scores. The page does the sums in your browser and sends nothing.

## What came out

| Setup | Row F1 | Entity F1 | Cell F1 |
|---|---|---|---|
| Hybrid | 59.4 | 64.4 | 63.6 |
| Vector | 58.9 | 64.0 | 62.9 |
| Keyword | 52.0 | 57.5 | 56.3 |

Hybrid leads vector by 0.5 points, and the order flips in 43% of redraws. Hybrid leads keyword by 7.4, and that lead holds.

The surprise is vector over keyword. It's a 6.9-point lead, about as big as the one that holds, and it's still too close to call: the 95% interval runs from −0.1 to +14.1. Vector and keyword disagree more from task to task, so the same size of gap is worth less.

Swapping the strict grader for the lenient one moved the hybrid lead over vector by 0.2 points. Redrawing the tasks moves it by about 6 either way.

## How the data was made

`build/config.py` holds 55 candidate tasks written before any score existed. Each one asks for a list with one or two facts per name, like "Find every studio album by Radiohead" with the release year and record label. A task was kept if Wikidata returned 8 to 20 rows with no empty cell. The first 40, taken in turn from seven families, became the benchmark: 529 gold rows in all.

For each task there's a pool of up to 300 opening passages from English Wikipedia: the true rows plus others of the same kind. Chemical elements and countries have smaller pools, because there are only 118 and 197 of them.

Three setups rank the same pool and pass their top 20 to the model:

| Setup | Method |
|---|---|
| Keyword | BM25, with `rank_bm25` |
| Vector | cosine similarity of `all-MiniLM-L6-v2` embeddings |
| Hybrid | reciprocal rank fusion of the two, k = 60 |

Qwen3-4B (Apache 2.0, 4-bit GGUF) reads the 20 passages and writes the table as JSON at temperature 0. The exact file, revision and prompt are in `data/outputs.json`, next to every table it wrote.

## How it's scored

- Row F1: a row is right only if the name and every cell are right.
- Entity F1: names only.
- Cell F1: single cells, counting the name as one.
- Lenient: each row earns the share of its cells that are right, with half credit for text one letter out or a year out by one.

A row that exactly repeats an earlier one is dropped before scoring. Where Wikidata lists several values, such as a festival year and a release year, any of them counts as right.

The grader stayed as first written. Reading the wrong answers afterwards turned up two quirks: "Warner Bros." is marked wrong against "Warner Bros. Records", and one table ran extra text into its titles. `build/05_score.py` scores everything again with both forgiven and saves it under `forgiving`. The biggest rise is 2.9 points, and none of the three calls changes.

Every gap gets 2,000 paired resamples of the 40 tasks. The page uses the same random generator and seed as `build/05_score.py`, so its numbers match `data/scores.json`.

The task sizes above 40 come from resampling the 40 measured differences. The published-margins table uses a pass or fail formula: tasks needed = 1.96² × (d − g²) / g², where g is the margin and d is the share of tasks the two systems disagree on. I found no published value for d, so 20% is a starting guess you can change.

## Gold audit

An AI assistant compared 100 random gold cells with the Wikipedia article for each entity. 99 agreed. The other was the publication year of Mother Night, where Wikidata says 1961 and Wikipedia says 1962. It stayed as it was. The check covered cells and didn't look for names missing from a list. Each verdict is in `data/audit.json`.

## Limits

- 40 tasks is small, and they all come from Wikidata. Don't read the ranking as a verdict on keyword or vector search.
- The model is small and makes mistakes. In 111 of its 1,801 rows it named something that wasn't in the passages it was given. The gaps here may be wider than you'd see with a production system.
- No real search product was run. The Exa margins are Exa's own numbers, as reported by [MarkTechPost](https://www.marktechpost.com/2026/10/20/exa-3-0-search-api-lite/).
- The bootstrap covers the luck of the task draw. It says nothing about prompts, model settings or a biased task list.

## Run it yourself

Everything runs free. The heavy steps ran on GitHub Actions, and you can start them from the Actions tab in your own fork.

```bash
pip install -r requirements.txt llama-cpp-python
python build/01_tasks.py          # tasks, gold and passages
python build/02_retrieve.py       # top 20 per setup
python build/03_extract.py 0 1    # model tables, slow on a laptop
python build/04_merge.py
python build/05_score.py          # writes data/scores.json
```

To open the page locally with the saved scores:

```bash
mkdir -p site/data && cp data/scores.json site/data/
python -m http.server -d site 8000
```

## Licences

Code: MIT. Wikidata facts: CC0. Wikipedia passages in `data/passages.json`: CC BY-SA 4.0, with the revision number of each article. Archivo font: SIL Open Font License.
