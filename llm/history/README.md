# When were these comparisons made?

The [quality timeline](https://spoj.github.io/anecdata-arena/llm/#llm/quality/time) groups models by **release date**. It always uses estimated Elo, even when the leaderboard is sorted by Conservative score. The table below counts comments by **posting date**. These answer different questions. A 2026 comparison of two older models belongs in 2026 below.

## Monthly coverage

[Download the monthly counts](coverage.csv). Each comment counts once in its posting month. The rows labeled 2025 and 2026 are annual totals.

| UTC period | HN comment bodies | Shortlisted | Scored comments | With quality verdict | Scored comparisons |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2025 | 3,264,297 | 19,564 | 1,964 | 1,454 | 2,895 |
| 2025-01 | 276,952 | 1,719 | 194 | 152 | 252 |
| 2025-02 | 268,451 | 1,420 | 190 | 137 | 261 |
| 2025-03 | 270,822 | 1,157 | 102 | 78 | 161 |
| 2025-04 | 256,945 | 1,717 | 225 | 171 | 383 |
| 2025-05 | 242,092 | 1,431 | 113 | 81 | 180 |
| 2025-06 | 230,753 | 1,351 | 127 | 89 | 197 |
| 2025-07 | 271,129 | 1,554 | 115 | 80 | 182 |
| 2025-08 | 288,485 | 2,591 | 319 | 230 | 435 |
| 2025-09 | 293,417 | 1,377 | 124 | 92 | 158 |
| 2025-10 | 294,212 | 1,457 | 141 | 114 | 211 |
| 2025-11 | 274,704 | 1,599 | 152 | 109 | 210 |
| 2025-12 | 296,335 | 2,191 | 162 | 121 | 265 |
| 2026 | 3,717,879 | 50,824 | 5,166 | 3,629 | 7,460 |
| 2026-01 | 331,036 | 2,101 | 148 | 120 | 271 |
| 2026-02 | 296,864 | 3,197 | 331 | 241 | 471 |
| 2026-03 | 315,949 | 2,456 | 207 | 131 | 308 |
| 2026-04 | 302,906 | 4,504 | 499 | 347 | 703 |
| 2026-05 | 309,988 | 3,581 | 432 | 271 | 589 |
| 2026-06 | 316,810 | 5,152 | 579 | 414 | 808 |
| 2026-07 | 313,928 | 5,321 | 613 | 420 | 917 |
| 2026-08 | 312,043 | 4,768 | 507 | 339 | 672 |
| 2026-09 | 324,388 | 5,364 | 592 | 416 | 864 |
| 2026-10 | 326,244 | 3,981 | 394 | 289 | 536 |
| 2026-11 | 310,359 | 4,894 | 476 | 352 | 698 |
| 2026-12 | 257,364 | 5,505 | 388 | 289 | 623 |

December 2026 stops on the 24th at 14:00 UTC (exclusive). We screened 6,982,176 indexed comment bodies, excluding placeholders and adding rediscovered public comments. Sol evaluated 153,742 candidates. The two readers received the same 70,388 shortlisted comments. The source cross-check traversed 723 UTC dates, including the partial last day. That checks the search traversal, not whether every historical HN record survives.

**72.5% of scored comments are from 2026.** We apply the same inclusion rules throughout, not equal quotas or weights by month. A popular launch can still dominate a period. The shortlist depends on detectable names and comparisons; shorthand, replies with missing context and comments about unreleased or ambiguous versions are harder to include. See [selection and weighting](../data/README.md).

## How often do people compare different generations?

This is the Quality view. “Pairs seen” counts distinct unordered matchups out of all possible pairs of the 338 releases with evidence in All. Counts include unranked releases. Same-day pairs have no newer member.

| Release gap | Pairs seen | Comparisons | Newer won | Older won | Ties |
| --- | ---: | ---: | ---: | ---: | ---: |
| Same day | 74 / 200 | 302 | — | — | 16 |
| 1–29 days | 517 / 3,648 | 2,019 | 986 | 885 | 148 |
| 30–89 days | 678 / 7,152 | 2,730 | 1,378 | 1,071 | 281 |
| 90–179 days | 407 / 9,888 | 1,067 | 518 | 451 | 98 |
| 180–364 days | 309 / 16,192 | 799 | 476 | 244 | 79 |
| 365+ days | 190 / 19,873 | 424 | 311 | 86 | 27 |

## Quality relative to GPT-4o

A few points from the same fit, not an estimate of what users knew on release day. The last column gives raw wins, losses and ties for the named model against GPT-4o. Where there is no direct comparison, the estimate rests entirely on other opponents. The intervals use paired differences in 1,747 comparable author resamples. A 100 Elo advantage corresponds to about a 64% modeled win probability, not a 64% improvement in quality.

| Release | Model | Elo difference | Middle 95% | Direct W–L–T |
| --- | --- | ---: | ---: | --- |
| 2025-01-20 | [DeepSeek R1](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-r1/gpt-4o) | +148 | +68 to +233 | 11–1–1 |
| 2025-02-24 | [Claude 3.7 Sonnet](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-sonnet-3.7/gpt-4o) | +121 | +57 to +198 | 11–2–1 |
| 2025-03-25 | [Gemini 2.5 Pro](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-2.5-pro/gpt-4o) | +126 | +61 to +201 | 7–1–0 |
| 2025-08-07 | [GPT-5](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-5/gpt-4o) | +153 | +92 to +225 | 34–25–2 |
| 2025-11-24 | [Claude Opus 4.5](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-opus-4.5/gpt-4o) | +367 | +299 to +459 | 1–0–0 |
| 2025-12-11 | [GPT-5.2](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-5.2/gpt-4o) | +276 | +179 to +400 | 0–4–0 |
| 2026-02-05 | [Claude Opus 4.6](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-opus-4.6/gpt-4o) | +406 | +335 to +501 | No direct comparisons |
| 2026-04-23 | [GPT-5.5](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-5.5/gpt-4o) | +433 | +350 to +544 | 2–0–0 |
| 2026-04-24 | [DeepSeek V4 Pro](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4-pro/gpt-4o) | +167 | +63 to +281 | No direct comparisons |
| 2026-05-28 | [Claude Opus 4.8](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-opus-4.8/gpt-4o) | +373 | +300 to +475 | No direct comparisons |
| 2026-07-09 | [GPT-5.6 Sol](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-5.6-sol/gpt-4o) | +481 | +392 to +606 | 1–0–0 |
| 2026-08-14 | [Qwen3.8 27B](https://spoj.github.io/anecdata-arena/llm/#llm/quality/qwen3.8-27b/gpt-4o) | +263 | +168 to +369 | No direct comparisons |
| 2026-09-22 | [Claude Opus 5.5](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-opus-5.5/gpt-4o) | +616 | +534 to +735 | No direct comparisons |
| 2026-11-18 | [Gemini 4 Neon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-neon/gpt-4o) | +795 | +664 to +992 | No direct comparisons |
| 2026-12-11 | [GPT-6.3 Astra](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra/gpt-4o) | +811 | +675 to +1,007 | No direct comparisons |
| 2026-12-21 | [Claude Opus 5.6](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-opus-5.6/gpt-4o) | +555 | +378 to +744 | No direct comparisons |
| 2026-12-21 | [Claude Sonnet 5.6](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-sonnet-5.6/gpt-4o) | +517 | −50 to +804 | No direct comparisons |

[Release metadata and announcement links](models.json) give the availability dates used for identity checks. These are day-level dates, not guarantees of universal access. Different tiers, sizes or explicitly distinguished variants can be separate releases. A provider may also update an endpoint under the same public model name. An HN launch thread is useful context, not an eligibility condition. The estimates are about the named releases as discussed, not immutable weights or the isolated effect of time.

[All and Quality results](../README.md) · [Browse direct evidence](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gap/long)
