# Language models

[Explore the comparisons](https://spoj.github.io/anecdata-arena/llm/) · [Labeling guide](data/README.md) · [Data](data/pairs_hn.jsonl) · [Judgments](data/judgments.jsonl) · [Evidence](evidence/hn_raw.jsonl) · [CSV](outputs/arena_leaderboard.csv) · [Full results](outputs/arena_results.json)

**Gemini 4 Neon leads the combined ranking. GPT-6.3 Astra ranks second overall and first on quality.** Astra stays first on quality when we remove any one discussion.

The [main ranking](https://spoj.github.io/anecdata-arena/llm/#llm) covers **990 comparisons from 812 comments** by 674 authors in 397 discussions. It includes all 38 models, from GPT-4o to Astra 6.3. The [timeline below the ranking](https://spoj.github.io/anecdata-arena/llm/#llm/all/time) plots those same scores by release date. [Read about the release gaps](history/README.md) or [browse the 190 comparisons at least 90 days apart](https://spoj.github.io/anecdata-arena/llm/#llm/all/gap/long).

## What counts?

The December 14, 2026 snapshot combines 507 original comparisons from 404 comments with 483 historical comparisons from 408 more comments. A comment can compare two pairs. We count each comparison once in All, then average repeated votes by the same author on the same pair. This leaves 981 votes.

The historical search covered selected releases and clear quality comparisons from January 2025 onward. The original collection also covers choice, speed and cost. Of its 507 comparisons, 107 have no quality judgment and 19 give mixed results. That leaves 381 for Quality, or **864** with the historical collection. We did not label the other three criteria in the historical collection.

| View | Comparisons | Authors | Leader | Leader’s range | First | Usable resamples |
| --- | ---: | ---: | --- | ---: | ---: | ---: |
| All | 990 | 674 | Gemini 4 Neon | 1–3 | 61% | 1,987 |
| [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality) | 864 | 606 | GPT-6.3 Astra | 1–4 | 64% | 1,987 |
| [Choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference) | 150 | 116 | Gemini 4 Neon | 1–2 | 97% | 1,729 |
| [Speed](https://spoj.github.io/anecdata-arena/llm/#llm/speed) | 65 | 53 | Gemini 4 Neon | 1–3 | 82% | 1,871 |
| [Cost](https://spoj.github.io/anecdata-arena/llm/#llm/cost) | 107 | 87 | DeepSeek-V4.1-Flash | 1–5 | 38% | 1,986 |

Each view starts with 2,000 [author resamples](../README.md#how-it-works). The last column counts those that could rank the same group. The range covers the middle 95% of those ranks. **First** shows how often the leader placed first in those runs. Hydrogen has no speed judgments and remains unranked for speed.

## Combined ranking

| Rank | Model | Comparisons | Authors | Threads | Elo | Rank range |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | Gemini 4 Neon | 137 | 103 | 39 | 1918 | 1–3 |
| 2 | GPT-6.3 Astra | 40 | 30 | 4 | 1843 | 1–8 |
| 3 | Gemini 4 Hydrogen | 25 | 19 | 14 | 1834 | 1–10 |
| 4 | Gemini 4 Carbon | 57 | 45 | 25 | 1781 | 2–10 |
| 5 | Claude Opus 5.5 | 309 | 256 | 120 | 1742 | 3–10 |
| 6 | GPT-6 Astra | 34 | 30 | 27 | 1739 | 2–12 |
| 7 | GPT-5.6 Sol | 37 | 29 | 27 | 1698 | 2–16 |
| 8 | Claude Fable 5 | 43 | 39 | 34 | 1682 | 2–15 |
| 9 | Claude Fable 5.2 | 157 | 137 | 66 | 1640 | 6–18 |
| 10 | DeepSeek-V4.1-Flash | 65 | 52 | 34 | 1611 | 6–24 |
| 11 | GPT-6.2 Astra | 104 | 91 | 42 | 1604 | 7–24 |
| 12 | Claude Sonnet 5.5 | 59 | 53 | 37 | 1596 | 7–25 |
| 13 | GPT-6.2 Sol | 64 | 60 | 28 | 1575 | 7–28 |
| 14 | Claude Opus 4.5 | 61 | 52 | 45 | 1573 | 5–21 |
| 15 | GPT-5.4 | 31 | 30 | 28 | 1550 | 5–25 |
| 16 | GPT-5.5 | 34 | 33 | 27 | 1540 | 7–26 |
| 17 | Claude Opus 4.6 | 51 | 48 | 40 | 1513 | 9–25 |
| 18 | Claude Opus 4.8 | 31 | 31 | 25 | 1506 | 10–31 |
| 19 | GPT-6 Luna | 33 | 30 | 27 | 1504 | 10–34 |
| 20 | Claude Opus 4 | 27 | 23 | 21 | 1468 | 7–30 |
| 21 | Gemini 3 Pro | 33 | 30 | 18 | 1468 | 9–29 |
| 22 | Qwen3.8 27B | 13 | 11 | 10 | 1451 | 12–36 |
| 23 | Claude Sonnet 4.5 | 29 | 28 | 22 | 1427 | 13–31 |
| 24 | Qwen3.6 27B | 13 | 12 | 10 | 1422 | 10–38 |
| 25 | Claude Opus 4.7 | 26 | 23 | 19 | 1415 | 14–36 |
| 26 | Claude Opus 5 | 31 | 25 | 22 | 1397 | 15–38 |
| 27 | GPT-5.2 | 34 | 31 | 24 | 1384 | 15–36 |
| 28 | Claude Sonnet 4 | 38 | 37 | 32 | 1371 | 17–34 |
| 29 | OpenAI o3 | 35 | 32 | 29 | 1341 | 17–36 |
| 30 | Gemini 2.5 Pro | 62 | 54 | 40 | 1325 | 22–35 |
| 31 | DeepSeek R1 | 27 | 21 | 16 | 1325 | 17–37 |
| 32 | OpenAI o1 | 29 | 28 | 22 | 1318 | 18–37 |
| 33 | OpenAI o3-mini | 23 | 21 | 14 | 1302 | 18–38 |
| 34 | Claude 3.5 Sonnet | 40 | 36 | 33 | 1263 | 25–38 |
| 35 | Claude 3.7 Sonnet | 49 | 43 | 34 | 1257 | 26–38 |
| 36 | GPT-5 | 39 | 36 | 28 | 1238 | 26–38 |
| 37 | GPT-4o | 54 | 52 | 50 | 1193 | 32–38 |
| 38 | Qwen3-Coder 480B | 6 | 5 | 4 | 1186 | 25–38 |

The three Qwen releases have only 6, 13 and 13 comparisons. Their places are especially uncertain. The explorer flags historical models with fewer than 15 comparisons.

## Fable and Opus

Of 75 comparisons, [53 address quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-fable-5.2/claude-opus-5.5). Fable 5.2 leads Opus 5.5 by **26–18**, with nine ties. [22 express a choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference/claude-fable-5.2/claude-opus-5.5). Opus leads **18–4**. Opus also wins all six speed and all [13 cost judgments](https://spoj.github.io/anecdata-arena/llm/#llm/cost/claude-fable-5.2/claude-opus-5.5).

The sets overlap. [One author](https://news.ycombinator.com/item?id=50787676) judged Fable’s work better and chose Opus on cost. Each view counts the relevant judgment once. An unreported reason or mixed experience adds no vote in that view.

## Astra 6.3

Astra ranks second in All and first on quality. The [launch thread](https://news.ycombinator.com/item?id=50857431) supplies 25 of its 40 comparisons and 20 of its 32 quality judgments. Removing that discussion leaves both ranks unchanged, with 12 quality judgments left.

On [stated choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference/gpt-6.3-astra), Astra fell from second to fifth with one new comment. Only two people have weighed in. [One preferred 6.3 to 6.2](https://news.ycombinator.com/item?id=50867891). [The other stayed with Opus 5.5](https://news.ycombinator.com/item?id=50877600) after a first look at 6.3. Astra’s rank ranges from second to eleventh across the middle 95% of usable resamples.

[Astra and Neon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra/gemini-4-neon) tied on [web development](https://news.ycombinator.com/item?id=50865734). Two authors favored Astra, one for [reviewing a physics paper](https://news.ycombinator.com/item?id=50869664) and one for [mathematical writing](https://news.ycombinator.com/item?id=50871883). The physics review also supplies the only direct comparison with Carbon.

The author of a [game port](https://news.ycombinator.com/item?id=50865282) reported progress with Astra after both Fable and Opus failed. In [another test](https://news.ycombinator.com/item?id=50864237) Astra stopped early and Fable was still running. The original verdict credited Fable’s persistence. The separate judgments leave the result open.

## Price and wait scenarios

We use the combined quality estimates for the 11 models with [price and speed assumptions](history/models.json). The [scenario CSV](outputs/scenarios.csv) asks what would happen if each doubling of output cost **or** generation time offset a 50-point quality lead. We chose 50 Elo as an illustration. The scenarios apply one penalty at a time and recenter each set of scores at 1,500. Both examples put Hydrogen first. Neither changes the rankings or the comments in the explorer.

For 1,000 baseline output tokens, the assumed dollar cost equals the output price per million times relative response length divided by 1,000. Seconds equal 1,000 times relative response length divided by tokens per second. The [input assumptions](history/models.json) use list prices and estimated response lengths and speeds. For example, Astra 6.3 uses 1.55 times the baseline length and an estimated 55 tokens per second.

The [earlier model](https://github.com/spoj/anecdata-arena/blob/07d85bf/llm/outputs/arena_results.json) inferred penalties of about 101 Elo per doubling of price and 397 per doubling of wait from 121 comparisons originally tagged for cost or speed. Those are exploratory estimates from people who chose to discuss these issues. They do not establish how much users generally value money or time.

Billing and output length can even reverse a comparison. [One practitioner](https://news.ycombinator.com/item?id=49900406) reported $0.11 per task for Opus and $0.21 for Sonnet. The output-only assumptions would instead make Opus 2.4 times as expensive. The cost view records that practitioner’s result.

## Reproducing the fits

[Build and verify](../README.md#reproduce) from the [combined table](data/pairs_hn.jsonl) and [archived comments](evidence/hn_raw.jsonl). All uses a ridge penalty of 0.02, quality 0.05 and the three smaller views 0.08. Each fit applies the author cap after selecting its judgments. The original `axis` field describes why a verdict was selected. Both All and Quality include release gap counts and resampled score differences for the timeline. In the JSON, `observed` is All, `fits` holds the four questions, and `scenarios` holds the hypothetical scores.
