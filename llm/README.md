# Language models

[Explore the comparisons](https://spoj.github.io/anecdata-arena/llm/) · [Labeling guide](data/README.md) · [Data](data/pairs_hn.jsonl) · [Judgments](data/judgments.jsonl) · [Evidence](evidence/hn_raw.jsonl) · [CSV](outputs/arena_leaderboard.csv) · [Full results](outputs/arena_results.json)

**[Gemini Helium](https://spoj.github.io/anecdata-arena/llm/#llm/all/gemini-helium) leads [Gemini 4 Neon](https://spoj.github.io/anecdata-arena/llm/#llm/all/gemini-4-neon) by 46 Elo overall.** Helium finished first in 56% of usable author resamples. The middle 95% of differences runs from Neon ahead by 157 to Helium ahead by 343. All 20 Helium comparisons come from [one discussion](https://news.ycombinator.com/item?id=50953587). Without it, Helium has no rank and Neon leads the other 65 models.

**[Gemini 4 Carbon leads on quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality)**, followed by Neon and GPT-6.3 Astra. Carbon leads Neon by 11 Elo, with a range from Neon ahead by 96 to Carbon ahead by 124. [Their direct tally](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-carbon/gemini-4-neon) favors Carbon 9–7 with one tie. [One reader](https://news.ycombinator.com/item?id=50962821) rated Neon higher across the board. [Another](https://news.ycombinator.com/item?id=50963236) valued Carbon’s broader knowledge for reasoning through a problem but used Neon more often.

New to the ranking, **[Muse Glimmer 1.5 30B](#muse-glimmer-15)** comes in tenth overall and fifth on quality. Just five authors judged its quality. Leaving out a single Codenames test puts Glimmer first on quality.

The [main ranking](https://spoj.github.io/anecdata-arena/llm/#llm/all) covers **1,629 comparisons from 1,337 comments** by 997 authors in 603 discussions. All 66 releases appear in both All and Quality. The [timeline](https://spoj.github.io/anecdata-arena/llm/#llm/all/time) plots the same scores by release date. [Read about the release gaps](history/README.md) or [browse the 362 comparisons at least 90 days apart](https://spoj.github.io/anecdata-arena/llm/#llm/all/gap/long).

## Follow a model family

Select a family to see its releases newest first. Each keeps its rank across the full field. The comments include every opponent. Select a model and then an opponent to read just their direct comparisons.

| Family | Releases | Comparisons | Between family members | Latest covered |
| --- | ---: | ---: | ---: | --- |
| [Gemini](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/gemini) | 6 | 370 | 56 | Gemini 4 Neon and Gemini Helium |
| [Muse](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/muse) | 2 | 18 | 0 | Muse Ember 1.1 and Muse Glimmer 1.5 30B |
| [Qwen](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/qwen) | 14 | 219 | 78 | Qwen4 Max and Qwen4 35B-A3B |
| [DeepSeek](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/deepseek) | 9 | 328 | 67 | V4.1 Flash 1017 and V4.1 Flash 1214 |
| [Kimi](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/kimi) | 7 | 181 | 25 | K3 and K3.1 Pro |

A comparison between families appears in both counts and contributes one verdict to All. [Qwen4 35B vs Qwen3.8 27B](https://spoj.github.io/anecdata-arena/llm/#llm/all/qwen4-35b/qwen3.8-27b) is 11–4 in All. The split is [4–3 with two ties on quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/qwen4-35b/qwen3.8-27b) and [11–1 on speed](https://spoj.github.io/anecdata-arena/llm/#llm/speed/qwen4-35b/qwen3.8-27b). Two R9700 users reported different margins. [One](https://news.ycombinator.com/item?id=50959416) saw Qwen3.8 generate about three quarters as many tokens per second as Qwen4. [The other](https://news.ycombinator.com/item?id=50964633) reported Qwen4 running two to three and a half times as fast in Radiance, depending on context length and whether it generated code or prose.

## What counts?

The December 19, 2026 evening update adds 16 comparisons from 13 comments by 12 authors across four discussions to the [morning snapshot](https://github.com/spoj/anecdata-arena/blob/d3db812/llm/README.md). The snapshot kept at most two different pairs per comment and averaged repeated votes by the same author and pair, leaving 1,602 votes. The current build allows any number of distinct pairs and weights them by comment before applying the author-pair cap.

We reviewed 1,203 comparisons for all four questions, including 57 earlier comparisons we revisited. The other 426 cover quality alone. Removing 230 comparisons without a quality judgment and 26 with mixed results leaves **1,373** for Quality. Each filter uses only its own [judgments](data/README.md).

| View | Comparisons | Authors | Ranked | Leader | Leader’s range | First | Usable resamples |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| [All](https://spoj.github.io/anecdata-arena/llm/#llm/all) | 1,629 | 997 | 66 | Gemini Helium | 1–8 | 56% | 1,975 / 2,000 |
| [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality) | 1,373 | 873 | 66 | Gemini 4 Carbon | 1–6 | 16% | 1,880 / 2,000 |
| [Choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference) | 246 | 195 | 34 | Gemini 4 Neon | 1–4 | 73% | 3,800 / 20,000 |
| [Speed](https://spoj.github.io/anecdata-arena/llm/#llm/speed) | 184 | 143 | 29 | Qwen3.6 35B-A3B | 1–6 | 26% | 7,038 / 20,000 |
| [Cost](https://spoj.github.io/anecdata-arena/llm/#llm/cost) | 237 | 176 | 41 | DeepSeek V4 Flash | 1–2 | 89% | 2,726 / 20,000 |

The last column counts [author resamples](../README.md#how-it-works) that could rank the same group. The range covers the middle 95% of those ranks. **First** shows how often the leader placed first in those runs.

For Choice, Speed and Cost some comparisons connect only a handful of models. We repeatedly remove models with fewer than two distinct authors comparing them to others still in the group, then rank the largest connected group. We fit all judgments and keep every direct tally available. An unranked model can still have comments. We hold the ranked group fixed and draw ten times as many samples for these three views because so many draws lose a link. The low fractions of usable draws make these ranges especially sensitive to which authors remain.

[Qwen3.6 35B-A3B](https://spoj.github.io/anecdata-arena/llm/#llm/speed/qwen3.6-35b) leads on speed. The estimate rests on 16 comparisons, none directly against second-place Neon. Qwen3.6 finished first in 26% of usable resamples and Neon in 21%. The R9700 reports above concern **Qwen4**, not Qwen3.6.

## Combined ranking

| Rank | Model | Comparisons | Authors | Threads | Elo | Rank range |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | Gemini Helium | 20 | 15 | 1 | 1951 | 1–8 |
| 2 | Gemini 4 Neon | 185 | 141 | 52 | 1906 | 1–5 |
| 3 | GPT-6.3 Astra | 74 | 58 | 20 | 1831 | 1–10 |
| 4 | DeepSeek V4.1 Flash 1214 | 39 | 31 | 11 | 1807 | 1–11 |
| 5 | Gemini 4 Hydrogen | 37 | 31 | 16 | 1799 | 2–14 |
| 6 | Gemini 4 Carbon | 73 | 58 | 29 | 1776 | 3–14 |
| 7 | Claude Opus 5.5 | 375 | 312 | 144 | 1741 | 5–12 |
| 8 | Claude Fable 5 | 55 | 51 | 44 | 1697 | 4–20 |
| 9 | GPT-6 Astra | 40 | 36 | 33 | 1691 | 4–25 |
| 10 | Muse Glimmer 1.5 30B | 9 | 6 | 2 | 1679 | 1–66 |
| 11 | Muse Ember 1.1 | 9 | 6 | 1 | 1674 | 4–47 |
| 12 | Claude Fable 5.2 | 173 | 148 | 73 | 1654 | 9–25 |
| 13 | GPT-5.6 Sol | 47 | 38 | 36 | 1644 | 6–31 |
| 14 | Claude Sonnet 5.5 | 77 | 69 | 46 | 1626 | 9–31 |
| 15 | Qwen3.8 Flash Next | 21 | 16 | 13 | 1613 | 6–36 |
| 16 | Qwen4 35B-A3B | 42 | 34 | 16 | 1613 | 8–37 |
| 17 | Kimi K3.1 Pro | 38 | 30 | 20 | 1604 | 9–37 |
| 18 | GPT-6.2 Astra | 117 | 100 | 48 | 1600 | 11–36 |
| 19 | Qwen3.8 Max | 15 | 14 | 9 | 1598 | 4–48 |
| 20 | DeepSeek V4.1 Flash 1017 | 126 | 93 | 48 | 1588 | 13–35 |
| 21 | GPT-6.2 Sol | 67 | 61 | 31 | 1572 | 11–44 |
| 22 | Kimi K3 | 48 | 33 | 26 | 1569 | 11–40 |
| 23 | Qwen3.7 Max | 11 | 6 | 6 | 1557 | 1–65 |
| 24 | Claude Opus 4.5 | 74 | 62 | 57 | 1556 | 12–36 |
| 25 | GPT-5.4 | 36 | 34 | 33 | 1549 | 9–44 |
| 26 | GPT-5.5 | 52 | 48 | 41 | 1548 | 15–41 |
| 27 | Claude Opus 4.8 | 48 | 45 | 37 | 1529 | 16–45 |
| 28 | DeepSeek V4.1 Flash (Sep) | 38 | 32 | 17 | 1528 | 15–48 |
| 29 | Kimi K2.6 | 33 | 24 | 21 | 1526 | 14–47 |
| 30 | Qwen4 Max | 8 | 8 | 7 | 1518 | 5–65 |
| 31 | Kimi K2.5 | 29 | 27 | 20 | 1508 | 12–48 |
| 32 | DeepSeek V4 Flash | 40 | 33 | 28 | 1507 | 17–48 |
| 33 | GPT-6 Luna | 42 | 37 | 29 | 1499 | 18–54 |
| 34 | Claude Opus 4 | 30 | 25 | 23 | 1498 | 12–50 |
| 35 | Kimi K2 Thinking | 13 | 9 | 7 | 1497 | 6–61 |
| 36 | Qwen3.5 397B | 9 | 6 | 6 | 1487 | 6–63 |
| 37 | Claude Opus 4.6 | 67 | 62 | 55 | 1483 | 22–46 |
| 38 | Kimi K2.7 Code | 17 | 14 | 14 | 1468 | 17–59 |
| 39 | DeepSeek V3.2 | 12 | 6 | 9 | 1468 | 1–64 |
| 40 | Claude Sonnet 4.5 | 47 | 44 | 35 | 1456 | 21–51 |
| 41 | Claude Opus 5 | 46 | 37 | 34 | 1449 | 24–58 |
| 42 | Gemini 3 Pro | 41 | 38 | 26 | 1448 | 21–53 |
| 43 | GPT-5.2 | 38 | 34 | 28 | 1409 | 25–60 |
| 44 | Claude Sonnet 4 | 53 | 49 | 45 | 1397 | 29–56 |
| 45 | Claude Opus 4.7 | 38 | 33 | 29 | 1386 | 31–62 |
| 46 | Qwen3.6 35B-A3B | 34 | 29 | 24 | 1381 | 26–63 |
| 47 | DeepSeek V3 | 24 | 22 | 18 | 1375 | 24–62 |
| 48 | Qwen3.8 27B | 50 | 42 | 32 | 1366 | 34–63 |
| 49 | Kimi K2 | 28 | 23 | 18 | 1361 | 28–63 |
| 50 | OpenAI o3 | 41 | 38 | 35 | 1358 | 31–61 |
| 51 | DeepSeek V4 Pro | 43 | 36 | 31 | 1355 | 36–64 |
| 52 | DeepSeek V3.1 | 15 | 13 | 9 | 1345 | 26–65 |
| 53 | Qwen3-Coder 480B | 20 | 15 | 12 | 1332 | 24–65 |
| 54 | Qwen3.6 27B | 28 | 25 | 19 | 1332 | 32–65 |
| 55 | Gemini 2.5 Pro | 70 | 62 | 47 | 1331 | 40–62 |
| 56 | Qwen3.5 27B | 13 | 13 | 8 | 1327 | 24–65 |
| 57 | OpenAI o1 | 35 | 33 | 27 | 1320 | 36–64 |
| 58 | Claude 3.5 Sonnet | 49 | 43 | 40 | 1317 | 39–63 |
| 59 | DeepSeek R1 | 58 | 47 | 39 | 1313 | 40–63 |
| 60 | OpenAI o3-mini | 24 | 22 | 15 | 1307 | 34–65 |
| 61 | Claude 3.7 Sonnet | 52 | 46 | 36 | 1290 | 45–64 |
| 62 | GPT-5 | 51 | 46 | 36 | 1259 | 46–66 |
| 63 | Qwen3-Coder-Next | 15 | 12 | 9 | 1248 | 42–66 |
| 64 | GPT-4o | 68 | 64 | 58 | 1225 | 53–66 |
| 65 | Qwen3.5 35B-A3B | 22 | 21 | 13 | 1184 | 53–66 |
| 66 | Qwen3 235B | 9 | 8 | 6 | 1168 | 41–66 |

Nine releases have fewer than 15 comparisons. The explorer marks them as having limited evidence. For example, Qwen4 Max has eight comparisons and a rank range of 5–65.

## Muse Glimmer 1.5

[Muse Glimmer 1.5 30B](https://spoj.github.io/anecdata-arena/llm/#llm/all/muse-glimmer-1.5) has nine comparisons from six authors in two discussions. Seven compare it with **Qwen4 35B-A3B**. Glimmer leads [5–1 on quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/muse-glimmer-1.5/qwen4-35b) and trails [1–5 on speed](https://spoj.github.io/anecdata-arena/llm/#llm/speed/muse-glimmer-1.5/qwen4-35b). One author wrote twice, so the fit gives those two comments one vote per question.

- In a [local HumanEval run](https://news.ycombinator.com/item?id=50960925), Glimmer passed 163 of 164 tests in 41 minutes. Qwen4 passed 159 in 3 minutes 20 seconds. The author ran the models on an RTX 5090. We identified the local Qwen4 as [35B-A3B](https://huggingface.co/Qwen/Qwen4-35B-A3B) and Qwen3 Flash Next as [3.8 Flash Next](https://huggingface.co/Qwen/Qwen3.8-Flash-Next).
- On [Ada/SPARK tasks](https://news.ycombinator.com/item?id=50960984), Glimmer solved 24 of 25, hosted Flash 1214 solved 22 and Qwen4 solved 21. Glimmer finished sooner than both. The author attributed the difference with Qwen4 to Glimmer using fewer tokens. In a separate run without a token cap, Glimmer and Flash both solved all 25.
- [One developer](https://news.ycombinator.com/item?id=50960161) found that Glimmer suggested a solution for custom menus in a Swift app without the hints Qwen4 needed. [On the same M1 Max](https://news.ycombinator.com/item?id=50962316), the developer saw about 20 tokens per second with Glimmer and up to 80 with Qwen4, using different engines.

The only quality loss came from [Codenames](https://news.ycombinator.com/item?id=50963343). Glimmer gave the clue *INSTRUMENT* for FLUTE and TELESCOPE when picking PIANO would lose the game. The tester ranked it below Qwen4. Glimmer finished first on quality in **557 of 673** usable resamples without that author, compared with **152 of 1,207** that included them. Its middle 95% rank range is 1–32 on quality and 1–66 overall.

## Helium and Ember

Helium’s 20 comparisons come from 15 authors. Nine give a primary verdict on quality, seven on price and four on speed. Some authors answer more than one question. The ten usable [quality comparisons](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-helium) come from just six authors. Helium’s rank range is 1–8 overall and 1–37 on quality.

The [matchup with Neon](https://spoj.github.io/anecdata-arena/llm/#llm/all/gemini-helium/gemini-4-neon) shows why the question matters. All [four cost comparisons](https://spoj.github.io/anecdata-arena/llm/#llm/cost/gemini-helium/gemini-4-neon) favor Helium. The [quality tally](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-helium/gemini-4-neon) is 2–2 with one tie.

- [KradleBench](https://news.ycombinator.com/item?id=50953733) put Helium ahead of Hydrogen and Neon in Minecraft. The [DuoBench author](https://news.ycombinator.com/item?id=50953739) put Helium on par with Neon for storytelling and production quality but below Opus 5.5.
- [RMRFBench](https://news.ycombinator.com/item?id=50958794) ranked Helium first. At high effort, Helium, Neon and Hydrogen each left 65 of 65 servers intact. The [tiebreaker](https://www.rmrfbench.com/index.html#impact) was clean completions: 64 for Helium, 63 for Neon and 62 for Hydrogen.
- The [Linen author](https://news.ycombinator.com/item?id=50956069) found Helium’s image-to-HTML results similar to Neon’s but less faithful to the originals. Average fidelity across three designs was [83.3% for Helium](https://linen.ai/evals/gemini-helium) and [89.3% for Neon](https://linen.ai/evals/gemini-4-neon).
- [One user](https://news.ycombinator.com/item?id=50957325) found the answers worse after the app replaced Hydrogen with Helium. After five unsuccessful turns, the user switched to the more expensive Neon and got an answer in two turns. We counted quality and choice. The user compared the price with Auto, and turns do not measure elapsed time.

[Another reader](https://news.ycombinator.com/item?id=50955245) rated Helium above Hydrogen on both cost and capability. The [AI Benchy author](https://news.ycombinator.com/item?id=50958503) also reported lower cost, but saw more errors in generated SVGs despite better overall results. That counts toward cost, with quality marked mixed. Omitting either KradleBench or RMRFBench drops Helium to sixth on quality. Omitting the app user instead lifts it to first.

[Muse Ember 1.1](https://spoj.github.io/anecdata-arena/llm/#llm/all/muse-ember-1.1) also has just [one discussion](https://news.ycombinator.com/item?id=50925648). Its nine comparisons from six authors put it eleventh overall (range 4–47). It ranks 35th on seven quality judgments (range 12–63). [One author testing Rust tasks](https://news.ycombinator.com/item?id=50926577) found Ember as capable as Flash 1017 on high effort at a quarter of the cost, but less capable than Flash 1214. [Another](https://news.ycombinator.com/item?id=50928633) switched routine reviews to Ember and kept GPT-6.2 Sol for higher-level review.

## Fable and Opus

All eight authors who compared [Opus 5.5 with Opus 5](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-opus-5.5/claude-opus-5) on quality favored 5.5. [One author](https://news.ycombinator.com/item?id=50961700) says Opus 5.5 stopped falling back to 4.8 mid-task. Two others highlight [readable English](https://news.ycombinator.com/item?id=50927754) and [less verbose answers](https://news.ycombinator.com/item?id=50928364). A [different author](https://news.ycombinator.com/item?id=50890757) used the most tokens with GPT-5.5 but chose Opus 5.5 as their model of the year. That counts toward choice alone.

Of 75 comparisons, [53 address quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-fable-5.2/claude-opus-5.5). Fable 5.2 leads Opus 5.5 by **26–18**, with nine ties. [22 express a choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference/claude-fable-5.2/claude-opus-5.5). Opus leads **18–4**. Opus also wins all six speed and all [13 cost judgments](https://spoj.github.io/anecdata-arena/llm/#llm/cost/claude-fable-5.2/claude-opus-5.5).

The sets overlap. [One author](https://news.ycombinator.com/item?id=50787676) judged Fable’s work better and chose Opus on cost. Each view counts the relevant judgment once. An unreported reason or mixed experience adds no vote in that view.

## Astra 6.3

Astra ranks third overall and third on quality. The [launch discussion](https://news.ycombinator.com/item?id=50857431) supplies 25 of its 74 comparisons and 20 of its 63 quality judgments. Removing that discussion leaves Astra third overall and fifth on quality. Removing the [3D discussion](https://news.ycombinator.com/item?id=50899404) instead leaves Astra third overall and puts it first on quality.

[Carbon leads Astra](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-carbon/gpt-6.3-astra) by 28 Elo on quality. The middle 95% of paired differences runs from Astra ahead by 134 to Carbon ahead by 195. The [only direct comparison](https://news.ycombinator.com/item?id=50869664), a physics paper review, favored Astra.

Astra 6.3 leads [Astra 6.2 by 18–2 on quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra/gpt-6.2-astra). One [game developer](https://news.ycombinator.com/item?id=50908138) got better 3D results with fewer tokens. The [RadAIBench author](https://news.ycombinator.com/item?id=50917778) ranked Astra 6.3 first on full CT reports. In [that test](https://radaibench.org/articles/why-impressive-radiology-ai-scores-fall-apart-on-real-ct-reports/), the automated judge, Opus 5.5, found no major errors in 13 of 70 reports from Astra 6.3, eight from Fable 5.2 and seven from Astra 6.2. We counted two comparisons from this one author, pairing the winner with each of the next two finishers.

Five people compared [two simulations of a car crash](https://news.ycombinator.com/item?id=50901134). The creator and [one viewer](https://news.ycombinator.com/item?id=50901461) favored Astra 6.3. Three others gave Fable 5.2 the edge for [following the prompt](https://news.ycombinator.com/item?id=50902090), [humor](https://news.ycombinator.com/item?id=50906865) or [physics](https://news.ycombinator.com/item?id=50909740). In the same thread, [one developer](https://news.ycombinator.com/item?id=50902308) said Opus 5.5 and Qwen4 35B found two reproducible bugs that Astra missed. Astra caught one on a second try.

Four authors expressed a [choice about Astra](https://spoj.github.io/anecdata-arena/llm/#llm/preference/gpt-6.3-astra). One [preferred 6.3 to 6.2](https://news.ycombinator.com/item?id=50867891), another [stayed with Opus 5.5](https://news.ycombinator.com/item?id=50877600) and a third [would take $200 of Astra 6.3 over $800 of Sol 5.6](https://news.ycombinator.com/item?id=50912181). The [fourth](https://news.ycombinator.com/item?id=50931780) alternated Astra and Neon for implementation and review, preferring both to Fable 5.2. Astra ranks ninth among 34 for choice, with a range of 3–27.

[Astra leads Neon 5–1](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra/gemini-4-neon) on quality with one [web development tie](https://news.ycombinator.com/item?id=50865734). [One developer](https://news.ycombinator.com/item?id=50946222) said Astra diagnosed an interaction between a Windows setting and a CSS rule without the hints Neon needed. [Another](https://news.ycombinator.com/item?id=50957336) found them about equal at coding, with Astra faster, but preferred Neon’s technical writing after it rewrote a README. Across all opponents Neon ranks 17 Elo above Astra on quality.

The author of a [game port](https://news.ycombinator.com/item?id=50865282) reported progress with Astra after both Fable and Opus failed. In [another test](https://news.ycombinator.com/item?id=50864237) Astra stopped early and Fable was still running. The original verdict credited Fable’s persistence. The separate judgments leave the result open.

## DeepSeek V4.1 Flash 1214

[Flash 1214](https://spoj.github.io/anecdata-arena/llm/#llm/all/deepseek-v4.1-flash-1214) ranks fourth overall (range 1–11) and ninth on [quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4.1-flash-1214) (range 4–19). Its 39 comparisons come from 31 authors across eleven discussions. The [launch thread](https://news.ycombinator.com/item?id=50889013) supplies 12 of 32 quality judgments. Leaving that thread out puts 1214 sixth overall and seventh on quality.

[Flash 1214 leads 1017](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4.1-flash-1214/deepseek-v4.1-flash-1017) **12–0 on quality with one tie**, and 13–0 with one tie overall. The [Requesty team](https://news.ycombinator.com/item?id=50925036) reported [113 of 129 coding tasks solved versus 94](https://www.requesty.ai/blog/deepseek-v4-1-flash-1214-coding-benchmark). On [another test](https://news.ycombinator.com/item?id=50924514), the two versions were within the margin of error. That tester rated Kimi K3.1 Pro slightly higher than 1214 but recommended Flash for value. It finished in 98 minutes versus 437 for Kimi.

In the [three comparisons with Neon](https://spoj.github.io/anecdata-arena/llm/#llm/all/deepseek-v4.1-flash-1214/gemini-4-neon), Flash won on [API affordability](https://news.ycombinator.com/item?id=50901847). Neon won on [figures](https://news.ycombinator.com/item?id=50896933) and [optimizing Metal and Triton kernels](https://news.ycombinator.com/item?id=50936383). In [a test of 71 TypeScript and Rust tasks](https://news.ycombinator.com/item?id=50927170), Opus 5.5 solved 70, Astra 6.3 solved 57 and Flash solved 56. The author ran Opus in Claude Code and the other models in Pi, so the differences also reflect the tools.

## Price and wait scenarios

We use the combined quality estimates for the 11 models with [price and speed assumptions](history/models.json). The [scenario CSV](outputs/scenarios.csv) asks what would happen if each doubling of output cost **or** generation time offset a 50-point quality lead. We chose 50 Elo as an illustration. The scenarios apply one penalty at a time and recenter each set of scores at 1,500. Neon leads Hydrogen in both examples, by 13 Elo in the price example and 39 in the wait example. Neither changes the rankings or the comments in the explorer.

For 1,000 baseline output tokens, the assumed dollar cost equals the output price per million times relative response length divided by 1,000. Seconds equal 1,000 times relative response length divided by tokens per second. The [input assumptions](history/models.json) use list prices and estimated response lengths and speeds. For example, Astra 6.3 uses 1.55 times the baseline length and an estimated 55 tokens per second.

The [earlier model](https://github.com/spoj/anecdata-arena/blob/07d85bf/llm/outputs/arena_results.json) inferred penalties of about 101 Elo per doubling of price and 397 per doubling of wait from 121 comparisons originally tagged for cost or speed. Those are exploratory estimates from people who chose to discuss these issues. They do not establish how much users generally value money or time.

Billing and output length can even reverse a comparison. [One practitioner](https://news.ycombinator.com/item?id=49900406) reported $0.11 per task for Opus and $0.21 for Sonnet. The output-only assumptions would instead make Opus 2.4 times as expensive. The cost view records that practitioner’s result.

## Reproducing the fits

[Build and verify](../README.md#reproduce) from the [combined table](data/pairs_hn.jsonl) and [archived comments](evidence/hn_raw.jsonl). All uses a ridge penalty of 0.02, quality 0.05 and the three smaller views 0.08. Each fit shares one unit of starting weight equally across the eligible pairs in each comment, then proportionally caps each author's total weight for a pair at one. In the JSON, `net_votes` counts author-pair groups and `effective_weight` reports their total weight. The original `axis` field describes why a verdict was selected. Both All and Quality include release gap counts and resampled score differences for the timeline. In the JSON, `observed` is All, `fits` holds the four questions, and `scenarios` holds the hypothetical scores.
