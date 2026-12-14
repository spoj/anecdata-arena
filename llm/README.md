# Language models

[Explore the comparisons](https://spoj.github.io/anecdata-arena/llm/) · [Labeling guide](data/README.md) · [Data](data/pairs_hn.jsonl) · [Judgments](data/judgments.jsonl) · [Evidence](evidence/hn_raw.jsonl) · [CSV](outputs/arena_leaderboard.csv) · [Full results](outputs/arena_results.json)

**Gemini 4 Neon leads the combined ranking. GPT-6.3 Astra ranks second overall and first on quality.** Astra stays first on quality when we remove any one discussion.

The [main ranking](https://spoj.github.io/anecdata-arena/llm/#llm/all) covers **1,451 comparisons from 1,197 comments** by 898 authors in 570 discussions. All 62 releases appear in both All and Quality. The [timeline](https://spoj.github.io/anecdata-arena/llm/#llm/all/time) plots the same scores by release date. [Read about the release gaps](history/README.md) or [browse the 342 comparisons at least 90 days apart](https://spoj.github.io/anecdata-arena/llm/#llm/all/gap/long).

## Follow a model family

Select a family to see its releases newest first. Each keeps its rank across the full field. The comments include every opponent. Select a model and then an opponent to read just their direct comparisons.

| Family | Releases | Comparisons | Between family members | Latest covered |
| --- | ---: | ---: | ---: | --- |
| [Qwen](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/qwen) | 14 | 200 | 72 | Qwen4 Max and Qwen4 35B-A3B |
| [DeepSeek](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/deepseek) | 8 | 270 | 50 | V4.1 Flash and V4.1 Flash 1017 |
| [Kimi](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/kimi) | 7 | 175 | 25 | K3 and K3.1 Pro |

A comparison between families appears in both counts and contributes one verdict to All. [Qwen4 35B vs Qwen3.8 27B](https://spoj.github.io/anecdata-arena/llm/#llm/all/qwen4-35b/qwen3.8-27b) is 6–4 in All. On [quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/qwen4-35b/qwen3.8-27b) it is 4–3 with one tie. [One author](https://news.ycombinator.com/item?id=50879686) found both adequate for work and preferred the speed of the 35B on their hardware.

## What counts?

The December 14, 2026 snapshot keeps all 990 earlier comparisons and adds 461 involving these families. A comment can compare two different pairs. We count each pair once in All, then average repeated votes by the same author on the same pair. This leaves 1,433 votes.

We reviewed 1,025 comparisons for all four questions, including 57 earlier comparisons we revisited. The other 426 cover quality alone. Removing 193 comparisons without a quality judgment and 23 with mixed results leaves **1,235** for Quality. Each filter uses only its own [judgments](data/README.md).

| View | Comparisons | Authors | Ranked | Leader | Leader’s range | First | Usable resamples |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| [All](https://spoj.github.io/anecdata-arena/llm/#llm/all) | 1,451 | 898 | 62 | Gemini 4 Neon | 1–3 | 55% | 1,980 / 2,000 |
| [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality) | 1,235 | 792 | 62 | GPT-6.3 Astra | 1–4 | 62% | 1,929 / 2,000 |
| [Choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference) | 225 | 177 | 30 | Gemini 4 Neon | 1–4 | 71% | 1,251 / 20,000 |
| [Speed](https://spoj.github.io/anecdata-arena/llm/#llm/speed) | 141 | 116 | 25 | Gemini 4 Neon | 1–8 | 43% | 8,419 / 20,000 |
| [Cost](https://spoj.github.io/anecdata-arena/llm/#llm/cost) | 200 | 150 | 39 | DeepSeek V4 Flash | 1–2 | 92% | 2,752 / 20,000 |

The last column counts [author resamples](../README.md#how-it-works) that could rank the same group. The range covers the middle 95% of those ranks. **First** shows how often the leader placed first in those runs.

For Choice, Speed and Cost some comparisons connect only a handful of models. We repeatedly remove models with fewer than two distinct authors comparing them to others still in the group, then rank the largest connected group. We fit all judgments and keep every direct tally available. An unranked model can still have comments. We hold the ranked group fixed and draw ten times as many samples for these three views because so many draws lose a link. Choice is especially sensitive to which authors remain.

## Combined ranking

| Rank | Model | Comparisons | Authors | Threads | Elo | Rank range |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | Gemini 4 Neon | 138 | 104 | 40 | 1934 | 1–3 |
| 2 | GPT-6.3 Astra | 40 | 30 | 4 | 1857 | 1–9 |
| 3 | Gemini 4 Hydrogen | 25 | 19 | 14 | 1851 | 1–10 |
| 4 | Gemini 4 Carbon | 57 | 45 | 25 | 1796 | 2–11 |
| 5 | Claude Opus 5.5 | 330 | 274 | 127 | 1755 | 4–10 |
| 6 | Claude Fable 5 | 54 | 50 | 43 | 1712 | 3–17 |
| 7 | GPT-6 Astra | 40 | 36 | 33 | 1708 | 3–20 |
| 8 | GPT-5.6 Sol | 46 | 38 | 35 | 1667 | 4–26 |
| 9 | Claude Fable 5.2 | 157 | 137 | 66 | 1655 | 7–24 |
| 10 | DeepSeek V4.1 Flash 1017 | 94 | 69 | 40 | 1647 | 6–27 |
| 11 | Qwen3.8 Flash Next | 20 | 15 | 12 | 1634 | 3–32 |
| 12 | Claude Sonnet 5.5 | 68 | 61 | 42 | 1619 | 7–33 |
| 13 | Qwen3.8 Max | 15 | 14 | 9 | 1619 | 3–40 |
| 14 | GPT-6.2 Astra | 106 | 92 | 42 | 1618 | 7–34 |
| 15 | Kimi K3.1 Pro | 33 | 25 | 16 | 1595 | 7–38 |
| 16 | GPT-6.2 Sol | 64 | 60 | 28 | 1591 | 8–40 |
| 17 | Claude Opus 4.5 | 71 | 59 | 54 | 1587 | 7–31 |
| 18 | Kimi K3 | 47 | 32 | 25 | 1580 | 8–39 |
| 19 | Qwen3.7 Max | 11 | 6 | 6 | 1573 | 1–61 |
| 20 | GPT-5.5 | 51 | 47 | 40 | 1568 | 10–36 |
| 21 | DeepSeek V4.1 Flash (Sep) | 35 | 30 | 15 | 1566 | 10–42 |
| 22 | GPT-5.4 | 35 | 34 | 32 | 1549 | 8–40 |
| 23 | Kimi K2.6 | 33 | 24 | 21 | 1545 | 10–43 |
| 24 | Qwen4 35B-A3B | 27 | 24 | 9 | 1544 | 9–49 |
| 25 | DeepSeek V4 Flash | 39 | 32 | 27 | 1541 | 12–42 |
| 26 | Qwen4 Max | 7 | 7 | 6 | 1539 | 2–61 |
| 27 | Claude Opus 4.8 | 47 | 44 | 36 | 1539 | 13–43 |
| 28 | Kimi K2.5 | 29 | 27 | 20 | 1526 | 10–45 |
| 29 | GPT-6 Luna | 39 | 35 | 28 | 1522 | 13–51 |
| 30 | Claude Opus 4 | 30 | 25 | 23 | 1520 | 8–46 |
| 31 | Kimi K2 Thinking | 13 | 9 | 7 | 1517 | 4–56 |
| 32 | Qwen3.5 397B | 9 | 6 | 6 | 1505 | 5–59 |
| 33 | Claude Opus 4.6 | 65 | 61 | 53 | 1499 | 18–42 |
| 34 | DeepSeek V3.2 | 12 | 6 | 9 | 1490 | 1–60 |
| 35 | Claude Opus 5 | 40 | 32 | 29 | 1490 | 17–53 |
| 36 | Kimi K2.7 Code | 17 | 14 | 14 | 1486 | 14–55 |
| 37 | Claude Sonnet 4.5 | 47 | 44 | 35 | 1476 | 17–46 |
| 38 | Gemini 3 Pro | 41 | 38 | 26 | 1470 | 16–48 |
| 39 | GPT-5.2 | 38 | 34 | 28 | 1430 | 20–55 |
| 40 | Claude Sonnet 4 | 53 | 49 | 45 | 1418 | 26–52 |
| 41 | Claude Opus 4.7 | 38 | 33 | 29 | 1403 | 27–58 |
| 42 | DeepSeek V3 | 24 | 22 | 18 | 1395 | 19–58 |
| 43 | Qwen3.8 27B | 43 | 37 | 29 | 1388 | 31–59 |
| 44 | Kimi K2 | 28 | 23 | 18 | 1381 | 25–58 |
| 45 | DeepSeek V4 Pro | 43 | 36 | 31 | 1379 | 32–59 |
| 46 | OpenAI o3 | 41 | 38 | 35 | 1378 | 26–58 |
| 47 | Qwen3.6 35B-A3B | 33 | 28 | 23 | 1376 | 26–60 |
| 48 | DeepSeek V3.1 | 15 | 13 | 9 | 1365 | 21–61 |
| 49 | Qwen3-Coder 480B | 20 | 15 | 12 | 1353 | 19–61 |
| 50 | Gemini 2.5 Pro | 70 | 62 | 47 | 1352 | 36–57 |
| 51 | Qwen3.6 27B | 28 | 25 | 19 | 1342 | 28–62 |
| 52 | OpenAI o1 | 35 | 33 | 27 | 1341 | 32–60 |
| 53 | Claude 3.5 Sonnet | 49 | 43 | 40 | 1337 | 35–59 |
| 54 | DeepSeek R1 | 58 | 47 | 39 | 1334 | 36–59 |
| 55 | Qwen3.5 27B | 13 | 13 | 8 | 1331 | 24–62 |
| 56 | OpenAI o3-mini | 24 | 22 | 15 | 1328 | 29–61 |
| 57 | Claude 3.7 Sonnet | 52 | 46 | 36 | 1311 | 40–60 |
| 58 | GPT-5 | 51 | 46 | 36 | 1279 | 42–62 |
| 59 | Qwen3-Coder-Next | 15 | 12 | 9 | 1260 | 40–62 |
| 60 | GPT-4o | 68 | 64 | 58 | 1246 | 49–62 |
| 61 | Qwen3.5 35B-A3B | 22 | 21 | 13 | 1195 | 49–62 |
| 62 | Qwen3 235B | 9 | 8 | 6 | 1188 | 36–62 |

Seven releases have fewer than 15 comparisons. The explorer marks them as having limited evidence. Qwen4 Max has just seven comparisons and a rank range of 2–61. Its point estimate is particularly uncertain.

## Fable and Opus

Of 75 comparisons, [53 address quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-fable-5.2/claude-opus-5.5). Fable 5.2 leads Opus 5.5 by **26–18**, with nine ties. [22 express a choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference/claude-fable-5.2/claude-opus-5.5). Opus leads **18–4**. Opus also wins all six speed and all [13 cost judgments](https://spoj.github.io/anecdata-arena/llm/#llm/cost/claude-fable-5.2/claude-opus-5.5).

The sets overlap. [One author](https://news.ycombinator.com/item?id=50787676) judged Fable’s work better and chose Opus on cost. Each view counts the relevant judgment once. An unreported reason or mixed experience adds no vote in that view.

## Astra 6.3

Astra ranks second in All and first on quality. The [launch thread](https://news.ycombinator.com/item?id=50857431) supplies 25 of its 40 comparisons and 20 of its 32 quality judgments. Removing that discussion leaves both ranks unchanged, with 12 quality judgments left.

Only two authors expressed a [choice about Astra](https://spoj.github.io/anecdata-arena/llm/#llm/preference/gpt-6.3-astra). [One preferred 6.3 to 6.2](https://news.ycombinator.com/item?id=50867891). [The other stayed with Opus 5.5](https://news.ycombinator.com/item?id=50877600) after a first look at 6.3. Astra ranks 16th among 30 for choice, with a range of 4–28.

[Astra and Neon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra/gemini-4-neon) tied on [web development](https://news.ycombinator.com/item?id=50865734). Two authors favored Astra, one for [reviewing a physics paper](https://news.ycombinator.com/item?id=50869664) and one for [mathematical writing](https://news.ycombinator.com/item?id=50871883). The physics review also supplies the only direct comparison with Carbon.

The author of a [game port](https://news.ycombinator.com/item?id=50865282) reported progress with Astra after both Fable and Opus failed. In [another test](https://news.ycombinator.com/item?id=50864237) Astra stopped early and Fable was still running. The original verdict credited Fable’s persistence. The separate judgments leave the result open.

## Price and wait scenarios

We use the combined quality estimates for the 11 models with [price and speed assumptions](history/models.json). The [scenario CSV](outputs/scenarios.csv) asks what would happen if each doubling of output cost **or** generation time offset a 50-point quality lead. We chose 50 Elo as an illustration. The scenarios apply one penalty at a time and recenter each set of scores at 1,500. Both examples put Hydrogen first. Neither changes the rankings or the comments in the explorer.

For 1,000 baseline output tokens, the assumed dollar cost equals the output price per million times relative response length divided by 1,000. Seconds equal 1,000 times relative response length divided by tokens per second. The [input assumptions](history/models.json) use list prices and estimated response lengths and speeds. For example, Astra 6.3 uses 1.55 times the baseline length and an estimated 55 tokens per second.

The [earlier model](https://github.com/spoj/anecdata-arena/blob/07d85bf/llm/outputs/arena_results.json) inferred penalties of about 101 Elo per doubling of price and 397 per doubling of wait from 121 comparisons originally tagged for cost or speed. Those are exploratory estimates from people who chose to discuss these issues. They do not establish how much users generally value money or time.

Billing and output length can even reverse a comparison. [One practitioner](https://news.ycombinator.com/item?id=49900406) reported $0.11 per task for Opus and $0.21 for Sonnet. The output-only assumptions would instead make Opus 2.4 times as expensive. The cost view records that practitioner’s result.

## Reproducing the fits

[Build and verify](../README.md#reproduce) from the [combined table](data/pairs_hn.jsonl) and [archived comments](evidence/hn_raw.jsonl). All uses a ridge penalty of 0.02, quality 0.05 and the three smaller views 0.08. Each fit applies the author cap after selecting its judgments. The original `axis` field describes why a verdict was selected. Both All and Quality include release gap counts and resampled score differences for the timeline. In the JSON, `observed` is All, `fits` holds the four questions, and `scenarios` holds the hypothetical scores.
