# LLM progress over time

[See progress below the ranking](https://spoj.github.io/anecdata-arena/llm/#llm/all/time) · [Release dates and sources](models.json) · [All comparisons](../data/pairs_hn.jsonl) · [Source comments](../evidence/hn_raw.jsonl) · [Results](../outputs/arena_results.json)

The timeline plots the scores from the [main ranking](https://spoj.github.io/anecdata-arena/llm/#llm/all). **All** uses 1,494 comparisons from 1,230 comments. [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/time) uses 1,271 comparisons from 1,054 comments. Both include all 63 models. Comments run from January 2, 2025 through December 15, 2026.

## How much better did the work get?

All puts [Astra 6.3 ahead of GPT-4o by 639 Elo](https://spoj.github.io/anecdata-arena/llm/#llm/all/gpt-6.3-astra/gpt-4o). The middle 95% of resampled differences runs from +429 to +938. To isolate how people judged the work, the examples below use **Quality**.

Pick any model as the baseline. The dots show the estimated gap in Elo for each release. Select a quarter to see the models, dates, estimated ranges and direct wins, losses and ties. Each date links to the release discussion. Each model links to its comparisons with the baseline.

| Model | Release | Estimated gap vs GPT-4o | Middle 95% of resampled gaps | Direct W · L · T |
| --- | --- | ---: | ---: | ---: |
| [DeepSeek R1](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-r1/gpt-4o) | Jan 2025 | +103 | −14 to +232 | 5 · 0 · 2 |
| [OpenAI o3](https://spoj.github.io/anecdata-arena/llm/#llm/quality/openai-o3/gpt-4o) | Apr 2025 | +166 | +27 to +336 | 7 · 2 · 0 |
| [Qwen3 235B](https://spoj.github.io/anecdata-arena/llm/#llm/quality/qwen3-235b/gpt-4o) | Apr 2025 | −277 | −579 to +10 | None |
| [Kimi K2](https://spoj.github.io/anecdata-arena/llm/#llm/quality/kimi-k2/gpt-4o) | Jul 2025 | +93 | −81 to +296 | 1 · 1 · 0 |
| [GPT-5](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-5/gpt-4o) | Aug 2025 | +49 | −99 to +229 | 3 · 8 · 0 |
| [Claude Opus 4.5](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-opus-4.5/gpt-4o) | Nov 2025 | +377 | +233 to +568 | 1 · 0 · 0 |
| [DeepSeek V4.1 Flash 1017](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4.1-flash-1017/gpt-4o) | Oct 2026 | +268 | +68 to +526 | None |
| [Kimi K3.1 Pro](https://spoj.github.io/anecdata-arena/llm/#llm/quality/kimi-k3.1-pro/gpt-4o) | Oct 2026 | +369 | +164 to +636 | None |
| [Qwen4 Max](https://spoj.github.io/anecdata-arena/llm/#llm/quality/qwen4-max/gpt-4o) | Nov 2026 | +354 | −47 to +839 | None |
| [Qwen4 35B-A3B](https://spoj.github.io/anecdata-arena/llm/#llm/quality/qwen4-35b/gpt-4o) | Dec 2026 | +303 | +85 to +562 | None |
| [GPT-6.3 Astra](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra/gpt-4o) | Dec 2026 | +818 | +603 to +1,181 | None |
| [DeepSeek V4.1 Flash 1214](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4.1-flash-1214/gpt-4o) | Dec 2026 | +569 | +321 to +942 | None |

The distinction matters. Eight of eleven direct comparisons favored GPT-4o over GPT-5, including one about [keeping track of characters in a story](https://news.ycombinator.com/item?id=44842280). GPT-5 came out slightly ahead when we included all other opponents. Its range spans zero. For Astra and GPT-4o the entire estimate is indirect. The explorer links to one chain of actual matchups so you can inspect the evidence. The fit uses every comparison.

### Comparing generations in one family

The [October DeepSeek V4.1 Flash 1017 and R1](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4.1-flash-1017/deepseek-r1) have no direct comparisons or common opponents in this sample. Longer chains of comparisons put Flash 1017 165 Elo ahead on quality (1,805 of 1,925 comparable resamples, middle 95% range −43 to +403 Elo). The new [December V4.1 Flash 1214](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4.1-flash-1214/deepseek-r1) stands 466 Elo ahead of R1 (1,924 of 1,925 resamples, +203 to +840) and 302 Elo ahead of [1017](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4.1-flash-1214/deepseek-v4.1-flash-1017) (+107 to +588) on 6–0 direct quality judgments. The [September and October Flash releases](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4.1-flash-1017/deepseek-v4.1-flash) have six direct comparisons. Four favor October, one favors September and one is a tie.

## How far apart were the releases?

The [combined ranking](https://spoj.github.io/anecdata-arena/llm/#llm/all/time) has direct evidence for 251 of 448 pairs under 90 days apart and 159 of 1,505 at least 90 days apart. The following breakdown uses **Quality**.

| Release gap | Pairs with a direct comparison | Comparisons | Newer won | Older won | Ties |
| --- | ---: | ---: | ---: | ---: | ---: |
| Same day | 6 / 6 | 32 | — | — | 4 |
| 1–29 days | 91 / 149 | 408 | 181 | 163 | 64 |
| 30–89 days | 140 / 293 | 514 | 251 | 177 | 86 |
| 90–179 days | 78 / 360 | 146 | 73 | 53 | 20 |
| 180–364 days | 57 / 580 | 136 | 79 | 37 | 20 |
| [365+ days](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gap/365) | 19 / 565 | 35 | 18 | 13 | 4 |

We found direct comments for **237 of 448** pairs released less than 90 days apart, versus **154 of 1,505** at least 90 days apart. In those [317 longer-gap comparisons](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gap/long) the newer model won 170 times, the older one 103 times, with 44 ties. The widest gap was 824 days. [One author](https://news.ycombinator.com/item?id=50003331) thought Claude 3.5 Sonnet anticipated a reader’s background better than Opus 5.5.

These fractions describe coverage of the selected roster. We deliberately looked for comparisons between generations, including older models that people remembered fondly. Model availability, tasks and who chose to comment changed over time. The counts cannot tell us how often a typical user compared models or how much better a model would be on a fixed task.

## What went into the estimates?

- We searched Hacker News by model name and release discussion across each quarter and checked selected comments and their threads against the HN API. The [combined table](../data/pairs_hn.jsonl) includes 507 original comparisons, 483 selected for quality, 461 more involving Qwen, DeepSeek or Kimi, and 43 from December 14–15. The [judgments](../data/judgments.jsonl) supply 381, 483, 371 and 36 quality verdicts respectively.
- We kept at most two different pairs per comment. A direct quality judgment requires an explicit comparison or an author reporting the two results on the same task. A tie requires parity on that task. Price, speed and switching alone do not count toward quality.
- The [labeling guide](../data/README.md) describes which revisions we grouped together. The release gap measures days between the first public releases of the named models. The explorer flags models with fewer than 15 comparisons in the selected view.
- Direct counts use the original judgments. For the Quality Bradley–Terry fit, each author contributes at most one vote per pair, giving half a win to each model for a tie. This yields 1,260 votes. We use a ridge penalty of 0.05 and no time discount. An advantage of 100 Elo corresponds to about a 64% win probability under the model.
- We resample authors together with all their judgments. In 1,925 of 2,000 draws all 63 models stayed connected. For each pair we subtract the two scores within each draw and report the middle 95% of those differences. The range shows sensitivity to the authors sampled. It leaves the model selection, searches and editorial judgments fixed.

[Build and verification commands](../../README.md#reproduce)
