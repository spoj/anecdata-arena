# Anecdata Arena

[Open the explorer](https://spoj.github.io/anecdata-arena/) to see how people on Hacker News compare the tools they use. Pick a name, then an opponent, to read the comments behind a matchup.

The December 14, 2026 snapshot contains **2,051 comparisons**. The four reports below cover 1,568. [LLM history](https://spoj.github.io/anecdata-arena/llm/#llm/history) adds 483 and follows 38 models back to the ones people used in January 2025. People decide what to try and what to write about, and an editor selects and interprets each comparison.

| Report | Comparisons | Authors | Threads | Leader | Rank range | Finished first |
| --- | ---: | ---: | ---: | --- | ---: | ---: |
| [LLMs](llm/README.md) | 507 | 339 | 129 | Gemini 4 Neon | 1–3 | 66% |
| [Coding harnesses](harness/README.md) | 503 | 328 | 259 | Pi | 1–2 | 92% |
| [Personal agents](personal/README.md) | 149 | 116 | 60 | Grok Bot | 1–5 | 48% |
| [Programming languages](lang/README.md) | 409 | 266 | 251 | Zig | 1–5 | 47% |

**Finished first** is the share of 2,000 reruns in which the leader came first when we resampled authors. The range covers the middle 95% of ranks. A close finish is worth a look at the comments.

## What changes the answer?

- **The release dates.** We found a direct comparison for 79% of pairs released less than 90 days apart and 14% of pairs released further apart. [History](llm/history/README.md) shows when an estimate relies entirely on shared opponents.
- **The question.** In the [Fable and Opus matchup](llm/README.md#fable-and-opus), Fable leads 26–18 on quality. Opus leads 18–4 on stated choice. A single comment can say both.
- **The discussion.** [Astra 6.3](llm/README.md#astra-63) is second on the original LLM comparisons. Its launch thread supplies 25 of 40 comparisons. Astra stays second when we remove that thread.
- **The opponent.** Pi has a stable lead across the harness network. The [direct Pi–OpenCode count](harness/README.md) is 11–10.

## How it works

A comment contributes at most two distinct pairs. Repeated judgments from the same author about the same pair are averaged into one vote per view. A tie gives half to each side. The LLM views use [separate judgments](llm/data/README.md) for quality, choice, speed and cost. The original **All** view retains one primary verdict per comparison.

Bradley–Terry estimates relative strength from direct and shared opponents. The fit uses a small ridge penalty and displays scores on an Elo scale centered at 1,500. Scores are relative to their own view. The harness default also adjusts for bundled model family and gives more weight to recent comparisons.

For each resample, we draw authors with replacement and keep their comparisons together. We also refit once per discussion with that entire discussion removed. Both checks require the same contenders to remain connected through comparisons. The explorer reports when only some reruns qualify. Missing evidence earns no rank. These checks leave search and labeling decisions fixed.

## Does it predict other comments?

We withheld one discussion at a time, removed its authors’ other comments from training and predicted the decisive comparisons. We compared Bradley–Terry with a simple win rate, adding one win and one loss per contender to smooth the baseline.

| Selected comparisons | Bradley–Terry | Simple win rate |
| --- | ---: | ---: |
| LLMs | 67.5% | 65.5% |
| Harnesses as used | 68.2% | 66.9% |
| Personal agents | 70.5% | 62.7% |
| Languages | 61.5% | 61.9% |

Each author and pair split one unit of test weight across their rows. Tied predictions receive half credit. Harness training uses a 180-day half-life here. Withholding each LLM matchup in turn also predicted the majority winner for **27 of 39** pairs with a decisive majority. These checks measure agreement with other selected comments. The advantage over win rate varies by arena.

## Reproduce

The build reads the archived evidence and produces the JSON, CSV and five self-contained HTML pages. Open [docs/index.html](docs/index.html) locally for an offline copy. Verification uses Node.js in addition to Python.

```sh
uv run --with numpy --with scipy python scripts/build_arena.py
uv run --with numpy --with scipy python -m unittest discover -s scripts
uv run --with numpy --with scipy python scripts/verify_all.py
uv run --with numpy --with scipy python scripts/check_predictions.py
```

[MIT License](LICENSE)
