# LLM progress over time

[See progress below the ranking](https://spoj.github.io/anecdata-arena/llm/#llm/all/time) · [Release dates and sources](models.json) · [All comparisons](../data/pairs_hn.jsonl) · [Source comments](../evidence/hn_raw.jsonl) · [Results](../outputs/arena_results.json)

The timeline plots the scores from the [main ranking](https://spoj.github.io/anecdata-arena/llm/#llm/all). **All** uses 1,451 comparisons from 1,197 comments. [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/time) uses 1,235 comparisons from 1,025 comments. Both include all 62 models. Comments run from January 2, 2025 through December 14, 2026.

## How much better did the work get?

All puts [Astra 6.3 ahead of GPT-4o by 611 Elo](https://spoj.github.io/anecdata-arena/llm/#llm/all/gpt-6.3-astra/gpt-4o). The middle 95% of resampled differences runs from +379 to +917. To isolate how people judged the work, the examples below use **Quality**.

Pick any model as the baseline. The dots show the estimated gap in Elo for each release. Select a quarter to see the models, dates, estimated ranges and direct wins, losses and ties. Each date links to the release discussion. Each model links to its comparisons with the baseline.

| Model | Release | Estimated gap vs GPT-4o | Middle 95% of resampled gaps | Direct W · L · T |
| --- | --- | ---: | ---: | ---: |
| [DeepSeek R1](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-r1/gpt-4o) | Jan 2025 | +103 | −15 to +228 | 5 · 0 · 2 |
| [OpenAI o3](https://spoj.github.io/anecdata-arena/llm/#llm/quality/openai-o3/gpt-4o) | Apr 2025 | +166 | +22 to +334 | 7 · 2 · 0 |
| [Qwen3 235B](https://spoj.github.io/anecdata-arena/llm/#llm/quality/qwen3-235b/gpt-4o) | Apr 2025 | −278 | −573 to +11 | None |
| [Kimi K2](https://spoj.github.io/anecdata-arena/llm/#llm/quality/kimi-k2/gpt-4o) | Jul 2025 | +93 | −78 to +291 | 1 · 1 · 0 |
| [GPT-5](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-5/gpt-4o) | Aug 2025 | +49 | −96 to +222 | 3 · 8 · 0 |
| [Claude Opus 4.5](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-opus-4.5/gpt-4o) | Nov 2025 | +383 | +249 to +568 | 1 · 0 · 0 |
| [DeepSeek V4.1 Flash 1017](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4.1-flash-1017/gpt-4o) | Oct 2026 | +296 | +102 to +528 | None |
| [Kimi K3.1 Pro](https://spoj.github.io/anecdata-arena/llm/#llm/quality/kimi-k3.1-pro/gpt-4o) | Oct 2026 | +337 | +121 to +581 | None |
| [Qwen4 Max](https://spoj.github.io/anecdata-arena/llm/#llm/quality/qwen4-max/gpt-4o) | Nov 2026 | +337 | −82 to +808 | None |
| [Qwen4 35B-A3B](https://spoj.github.io/anecdata-arena/llm/#llm/quality/qwen4-35b/gpt-4o) | Dec 2026 | +297 | +80 to +542 | None |
| [GPT-6.3 Astra](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra/gpt-4o) | Dec 2026 | +797 | +585 to +1,176 | None |

The distinction matters. Eight of eleven direct comparisons favored GPT-4o over GPT-5, including one about [keeping track of characters in a story](https://news.ycombinator.com/item?id=44842280). GPT-5 came out slightly ahead when we included all other opponents. Its range spans zero. For Astra and GPT-4o the entire estimate is indirect. The explorer links to one chain of actual matchups so you can inspect the evidence. The fit uses every comparison.

### Comparing generations in one family

The [October DeepSeek V4.1 Flash 1017 and R1](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4.1-flash-1017/deepseek-r1) have no direct comparisons or common opponents in this sample. Longer chains of comparisons put Flash 192 Elo ahead on quality. It finished ahead in 1,868 of 1,929 comparable resamples, with a middle 95% range of −9 to +417 Elo. The [September and October Flash releases](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4.1-flash-1017/deepseek-v4.1-flash) have six direct comparisons. Four favor October, one favors September and one is a tie.

## How far apart were the releases?

The [combined ranking](https://spoj.github.io/anecdata-arena/llm/#llm/all/time) has direct evidence for 244 of 434 pairs under 90 days apart and 156 of 1,457 at least 90 days apart. The following breakdown uses **Quality**.

| Release gap | Pairs with a direct comparison | Comparisons | Newer won | Older won | Ties |
| --- | ---: | ---: | ---: | ---: | ---: |
| Same day | 6 / 6 | 32 | — | — | 4 |
| 1–29 days | 89 / 143 | 391 | 176 | 153 | 62 |
| 30–89 days | 136 / 285 | 499 | 240 | 173 | 86 |
| 90–179 days | 77 / 352 | 144 | 72 | 52 | 20 |
| 180–364 days | 55 / 562 | 134 | 77 | 37 | 20 |
| [365+ days](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gap/365) | 19 / 543 | 35 | 18 | 13 | 4 |

We found direct comments for **231 of 434** pairs released less than 90 days apart, versus **151 of 1,457** at least 90 days apart. In those [313 longer-gap comparisons](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gap/long) the newer model won 167 times, the older one 102 times, with 44 ties. The widest gap was 824 days. [One author](https://news.ycombinator.com/item?id=50003331) thought Claude 3.5 Sonnet anticipated a reader’s background better than Opus 5.5.

These fractions describe coverage of the selected roster. We deliberately looked for comparisons between generations, including older models that people remembered fondly. Model availability, tasks and who chose to comment changed over time. The counts cannot tell us how often a typical user compared models or how much better a model would be on a fixed task.

## What went into the estimates?

- We searched Hacker News by model name and release discussion across each quarter and checked selected comments and their threads against the HN API. The [combined table](../data/pairs_hn.jsonl) includes 507 original comparisons, 483 selected for quality and 461 more involving Qwen, DeepSeek or Kimi. The [judgments](../data/judgments.jsonl) supply 381, 483 and 371 quality verdicts respectively.
- We kept at most two different pairs per comment. A direct quality judgment requires an explicit comparison or an author reporting the two results on the same task. A tie requires parity on that task. Price, speed and switching alone do not count toward quality.
- The [labeling guide](../data/README.md) describes which revisions we grouped together. The release gap measures days between the first public releases of the named models. The explorer flags models with fewer than 15 comparisons in the selected view.
- Direct counts use the original judgments. For the Quality Bradley–Terry fit, each author contributes at most one vote per pair, giving half a win to each model for a tie. This yields 1,224 votes. We use a ridge penalty of 0.05 and no time discount. An advantage of 100 Elo corresponds to about a 64% win probability under the model.
- We resample authors together with all their judgments. In 1,929 of 2,000 draws all 62 models stayed connected. For each pair we subtract the two scores within each draw and report the middle 95% of those differences. The range shows sensitivity to the authors sampled. It leaves the model selection, searches and editorial judgments fixed.

[Build and verification commands](../../README.md#reproduce)
