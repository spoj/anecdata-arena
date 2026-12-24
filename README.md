# Anecdata Arena

[Open the explorer](https://spoj.github.io/anecdata-arena/) to read how people on Hacker News compare the tools they use. Select a name and an opponent to see the underlying comments.

This snapshot contains **11,539 comparisons** and 37 unscored field notes. The [LLM arena](llm/README.md) covers comments posted from January 1, 2025 until just before 14:00 UTC on December 24, 2026. The [personal agent arena](personal/README.md) now covers 19 always-on or DIY assistants, using a fresh reading of 2026 comments.

[Gemini 4 Neon](https://spoj.github.io/anecdata-arena/llm/#llm/all) leads the LLMs and [Meta Muse](https://spoj.github.io/anecdata-arena/personal/#personal/all/muse) leads personal agents in the default **Conservative** order. It subtracts a larger penalty from less certain estimates. Switch to [Estimated](https://spoj.github.io/anecdata-arena/llm/#llm/all?sort=estimated) to see the fitted Elo order and rank ranges reported below.

| Report | Comparisons | Authors | Threads | Leader by estimate | Rank range | Finished first |
| --- | ---: | ---: | ---: | --- | ---: | ---: |
| [LLMs](llm/README.md) | 10,355 | 3,640 | 2,098 | Muse Ember 1.1 | 1–6 | 27.2% |
| [Decision models](decision/README.md) | 56 | 42 | 26 | Direct results only | — | — |
| [Coding harnesses](harness/README.md) | 503 | 328 | 259 | Pi | 1–2 | 92% |
| [Personal agents](personal/README.md) | 216 | 166 | 72 | Meta Muse | 1–5 | 38% |
| [Programming languages](lang/README.md) | 409 | 266 | 251 | Zig | 1–5 | 47% |

**Finished first** is the share of comparable author resamples in which the leader came first. The range shows the middle 95% of ranks. Each overall ranking uses 2,000 draws. Authors choose what to try and what to write about, so these results describe the collected comments, not the whole user population.

## What changes the answer?

- **The question.** [Muse Ember 1.1](https://spoj.github.io/anecdata-arena/llm/#llm/all/muse-ember-1.1?sort=estimated) leads All by estimated Elo, with 13 comparisons from nine authors. On [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality), [GPT-6.3 Astra](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra) leads [Gemini 4 Neon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-neon) by 37 Conservative points. Their [only scored quality comparison](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra/gemini-4-neon) favored Neon. [Another author](https://spoj.github.io/anecdata-arena/llm/#llm/cost/gpt-6.3-astra/gemini-4-neon) got about the same usage from both on comparably priced plans. [What changed with Claude 5.6](llm/README.md#claude-56-on-quality).
- **The trade-off.** [One author](https://news.ycombinator.com/item?id=47157309) chose ZeroClaw for perceived safety but found OpenClaw easier to install. The [agent explorer](https://spoj.github.io/anecdata-arena/personal/#personal/polish/openclaw/zeroclaw) shows which agent won each question, even when there isn’t enough evidence for a rank.
- **The dates.** For LLMs we found 1,964 qualifying comments in 2025 and 5,166 in 2026. Comments have no age penalty. In the explorer, open **Comments by posting month** below the filters, or see [coverage by month](llm/history/README.md). The [quality timeline](https://spoj.github.io/anecdata-arena/llm/#llm/quality/time) groups models by release date instead.
- **The opponent.** On Quality, 11.5% of possible model pairs released less than 90 days apart have a direct comparison, versus 2.0% of those released at least 90 days apart. An estimate between two models can depend entirely on shared opponents.
- **The evidence.** The [decision explorer](https://spoj.github.io/anecdata-arena/decision/) separates 47 comparisons between decision models from nine against other tools. Its 37 [field notes](https://spoj.github.io/anecdata-arena/decision/#decision/notes) contribute no votes.

## How it works

The LLM views have evidence for **338 releases**. All ranks 212. In both the LLM and personal agent views, a comment shares one unit of weight equally among its qualifying pairs. We cap each author’s total for a pair at one. Each pair gets four questions about [models](llm/data/README.md) or [agents](personal/data/README.md). We refit from the votes without carrying over previous ratings. Other arenas retain their own sampling rules.

Bradley–Terry estimates relative strength from direct comparisons and shared opponents. The fit uses a small ridge penalty. Elo is relative to the field in each view. The harness default adjusts for the bundled model family and gives more weight to recent comparisons. Resampling authors together and separately dropping one discussion at a time show how sensitive a ranking is to who posted and where. Neither test captures missed comments or reading errors.

## Can it predict another discussion?

For each discussion, remove the whole discussion and its authors’ other comments. Compare the fitted ordering with a simple win rate smoothed by adding one win and one loss per contender. Score only decisive comparisons still connected by other evidence. A tied prediction gets half credit.

| Held-out comments | Bradley–Terry | Win rate |
| --- | ---: | ---: |
| LLMs · All | 59.7% | 59.4% |
| LLMs · Quality | 66.6% | 61.9% |
| Harnesses as used | 68.2% | 66.9% |
| Personal agents | 61.2% | 59.1% |
| Languages | 61.5% | 61.9% |

For LLMs and personal agents, the test uses the same comment shares and author-pair caps as the ranking. The LLM All view scored 9,441 held-out comparisons and skipped 138 that had no remaining path. Withholding each LLM matchup instead, the fit predicted the weighted majority for 1,465 of 2,403 connected matchups with a decisive majority. These are checks of agreement with other selected comments, not task benchmarks.

## Reproduce

The build refits the archived comparisons and writes JSON, CSV and six self-contained HTML pages. Open [docs/index.html](docs/index.html) locally for an offline copy. Verification also uses Node.js. On a multicore machine, limiting BLAS threads avoids overhead in the many small fits.

```sh
export OPENBLAS_NUM_THREADS=1
uv run --with numpy --with scipy python scripts/build_arena.py
uv run --with numpy --with scipy python -m unittest discover -s scripts
uv run --with numpy --with scipy python scripts/verify_all.py
uv run --with numpy --with scipy python scripts/check_predictions.py
```

[MIT License](LICENSE) · [LLM sources](llm/data/README.md) · [Agent sources](personal/data/README.md)
