# Anecdata Arena

[Open the explorer](https://spoj.github.io/anecdata-arena/) to read how people on Hacker News compare the tools they use. Select a name and an opponent to see the underlying comments.

This snapshot contains **11,343 comparisons** and 37 unscored field notes through December 20, 2026. The [LLM arena](llm/README.md) was rebuilt from comments posted in 2025 and 2026, with the same rules applied to both years.

[Gemini 4 Neon](https://spoj.github.io/anecdata-arena/llm/#llm/all) leads the default **Conservative** LLM ranking. It subtracts a larger penalty from less certain estimates. Switch to [Estimated](https://spoj.github.io/anecdata-arena/llm/#llm/all?sort=estimated) to see the fitted Elo order and rank ranges reported below.

| Report | Comparisons | Authors | Threads | Leader by estimate | Rank range | Finished first |
| --- | ---: | ---: | ---: | --- | ---: | ---: |
| [LLMs](llm/README.md) | 10,226 | 3,595 | 2,068 | MiniMax-M4 | 1–6 | 45.5% |
| [Decision models](decision/README.md) | 56 | 42 | 26 | Direct results only | — | — |
| [Coding harnesses](harness/README.md) | 503 | 328 | 259 | Pi | 1–2 | 92% |
| [Personal agents](personal/README.md) | 149 | 116 | 60 | Grok Bot | 1–5 | 48% |
| [Programming languages](lang/README.md) | 409 | 266 | 251 | Zig | 1–5 | 47% |

**Finished first** is the share of comparable author resamples in which the leader came first. The range shows the middle 95% of ranks. Each view uses 2,000 draws. Authors choose what to try and what to write about, so these results describe the collected comments, not the whole user population.

## What changes the answer?

- **The question.** [MiniMax-M4](https://spoj.github.io/anecdata-arena/llm/#llm/all/minimax-m4?sort=estimated) leads All by estimated Elo, with 11 comparisons from 8 authors. On [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality), [GPT-6.3 Astra](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra) leads [Gemini 4 Neon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-neon) by just 0.8 points in the Conservative ranking. By [estimated Elo](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-neon/gpt-6.3-astra?sort=estimated), Neon leads Astra by 12 Elo. The resampled difference ranges from −177 to +227. [Why one comment can support different winners](llm/README.md#one-comment-different-answers).
- **The dates.** We found 1,964 qualifying comments in 2025 and 5,070 in 2026. Comments have no age penalty. In the explorer, open **Comments by posting month** below the filters, or see [coverage by month](llm/history/README.md). The [quality timeline](https://spoj.github.io/anecdata-arena/llm/#llm/quality/time) groups models by release date instead.
- **The opponent.** On Quality, 11.7% of possible model pairs released less than 90 days apart have a direct comparison, versus 2.0% of those released further apart. An estimate between two models can depend entirely on shared opponents.
- **The evidence.** The [decision explorer](https://spoj.github.io/anecdata-arena/decision/) separates 47 comparisons between decision models from nine against other tools. Its 37 [field notes](https://spoj.github.io/anecdata-arena/decision/#decision/notes) contribute no votes.

## How it works

The LLM views have evidence for **333 releases**. All ranks 210. In each view, a comment shares one unit of weight equally among its qualifying pairs. We cap each author’s total for a pair at one. [Every pair gets the same four questions](llm/data/README.md). No previous results are carried forward. Other arenas retain their own sampling rules.

Bradley–Terry estimates relative strength from direct comparisons and shared opponents. The fit uses a small ridge penalty. Elo is relative to the field in each view. The harness default adjusts for the bundled model family and gives more weight to recent comparisons. Resampling authors together and separately dropping one discussion at a time show how sensitive a ranking is to who posted and where. Neither test captures missed comments or reading errors.

## Can it predict another discussion?

For each discussion, remove the whole discussion and its authors’ other comments. Compare the fitted ordering with a simple win rate smoothed by adding one win and one loss per contender. Score only decisive comparisons still connected by other evidence. A tied prediction gets half credit.

| Held-out comments | Bradley–Terry | Win rate |
| --- | ---: | ---: |
| LLMs · All | 59.6% | 59.4% |
| LLMs · Quality | 66.4% | 62.0% |
| Harnesses as used | 68.2% | 66.9% |
| Personal agents | 70.5% | 62.7% |
| Languages | 61.5% | 61.9% |

For LLMs, the test uses the same comment shares and author-pair caps as the ranking. All scored 9,318 held-out comparisons and skipped 139 that had no remaining path. Withholding each LLM matchup instead, the fit predicted the weighted majority for 1,443 of 2,381 connected matchups with a decisive majority. These are checks of agreement with other selected comments, not task benchmarks.

## Reproduce

The build refits the archived comparisons and writes JSON, CSV and six self-contained HTML pages. Open [docs/index.html](docs/index.html) locally for an offline copy. Verification also uses Node.js. On a multicore machine, limiting BLAS threads avoids overhead in the many small fits.

```sh
export OPENBLAS_NUM_THREADS=1
uv run --with numpy --with scipy python scripts/build_arena.py
uv run --with numpy --with scipy python -m unittest discover -s scripts
uv run --with numpy --with scipy python scripts/verify_all.py
uv run --with numpy --with scipy python scripts/check_predictions.py
```

[MIT License](LICENSE) · [HN sources and selection](llm/data/README.md)
