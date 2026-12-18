# LLM progress over time

[See progress below the ranking](https://spoj.github.io/anecdata-arena/llm/#llm/all/time) · [Release dates and sources](models.json) · [All comparisons](../data/pairs_hn.jsonl) · [Source comments](../evidence/hn_raw.jsonl) · [Results](../outputs/arena_results.json)

The timeline plots the scores from the [main ranking](https://spoj.github.io/anecdata-arena/llm/#llm/all). **All** uses 1,589 comparisons from 1,305 comments. [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/time) uses 1,348 comparisons from 1,113 comments. Both include all 65 models. Comments run from January 2, 2025 through December 18, 2026.

## How much better did the work get?

All puts [Astra 6.3 ahead of GPT-4o by 600 Elo](https://spoj.github.io/anecdata-arena/llm/#llm/all/gpt-6.3-astra/gpt-4o). The middle 95% of resampled differences runs from +401 to +897. To isolate how people judged the work, the examples below use **Quality**.

Pick any model as the baseline. The dots show the estimated gap in Elo for each release. Select a quarter to see the models, dates, estimated ranges and direct wins, losses and ties. Each date links to the release discussion. Each model links to its comparisons with the baseline.

| Model | Release | Estimated gap vs GPT-4o | Middle 95% of resampled gaps | Direct W · L · T |
| --- | --- | ---: | ---: | ---: |
| [DeepSeek R1](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-r1/gpt-4o) | Jan 2025 | +103 | −15 to +225 | 5 · 0 · 2 |
| [OpenAI o3](https://spoj.github.io/anecdata-arena/llm/#llm/quality/openai-o3/gpt-4o) | Apr 2025 | +166 | +25 to +334 | 7 · 2 · 0 |
| [Qwen3 235B](https://spoj.github.io/anecdata-arena/llm/#llm/quality/qwen3-235b/gpt-4o) | Apr 2025 | −277 | −593 to +22 | None |
| [Kimi K2](https://spoj.github.io/anecdata-arena/llm/#llm/quality/kimi-k2/gpt-4o) | Jul 2025 | +93 | −90 to +286 | 1 · 1 · 0 |
| [GPT-5](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-5/gpt-4o) | Aug 2025 | +49 | −109 to +223 | 3 · 8 · 0 |
| [Claude Opus 4.5](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-opus-4.5/gpt-4o) | Nov 2025 | +372 | +227 to +575 | 1 · 0 · 0 |
| [DeepSeek V4.1 Flash 1017](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4.1-flash-1017/gpt-4o) | Oct 2026 | +247 | +48 to +481 | None |
| [Kimi K3.1 Pro](https://spoj.github.io/anecdata-arena/llm/#llm/quality/kimi-k3.1-pro/gpt-4o) | Oct 2026 | +368 | +165 to +629 | None |
| [Qwen4 Max](https://spoj.github.io/anecdata-arena/llm/#llm/quality/qwen4-max/gpt-4o) | Nov 2026 | +331 | −80 to +739 | None |
| [Qwen4 35B-A3B](https://spoj.github.io/anecdata-arena/llm/#llm/quality/qwen4-35b/gpt-4o) | Dec 2026 | +351 | +129 to +614 | None |
| [Muse Ember 1.1](https://spoj.github.io/anecdata-arena/llm/#llm/quality/muse-ember-1.1/gpt-4o) | Dec 2026 | +237 | −102 to +554 | None |
| [GPT-6.3 Astra](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra/gpt-4o) | Dec 2026 | +689 | +483 to +985 | None |
| [DeepSeek V4.1 Flash 1214](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4.1-flash-1214/gpt-4o) | Dec 2026 | +525 | +288 to +837 | None |
| [Gemini Helium](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-helium/gpt-4o) | Dec 2026 | +706 | +291 to +1,281 | None |

The distinction matters. Eight of eleven direct comparisons favored GPT-4o over GPT-5, including one about [keeping track of characters in a story](https://news.ycombinator.com/item?id=44842280). GPT-5 came out slightly ahead when we included all other opponents. Its range spans zero. For Astra and GPT-4o the entire estimate is indirect. The explorer links to one chain of actual matchups so you can inspect the evidence. The fit uses every comparison.

### Comparing generations in one family

The [October DeepSeek V4.1 Flash 1017 and R1](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4.1-flash-1017/deepseek-r1) have no direct comparisons or common opponents in this sample. Longer chains of comparisons put Flash 1017 144 Elo ahead on quality (1,513 of 1,655 comparable resamples, middle 95% range −56 to +382 Elo).

The [December V4.1 Flash 1214](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4.1-flash-1214/deepseek-r1) stands 422 Elo ahead of R1 (1,655 of 1,655 resamples, +185 to +713) and 278 Elo ahead of [1017](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4.1-flash-1214/deepseek-v4.1-flash-1017) (+138 to +472). Eleven direct quality judgments favor 1214 and [one is a tie](https://news.ycombinator.com/item?id=50924514). The [September and October Flash releases](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4.1-flash-1017/deepseek-v4.1-flash) have seven direct comparisons. Five favor October, one favors September and one is a tie.

## How far apart were the releases?

The [combined ranking](https://spoj.github.io/anecdata-arena/llm/#llm/all/time) has direct evidence for 264 of 480 pairs under 90 days apart and 164 of 1,600 at least 90 days apart. The following breakdown uses **Quality**.

| Release gap | Pairs with a direct comparison | Comparisons | Newer won | Older won | Ties |
| --- | ---: | ---: | ---: | ---: | ---: |
| Same day | 6 / 6 | 32 | — | — | 4 |
| 1–29 days | 95 / 162 | 433 | 200 | 169 | 64 |
| 30–89 days | 146 / 312 | 560 | 276 | 190 | 94 |
| 90–179 days | 78 / 376 | 149 | 74 | 54 | 21 |
| 180–364 days | 58 / 616 | 138 | 79 | 38 | 21 |
| [365+ days](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gap/365) | 20 / 608 | 36 | 19 | 13 | 4 |

We found direct comments for **247 of 480** pairs released less than 90 days apart, versus **156 of 1,600** at least 90 days apart. In those [323 longer-gap comparisons](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gap/long) the newer model won 172 times, the older one 105 times, with 46 ties. The widest gap was 824 days. [One author](https://news.ycombinator.com/item?id=50003331) thought Claude 3.5 Sonnet anticipated a reader’s background better than Opus 5.5.

These fractions describe coverage of the selected roster. We deliberately looked for comparisons between generations, including older models that people remembered fondly. Model availability, tasks and who chose to comment changed over time. The counts cannot tell us how often a typical user compared models or how much better a model would be on a fixed task.

## What went into the estimates?

- We searched Hacker News by model name and release discussion across each quarter and checked selected comments and their threads against the HN API. The [combined table](../data/pairs_hn.jsonl) includes 507 original comparisons, 483 selected for quality, 461 more involving Qwen, DeepSeek or Kimi, and 138 from December 14–18. The [judgments](../data/judgments.jsonl) supply 381, 483, 371 and 113 quality verdicts respectively.
- We kept at most two different pairs per comment. A direct quality judgment requires an explicit comparison or an author reporting the two results on the same task. A tie requires parity on that task. Price, speed and switching alone do not count toward quality.
- The [labeling guide](../data/README.md) describes which revisions we grouped together. The release gap measures days between the first public releases of the named models. The explorer flags models with fewer than 15 comparisons in the selected view.
- Direct counts use the original judgments. For the Quality Bradley–Terry fit, each author contributes at most one vote per pair, giving half a win to each model for a tie. This yields 1,330 votes. We use a ridge penalty of 0.05 and no time discount. An advantage of 100 Elo corresponds to about a 64% win probability under the model.
- We resample authors together with all their judgments. In 1,655 of 2,000 draws all 65 models stayed connected. For each pair we subtract the two scores within each draw and report the middle 95% of those differences. The range shows sensitivity to the authors sampled. It leaves the model selection, searches and editorial judgments fixed.

[Build and verification commands](../../README.md#reproduce)
