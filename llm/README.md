# Language models

[Explore the comparisons](https://spoj.github.io/anecdata-arena/llm/) · [Labeling guide](data/README.md) · [Data](data/pairs_hn.jsonl) · [Judgments](data/judgments.jsonl) · [Evidence](evidence/hn_raw.jsonl) · [CSV](outputs/arena_leaderboard.csv) · [Full results](outputs/arena_results.json)

**Gemini 4 Neon leads the combined ranking. GPT-6.3 Astra ranks second overall and first on quality.** Astra stays first on quality when we remove any one discussion.

The [main ranking](https://spoj.github.io/anecdata-arena/llm/#llm/all) covers **1,494 comparisons from 1,230 comments** by 925 authors in 577 discussions. All 63 releases appear in both All and Quality. The [timeline](https://spoj.github.io/anecdata-arena/llm/#llm/all/time) plots the same scores by release date. [Read about the release gaps](history/README.md) or [browse the 347 comparisons at least 90 days apart](https://spoj.github.io/anecdata-arena/llm/#llm/all/gap/long).

## Follow a model family

Select a family to see its releases newest first. Each keeps its rank across the full field. The comments include every opponent. Select a model and then an opponent to read just their direct comparisons.

| Family | Releases | Comparisons | Between family members | Latest covered |
| --- | ---: | ---: | ---: | --- |
| [Qwen](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/qwen) | 14 | 200 | 72 | Qwen4 Max and Qwen4 35B-A3B |
| [DeepSeek](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/deepseek) | 9 | 299 | 59 | V4.1 Flash 1017 and V4.1 Flash 1214 |
| [Kimi](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/kimi) | 7 | 178 | 25 | K3 and K3.1 Pro |

A comparison between families appears in both counts and contributes one verdict to All. [Qwen4 35B vs Qwen3.8 27B](https://spoj.github.io/anecdata-arena/llm/#llm/all/qwen4-35b/qwen3.8-27b) is 6–4 in All. On [quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/qwen4-35b/qwen3.8-27b) it is 4–3 with one tie. [One author](https://news.ycombinator.com/item?id=50879686) found both adequate for work and preferred the speed of the 35B on their hardware.

## What counts?

The December 15, 2026 snapshot keeps all 1,451 earlier comparisons and adds 43 from December 14–15, including the debut of DeepSeek V4.1 Flash 1214. A comment can compare two different pairs. We count each pair once in All, then average repeated votes by the same author on the same pair. This leaves 1,476 votes.

We reviewed 1,068 comparisons for all four questions, including 57 earlier comparisons we revisited. The other 426 cover quality alone. Removing 198 comparisons without a quality judgment and 25 with mixed results leaves **1,271** for Quality. Each filter uses only its own [judgments](data/README.md).

| View | Comparisons | Authors | Ranked | Leader | Leader’s range | First | Usable resamples |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| [All](https://spoj.github.io/anecdata-arena/llm/#llm/all) | 1,494 | 925 | 63 | Gemini 4 Neon | 1–4 | 48% | 1,981 / 2,000 |
| [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality) | 1,271 | 817 | 63 | GPT-6.3 Astra | 1–4 | 62% | 1,925 / 2,000 |
| [Choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference) | 229 | 181 | 30 | Gemini 4 Neon | 1–5 | 69% | 1,279 / 20,000 |
| [Speed](https://spoj.github.io/anecdata-arena/llm/#llm/speed) | 152 | 124 | 26 | Gemini 4 Neon | 1–6 | 57% | 8,695 / 20,000 |
| [Cost](https://spoj.github.io/anecdata-arena/llm/#llm/cost) | 212 | 158 | 40 | DeepSeek V4 Flash | 1–2 | 90% | 2,670 / 20,000 |

The last column counts [author resamples](../README.md#how-it-works) that could rank the same group. The range covers the middle 95% of those ranks. **First** shows how often the leader placed first in those runs.

For Choice, Speed and Cost some comparisons connect only a handful of models. We repeatedly remove models with fewer than two distinct authors comparing them to others still in the group, then rank the largest connected group. We fit all judgments and keep every direct tally available. An unranked model can still have comments. We hold the ranked group fixed and draw ten times as many samples for these three views because so many draws lose a link. Choice is especially sensitive to which authors remain.

## Combined ranking

| Rank | Model | Comparisons | Authors | Threads | Elo | Rank range |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | Gemini 4 Neon | 143 | 108 | 43 | 1945 | 1–4 |
| 2 | GPT-6.3 Astra | 44 | 34 | 7 | 1873 | 1–8 |
| 3 | Gemini 4 Hydrogen | 28 | 22 | 15 | 1863 | 1–9 |
| 4 | DeepSeek V4.1 Flash 1214 | 16 | 11 | 2 | 1835 | 1–12 |
| 5 | Gemini 4 Carbon | 59 | 47 | 26 | 1810 | 2–10 |
| 6 | Claude Opus 5.5 | 344 | 286 | 132 | 1761 | 4–10 |
| 7 | GPT-6 Astra | 40 | 36 | 33 | 1710 | 4–21 |
| 8 | Claude Fable 5 | 54 | 50 | 43 | 1710 | 3–19 |
| 9 | Claude Fable 5.2 | 160 | 140 | 68 | 1665 | 7–22 |
| 10 | GPT-5.6 Sol | 46 | 38 | 35 | 1665 | 5–25 |
| 11 | Claude Sonnet 5.5 | 75 | 67 | 44 | 1638 | 7–28 |
| 12 | Qwen3.8 Flash Next | 20 | 15 | 12 | 1631 | 5–31 |
| 13 | GPT-6.2 Astra | 107 | 93 | 43 | 1625 | 8–33 |
| 14 | Kimi K3.1 Pro | 35 | 27 | 17 | 1620 | 8–32 |
| 15 | Qwen3.8 Max | 15 | 14 | 9 | 1619 | 4–43 |
| 16 | DeepSeek V4.1 Flash 1017 | 114 | 84 | 42 | 1612 | 10–31 |
| 17 | GPT-6.2 Sol | 65 | 60 | 29 | 1603 | 8–37 |
| 18 | Kimi K3 | 48 | 33 | 26 | 1586 | 9–37 |
| 19 | Claude Opus 4.5 | 73 | 61 | 56 | 1569 | 10–33 |
| 20 | Qwen3.7 Max | 11 | 6 | 6 | 1568 | 1–62 |
| 21 | GPT-5.5 | 51 | 47 | 40 | 1562 | 11–36 |
| 22 | DeepSeek V4.1 Flash (Sep) | 37 | 32 | 16 | 1549 | 12–43 |
| 23 | GPT-5.4 | 35 | 34 | 32 | 1541 | 10–40 |
| 24 | Qwen4 Max | 7 | 7 | 6 | 1540 | 3–62 |
| 25 | Qwen4 35B-A3B | 27 | 24 | 9 | 1539 | 10–47 |
| 26 | Kimi K2.6 | 33 | 24 | 21 | 1538 | 12–43 |
| 27 | Claude Opus 4.8 | 47 | 44 | 36 | 1535 | 14–43 |
| 28 | DeepSeek V4 Flash | 39 | 32 | 27 | 1528 | 14–45 |
| 29 | GPT-6 Luna | 42 | 37 | 29 | 1518 | 15–50 |
| 30 | Kimi K2.5 | 29 | 27 | 20 | 1515 | 12–45 |
| 31 | Claude Opus 4 | 30 | 25 | 23 | 1508 | 10–46 |
| 32 | Kimi K2 Thinking | 13 | 9 | 7 | 1505 | 7–59 |
| 33 | Qwen3.5 397B | 9 | 6 | 6 | 1494 | 7–60 |
| 34 | Claude Opus 4.6 | 65 | 61 | 53 | 1489 | 20–43 |
| 35 | Claude Opus 5 | 40 | 32 | 29 | 1487 | 18–53 |
| 36 | Kimi K2.7 Code | 17 | 14 | 14 | 1481 | 14–56 |
| 37 | DeepSeek V3.2 | 12 | 6 | 9 | 1478 | 1–61 |
| 38 | Claude Sonnet 4.5 | 47 | 44 | 35 | 1466 | 21–47 |
| 39 | Gemini 3 Pro | 41 | 38 | 26 | 1458 | 20–50 |
| 40 | GPT-5.2 | 38 | 34 | 28 | 1418 | 23–57 |
| 41 | Claude Sonnet 4 | 53 | 49 | 45 | 1406 | 28–53 |
| 42 | Claude Opus 4.7 | 38 | 33 | 29 | 1395 | 29–59 |
| 43 | DeepSeek V3 | 24 | 22 | 18 | 1384 | 22–59 |
| 44 | Qwen3.8 27B | 43 | 37 | 29 | 1382 | 31–60 |
| 45 | Kimi K2 | 28 | 23 | 18 | 1370 | 27–60 |
| 46 | DeepSeek V4 Pro | 43 | 36 | 31 | 1369 | 33–61 |
| 47 | Qwen3.6 35B-A3B | 33 | 28 | 23 | 1369 | 27–61 |
| 48 | OpenAI o3 | 41 | 38 | 35 | 1367 | 27–59 |
| 49 | DeepSeek V3.1 | 15 | 13 | 9 | 1354 | 23–61 |
| 50 | Qwen3-Coder 480B | 20 | 15 | 12 | 1341 | 21–62 |
| 51 | Gemini 2.5 Pro | 70 | 62 | 47 | 1341 | 38–59 |
| 52 | Qwen3.6 27B | 28 | 25 | 19 | 1334 | 30–62 |
| 53 | OpenAI o1 | 35 | 33 | 27 | 1329 | 32–60 |
| 54 | Claude 3.5 Sonnet | 49 | 43 | 40 | 1326 | 37–60 |
| 55 | Qwen3.5 27B | 13 | 13 | 8 | 1322 | 24–63 |
| 56 | DeepSeek R1 | 58 | 47 | 39 | 1322 | 38–60 |
| 57 | OpenAI o3-mini | 24 | 22 | 15 | 1316 | 32–62 |
| 58 | Claude 3.7 Sonnet | 52 | 46 | 36 | 1300 | 41–61 |
| 59 | GPT-5 | 51 | 46 | 36 | 1268 | 43–63 |
| 60 | Qwen3-Coder-Next | 15 | 12 | 9 | 1251 | 41–63 |
| 61 | GPT-4o | 68 | 64 | 58 | 1234 | 51–63 |
| 62 | Qwen3.5 35B-A3B | 22 | 21 | 13 | 1186 | 51–63 |
| 63 | Qwen3 235B | 9 | 8 | 6 | 1177 | 37–63 |

Seven releases have fewer than 15 comparisons. The explorer marks them as having limited evidence. Qwen4 Max has just 7 comparisons and a rank range of 3–62. Its point estimate is particularly uncertain.

## Fable and Opus

Of 75 comparisons, [53 address quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-fable-5.2/claude-opus-5.5). Fable 5.2 leads Opus 5.5 by **26–18**, with nine ties. [22 express a choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference/claude-fable-5.2/claude-opus-5.5). Opus leads **18–4**. Opus also wins all six speed and all [13 cost judgments](https://spoj.github.io/anecdata-arena/llm/#llm/cost/claude-fable-5.2/claude-opus-5.5).

The sets overlap. [One author](https://news.ycombinator.com/item?id=50787676) judged Fable’s work better and chose Opus on cost. Each view counts the relevant judgment once. An unreported reason or mixed experience adds no vote in that view.

## Astra 6.3

Astra ranks second in All and first on quality. The [launch thread](https://news.ycombinator.com/item?id=50857431) supplies 25 of its 44 comparisons and 20 of its 36 quality judgments. Removing that discussion leaves both ranks unchanged, with 16 quality judgments left.

Only two authors expressed a [choice about Astra](https://spoj.github.io/anecdata-arena/llm/#llm/preference/gpt-6.3-astra). [One preferred 6.3 to 6.2](https://news.ycombinator.com/item?id=50867891). [The other stayed with Opus 5.5](https://news.ycombinator.com/item?id=50877600) after a first look at 6.3. Astra ranks 16th among 30 for choice, with a range of 4–28.

[Astra and Neon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra/gemini-4-neon) tied on [web development](https://news.ycombinator.com/item?id=50865734). Two authors favored Astra, one for [reviewing a physics paper](https://news.ycombinator.com/item?id=50869664) and one for [mathematical writing](https://news.ycombinator.com/item?id=50871883). The physics review also supplies the only direct comparison with Carbon.

The author of a [game port](https://news.ycombinator.com/item?id=50865282) reported progress with Astra after both Fable and Opus failed. In [another test](https://news.ycombinator.com/item?id=50864237) Astra stopped early and Fable was still running. The original verdict credited Fable’s persistence. The separate judgments leave the result open.

## DeepSeek V4.1 Flash 1214

Released December 14, [DeepSeek V4.1 Flash 1214](https://spoj.github.io/anecdata-arena/llm/#llm/all/deepseek-v4.1-flash-1214) enters at fourth overall (range 1–12) and fifth on [quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4.1-flash-1214) (range 1–19). Early evidence is concentrated in two launch-day threads: 16 comparisons from 11 authors overall, including 13 quality judgments from 10 authors.

Direct comparisons with [V4.1 Flash 1017](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4.1-flash-1214/deepseek-v4.1-flash-1017) favor 1214 by **6–0** on quality (7–0 in All). Against frontier models, early tests are mixed: a [code analysis trial](https://news.ycombinator.com/item?id=50889518) tied Astra 6.3 on quality while rating 1214 faster and cheaper, a [private benchmark](https://news.ycombinator.com/item?id=50894816) placed 1214 above Hydrogen and just below Opus 5.5, a [medicinal chemistry test](https://news.ycombinator.com/item?id=50896933) gave Neon a slight edge on figures, and a [long-story reading test](https://news.ycombinator.com/item?id=50890085) favored both Sonnet and Hydrogen.

## Price and wait scenarios

We use the combined quality estimates for the 11 models with [price and speed assumptions](history/models.json). The [scenario CSV](outputs/scenarios.csv) asks what would happen if each doubling of output cost **or** generation time offset a 50-point quality lead. We chose 50 Elo as an illustration. The scenarios apply one penalty at a time and recenter each set of scores at 1,500. The price example puts Hydrogen first; the wait example puts GPT-6.3 Astra first. Neither changes the rankings or the comments in the explorer.

For 1,000 baseline output tokens, the assumed dollar cost equals the output price per million times relative response length divided by 1,000. Seconds equal 1,000 times relative response length divided by tokens per second. The [input assumptions](history/models.json) use list prices and estimated response lengths and speeds. For example, Astra 6.3 uses 1.55 times the baseline length and an estimated 55 tokens per second.

The [earlier model](https://github.com/spoj/anecdata-arena/blob/07d85bf/llm/outputs/arena_results.json) inferred penalties of about 101 Elo per doubling of price and 397 per doubling of wait from 121 comparisons originally tagged for cost or speed. Those are exploratory estimates from people who chose to discuss these issues. They do not establish how much users generally value money or time.

Billing and output length can even reverse a comparison. [One practitioner](https://news.ycombinator.com/item?id=49900406) reported $0.11 per task for Opus and $0.21 for Sonnet. The output-only assumptions would instead make Opus 2.4 times as expensive. The cost view records that practitioner’s result.

## Reproducing the fits

[Build and verify](../README.md#reproduce) from the [combined table](data/pairs_hn.jsonl) and [archived comments](evidence/hn_raw.jsonl). All uses a ridge penalty of 0.02, quality 0.05 and the three smaller views 0.08. Each fit applies the author cap after selecting its judgments. The original `axis` field describes why a verdict was selected. Both All and Quality include release gap counts and resampled score differences for the timeline. In the JSON, `observed` is All, `fits` holds the four questions, and `scenarios` holds the hypothetical scores.
