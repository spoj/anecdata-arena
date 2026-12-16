# Language models

[Explore the comparisons](https://spoj.github.io/anecdata-arena/llm/) · [Labeling guide](data/README.md) · [Data](data/pairs_hn.jsonl) · [Judgments](data/judgments.jsonl) · [Evidence](evidence/hn_raw.jsonl) · [CSV](outputs/arena_leaderboard.csv) · [Full results](outputs/arena_results.json)

**Gemini 4 Neon leads overall, followed by DeepSeek V4.1 Flash 1214. On [quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality), Gemini 4 Carbon and GPT-6.3 Astra are less than one Elo apart.** Carbon leads 2,000.35 to 1,999.47. The middle 95% of resampled gaps runs from Astra ahead by 206 to Carbon ahead by 200. Astra finished first in 38% of comparable author resamples and Carbon in 32%. The [only direct comparison](https://news.ycombinator.com/item?id=50869664) favored Astra.

The [main ranking](https://spoj.github.io/anecdata-arena/llm/#llm/all) covers **1,526 comparisons from 1,256 comments** by 945 authors in 585 discussions. All 63 releases appear in both All and Quality. The [timeline](https://spoj.github.io/anecdata-arena/llm/#llm/all/time) plots the same scores by release date. [Read about the release gaps](history/README.md) or [browse the 352 comparisons at least 90 days apart](https://spoj.github.io/anecdata-arena/llm/#llm/all/gap/long).

## Follow a model family

Select a family to see its releases newest first. Each keeps its rank across the full field. The comments include every opponent. Select a model and then an opponent to read just their direct comparisons.

| Family | Releases | Comparisons | Between family members | Latest covered |
| --- | ---: | ---: | ---: | --- |
| [Qwen](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/qwen) | 14 | 205 | 73 | Qwen4 Max and Qwen4 35B-A3B |
| [DeepSeek](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/deepseek) | 9 | 305 | 61 | V4.1 Flash 1017 and V4.1 Flash 1214 |
| [Kimi](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/kimi) | 7 | 179 | 25 | K3 and K3.1 Pro |

A comparison between families appears in both counts and contributes one verdict to All. [Qwen4 35B vs Qwen3.8 27B](https://spoj.github.io/anecdata-arena/llm/#llm/all/qwen4-35b/qwen3.8-27b) is 6–4 in All. On [quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/qwen4-35b/qwen3.8-27b) it is 4–3 with one tie. [One author](https://news.ycombinator.com/item?id=50879686) found both adequate for work and preferred the speed of the 35B on their hardware.

## What counts?

The December 16, 2026 evening update adds seven comparisons from five comments. Three came from December 16 comments. We found four more when we reread comments from December 14–15. A comment can compare two different pairs. We count each pair once in All, then average repeated votes by the same author on the same pair. This leaves 1,506 votes.

We reviewed 1,100 comparisons for all four questions, including 57 earlier comparisons we revisited. The other 426 cover quality alone. Removing 204 comparisons without a quality judgment and 25 with mixed results leaves **1,297** for Quality. Each filter uses only its own [judgments](data/README.md).

| View | Comparisons | Authors | Ranked | Leader | Leader’s range | First | Usable resamples |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| [All](https://spoj.github.io/anecdata-arena/llm/#llm/all) | 1,526 | 945 | 63 | Gemini 4 Neon | 1–4 | 40% | 1,984 / 2,000 |
| [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality) | 1,297 | 832 | 63 | Gemini 4 Carbon | 1–5 | 32% | 1,939 / 2,000 |
| [Choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference) | 236 | 188 | 33 | Gemini 4 Neon | 1–3 | 83% | 2,557 / 20,000 |
| [Speed](https://spoj.github.io/anecdata-arena/llm/#llm/speed) | 157 | 126 | 26 | Gemini 4 Neon | 1–6 | 57% | 8,794 / 20,000 |
| [Cost](https://spoj.github.io/anecdata-arena/llm/#llm/cost) | 219 | 163 | 40 | DeepSeek V4 Flash | 1–2 | 89% | 2,706 / 20,000 |

The last column counts [author resamples](../README.md#how-it-works) that could rank the same group. The range covers the middle 95% of those ranks. **First** shows how often the leader placed first in those runs.

For Choice, Speed and Cost some comparisons connect only a handful of models. We repeatedly remove models with fewer than two distinct authors comparing them to others still in the group, then rank the largest connected group. We fit all judgments and keep every direct tally available. An unranked model can still have comments. We hold the ranked group fixed and draw ten times as many samples for these three views because so many draws lose a link. Choice is especially sensitive to which authors remain.

## Combined ranking

| Rank | Model | Comparisons | Authors | Threads | Elo | Rank range |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | Gemini 4 Neon | 147 | 111 | 44 | 1944 | 1–4 |
| 2 | DeepSeek V4.1 Flash 1214 | 22 | 16 | 3 | 1912 | 1–7 |
| 3 | Gemini 4 Hydrogen | 28 | 22 | 15 | 1871 | 1–9 |
| 4 | GPT-6.3 Astra | 60 | 45 | 11 | 1855 | 1–8 |
| 5 | Gemini 4 Carbon | 59 | 47 | 26 | 1813 | 2–10 |
| 6 | Claude Opus 5.5 | 353 | 295 | 135 | 1764 | 4–10 |
| 7 | GPT-6 Astra | 40 | 36 | 33 | 1708 | 4–21 |
| 8 | Claude Fable 5 | 54 | 50 | 43 | 1705 | 4–19 |
| 9 | Claude Fable 5.2 | 167 | 146 | 70 | 1672 | 7–21 |
| 10 | GPT-5.6 Sol | 47 | 38 | 36 | 1657 | 6–27 |
| 11 | Claude Sonnet 5.5 | 75 | 67 | 44 | 1641 | 8–28 |
| 12 | Qwen3.8 Flash Next | 20 | 15 | 12 | 1640 | 4–31 |
| 13 | GPT-6.2 Astra | 115 | 99 | 47 | 1627 | 8–31 |
| 14 | Kimi K3.1 Pro | 36 | 28 | 18 | 1617 | 8–33 |
| 15 | Qwen3.8 Max | 15 | 14 | 9 | 1616 | 4–43 |
| 16 | DeepSeek V4.1 Flash 1017 | 116 | 86 | 42 | 1615 | 9–30 |
| 17 | GPT-6.2 Sol | 65 | 60 | 29 | 1604 | 9–37 |
| 18 | Kimi K3 | 48 | 33 | 26 | 1583 | 9–37 |
| 19 | Qwen4 35B-A3B | 30 | 27 | 12 | 1579 | 8–41 |
| 20 | Qwen3.7 Max | 11 | 6 | 6 | 1564 | 1–62 |
| 21 | Claude Opus 4.5 | 74 | 62 | 57 | 1560 | 10–34 |
| 22 | GPT-5.5 | 52 | 48 | 41 | 1555 | 12–37 |
| 23 | DeepSeek V4.1 Flash (Sep) | 37 | 32 | 16 | 1552 | 11–44 |
| 24 | GPT-5.4 | 35 | 34 | 32 | 1536 | 11–42 |
| 25 | Qwen4 Max | 8 | 8 | 7 | 1535 | 4–62 |
| 26 | Kimi K2.6 | 33 | 24 | 21 | 1534 | 12–44 |
| 27 | Claude Opus 4.8 | 47 | 44 | 36 | 1531 | 15–43 |
| 28 | DeepSeek V4 Flash | 39 | 32 | 27 | 1529 | 13–45 |
| 29 | GPT-6 Luna | 42 | 37 | 29 | 1522 | 15–49 |
| 30 | Kimi K2.5 | 29 | 27 | 20 | 1511 | 12–47 |
| 31 | Claude Opus 4 | 30 | 25 | 23 | 1503 | 10–48 |
| 32 | Kimi K2 Thinking | 13 | 9 | 7 | 1501 | 7–58 |
| 33 | Qwen3.5 397B | 9 | 6 | 6 | 1491 | 6–61 |
| 34 | Claude Opus 4.6 | 66 | 62 | 54 | 1484 | 21–44 |
| 35 | Claude Opus 5 | 41 | 33 | 30 | 1481 | 18–54 |
| 36 | Kimi K2.7 Code | 17 | 14 | 14 | 1477 | 14–56 |
| 37 | DeepSeek V3.2 | 12 | 6 | 9 | 1473 | 1–62 |
| 38 | Claude Sonnet 4.5 | 47 | 44 | 35 | 1461 | 21–49 |
| 39 | Gemini 3 Pro | 41 | 38 | 26 | 1452 | 20–51 |
| 40 | GPT-5.2 | 38 | 34 | 28 | 1412 | 24–58 |
| 41 | Claude Sonnet 4 | 53 | 49 | 45 | 1402 | 27–54 |
| 42 | Claude Opus 4.7 | 38 | 33 | 29 | 1393 | 28–59 |
| 43 | Qwen3.6 35B-A3B | 34 | 29 | 24 | 1389 | 25–60 |
| 44 | Qwen3.8 27B | 44 | 38 | 29 | 1385 | 31–60 |
| 45 | DeepSeek V3 | 24 | 22 | 18 | 1379 | 22–60 |
| 46 | DeepSeek V4 Pro | 43 | 36 | 31 | 1367 | 33–61 |
| 47 | Kimi K2 | 28 | 23 | 18 | 1366 | 27–60 |
| 48 | OpenAI o3 | 41 | 38 | 35 | 1362 | 29–59 |
| 49 | DeepSeek V3.1 | 15 | 13 | 9 | 1349 | 24–62 |
| 50 | Qwen3.6 27B | 28 | 25 | 19 | 1340 | 30–62 |
| 51 | Qwen3-Coder 480B | 20 | 15 | 12 | 1336 | 20–62 |
| 52 | Gemini 2.5 Pro | 70 | 62 | 47 | 1336 | 38–59 |
| 53 | Qwen3.5 27B | 13 | 13 | 8 | 1333 | 23–63 |
| 54 | OpenAI o1 | 35 | 33 | 27 | 1324 | 34–61 |
| 55 | Claude 3.5 Sonnet | 49 | 43 | 40 | 1321 | 37–60 |
| 56 | DeepSeek R1 | 58 | 47 | 39 | 1317 | 38–60 |
| 57 | OpenAI o3-mini | 24 | 22 | 15 | 1312 | 31–62 |
| 58 | Claude 3.7 Sonnet | 52 | 46 | 36 | 1295 | 41–61 |
| 59 | GPT-5 | 51 | 46 | 36 | 1263 | 44–63 |
| 60 | Qwen3-Coder-Next | 15 | 12 | 9 | 1254 | 40–63 |
| 61 | GPT-4o | 68 | 64 | 58 | 1229 | 51–63 |
| 62 | Qwen3.5 35B-A3B | 22 | 21 | 13 | 1191 | 50–63 |
| 63 | Qwen3 235B | 9 | 8 | 6 | 1172 | 38–63 |

Seven releases have fewer than 15 comparisons. The explorer marks them as having limited evidence. Qwen4 Max has just 8 comparisons and a rank range of 4–62. Its point estimate is particularly uncertain.

## Fable and Opus

All five authors who compared [Opus 5.5 with Opus 5](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-opus-5.5/claude-opus-5) on quality favored 5.5. The [latest comment](https://news.ycombinator.com/item?id=50917334) describes a jump in capability. A [different author](https://news.ycombinator.com/item?id=50890757) used the most tokens with GPT-5.5 but chose Opus 5.5 as their model of the year. That counts toward choice alone.

Of 75 comparisons, [53 address quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-fable-5.2/claude-opus-5.5). Fable 5.2 leads Opus 5.5 by **26–18**, with nine ties. [22 express a choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference/claude-fable-5.2/claude-opus-5.5). Opus leads **18–4**. Opus also wins all six speed and all [13 cost judgments](https://spoj.github.io/anecdata-arena/llm/#llm/cost/claude-fable-5.2/claude-opus-5.5).

The sets overlap. [One author](https://news.ycombinator.com/item?id=50787676) judged Fable’s work better and chose Opus on cost. Each view counts the relevant judgment once. An unreported reason or mixed experience adds no vote in that view.

## Astra 6.3

Astra ranks fourth overall and second on quality. The [launch discussion](https://news.ycombinator.com/item?id=50857431) supplies 25 of its 60 comparisons and 20 of its 51 quality judgments. Removing that discussion leaves Astra fourth overall and third on quality. Removing the [3D discussion](https://news.ycombinator.com/item?id=50899404) instead puts it third overall and first on quality.

Astra 6.3 leads [Astra 6.2 by 16–2 on quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra/gpt-6.2-astra). One [game developer](https://news.ycombinator.com/item?id=50908138) got better 3D results with fewer tokens. The [RadAIBench author](https://news.ycombinator.com/item?id=50917778) ranked Astra 6.3 first on full CT reports. In [that test](https://radaibench.org/articles/why-impressive-radiology-ai-scores-fall-apart-on-real-ct-reports/), the automated judge, Opus 5.5, found no major errors in 13 of 70 reports from Astra 6.3, eight from Fable 5.2 and seven from Astra 6.2. We counted two comparisons from this one author, pairing the winner with each of the next two finishers.

Five people compared [two simulations of a car crash](https://news.ycombinator.com/item?id=50901134). The creator and [one viewer](https://news.ycombinator.com/item?id=50901461) favored Astra 6.3. Three others gave Fable 5.2 the edge for [following the prompt](https://news.ycombinator.com/item?id=50902090), [humor](https://news.ycombinator.com/item?id=50906865) or [physics](https://news.ycombinator.com/item?id=50909740). In the same thread, [one developer](https://news.ycombinator.com/item?id=50902308) said Opus 5.5 and Qwen4 35B found two reproducible bugs that Astra missed. Astra caught one on a second try.

Three authors expressed a [choice about Astra](https://spoj.github.io/anecdata-arena/llm/#llm/preference/gpt-6.3-astra). One [preferred 6.3 to 6.2](https://news.ycombinator.com/item?id=50867891), another [stayed with Opus 5.5](https://news.ycombinator.com/item?id=50877600) and the third [would take $200 of Astra 6.3 over $800 of Sol 5.6](https://news.ycombinator.com/item?id=50912181). Astra ranks 13th among 33 for choice, with a range of 3–28.

[Astra and Neon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra/gemini-4-neon) tied on [web development](https://news.ycombinator.com/item?id=50865734). Three authors favored Astra. Two cited [reviewing a physics paper](https://news.ycombinator.com/item?id=50869664) and [mathematical writing](https://news.ycombinator.com/item?id=50871883). The [third](https://news.ycombinator.com/item?id=50885132) could delegate more work with each step from Opus 5.5 to Neon to Astra 6.3. The physics review also supplies the only direct comparison with Carbon.

The author of a [game port](https://news.ycombinator.com/item?id=50865282) reported progress with Astra after both Fable and Opus failed. In [another test](https://news.ycombinator.com/item?id=50864237) Astra stopped early and Fable was still running. The original verdict credited Fable’s persistence. The separate judgments leave the result open.

## DeepSeek V4.1 Flash 1214

[Flash 1214](https://spoj.github.io/anecdata-arena/llm/#llm/all/deepseek-v4.1-flash-1214) ranks second overall (range 1–7) and fifth on [quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4.1-flash-1214) (range 1–13). Its 22 comparisons come from 16 authors across three discussions. The [launch thread](https://news.ycombinator.com/item?id=50889013) supplies 12 of 17 quality judgments. Leaving that thread out puts 1214 first on quality with only five judgments left.

All six comparisons from December 15 favor 1214. Two authors rated it above 1017 for [interaction](https://news.ycombinator.com/item?id=50903351) and [drawing](https://news.ycombinator.com/item?id=50903939), bringing the [direct tally](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4.1-flash-1214/deepseek-v4.1-flash-1017) to **8–0** on quality and 9–0 overall. [One programmer](https://news.ycombinator.com/item?id=50907898) rated it above both Kimi K3.1 Pro and Qwen4 Max for coding. The other two comparisons concern [API cost relative to Neon](https://news.ycombinator.com/item?id=50901847) and [choosing Flash for tasks that might challenge Qwen4 35B](https://news.ycombinator.com/item?id=50900842).

The [two direct comparisons with Neon](https://spoj.github.io/anecdata-arena/llm/#llm/all/deepseek-v4.1-flash-1214/gemini-4-neon) split 1–1. One author could afford to use Flash through the API but needed a subscription for Neon. The other rated [Neon’s figures](https://news.ycombinator.com/item?id=50896933) higher. In other tests, Flash [tied Astra 6.3 on code analysis](https://news.ycombinator.com/item?id=50889518) while running faster and costing less, [placed between Opus 5.5 and Hydrogen](https://news.ycombinator.com/item?id=50894816) on a private benchmark and [trailed Sonnet and Hydrogen](https://news.ycombinator.com/item?id=50890085) on a long story.

## Price and wait scenarios

We use the combined quality estimates for the 11 models with [price and speed assumptions](history/models.json). The [scenario CSV](outputs/scenarios.csv) asks what would happen if each doubling of output cost **or** generation time offset a 50-point quality lead. We chose 50 Elo as an illustration. The scenarios apply one penalty at a time and recenter each set of scores at 1,500. Hydrogen leads both examples, edging Neon by 3.7 Elo in the wait example. Neither changes the rankings or the comments in the explorer.

For 1,000 baseline output tokens, the assumed dollar cost equals the output price per million times relative response length divided by 1,000. Seconds equal 1,000 times relative response length divided by tokens per second. The [input assumptions](history/models.json) use list prices and estimated response lengths and speeds. For example, Astra 6.3 uses 1.55 times the baseline length and an estimated 55 tokens per second.

The [earlier model](https://github.com/spoj/anecdata-arena/blob/07d85bf/llm/outputs/arena_results.json) inferred penalties of about 101 Elo per doubling of price and 397 per doubling of wait from 121 comparisons originally tagged for cost or speed. Those are exploratory estimates from people who chose to discuss these issues. They do not establish how much users generally value money or time.

Billing and output length can even reverse a comparison. [One practitioner](https://news.ycombinator.com/item?id=49900406) reported $0.11 per task for Opus and $0.21 for Sonnet. The output-only assumptions would instead make Opus 2.4 times as expensive. The cost view records that practitioner’s result.

## Reproducing the fits

[Build and verify](../README.md#reproduce) from the [combined table](data/pairs_hn.jsonl) and [archived comments](evidence/hn_raw.jsonl). All uses a ridge penalty of 0.02, quality 0.05 and the three smaller views 0.08. Each fit applies the author cap after selecting its judgments. The original `axis` field describes why a verdict was selected. Both All and Quality include release gap counts and resampled score differences for the timeline. In the JSON, `observed` is All, `fits` holds the four questions, and `scenarios` holds the hypothetical scores.
