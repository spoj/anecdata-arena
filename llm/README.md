# Language models

[Explore the comparisons](https://spoj.github.io/anecdata-arena/llm/) · [Labeling guide](data/README.md) · [Data](data/pairs_hn.jsonl) · [Judgments](data/judgments.jsonl) · [Evidence](evidence/hn_raw.jsonl) · [CSV](outputs/arena_leaderboard.csv) · [Full results](outputs/arena_results.json)

**[Gemini Helium](https://spoj.github.io/anecdata-arena/llm/#llm/all/gemini-helium) still ranks first overall, but its lead over [Gemini 4 Neon](https://spoj.github.io/anecdata-arena/llm/#llm/all/gemini-4-neon) has narrowed from 80 to 46 Elo.** Helium finished first in 57% of comparable author resamples, down from 66% in the [December 18 snapshot](https://github.com/spoj/anecdata-arena/blob/70305ab/llm/README.md). The middle 95% of differences runs from Neon ahead by 162 to Helium ahead by 373. All 20 Helium comparisons come from [one discussion](https://news.ycombinator.com/item?id=50953587). Without it, Helium has no rank and Neon leads the other 64 models.

**[Gemini 4 Carbon leads on quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality)**, followed by Neon and GPT-6.3 Astra. Carbon leads Neon by 13 Elo, with a range from Neon ahead by 95 to Carbon ahead by 125. [Their direct tally](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-carbon/gemini-4-neon) favors Carbon 8–6 with one tie. Helium fell from second to fourth as its quality sample grew from four comparisons to ten.

The [main ranking](https://spoj.github.io/anecdata-arena/llm/#llm/all) covers **1,613 comparisons from 1,324 comments** by 988 authors in 601 discussions. All 65 releases appear in both All and Quality. The [timeline](https://spoj.github.io/anecdata-arena/llm/#llm/all/time) plots the same scores by release date. [Read about the release gaps](history/README.md) or [browse the 360 comparisons at least 90 days apart](https://spoj.github.io/anecdata-arena/llm/#llm/all/gap/long).

## Follow a model family

Select a family to see its releases newest first. Each keeps its rank across the full field. The comments include every opponent. Select a model and then an opponent to read just their direct comparisons.

| Family | Releases | Comparisons | Between family members | Latest covered |
| --- | ---: | ---: | ---: | --- |
| [Gemini](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/gemini) | 6 | 366 | 54 | Gemini 4 Neon and Gemini Helium |
| [Muse](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/muse) | 1 | 9 | 0 | Muse Ember 1.1 |
| [Qwen](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/qwen) | 14 | 210 | 77 | Qwen4 Max and Qwen4 35B-A3B |
| [DeepSeek](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/deepseek) | 9 | 326 | 66 | V4.1 Flash 1017 and V4.1 Flash 1214 |
| [Kimi](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/kimi) | 7 | 181 | 25 | K3 and K3.1 Pro |

A comparison between families appears in both counts and contributes one verdict to All. [Qwen4 35B vs Qwen3.8 27B](https://spoj.github.io/anecdata-arena/llm/#llm/all/qwen4-35b/qwen3.8-27b) is 10–4 in All. The split is [4–3 with two ties on quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/qwen4-35b/qwen3.8-27b) and [10–1 on speed](https://spoj.github.io/anecdata-arena/llm/#llm/speed/qwen4-35b/qwen3.8-27b). Two users of the RX 7900 XTX reported increases from [66 to 160](https://news.ycombinator.com/item?id=50957676) and [20–30 to about 140](https://news.ycombinator.com/item?id=50957799) tokens per second on switching to Qwen4. [A third user](https://news.ycombinator.com/item?id=50959416) reported a smaller difference on an R9700: Qwen3.8 generated about three quarters as many tokens per second as Qwen4.

## What counts?

The December 19, 2026 update adds 24 comparisons from 19 comments by 19 authors across five discussions, posted December 18–19. A comment can compare two different pairs. We count each pair once in All, then average repeated votes by the same author on the same pair. This leaves 1,587 votes.

We reviewed 1,187 comparisons for all four questions, including 57 earlier comparisons we revisited. The other 426 cover quality alone. Removing 227 comparisons without a quality judgment and 26 with mixed results leaves **1,360** for Quality. Each filter uses only its own [judgments](data/README.md).

| View | Comparisons | Authors | Ranked | Leader | Leader’s range | First | Usable resamples |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| [All](https://spoj.github.io/anecdata-arena/llm/#llm/all) | 1,613 | 988 | 65 | Gemini Helium | 1–8 | 57% | 1,972 / 2,000 |
| [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality) | 1,360 | 865 | 65 | Gemini 4 Carbon | 1–5 | 27% | 1,919 / 2,000 |
| [Choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference) | 244 | 195 | 34 | Gemini 4 Neon | 1–4 | 71% | 3,800 / 20,000 |
| [Speed](https://spoj.github.io/anecdata-arena/llm/#llm/speed) | 175 | 138 | 28 | Qwen3.6 35B-A3B | 1–6 | 22% | 7,163 / 20,000 |
| [Cost](https://spoj.github.io/anecdata-arena/llm/#llm/cost) | 237 | 176 | 41 | DeepSeek V4 Flash | 1–2 | 89% | 2,726 / 20,000 |

The last column counts [author resamples](../README.md#how-it-works) that could rank the same group. The range covers the middle 95% of those ranks. **First** shows how often the leader placed first in those runs.

For Choice, Speed and Cost some comparisons connect only a handful of models. We repeatedly remove models with fewer than two distinct authors comparing them to others still in the group, then rank the largest connected group. We fit all judgments and keep every direct tally available. An unranked model can still have comments. We hold the ranked group fixed and draw ten times as many samples for these three views because so many draws lose a link. The low fractions of usable draws make these ranges especially sensitive to which authors remain.

[Qwen3.6 35B-A3B](https://spoj.github.io/anecdata-arena/llm/#llm/speed/qwen3.6-35b) overtook Neon on speed. The estimate rests on 16 comparisons, none directly against Neon. Qwen3.6 finished first in 22% of usable resamples and Neon in 23%. The three new Qwen speed reports above concern **Qwen4**, not Qwen3.6.

## Combined ranking

| Rank | Model | Comparisons | Authors | Threads | Elo | Rank range |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | Gemini Helium | 20 | 15 | 1 | 1956 | 1–8 |
| 2 | Gemini 4 Neon | 181 | 137 | 51 | 1910 | 1–4 |
| 3 | GPT-6.3 Astra | 74 | 58 | 20 | 1836 | 1–9 |
| 4 | DeepSeek V4.1 Flash 1214 | 37 | 29 | 10 | 1824 | 1–11 |
| 5 | Gemini 4 Hydrogen | 37 | 31 | 16 | 1805 | 2–14 |
| 6 | Gemini 4 Carbon | 71 | 56 | 29 | 1778 | 3–13 |
| 7 | Claude Opus 5.5 | 372 | 309 | 143 | 1748 | 5–12 |
| 8 | Claude Fable 5 | 55 | 51 | 44 | 1701 | 4–21 |
| 9 | GPT-6 Astra | 40 | 36 | 33 | 1696 | 4–23 |
| 10 | Muse Ember 1.1 | 9 | 6 | 1 | 1683 | 4–43 |
| 11 | Claude Fable 5.2 | 173 | 148 | 73 | 1660 | 8–23 |
| 12 | GPT-5.6 Sol | 47 | 38 | 36 | 1649 | 6–30 |
| 13 | Claude Sonnet 5.5 | 77 | 69 | 46 | 1632 | 9–30 |
| 14 | Qwen3.8 Flash Next | 20 | 15 | 12 | 1628 | 4–33 |
| 15 | Kimi K3.1 Pro | 38 | 30 | 20 | 1609 | 9–34 |
| 16 | GPT-6.2 Astra | 117 | 100 | 48 | 1606 | 10–35 |
| 17 | Qwen3.8 Max | 15 | 14 | 9 | 1603 | 5–44 |
| 18 | DeepSeek V4.1 Flash 1017 | 125 | 92 | 47 | 1596 | 12–35 |
| 19 | Qwen4 35B-A3B | 34 | 30 | 15 | 1583 | 9–41 |
| 20 | GPT-6.2 Sol | 67 | 61 | 31 | 1577 | 11–41 |
| 21 | Kimi K3 | 48 | 33 | 26 | 1574 | 11–39 |
| 22 | Qwen3.7 Max | 11 | 6 | 6 | 1560 | 1–64 |
| 23 | Claude Opus 4.5 | 74 | 62 | 57 | 1557 | 11–36 |
| 24 | GPT-5.5 | 52 | 48 | 41 | 1552 | 13–38 |
| 25 | GPT-5.4 | 36 | 34 | 33 | 1551 | 9–44 |
| 26 | DeepSeek V4.1 Flash (Sep) | 38 | 32 | 17 | 1535 | 14–46 |
| 27 | Claude Opus 4.8 | 48 | 45 | 37 | 1534 | 16–44 |
| 28 | Kimi K2.6 | 33 | 24 | 21 | 1529 | 14–45 |
| 29 | Qwen4 Max | 8 | 8 | 7 | 1519 | 4–64 |
| 30 | DeepSeek V4 Flash | 40 | 33 | 28 | 1512 | 16–46 |
| 31 | Kimi K2.5 | 29 | 27 | 20 | 1508 | 13–46 |
| 32 | GPT-6 Luna | 42 | 37 | 29 | 1505 | 17–53 |
| 33 | Claude Opus 4 | 30 | 25 | 23 | 1500 | 12–49 |
| 34 | Kimi K2 Thinking | 13 | 9 | 7 | 1499 | 6–60 |
| 35 | Qwen3.5 397B | 9 | 6 | 6 | 1488 | 6–63 |
| 36 | Claude Opus 4.6 | 67 | 62 | 55 | 1484 | 21–44 |
| 37 | Kimi K2.7 Code | 17 | 14 | 14 | 1472 | 14–57 |
| 38 | DeepSeek V3.2 | 12 | 6 | 9 | 1469 | 1–63 |
| 39 | Claude Sonnet 4.5 | 47 | 44 | 35 | 1457 | 22–50 |
| 40 | Claude Opus 5 | 45 | 36 | 33 | 1457 | 23–57 |
| 41 | Gemini 3 Pro | 41 | 38 | 26 | 1450 | 21–52 |
| 42 | GPT-5.2 | 38 | 34 | 28 | 1411 | 25–59 |
| 43 | Claude Sonnet 4 | 53 | 49 | 45 | 1398 | 29–55 |
| 44 | Claude Opus 4.7 | 38 | 33 | 29 | 1389 | 31–61 |
| 45 | Qwen3.6 35B-A3B | 34 | 29 | 24 | 1379 | 28–62 |
| 46 | DeepSeek V3 | 24 | 22 | 18 | 1376 | 23–61 |
| 47 | Qwen3.8 27B | 49 | 41 | 32 | 1365 | 34–62 |
| 48 | Kimi K2 | 28 | 23 | 18 | 1363 | 29–62 |
| 49 | OpenAI o3 | 41 | 38 | 35 | 1359 | 31–61 |
| 50 | DeepSeek V4 Pro | 43 | 36 | 31 | 1359 | 35–63 |
| 51 | DeepSeek V3.1 | 15 | 13 | 9 | 1346 | 25–64 |
| 52 | Qwen3-Coder 480B | 20 | 15 | 12 | 1333 | 23–64 |
| 53 | Gemini 2.5 Pro | 70 | 62 | 47 | 1333 | 40–61 |
| 54 | Qwen3.6 27B | 28 | 25 | 19 | 1332 | 31–64 |
| 55 | Qwen3.5 27B | 13 | 13 | 8 | 1325 | 25–64 |
| 56 | OpenAI o1 | 35 | 33 | 27 | 1321 | 33–63 |
| 57 | Claude 3.5 Sonnet | 49 | 43 | 40 | 1318 | 38–62 |
| 58 | DeepSeek R1 | 58 | 47 | 39 | 1314 | 40–62 |
| 59 | OpenAI o3-mini | 24 | 22 | 15 | 1309 | 34–64 |
| 60 | Claude 3.7 Sonnet | 52 | 46 | 36 | 1291 | 44–63 |
| 61 | GPT-5 | 51 | 46 | 36 | 1260 | 45–65 |
| 62 | Qwen3-Coder-Next | 15 | 12 | 9 | 1248 | 42–65 |
| 63 | GPT-4o | 68 | 64 | 58 | 1226 | 52–65 |
| 64 | Qwen3.5 35B-A3B | 22 | 21 | 13 | 1184 | 52–65 |
| 65 | Qwen3 235B | 9 | 8 | 6 | 1169 | 40–65 |

Eight releases have fewer than 15 comparisons. The explorer marks them as having limited evidence. For example, Qwen4 Max has eight comparisons and a rank range of 4–64.

## Helium and Ember

Helium’s 20 comparisons come from 15 authors. Nine give a primary verdict on quality, seven on price and four on speed. Some authors answer more than one question. The ten usable [quality comparisons](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-helium) come from just six authors. Helium’s rank range is 1–8 overall and 1–36 on quality.

The [matchup with Neon](https://spoj.github.io/anecdata-arena/llm/#llm/all/gemini-helium/gemini-4-neon) shows why the question matters. All [four cost comparisons](https://spoj.github.io/anecdata-arena/llm/#llm/cost/gemini-helium/gemini-4-neon) favor Helium. The [quality tally](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-helium/gemini-4-neon) is 2–2 with one tie.

- [KradleBench](https://news.ycombinator.com/item?id=50953733) put Helium ahead of Hydrogen and Neon in Minecraft. The [DuoBench author](https://news.ycombinator.com/item?id=50953739) put Helium on par with Neon for storytelling and production quality but below Opus 5.5.
- [RMRFBench](https://news.ycombinator.com/item?id=50958794) ranked Helium first. At high effort, Helium, Neon and Hydrogen each left 65 of 65 servers intact. The [tiebreaker](https://www.rmrfbench.com/index.html#impact) was clean completions: 64 for Helium, 63 for Neon and 62 for Hydrogen.
- The [Linen author](https://news.ycombinator.com/item?id=50956069) found Helium’s image-to-HTML results similar to Neon’s but less faithful to the originals. Average fidelity across three designs was [83.3% for Helium](https://linen.ai/evals/gemini-helium) and [89.3% for Neon](https://linen.ai/evals/gemini-4-neon).
- [One user](https://news.ycombinator.com/item?id=50957325) found the answers worse after the app replaced Hydrogen with Helium. After five unsuccessful turns, the user switched to the more expensive Neon and got an answer in two turns. We counted quality and choice. The user compared the price with Auto, and turns do not measure elapsed time.

[Another reader](https://news.ycombinator.com/item?id=50955245) rated Helium above Hydrogen on both cost and capability. The [AI Benchy author](https://news.ycombinator.com/item?id=50958503) also reported lower cost, but saw more errors in generated SVGs despite better overall results. That counts toward cost, with quality marked mixed. Omitting either KradleBench or RMRFBench drops Helium to fifth on quality. Omitting the app user instead lifts it to first.

[Muse Ember 1.1](https://spoj.github.io/anecdata-arena/llm/#llm/all/muse-ember-1.1) also has just [one discussion](https://news.ycombinator.com/item?id=50925648). Its nine comparisons from six authors put it tenth overall (range 4–43). It ranks 34th on seven quality judgments (range 11–62). [One author testing Rust tasks](https://news.ycombinator.com/item?id=50926577) found Ember as capable as Flash 1017 on high effort at a quarter of the cost, but less capable than Flash 1214. [Another](https://news.ycombinator.com/item?id=50928633) switched routine reviews to Ember and kept GPT-6.2 Sol for higher-level review.

## Fable and Opus

All seven authors who compared [Opus 5.5 with Opus 5](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-opus-5.5/claude-opus-5) on quality favored 5.5. Two recent comments highlight [readable English](https://news.ycombinator.com/item?id=50927754) and [less verbose answers](https://news.ycombinator.com/item?id=50928364). A [different author](https://news.ycombinator.com/item?id=50890757) used the most tokens with GPT-5.5 but chose Opus 5.5 as their model of the year. That counts toward choice alone.

Of 75 comparisons, [53 address quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-fable-5.2/claude-opus-5.5). Fable 5.2 leads Opus 5.5 by **26–18**, with nine ties. [22 express a choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference/claude-fable-5.2/claude-opus-5.5). Opus leads **18–4**. Opus also wins all six speed and all [13 cost judgments](https://spoj.github.io/anecdata-arena/llm/#llm/cost/claude-fable-5.2/claude-opus-5.5).

The sets overlap. [One author](https://news.ycombinator.com/item?id=50787676) judged Fable’s work better and chose Opus on cost. Each view counts the relevant judgment once. An unreported reason or mixed experience adds no vote in that view.

## Astra 6.3

Astra ranks third overall and third on quality. The [launch discussion](https://news.ycombinator.com/item?id=50857431) supplies 25 of its 74 comparisons and 20 of its 63 quality judgments. Removing that discussion leaves Astra third overall and fourth on quality. Removing the [3D discussion](https://news.ycombinator.com/item?id=50899404) instead leaves Astra third overall and puts it first on quality.

[Carbon leads Astra](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-carbon/gpt-6.3-astra) by 28 Elo on quality. The middle 95% of paired differences runs from Astra ahead by 141 to Carbon ahead by 186. The [only direct comparison](https://news.ycombinator.com/item?id=50869664), a physics paper review, favored Astra.

Astra 6.3 leads [Astra 6.2 by 18–2 on quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra/gpt-6.2-astra). One [game developer](https://news.ycombinator.com/item?id=50908138) got better 3D results with fewer tokens. The [RadAIBench author](https://news.ycombinator.com/item?id=50917778) ranked Astra 6.3 first on full CT reports. In [that test](https://radaibench.org/articles/why-impressive-radiology-ai-scores-fall-apart-on-real-ct-reports/), the automated judge, Opus 5.5, found no major errors in 13 of 70 reports from Astra 6.3, eight from Fable 5.2 and seven from Astra 6.2. We counted two comparisons from this one author, pairing the winner with each of the next two finishers.

Five people compared [two simulations of a car crash](https://news.ycombinator.com/item?id=50901134). The creator and [one viewer](https://news.ycombinator.com/item?id=50901461) favored Astra 6.3. Three others gave Fable 5.2 the edge for [following the prompt](https://news.ycombinator.com/item?id=50902090), [humor](https://news.ycombinator.com/item?id=50906865) or [physics](https://news.ycombinator.com/item?id=50909740). In the same thread, [one developer](https://news.ycombinator.com/item?id=50902308) said Opus 5.5 and Qwen4 35B found two reproducible bugs that Astra missed. Astra caught one on a second try.

Four authors expressed a [choice about Astra](https://spoj.github.io/anecdata-arena/llm/#llm/preference/gpt-6.3-astra). One [preferred 6.3 to 6.2](https://news.ycombinator.com/item?id=50867891), another [stayed with Opus 5.5](https://news.ycombinator.com/item?id=50877600) and a third [would take $200 of Astra 6.3 over $800 of Sol 5.6](https://news.ycombinator.com/item?id=50912181). The [fourth](https://news.ycombinator.com/item?id=50931780) alternated Astra and Neon for implementation and review, preferring both to Fable 5.2. Astra ranks tenth among 34 for choice, with a range of 3–27.

[Astra leads Neon 5–1](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra/gemini-4-neon) on quality with one [web development tie](https://news.ycombinator.com/item?id=50865734). [One developer](https://news.ycombinator.com/item?id=50946222) said Astra diagnosed an interaction between a Windows setting and a CSS rule without the hints Neon needed. [Another](https://news.ycombinator.com/item?id=50957336) found them about equal at coding, with Astra faster, but preferred Neon’s technical writing after it rewrote a README. Across all opponents Neon ranks 15 Elo above Astra on quality.

The author of a [game port](https://news.ycombinator.com/item?id=50865282) reported progress with Astra after both Fable and Opus failed. In [another test](https://news.ycombinator.com/item?id=50864237) Astra stopped early and Fable was still running. The original verdict credited Fable’s persistence. The separate judgments leave the result open.

## DeepSeek V4.1 Flash 1214

[Flash 1214](https://spoj.github.io/anecdata-arena/llm/#llm/all/deepseek-v4.1-flash-1214) ranks fourth overall (range 1–11) and seventh on [quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4.1-flash-1214) (range 3–20). Its 37 comparisons come from 29 authors across ten discussions. The [launch thread](https://news.ycombinator.com/item?id=50889013) supplies 12 of 30 quality judgments. Leaving that thread out puts 1214 fifth overall and sixth on quality.

[Flash 1214 leads 1017](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4.1-flash-1214/deepseek-v4.1-flash-1017) **11–0 on quality with one tie**, and 12–0 with one tie overall. The [Requesty team](https://news.ycombinator.com/item?id=50925036) reported [113 of 129 coding tasks solved versus 94](https://www.requesty.ai/blog/deepseek-v4-1-flash-1214-coding-benchmark). On [another test](https://news.ycombinator.com/item?id=50924514), the two versions were within the margin of error. That tester rated Kimi K3.1 Pro slightly higher than 1214 but recommended Flash for value. It finished in 98 minutes versus 437 for Kimi.

In the [three comparisons with Neon](https://spoj.github.io/anecdata-arena/llm/#llm/all/deepseek-v4.1-flash-1214/gemini-4-neon), Flash won on [API affordability](https://news.ycombinator.com/item?id=50901847). Neon won on [figures](https://news.ycombinator.com/item?id=50896933) and [optimizing Metal and Triton kernels](https://news.ycombinator.com/item?id=50936383). In [a test of 71 TypeScript and Rust tasks](https://news.ycombinator.com/item?id=50927170), Opus 5.5 solved 70, Astra 6.3 solved 57 and Flash solved 56. The author ran Opus in Claude Code and the other models in Pi, so the differences also reflect the tools.

## Price and wait scenarios

We use the combined quality estimates for the 11 models with [price and speed assumptions](history/models.json). The [scenario CSV](outputs/scenarios.csv) asks what would happen if each doubling of output cost **or** generation time offset a 50-point quality lead. We chose 50 Elo as an illustration. The scenarios apply one penalty at a time and recenter each set of scores at 1,500. Neon leads Hydrogen in both examples, by 11 Elo in the price example and 37 in the wait example. Neither changes the rankings or the comments in the explorer.

For 1,000 baseline output tokens, the assumed dollar cost equals the output price per million times relative response length divided by 1,000. Seconds equal 1,000 times relative response length divided by tokens per second. The [input assumptions](history/models.json) use list prices and estimated response lengths and speeds. For example, Astra 6.3 uses 1.55 times the baseline length and an estimated 55 tokens per second.

The [earlier model](https://github.com/spoj/anecdata-arena/blob/07d85bf/llm/outputs/arena_results.json) inferred penalties of about 101 Elo per doubling of price and 397 per doubling of wait from 121 comparisons originally tagged for cost or speed. Those are exploratory estimates from people who chose to discuss these issues. They do not establish how much users generally value money or time.

Billing and output length can even reverse a comparison. [One practitioner](https://news.ycombinator.com/item?id=49900406) reported $0.11 per task for Opus and $0.21 for Sonnet. The output-only assumptions would instead make Opus 2.4 times as expensive. The cost view records that practitioner’s result.

## Reproducing the fits

[Build and verify](../README.md#reproduce) from the [combined table](data/pairs_hn.jsonl) and [archived comments](evidence/hn_raw.jsonl). All uses a ridge penalty of 0.02, quality 0.05 and the three smaller views 0.08. Each fit applies the author cap after selecting its judgments. The original `axis` field describes why a verdict was selected. Both All and Quality include release gap counts and resampled score differences for the timeline. In the JSON, `observed` is All, `fits` holds the four questions, and `scenarios` holds the hypothetical scores.
