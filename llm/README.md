# Language models

[Explore the comparisons](https://spoj.github.io/anecdata-arena/llm/) · [Labeling guide](data/README.md) · [Data](data/pairs_hn.jsonl) · [Judgments](data/judgments.jsonl) · [Evidence](evidence/hn_raw.jsonl) · [CSV](outputs/arena_leaderboard.csv) · [Full results](outputs/arena_results.json)

**[Gemini Helium](https://spoj.github.io/anecdata-arena/llm/#llm/all/gemini-helium) ranks first overall, but all 10 comparisons come from [one discussion](https://news.ycombinator.com/item?id=50953587).** Eight authors supplied those comparisons. [Gemini 4 Neon](https://spoj.github.io/anecdata-arena/llm/#llm/all/gemini-4-neon) ranks second on 167 comparisons across 51 discussions. Helium leads Neon by 80 Elo, but the middle 95% of differences when we resampled authors runs from Neon ahead by 182 to Helium ahead by 630. Remove the launch discussion and Helium drops out entirely. Neon leads the remaining 64 models.

**[Gemini 4 Carbon leads on quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality)**, followed by Helium, Neon and GPT-6.3 Astra. Carbon has 46 quality comparisons from 37 authors. Helium has four from two authors. Helium’s quality rank range is 1–22.

The [main ranking](https://spoj.github.io/anecdata-arena/llm/#llm/all) covers **1,589 comparisons from 1,305 comments** by 975 authors in 598 discussions. All 65 releases appear in both All and Quality. The [timeline](https://spoj.github.io/anecdata-arena/llm/#llm/all/time) plots the same scores by release date. [Read about the release gaps](history/README.md) or [browse the 357 comparisons at least 90 days apart](https://spoj.github.io/anecdata-arena/llm/#llm/all/gap/long).

## Follow a model family

Select a family to see its releases newest first. Each keeps its rank across the full field. The comments include every opponent. Select a model and then an opponent to read just their direct comparisons.

| Family | Releases | Comparisons | Between family members | Latest covered |
| --- | ---: | ---: | ---: | --- |
| [Gemini](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/gemini) | 6 | 347 | 40 | Gemini 4 Neon and Gemini Helium |
| [Muse](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/muse) | 1 | 9 | 0 | Muse Ember 1.1 |
| [Qwen](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/qwen) | 14 | 207 | 74 | Qwen4 Max and Qwen4 35B-A3B |
| [DeepSeek](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/deepseek) | 9 | 325 | 66 | V4.1 Flash 1017 and V4.1 Flash 1214 |
| [Kimi](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/kimi) | 7 | 180 | 25 | K3 and K3.1 Pro |

A comparison between families appears in both counts and contributes one verdict to All. [Qwen4 35B vs Qwen3.8 27B](https://spoj.github.io/anecdata-arena/llm/#llm/all/qwen4-35b/qwen3.8-27b) is 7–4 in All. On [quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/qwen4-35b/qwen3.8-27b) it is 4–3 with two ties. [One developer](https://news.ycombinator.com/item?id=50941669) found them equally good at coding but said the 35B was much faster.

## What counts?

The December 18, 2026 update adds 63 comparisons from 49 comments by 47 authors, posted December 16–18. A comment can compare two different pairs. We count each pair once in All, then average repeated votes by the same author on the same pair. This leaves 1,564 votes.

We reviewed 1,163 comparisons for all four questions, including 57 earlier comparisons we revisited. The other 426 cover quality alone. Removing 216 comparisons without a quality judgment and 25 with mixed results leaves **1,348** for Quality. Each filter uses only its own [judgments](data/README.md).

| View | Comparisons | Authors | Ranked | Leader | Leader’s range | First | Usable resamples |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| [All](https://spoj.github.io/anecdata-arena/llm/#llm/all) | 1,589 | 975 | 65 | Gemini Helium | 1–9 | 66% | 1,970 / 2,000 |
| [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality) | 1,348 | 857 | 65 | Gemini 4 Carbon | 1–5 | 27% | 1,655 / 2,000 |
| [Choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference) | 242 | 193 | 34 | Gemini 4 Neon | 1–4 | 74% | 3,087 / 20,000 |
| [Speed](https://spoj.github.io/anecdata-arena/llm/#llm/speed) | 167 | 134 | 28 | Gemini 4 Neon | 1–5 | 67% | 5,076 / 20,000 |
| [Cost](https://spoj.github.io/anecdata-arena/llm/#llm/cost) | 228 | 170 | 41 | DeepSeek V4 Flash | 1–2 | 89% | 2,518 / 20,000 |

The last column counts [author resamples](../README.md#how-it-works) that could rank the same group. The range covers the middle 95% of those ranks. **First** shows how often the leader placed first in those runs.

For Choice, Speed and Cost some comparisons connect only a handful of models. We repeatedly remove models with fewer than two distinct authors comparing them to others still in the group, then rank the largest connected group. We fit all judgments and keep every direct tally available. An unranked model can still have comments. We hold the ranked group fixed and draw ten times as many samples for these three views because so many draws lose a link. The low fractions of usable draws make these ranges especially sensitive to which authors remain.

## Combined ranking

| Rank | Model | Comparisons | Authors | Threads | Elo | Rank range |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | Gemini Helium | 10 | 8 | 1 | 1993 | 1–9 |
| 2 | Gemini 4 Neon | 167 | 127 | 51 | 1913 | 1–4 |
| 3 | GPT-6.3 Astra | 71 | 55 | 19 | 1826 | 1–9 |
| 4 | DeepSeek V4.1 Flash 1214 | 37 | 29 | 10 | 1822 | 1–10 |
| 5 | Gemini 4 Hydrogen | 33 | 27 | 16 | 1812 | 2–13 |
| 6 | Gemini 4 Carbon | 66 | 51 | 29 | 1783 | 3–13 |
| 7 | Claude Opus 5.5 | 369 | 308 | 142 | 1745 | 5–12 |
| 8 | Claude Fable 5 | 55 | 51 | 44 | 1701 | 4–20 |
| 9 | GPT-6 Astra | 40 | 36 | 33 | 1695 | 4–23 |
| 10 | Muse Ember 1.1 | 9 | 6 | 1 | 1680 | 4–42 |
| 11 | Claude Fable 5.2 | 172 | 147 | 72 | 1654 | 8–23 |
| 12 | GPT-5.6 Sol | 47 | 38 | 36 | 1648 | 7–30 |
| 13 | Claude Sonnet 5.5 | 77 | 69 | 46 | 1630 | 9–29 |
| 14 | Qwen3.8 Flash Next | 20 | 15 | 12 | 1627 | 4–32 |
| 15 | Kimi K3.1 Pro | 37 | 29 | 19 | 1618 | 8–33 |
| 16 | Qwen3.8 Max | 15 | 14 | 9 | 1603 | 4–46 |
| 17 | GPT-6.2 Astra | 117 | 100 | 48 | 1602 | 10–35 |
| 18 | DeepSeek V4.1 Flash 1017 | 124 | 91 | 46 | 1590 | 12–33 |
| 19 | GPT-6.2 Sol | 67 | 61 | 31 | 1575 | 11–41 |
| 20 | Kimi K3 | 48 | 33 | 26 | 1574 | 11–39 |
| 21 | Qwen4 35B-A3B | 31 | 27 | 13 | 1566 | 10–43 |
| 22 | Qwen3.7 Max | 11 | 6 | 6 | 1560 | 1–63 |
| 23 | Claude Opus 4.5 | 74 | 62 | 57 | 1556 | 11–36 |
| 24 | GPT-5.5 | 52 | 48 | 41 | 1551 | 14–38 |
| 25 | GPT-5.4 | 36 | 34 | 33 | 1550 | 9–42 |
| 26 | Claude Opus 4.8 | 48 | 45 | 37 | 1534 | 16–43 |
| 27 | DeepSeek V4.1 Flash (Sep) | 38 | 32 | 17 | 1533 | 14–45 |
| 28 | Kimi K2.6 | 33 | 24 | 21 | 1528 | 14–46 |
| 29 | Qwen4 Max | 8 | 8 | 7 | 1519 | 4–65 |
| 30 | DeepSeek V4 Flash | 40 | 33 | 28 | 1511 | 17–47 |
| 31 | Kimi K2.5 | 29 | 27 | 20 | 1507 | 14–48 |
| 32 | GPT-6 Luna | 42 | 37 | 29 | 1502 | 16–52 |
| 33 | Claude Opus 4 | 30 | 25 | 23 | 1499 | 12–49 |
| 34 | Kimi K2 Thinking | 13 | 9 | 7 | 1498 | 7–60 |
| 35 | Qwen3.5 397B | 9 | 6 | 6 | 1488 | 6–63 |
| 36 | Claude Opus 4.6 | 67 | 62 | 55 | 1484 | 22–45 |
| 37 | Kimi K2.7 Code | 17 | 14 | 14 | 1472 | 15–58 |
| 38 | DeepSeek V3.2 | 12 | 6 | 9 | 1469 | 1–63 |
| 39 | Claude Sonnet 4.5 | 47 | 44 | 35 | 1457 | 21–50 |
| 40 | Claude Opus 5 | 45 | 36 | 33 | 1457 | 23–57 |
| 41 | Gemini 3 Pro | 41 | 38 | 26 | 1449 | 21–52 |
| 42 | GPT-5.2 | 38 | 34 | 28 | 1410 | 25–59 |
| 43 | Claude Sonnet 4 | 53 | 49 | 45 | 1398 | 30–55 |
| 44 | Claude Opus 4.7 | 38 | 33 | 29 | 1389 | 31–60 |
| 45 | Qwen3.6 35B-A3B | 34 | 29 | 24 | 1381 | 26–62 |
| 46 | Qwen3.8 27B | 46 | 38 | 30 | 1376 | 33–62 |
| 47 | DeepSeek V3 | 24 | 22 | 18 | 1376 | 24–62 |
| 48 | Kimi K2 | 28 | 23 | 18 | 1362 | 30–62 |
| 49 | OpenAI o3 | 41 | 38 | 35 | 1359 | 30–60 |
| 50 | DeepSeek V4 Pro | 43 | 36 | 31 | 1358 | 36–63 |
| 51 | DeepSeek V3.1 | 15 | 13 | 9 | 1345 | 26–64 |
| 52 | Qwen3.6 27B | 28 | 25 | 19 | 1334 | 31–64 |
| 53 | Qwen3-Coder 480B | 20 | 15 | 12 | 1333 | 26–64 |
| 54 | Gemini 2.5 Pro | 70 | 62 | 47 | 1332 | 41–60 |
| 55 | Qwen3.5 27B | 13 | 13 | 8 | 1325 | 26–64 |
| 56 | OpenAI o1 | 35 | 33 | 27 | 1321 | 36–63 |
| 57 | Claude 3.5 Sonnet | 49 | 43 | 40 | 1317 | 39–62 |
| 58 | DeepSeek R1 | 58 | 47 | 39 | 1314 | 40–62 |
| 59 | OpenAI o3-mini | 24 | 22 | 15 | 1308 | 35–64 |
| 60 | Claude 3.7 Sonnet | 52 | 46 | 36 | 1291 | 44–63 |
| 61 | GPT-5 | 51 | 46 | 36 | 1260 | 46–65 |
| 62 | Qwen3-Coder-Next | 15 | 12 | 9 | 1248 | 41–65 |
| 63 | GPT-4o | 68 | 64 | 58 | 1226 | 53–65 |
| 64 | Qwen3.5 35B-A3B | 22 | 21 | 13 | 1185 | 53–65 |
| 65 | Qwen3 235B | 9 | 8 | 6 | 1168 | 41–65 |

Nine releases have fewer than 15 comparisons. The explorer marks them as having limited evidence. For example, Qwen4 Max has eight comparisons and a rank range of 4–65.

## Helium and Ember

Six of Helium’s ten comparisons concern speed or price. Two authors found it cheaper than Neon, and two [found it faster than Hydrogen](https://spoj.github.io/anecdata-arena/llm/#llm/speed/gemini-helium/gemini-4-hydrogen). [One author](https://news.ycombinator.com/item?id=50953933) found it slower than Astra 6.3 on low effort. [Another](https://news.ycombinator.com/item?id=50954799) reported identical token prices for Helium and Hydrogen.

The four [quality comparisons](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-helium) come from two tests:

- [KradleBench](https://news.ycombinator.com/item?id=50953733) put Helium ahead of Hydrogen and Neon in Minecraft. Leave out this comment and Helium ranks 12th on quality.
- The [DuoBench author](https://news.ycombinator.com/item?id=50953739) put Helium on par with Neon for storytelling and production quality but below Opus 5.5. Leave out this comment instead and Helium ranks first.

Helium finishes first in 41% of usable quality resamples, more often than Carbon at 27%. The full sample puts Carbon first by 17 Elo. Carbon outscores Helium in 862 of 1,655 comparable draws (52%). With only two authors evaluating Helium, resampling can give one test all the weight. Draws with neither author cannot rank Helium and are excluded.

[Muse Ember 1.1](https://spoj.github.io/anecdata-arena/llm/#llm/all/muse-ember-1.1) also has just [one discussion](https://news.ycombinator.com/item?id=50925648). Its nine comparisons from six authors put it tenth overall (range 4–42). It ranks 34th on seven quality judgments (range 12–61). [One author testing Rust tasks](https://news.ycombinator.com/item?id=50926577) found Ember as capable as Flash 1017 on high effort at a quarter of the cost, but less capable than Flash 1214. [Another](https://news.ycombinator.com/item?id=50928633) switched routine reviews to Ember and kept GPT-6.2 Sol for higher-level review.

## Fable and Opus

All seven authors who compared [Opus 5.5 with Opus 5](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-opus-5.5/claude-opus-5) on quality favored 5.5. Two recent comments highlight [readable English](https://news.ycombinator.com/item?id=50927754) and [less verbose answers](https://news.ycombinator.com/item?id=50928364). A [different author](https://news.ycombinator.com/item?id=50890757) used the most tokens with GPT-5.5 but chose Opus 5.5 as their model of the year. That counts toward choice alone.

Of 75 comparisons, [53 address quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-fable-5.2/claude-opus-5.5). Fable 5.2 leads Opus 5.5 by **26–18**, with nine ties. [22 express a choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference/claude-fable-5.2/claude-opus-5.5). Opus leads **18–4**. Opus also wins all six speed and all [13 cost judgments](https://spoj.github.io/anecdata-arena/llm/#llm/cost/claude-fable-5.2/claude-opus-5.5).

The sets overlap. [One author](https://news.ycombinator.com/item?id=50787676) judged Fable’s work better and chose Opus on cost. Each view counts the relevant judgment once. An unreported reason or mixed experience adds no vote in that view.

## Astra 6.3

Astra ranks third overall and fourth on quality. The [launch discussion](https://news.ycombinator.com/item?id=50857431) supplies 25 of its 71 comparisons and 20 of its 61 quality judgments. Removing that discussion leaves Astra fourth in both views. Removing the [3D discussion](https://news.ycombinator.com/item?id=50899404) instead leaves Astra third overall and puts it first on quality.

[Carbon leads Astra](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-carbon/gpt-6.3-astra) by 34 Elo on quality. The middle 95% of paired differences runs from Astra ahead by 143 to Carbon ahead by 200. The [only direct comparison](https://news.ycombinator.com/item?id=50869664), a physics paper review, favored Astra.

Astra 6.3 leads [Astra 6.2 by 18–2 on quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra/gpt-6.2-astra). One [game developer](https://news.ycombinator.com/item?id=50908138) got better 3D results with fewer tokens. The [RadAIBench author](https://news.ycombinator.com/item?id=50917778) ranked Astra 6.3 first on full CT reports. In [that test](https://radaibench.org/articles/why-impressive-radiology-ai-scores-fall-apart-on-real-ct-reports/), the automated judge, Opus 5.5, found no major errors in 13 of 70 reports from Astra 6.3, eight from Fable 5.2 and seven from Astra 6.2. We counted two comparisons from this one author, pairing the winner with each of the next two finishers.

Five people compared [two simulations of a car crash](https://news.ycombinator.com/item?id=50901134). The creator and [one viewer](https://news.ycombinator.com/item?id=50901461) favored Astra 6.3. Three others gave Fable 5.2 the edge for [following the prompt](https://news.ycombinator.com/item?id=50902090), [humor](https://news.ycombinator.com/item?id=50906865) or [physics](https://news.ycombinator.com/item?id=50909740). In the same thread, [one developer](https://news.ycombinator.com/item?id=50902308) said Opus 5.5 and Qwen4 35B found two reproducible bugs that Astra missed. Astra caught one on a second try.

Four authors expressed a [choice about Astra](https://spoj.github.io/anecdata-arena/llm/#llm/preference/gpt-6.3-astra). One [preferred 6.3 to 6.2](https://news.ycombinator.com/item?id=50867891), another [stayed with Opus 5.5](https://news.ycombinator.com/item?id=50877600) and a third [would take $200 of Astra 6.3 over $800 of Sol 5.6](https://news.ycombinator.com/item?id=50912181). The [fourth](https://news.ycombinator.com/item?id=50931780) alternated Astra and Neon for implementation and review, preferring both to Fable 5.2. Astra ranks 11th among 34 for choice, with a range of 3–27.

[Astra leads Neon 5–0](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra/gemini-4-neon) on quality with one [web development tie](https://news.ycombinator.com/item?id=50865734). [One developer](https://news.ycombinator.com/item?id=50946222) said Astra diagnosed an interaction between a Windows setting and a CSS rule without the hints Neon needed. Across all opponents Neon ranks just four Elo above Astra.

The author of a [game port](https://news.ycombinator.com/item?id=50865282) reported progress with Astra after both Fable and Opus failed. In [another test](https://news.ycombinator.com/item?id=50864237) Astra stopped early and Fable was still running. The original verdict credited Fable’s persistence. The separate judgments leave the result open.

## DeepSeek V4.1 Flash 1214

[Flash 1214](https://spoj.github.io/anecdata-arena/llm/#llm/all/deepseek-v4.1-flash-1214) ranks fourth overall (range 1–10) and sixth on [quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4.1-flash-1214) (range 3–19). Its 37 comparisons come from 29 authors across ten discussions. The [launch thread](https://news.ycombinator.com/item?id=50889013) supplies 12 of 30 quality judgments. Leaving that thread out puts 1214 fifth overall and still sixth on quality.

[Flash 1214 leads 1017](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4.1-flash-1214/deepseek-v4.1-flash-1017) **11–0 on quality with one tie**, and 12–0 with one tie overall. The [Requesty team](https://news.ycombinator.com/item?id=50925036) reported [113 of 129 coding tasks solved versus 94](https://www.requesty.ai/blog/deepseek-v4-1-flash-1214-coding-benchmark). On [another test](https://news.ycombinator.com/item?id=50924514), the two versions were within the margin of error. That tester rated Kimi K3.1 Pro slightly higher than 1214 but recommended Flash for value. It finished in 98 minutes versus 437 for Kimi.

In the [three comparisons with Neon](https://spoj.github.io/anecdata-arena/llm/#llm/all/deepseek-v4.1-flash-1214/gemini-4-neon), Flash won on [API affordability](https://news.ycombinator.com/item?id=50901847). Neon won on [figures](https://news.ycombinator.com/item?id=50896933) and [optimizing Metal and Triton kernels](https://news.ycombinator.com/item?id=50936383). In [a test of 71 TypeScript and Rust tasks](https://news.ycombinator.com/item?id=50927170), Opus 5.5 solved 70, Astra 6.3 solved 57 and Flash solved 56. The author ran Opus in Claude Code and the other models in Pi, so the differences also reflect the tools.

## Price and wait scenarios

We use the combined quality estimates for the 11 models with [price and speed assumptions](history/models.json). The [scenario CSV](outputs/scenarios.csv) asks what would happen if each doubling of output cost **or** generation time offset a 50-point quality lead. We chose 50 Elo as an illustration. The scenarios apply one penalty at a time and recenter each set of scores at 1,500. Hydrogen leads Neon by 8.7 Elo in the price example. Neon leads Hydrogen by 17.6 Elo in the wait example. Neither changes the rankings or the comments in the explorer.

For 1,000 baseline output tokens, the assumed dollar cost equals the output price per million times relative response length divided by 1,000. Seconds equal 1,000 times relative response length divided by tokens per second. The [input assumptions](history/models.json) use list prices and estimated response lengths and speeds. For example, Astra 6.3 uses 1.55 times the baseline length and an estimated 55 tokens per second.

The [earlier model](https://github.com/spoj/anecdata-arena/blob/07d85bf/llm/outputs/arena_results.json) inferred penalties of about 101 Elo per doubling of price and 397 per doubling of wait from 121 comparisons originally tagged for cost or speed. Those are exploratory estimates from people who chose to discuss these issues. They do not establish how much users generally value money or time.

Billing and output length can even reverse a comparison. [One practitioner](https://news.ycombinator.com/item?id=49900406) reported $0.11 per task for Opus and $0.21 for Sonnet. The output-only assumptions would instead make Opus 2.4 times as expensive. The cost view records that practitioner’s result.

## Reproducing the fits

[Build and verify](../README.md#reproduce) from the [combined table](data/pairs_hn.jsonl) and [archived comments](evidence/hn_raw.jsonl). All uses a ridge penalty of 0.02, quality 0.05 and the three smaller views 0.08. Each fit applies the author cap after selecting its judgments. The original `axis` field describes why a verdict was selected. Both All and Quality include release gap counts and resampled score differences for the timeline. In the JSON, `observed` is All, `fits` holds the four questions, and `scenarios` holds the hypothetical scores.
