# LLM progress over time

[See progress below the ranking](https://spoj.github.io/anecdata-arena/llm/#llm/all/time) · [Release dates and sources](models.json) · [All comparisons](../data/pairs_hn.jsonl) · [Source comments](../evidence/hn_raw.jsonl) · [Results](../outputs/arena_results.json)

The timeline is part of the [main ranking](https://spoj.github.io/anecdata-arena/llm/#llm). It plots the scores for the selected filter. **All** uses 990 comparisons from 812 comments. [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/time) uses 864 of those comparisons from 713 comments. The 38 models and their release dates are the same in both. The comments run from January 3, 2025 through December 14, 2026. People were still comparing GPT-4o, Claude 3.5 Sonnet and OpenAI o1 in 2025.

## How much better did the work get?

The mixed verdicts in All put [Astra 6.3 ahead of GPT-4o by 649 Elo](https://spoj.github.io/anecdata-arena/llm/#llm/all/gpt-6.3-astra/gpt-4o). The middle 95% of resampled differences runs from +380 to +1,042. To isolate how people judged the work, the examples below use **Quality**.

Pick any model as the baseline. The dots show the estimated gap in Elo for each release. Select a quarter to see the models, dates, estimated ranges and direct wins, losses and ties. Each date links to the release discussion. Each model links to its comparisons with the baseline.

| Model | Release | Estimated gap vs GPT-4o | Middle 95% of resampled gaps | Direct W · L · T |
| --- | --- | ---: | ---: | ---: |
| [DeepSeek R1](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-r1/gpt-4o) | Jan 2025 | +133 | −24 to +300 | 4 · 0 · 0 |
| [OpenAI o3](https://spoj.github.io/anecdata-arena/llm/#llm/quality/openai-o3/gpt-4o) | Apr 2025 | +147 | +3 to +339 | 7 · 2 · 0 |
| [GPT-5](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-5/gpt-4o) | Aug 2025 | +43 | −123 to +232 | 3 · 8 · 0 |
| [Claude Opus 4.5](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-opus-4.5/gpt-4o) | Nov 2025 | +372 | +215 to +589 | 1 · 0 · 0 |
| [GPT-6.3 Astra](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra/gpt-4o) | Dec 2026 | +787 | +513 to +1,228 | None |

The distinction matters. Eight of eleven direct comparisons favored GPT-4o over GPT-5, including one about [keeping track of characters in a story](https://news.ycombinator.com/item?id=44842280). GPT-5 came out slightly ahead when we included all other opponents. Its range spans zero. For Astra and GPT-4o the entire estimate is indirect. The explorer links to one chain of actual matchups so you can inspect the evidence. The fit uses every comparison.

## How far apart were the releases?

The [combined ranking](https://spoj.github.io/anecdata-arena/llm/#llm/all/time) has direct evidence for 120 of 150 pairs under 90 days apart and 79 of 553 at least 90 days apart. The following breakdown uses **Quality**. For releases at least 90 days apart the same 190 judgments appear in both.

| Release gap | Pairs with a direct comparison | Comparisons | Newer won | Older won | Ties |
| --- | ---: | ---: | ---: | ---: | ---: |
| Same day | 3 / 3 | 20 | — | — | 3 |
| 1–29 days | 40 / 45 | 273 | 123 | 108 | 42 |
| 30–89 days | 75 / 102 | 381 | 204 | 127 | 50 |
| 90–179 days | 30 / 109 | 65 | 39 | 22 | 4 |
| 180–364 days | 34 / 185 | 95 | 63 | 26 | 6 |
| [365+ days](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gap/365) | 15 / 259 | 30 | 17 | 12 | 1 |

We found direct comments for **118 of 150** pairs released less than 90 days apart, versus **79 of 553** at least 90 days apart. In those [190 longer-gap comparisons](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gap/long) the newer model won 119 times, the older one 60 times, with 11 ties. The widest gap was 824 days. [One author](https://news.ycombinator.com/item?id=50003331) thought Claude 3.5 Sonnet anticipated a reader’s background better than Opus 5.5.

These fractions describe coverage of the selected roster. We deliberately looked for comparisons between generations, including older models that people remembered fondly. Model availability, tasks and who chose to comment changed over time. The counts cannot tell us how often a typical user compared models or how much better a model would be on a fixed task.

## What went into the estimates?

- We searched Hacker News by model name and release discussion across each quarter. We checked selected comments and their discussion threads against the HN API. The [combined table](../data/pairs_hn.jsonl) contains 483 comparisons selected for quality and 507 original comparisons. The [judgments](../data/judgments.jsonl) supply 381 quality verdicts from the original sample.
- We used the [quality criteria](../data/README.md) and kept at most two different pairs per comment. A direct judgment requires an explicit comparison or an author reporting the two results on the same task. A tie requires parity on that task. Price, speed and switching alone do not count. The notes explain how we read the historical sources. The build checks the excerpt against the archived text.
- We chose notable releases in each quarter, including Qwen3-Coder 480B for coding and Qwen3.6 27B and Qwen3.8 27B for local use. Those three have just 6, 13 and 13 comparisons respectively. The explorer flags models with fewer than 15. The release gap measures days between first public releases of the named models. We group minor revisions of 3.5 Sonnet, Gemini 2.5 Pro and full-size R1, including R1-0528. We exclude o1-preview, o3-pro, distilled R1 and different Qwen sizes from those labels.
- Direct counts use the original judgments. For the Quality Bradley–Terry fit, each author contributes at most one vote per pair, giving half a win to each model for a tie. This yields 858 votes. We use a ridge penalty of 0.05 and no time discount. An advantage of 100 Elo corresponds to about a 64% win probability under the model.
- We resample authors together with all their judgments. In 1,987 of 2,000 draws all 38 models stayed connected. For each pair we subtract the two scores within each draw and report the middle 95% of those differences. The range shows sensitivity to the authors sampled. It leaves the model selection, searches and editorial judgments fixed.

[Build and verification commands](../../README.md#reproduce)
