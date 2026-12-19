# Anecdata Arena

[Open the explorer](https://spoj.github.io/anecdata-arena/) to see how people on Hacker News compare the tools they use. Pick a name, then an opponent, to read the comments behind a matchup.

The December 19, 2026 snapshot contains **2,746 comparisons** plus 37 unscored field notes. The [LLM ranking](https://spoj.github.io/anecdata-arena/llm/#llm/all) covers 66 models. Follow [Gemini](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/gemini), [Qwen](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/qwen), [DeepSeek](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/deepseek) or [Kimi](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/kimi) release by release, or [compare all models over time](https://spoj.github.io/anecdata-arena/llm/#llm/all/time). People decide what to try and what to write about, and an editor selects and interprets each comparison.

| Report | Comparisons | Authors | Threads | Leader | Rank range | Finished first |
| --- | ---: | ---: | ---: | --- | ---: | ---: |
| [LLMs](llm/README.md) | 1629 | 997 | 603 | Gemini Helium | 1–8 | 56% |
| [Decision models](decision/README.md) | 56 | 42 | 26 | Direct results only | — | — |
| [Coding harnesses](harness/README.md) | 503 | 328 | 259 | Pi | 1–2 | 92% |
| [Personal agents](personal/README.md) | 149 | 116 | 60 | Grok Bot | 1–5 | 48% |
| [Programming languages](lang/README.md) | 409 | 266 | 251 | Zig | 1–5 | 47% |

**[Gemini Helium](llm/README.md#helium-and-ember) leads overall.** All 20 Helium comparisons come from one discussion. Without it, Helium has no rank and Gemini 4 Neon leads. Gemini 4 Carbon leads on [quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality), followed by Neon and GPT-6.3 Astra.

New to the ranking: [Muse Glimmer 1.5 30B](llm/README.md#muse-glimmer-15). Against Qwen4 35B, Glimmer leads 5–1 on quality and trails 1–5 on speed. Only five authors judged its quality.

The [decision model explorer](https://spoj.github.io/anecdata-arena/decision/) separates 47 comparisons between decision models from nine against other tools. [Jev vs Gemini Decision 1](https://spoj.github.io/anecdata-arena/decision/#decision/direct/jev/gemini-decision-1) splits 1–2 on quality and 3–0 on cost. The table above counts only comments with comparisons. [Field notes](https://spoj.github.io/anecdata-arena/decision/#decision/notes) record other experiences separately.

**Finished first** is the share of usable reruns out of 2,000 in which the leader came first when we resampled authors. The range covers the middle 95% of ranks. A close finish is worth a look at the comments.

## What changes the answer?

- **The release dates.** We found a direct comparison for 54% of model pairs released less than 90 days apart and 10% of pairs released further apart. [Release analysis](llm/history/README.md) shows when an estimate relies entirely on shared opponents.
- **The question.** In the [Fable and Opus matchup](llm/README.md#fable-and-opus), Fable leads 26–18 on quality. Opus leads 18–4 on stated choice. A single comment can say both.
- **The discussion.** [Astra 6.3](llm/README.md#astra-63) ranks third on quality, 28 Elo behind Gemini 4 Carbon. It moves to first if we leave out the 3D discussion.
- **The opponent.** Pi has a stable lead across the harness network. The [direct Pi–OpenCode count](harness/README.md) is 11–10.

## How it works

An LLM comment can contribute any number of distinct pairs. In each view, its eligible pairs split one unit of starting weight equally. If an author's weights for a pair sum to more than one, we scale them down proportionally to one. **All** uses one primary verdict per pair; its [filters](llm/data/README.md) use separate quality, choice, speed and cost judgments. In the other arenas a comment can contribute at most two distinct pairs, and repeat judgments from one author are combined per matchup and view. Ties split their weight equally.

Bradley–Terry estimates relative strength from direct and shared opponents. The fit uses a small ridge penalty and displays scores on an Elo scale centered at 1,500. Scores are relative to their own view. The harness default also adjusts for bundled model family and gives more weight to recent comparisons.

For each resample, we draw authors with replacement and keep their comparisons together. We also refit once per discussion with that entire discussion removed. Both checks require the same contenders to remain connected through comparisons. The explorer reports when only some reruns qualify. Missing evidence earns no rank. These checks leave search and labeling decisions fixed.

## Does it predict other comments?

For the December 19 snapshot, we withheld one discussion at a time, removed its authors’ other comments from training and predicted the decisive comparisons. We compared Bradley–Terry with a simple win rate, adding one win and one loss per contender to smooth the baseline.

| Selected comparisons | Bradley–Terry | Simple win rate |
| --- | ---: | ---: |
| LLMs | 61.8% | 60.0% |
| Harnesses as used | 68.2% | 66.9% |
| Personal agents | 70.5% | 62.7% |
| Languages | 61.5% | 61.9% |

The figures above use the snapshot's equal test weighting within each author and pair. Current LLM prediction checks use the comment shares and author-pair cap for both fitting and scoring. Tied predictions receive half credit. Harness training uses a 180-day half-life here. Withholding each LLM matchup in turn also predicted the majority winner for **221 of 344** pairs with a decisive majority. These checks measure agreement with other selected comments. The advantage over win rate varies by arena.

## Reproduce

The build reads the archived evidence and produces the JSON, CSV and six self-contained HTML pages. Open [docs/index.html](docs/index.html) locally for an offline copy. Verification uses Node.js in addition to Python.

```sh
uv run --with numpy --with scipy python scripts/build_arena.py
uv run --with numpy --with scipy python -m unittest discover -s scripts
uv run --with numpy --with scipy python scripts/verify_all.py
uv run --with numpy --with scipy python scripts/check_predictions.py
```

[MIT License](LICENSE)
