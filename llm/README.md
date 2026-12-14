# Language models

[Explore the comparisons](https://spoj.github.io/anecdata-arena/llm/) · [Labeling guide](data/README.md) · [Data](data/pairs_hn.jsonl) · [Judgments](data/judgments.jsonl) · [Evidence](evidence/hn_raw.jsonl) · [CSV](outputs/arena_leaderboard.csv) · [Full results](outputs/arena_results.json)

**Gemini 4 Neon leads across the original comparisons and on stated choice. GPT-6.3 Astra leads on quality.** Astra stays first on quality when we remove any one discussion.

**[History](https://spoj.github.io/anecdata-arena/llm/#llm/history)** tracks 38 models across 864 quality comparisons since January 2025. Pick a baseline, select a quarter, or [read the 190 comparisons between releases at least 90 days apart](https://spoj.github.io/anecdata-arena/llm/#llm/history/gap/long). The [historical estimates](history/README.md) use a separate fit and leave the five current views unchanged.

The December 14, 2026 snapshot covers 404 comments from 339 authors in 129 threads, starting September 23. The [All view](https://spoj.github.io/anecdata-arena/llm/#llm) counts 507 comparisons, which yield 499 author-pair votes. Its verdicts mix reasons. The four narrower views each ask one question of the same comments.

| View | Comparisons | Authors | Leader | Leader’s range | First | Usable resamples |
| --- | ---: | ---: | --- | ---: | ---: | ---: |
| All | 507 | 339 | Gemini 4 Neon | 1–3 | 66% | 2,000 |
| [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality) | 381 | 263 | GPT-6.3 Astra | 1–4 | 62% | 2,000 |
| [Choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference) | 150 | 116 | Gemini 4 Neon | 1–2 | 97% | 1,729 |
| [Speed](https://spoj.github.io/anecdata-arena/llm/#llm/speed) | 65 | 53 | Gemini 4 Neon | 1–3 | 82% | 1,871 |
| [Cost](https://spoj.github.io/anecdata-arena/llm/#llm/cost) | 107 | 87 | DeepSeek-V4.1-Flash | 1–5 | 38% | 1,986 |

Each view starts with 2,000 [author resamples](../README.md#how-it-works). The last column counts those that could rank the same group. The range covers the middle 95% of those ranks. **First** shows how often the leader placed first in those runs. Hydrogen has no speed judgments and remains unranked for speed.

## Original comparisons

| Rank | Model | Comparisons | Authors | Threads | Elo | Rank range |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | Gemini 4 Neon | 136 | 102 | 39 | 1722 | 1–3 |
| 2 | GPT-6.3 Astra | 40 | 30 | 4 | 1646 | 1–5 |
| 3 | Gemini 4 Hydrogen | 25 | 19 | 14 | 1639 | 1–6 |
| 4 | Gemini 4 Carbon | 57 | 45 | 25 | 1586 | 2–5 |
| 5 | Claude Opus 5.5 | 282 | 238 | 110 | 1544 | 3–5 |
| 6 | Claude Fable 5.2 | 155 | 135 | 66 | 1450 | 6–9 |
| 7 | DeepSeek-V4.1-Flash | 64 | 52 | 34 | 1413 | 6–11 |
| 8 | Claude Sonnet 5.5 | 56 | 50 | 36 | 1405 | 6–11 |
| 9 | GPT-6.2 Astra | 103 | 90 | 42 | 1403 | 6–11 |
| 10 | GPT-6.2 Sol | 64 | 60 | 28 | 1379 | 6–11 |
| 11 | GPT-6 Luna | 32 | 29 | 26 | 1314 | 7–11 |

## Fable and Opus

Of 75 comparisons, [53 address quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-fable-5.2/claude-opus-5.5). Fable 5.2 leads Opus 5.5 by **26–18**, with nine ties. [22 express a choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference/claude-fable-5.2/claude-opus-5.5). Opus leads **18–4**. Opus also wins all six speed and all [13 cost judgments](https://spoj.github.io/anecdata-arena/llm/#llm/cost/claude-fable-5.2/claude-opus-5.5).

The sets overlap. [One author](https://news.ycombinator.com/item?id=50787676) judged Fable’s work better and chose Opus on cost. Each view counts the relevant judgment once. An unreported reason or mixed experience adds no vote in that view.

## Astra 6.3

Astra ranks second in All and first on quality. The [launch thread](https://news.ycombinator.com/item?id=50857431) supplies 25 of its 40 comparisons and 20 of its 32 quality judgments. Removing that discussion leaves both ranks unchanged, with 12 quality judgments left.

On [stated choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference/gpt-6.3-astra), Astra fell from second to fifth with one new comment. Only two people have weighed in. [One preferred 6.3 to 6.2](https://news.ycombinator.com/item?id=50867891). [The other stayed with Opus 5.5](https://news.ycombinator.com/item?id=50877600) after a first look at 6.3. Astra’s rank ranges from second to eleventh across the middle 95% of usable resamples.

[Astra and Neon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra/gemini-4-neon) tied on [web development](https://news.ycombinator.com/item?id=50865734). Two authors favored Astra, one for [reviewing a physics paper](https://news.ycombinator.com/item?id=50869664) and one for [mathematical writing](https://news.ycombinator.com/item?id=50871883). The physics review also supplies the only direct comparison with Carbon.

The author of a [game port](https://news.ycombinator.com/item?id=50865282) reported progress with Astra after both Fable and Opus failed. In [another test](https://news.ycombinator.com/item?id=50864237) Astra stopped early and Fable was still running. The original verdict credited Fable’s persistence. The separate judgments leave the result open.

## Price and wait scenarios

The [scenario CSV](outputs/scenarios.csv) asks what would happen if each doubling of output cost **or** generation time offset a 50-point quality lead. We chose 50 Elo as an illustration. The scenarios apply one penalty at a time and recenter each set of scores at 1,500. Both examples put Hydrogen first. Neither changes the rankings or the comments in the explorer.

For 1,000 baseline output tokens, the assumed dollar cost equals the output price per million times relative response length divided by 1,000. Seconds equal 1,000 times relative response length divided by tokens per second. The [input assumptions](../scripts/build_arena.py) use list prices and estimated response lengths and speeds. For example, Astra 6.3 uses 1.55 times the baseline length and an estimated 55 tokens per second.

The [earlier model](https://github.com/spoj/anecdata-arena/blob/07d85bf/llm/outputs/arena_results.json) inferred penalties of about 101 Elo per doubling of price and 397 per doubling of wait from 121 comparisons originally tagged for cost or speed. Those are exploratory estimates from people who chose to discuss these issues. They do not establish how much users generally value money or time.

Billing and output length can even reverse a comparison. [One practitioner](https://news.ycombinator.com/item?id=49900406) reported $0.11 per task for Opus and $0.21 for Sonnet. The output-only assumptions would instead make Opus 2.4 times as expensive. The cost view records that practitioner’s result.

## Reproducing the fits

[Build and verify](../README.md#reproduce) from the archived [HN collection](scripts/harvest_hn.py). All uses a ridge penalty of 0.02, quality 0.05 and the three smaller views 0.08. Each fit applies the author cap after selecting its judgments. The original `axis` field is kept for historical comparisons. In the JSON, `observed` is All, `fits` holds the four questions, and `scenarios` holds the hypothetical scores.
