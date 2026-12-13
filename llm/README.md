# Language models

[Explore the comparisons](https://spoj.github.io/anecdata-arena/llm/) · [Labeling guide](data/README.md) · [Data](data/pairs_hn.jsonl) · [Judgments](data/judgments.jsonl) · [Evidence](evidence/hn_raw.jsonl) · [CSV](outputs/arena_leaderboard.csv) · [Full results](outputs/arena_results.json)

**Gemini 4 Neon leads across the original comparisons and on stated choice. GPT-6.3 Astra leads on quality.** Astra stays first on quality when we remove any one discussion.

The December 13, 2026 snapshot covers 391 comments from 327 authors in 124 threads, starting September 23. The [All view](https://spoj.github.io/anecdata-arena/llm/#llm) keeps the original 492 comparisons and 485 author-pair votes. Its verdicts mix reasons. The four narrower views each ask one question of the same comments.

| View | Comparisons | Authors | Leader | Leader’s range | First | Usable resamples |
| --- | ---: | ---: | --- | ---: | ---: | ---: |
| All | 492 | 327 | Gemini 4 Neon | 1–3 | 52% | 2,000 |
| [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality) | 371 | 256 | GPT-6.3 Astra | 1–4 | 62% | 2,000 |
| [Choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference) | 145 | 112 | Gemini 4 Neon | 1–2 | 97% | 1,226 |
| [Speed](https://spoj.github.io/anecdata-arena/llm/#llm/speed) | 65 | 53 | Gemini 4 Neon | 1–3 | 82% | 1,871 |
| [Cost](https://spoj.github.io/anecdata-arena/llm/#llm/cost) | 104 | 84 | DeepSeek-V4.1-Flash | 1–5 | 37% | 1,986 |

Each view starts with 2,000 [author resamples](../README.md#how-it-works). The last column counts those that could rank the same group. The range covers the middle 95% of those ranks. **First** shows how often the leader placed first in those runs. Hydrogen has no speed judgments and remains unranked for speed. Astra 6.3 ranks second on choice on the strength of [one comment](https://news.ycombinator.com/item?id=50867891). Resamples that miss that author cannot rank the full group.

## Original comparisons

| Rank | Model | Comparisons | Authors | Threads | Elo | Rank range |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | Gemini 4 Neon | 132 | 100 | 38 | 1716 | 1–3 |
| 2 | GPT-6.3 Astra | 36 | 26 | 4 | 1674 | 1–5 |
| 3 | Gemini 4 Hydrogen | 25 | 19 | 14 | 1638 | 1–6 |
| 4 | Gemini 4 Carbon | 57 | 45 | 25 | 1585 | 2–5 |
| 5 | Claude Opus 5.5 | 272 | 230 | 105 | 1543 | 3–5 |
| 6 | Claude Fable 5.2 | 149 | 129 | 62 | 1452 | 6–9 |
| 7 | DeepSeek-V4.1-Flash | 64 | 52 | 34 | 1410 | 6–11 |
| 8 | GPT-6.2 Astra | 103 | 90 | 42 | 1404 | 6–11 |
| 9 | Claude Sonnet 5.5 | 52 | 46 | 32 | 1400 | 6–11 |
| 10 | GPT-6.2 Sol | 62 | 58 | 27 | 1368 | 6–11 |
| 11 | GPT-6 Luna | 32 | 29 | 26 | 1310 | 7–11 |

## Fable and Opus

Of 72 comparisons, [51 address quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-fable-5.2/claude-opus-5.5). Fable 5.2 leads Opus 5.5 by **25–18**, with eight ties. [22 express a choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference/claude-fable-5.2/claude-opus-5.5). Opus leads **18–4**. Opus also wins all six speed and all 12 cost judgments.

The sets overlap. [One author](https://news.ycombinator.com/item?id=50787676) judged Fable’s work better and chose Opus on cost. Each view counts the relevant judgment once. An unreported reason or mixed experience adds no vote in that view.

## Astra 6.3

Astra ranks second in All and first on quality. The [launch thread](https://news.ycombinator.com/item?id=50857431) supplies 24 of its 36 comparisons and 20 of its 30 quality judgments. Removing that discussion leaves both ranks unchanged, with only ten quality judgments left.

[Astra and Neon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra/gemini-4-neon) tied on [web development](https://news.ycombinator.com/item?id=50865734). Two authors favored Astra, one for [reviewing a physics paper](https://news.ycombinator.com/item?id=50869664) and one for [mathematical writing](https://news.ycombinator.com/item?id=50871883). The physics review also supplies the only direct comparison with Carbon.

For example, the author of a [game port](https://news.ycombinator.com/item?id=50865282) reported progress with Astra after both Fable and Opus failed. In [another test](https://news.ycombinator.com/item?id=50864237) Astra stopped early and Fable was still running. The original verdict credited Fable’s persistence. The separate judgments leave the result open.

## Price and wait scenarios

The [scenario CSV](outputs/scenarios.csv) asks what would happen if each doubling of output cost **or** generation time offset a 50-point quality lead. We chose 50 Elo as an illustration. The scenarios apply one penalty at a time and recenter each set of scores at 1,500. Both examples put Hydrogen first. Neither changes the rankings or the comments in the explorer.

For 1,000 baseline output tokens, the assumed dollar cost equals the output price per million times relative response length divided by 1,000. Seconds equal 1,000 times relative response length divided by tokens per second. The [input assumptions](../scripts/build_arena.py) use list prices and estimated response lengths and speeds. For example, Astra 6.3 uses 1.55 times the baseline length and an estimated 55 tokens per second.

The [earlier model](https://github.com/spoj/anecdata-arena/blob/07d85bf/llm/outputs/arena_results.json) inferred penalties of about 101 Elo per doubling of price and 397 per doubling of wait from 121 comparisons originally tagged for cost or speed. Those are exploratory estimates from people who chose to discuss these issues. They do not establish how much users generally value money or time.

Billing and output length can even reverse a comparison. [One practitioner](https://news.ycombinator.com/item?id=49900406) reported $0.11 per task for Opus and $0.21 for Sonnet. The output-only assumptions would instead make Opus 2.4 times as expensive. The cost view records that practitioner’s result.

## Reproducing the fits

[Build and verify](../README.md#reproduce) from the archived [HN collection](scripts/harvest_hn.py). All uses a ridge penalty of 0.02, quality 0.05 and the three smaller views 0.08. Each fit applies the author cap after selecting its judgments. The original `axis` field is kept for historical comparisons. In the JSON, `observed` is All, `fits` holds the four questions, and `scenarios` holds the hypothetical scores.
