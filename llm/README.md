# Language models on Hacker News

**7,034 comments** by 3,595 authors in 2,068 discussions give 10,226 direct comparisons. [Explore all 333 releases](https://spoj.github.io/anecdata-arena/llm/), including 123 with direct evidence but no overall rank. For progress in the work itself, use [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/time), not All.

## Two ways to rank

**Conservative** is the default. Its score is **estimated Elo − 1.96 × model standard error**. The standard error comes from the fitted Bradley–Terry model (`elo_se_fisher`), not from resampling authors. A less precise estimate gets a larger penalty. This is a sorting rule, not a guaranteed lower bound. We sort before rounding and break ties by estimated rank.

| View | Conservative leader | Score | Estimated rank |
| --- | --- | ---: | ---: |
| [All](https://spoj.github.io/anecdata-arena/llm/#llm/all) | Gemini 4 Neon | 1,836 | 3 |
| [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality) | GPT-6.3 Astra | 2,006 | 3 |
| [Choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference) | GPT-5.6 Luna | 1,618 | 3 |
| [Speed](https://spoj.github.io/anecdata-arena/llm/#llm/speed) | Claude Haiku 4.5 | 1,636 | 2 |
| [Cost](https://spoj.github.io/anecdata-arena/llm/#llm/cost) | DeepSeek V4 Flash | 1,961 | 6 |

In [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality), GPT-6.3 Astra leads Gemini 4 Neon by **0.8 conservative points**. Gemini 4 Neon has the higher estimated Elo, but GPT-6.3 Astra has a smaller uncertainty penalty. Their [only direct comparison](https://news.ycombinator.com/item?id=50895315) favored Gemini 4 Neon. Leave out [one comment comparing Astra with Opus 5.5](https://news.ycombinator.com/item?id=50971333) and Neon retakes the conservative lead.

**Estimated** orders models by fitted Elo, without the penalty. Both orders use exactly the same comments, weights and eligible models. The timeline, head-to-head estimates, resampled ranks, first-place shares and discussion checks always use estimated Elo. The following tables and downloaded fits report that order.

| View | Comments | Comparisons | Authors | Ranked | Estimated leader | Rank range | First | Usable draws |
| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| [All](https://spoj.github.io/anecdata-arena/llm/#llm/all?sort=estimated) | 7,034 | 10,226 | 3,595 | 210 | MiniMax-M4 | 1–6 | 45.5% | 1,761 / 2,000 |
| [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality?sort=estimated) | 5,013 | 7,243 | 2,783 | 183 | Gemini 4 Neon | 1–7 | 21.0% | 1,755 / 2,000 |
| [Choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference?sort=estimated) | 1,195 | 1,401 | 927 | 82 | Gemini 4 Neon | 1–7 | 64.8% | 1,914 / 2,000 |
| [Speed](https://spoj.github.io/anecdata-arena/llm/#llm/speed?sort=estimated) | 1,017 | 1,336 | 755 | 91 | Claude 3.5 Sonnet | 1–19 | 18.3% | 1,872 / 2,000 |
| [Cost](https://spoj.github.io/anecdata-arena/llm/#llm/cost?sort=estimated) | 1,697 | 2,397 | 1,101 | 115 | Gemini 1.5 Flash | 1–6 | 49.9% | 1,834 / 2,000 |

Each row answers a different question. A comment can appear in more than one row. A model with a handful of wins can land near the top, so check its authors, discussions and range before drawing a conclusion. **First** is the share of usable author resamples in which the model finished first, not the probability it is the best model.

## One comment, different answers

[One reviewer](https://news.ycombinator.com/item?id=46303642) got better results from GPT-5.2 on complex reviews but used Opus 4.5 by default because it was faster. That gives GPT-5.2 a quality win and Opus a speed win, a choice win and the primary verdict. It says nothing about price.

| GPT-5.2 vs Claude Opus 4.5 | Wins | Losses | Ties |
| --- | ---: | ---: | ---: |
| [All](https://spoj.github.io/anecdata-arena/llm/#llm/all/gpt-5.2/claude-opus-4.5) | 17 | 21 | 3 |
| [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-5.2/claude-opus-4.5) | 14 | 16 | 3 |
| [Choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference/gpt-5.2/claude-opus-4.5) | 3 | 4 | 0 |
| [Speed](https://spoj.github.io/anecdata-arena/llm/#llm/speed/gpt-5.2/claude-opus-4.5) | 1 | 7 | 0 |
| [Cost](https://spoj.github.io/anecdata-arena/llm/#llm/cost/gpt-5.2/claude-opus-4.5) | 4 | 0 | 0 |

These are direct counts for GPT-5.2, before weighting. All takes an explicit choice if available, then falls back to quality, speed and cost, in that order, skipping mixed or unclear results. Across the corpus that yielded 1,401 primary verdicts on choice, 6,650 on quality, 609 on speed and 1,566 on cost. We did not import a previous winner or give any releases special treatment.

## Quality by estimated Elo

[Gemini 4 Neon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-neon?sort=estimated) leads [Gemini 4 Carbon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-carbon?sort=estimated) by 7 Elo. The middle 95% of resampled differences runs from −172 to +214. Their [direct tally](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-neon/gemini-4-carbon) is 2–2–2 (wins, losses, ties for Gemini 4 Neon).

15 of the leader’s 59 comparisons come from [one discussion](https://news.ycombinator.com/item?id=50552424). Removing it puts the leader at rank 2. We could compare the same group in 1,704 of 1,704 discussion omissions.

| Rank | Quality | Comparisons | Authors | Threads | Elo | Rank range | First |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | [Gemini 4 Neon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-neon?sort=estimated) | 59 | 41 | 18 | 2,170 | 1–7 | 21.0% |
| 2 | [Gemini 4 Carbon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-carbon?sort=estimated) | 30 | 24 | 11 | 2,164 | 1–9 | 21.0% |
| 3 | [GPT-6.3 Astra](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra?sort=estimated) | 59 | 41 | 21 | 2,158 | 1–7 | 17.9% |
| 4 | [Muse Ember 1.1](https://spoj.github.io/anecdata-arena/llm/#llm/quality/muse-ember-1.1?sort=estimated) | 8 | 5 | 3 | 2,056 | 1–19 | 4.7% |
| 5 | [Claude Fable 5.2](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-fable-5.2?sort=estimated) | 116 | 73 | 45 | 2,004 | 4–16 | 0.0% |
| 6 | [Gemini 4 Argon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-argon?sort=estimated) | 53 | 31 | 13 | 1,997 | 4–19 | 0.0% |
| 7 | [Gemini 4 Hydrogen](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-hydrogen?sort=estimated) | 32 | 14 | 9 | 1,993 | 3–22 | 0.3% |
| 8 | [Claude Opus 5.5](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-opus-5.5?sort=estimated) | 565 | 363 | 196 | 1,991 | 6–14 | 0.0% |
| 9 | [Mistral 5 Flash](https://spoj.github.io/anecdata-arena/llm/#llm/quality/mistral-5-flash?sort=estimated) | 12 | 8 | 3 | 1,961 | 1–65 | 4.5% |
| 10 | [Claude Fable 5.1](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-fable-5.1?sort=estimated) | 111 | 83 | 54 | 1,933 | 8–22 | 0.0% |
| 11 | [DeepSeek V4.1 Flash 1214](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4.1-flash-1214?sort=estimated) | 30 | 19 | 10 | 1,929 | 4–47 | 0.3% |
| 12 | [GPT-6 Astra](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6-astra?sort=estimated) | 145 | 83 | 60 | 1,927 | 8–22 | 0.0% |

## All by estimated Elo

[MiniMax-M4](https://spoj.github.io/anecdata-arena/llm/#llm/all/minimax-m4?sort=estimated) leads [Muse Ember 1.1](https://spoj.github.io/anecdata-arena/llm/#llm/all/muse-ember-1.1?sort=estimated) by 78 Elo. The middle 95% of resampled differences runs from −280 to +486. Nobody in this view compared the two directly. The estimate comes from other opponents.

6 of the leader’s 11 comparisons come from [one discussion](https://news.ycombinator.com/item?id=50747624). Removing it puts the leader at rank 1. We could compare the same group in 2,067 of 2,068 discussion omissions.

| Rank | All | Comparisons | Authors | Threads | Elo | Rank range | First |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | [MiniMax-M4](https://spoj.github.io/anecdata-arena/llm/#llm/all/minimax-m4?sort=estimated) | 11 | 8 | 4 | 2,216 | 1–6 | 45.5% |
| 2 | [Muse Ember 1.1](https://spoj.github.io/anecdata-arena/llm/#llm/all/muse-ember-1.1?sort=estimated) | 12 | 8 | 3 | 2,138 | 1–7 | 13.5% |
| 3 | [Gemini 4 Neon](https://spoj.github.io/anecdata-arena/llm/#llm/all/gemini-4-neon?sort=estimated) | 80 | 54 | 21 | 1,973 | 3–12 | 0.1% |
| 4 | [Cursor Composer 2](https://spoj.github.io/anecdata-arena/llm/#llm/all/cursor-composer-2?sort=estimated) | 9 | 7 | 6 | 1,947 | 1–60 | 20.1% |
| 5 | [DeepSeek V4.1 Flash 1214](https://spoj.github.io/anecdata-arena/llm/#llm/all/deepseek-v4.1-flash-1214?sort=estimated) | 46 | 27 | 10 | 1,914 | 3–26 | 0.2% |
| 6 | [GPT-6.3 Astra](https://spoj.github.io/anecdata-arena/llm/#llm/all/gpt-6.3-astra?sort=estimated) | 78 | 52 | 22 | 1,902 | 4–19 | 0.0% |
| 7 | [Gemini 1.5 Flash](https://spoj.github.io/anecdata-arena/llm/#llm/all/gemini-1.5-flash?sort=estimated) | 19 | 9 | 8 | 1,881 | 1–102 | 7.0% |
| 8 | [MiMo-V2.5](https://spoj.github.io/anecdata-arena/llm/#llm/all/mimo-v2.5?sort=estimated) | 27 | 17 | 21 | 1,848 | 4–49 | 0.1% |
| 9 | [GPT-6.1 Terra](https://spoj.github.io/anecdata-arena/llm/#llm/all/gpt-6.1-terra?sort=estimated) | 24 | 22 | 11 | 1,841 | 4–48 | 0.1% |
| 10 | [Mistral 5 Flash](https://spoj.github.io/anecdata-arena/llm/#llm/all/mistral-5-flash?sort=estimated) | 18 | 11 | 3 | 1,809 | 5–90 | 0.1% |
| 11 | [Claude Opus 5.5](https://spoj.github.io/anecdata-arena/llm/#llm/all/claude-opus-5.5?sort=estimated) | 736 | 474 | 218 | 1,803 | 11–26 | 0.0% |
| 12 | [Muse Spark 1.1](https://spoj.github.io/anecdata-arena/llm/#llm/all/muse-spark-1.1?sort=estimated) | 15 | 11 | 6 | 1,797 | 3–119 | 1.0% |

## Who counts?

- We searched comments posted from January 1, 2025 through December 20, 2026 at 16:45 UTC (exclusive). We applied the same screen across the period, not a quota by month, family or launch. [Monthly coverage](history/README.md) separates the date of the comment from the release dates of its subjects.
- Sol shortlisted plausible comparisons. Luna read the comments without thread context. Astra read the entire shortlist with context. A separate check saw candidate pairs but not proposed winners. An answer needs corroboration, a dated release identity and a public HN source. Model readings can be wrong. [Evidence and review rules](data/README.md).
- 607 comments contribute more than two pairs. Each comment splits one unit across its eligible pairs in each view. After capping each author’s contribution to a pair at one, All has 6,517.9 units of weight. There is no time decay.
- All eligible pairs enter the fit. Each view ranks only the largest connected group where every release has at least five distinct authors comparing it to others in that group. We chose this threshold after testing how often resampling left a connected group, without using who won. Ranges cover the middle 95% of author resamples that keep the same group connected.
- Elo is relative to a particular fit. Bradley–Terry uses a ridge penalty of 0.02 for All, 0.05 for Quality and 0.08 for the narrower cost, speed and choice questions. Direct counts include pairs with no Elo. The speed and cost views reflect what authors reported, not provider list prices or independent measurements.

## Data

[Leaderboard CSV](outputs/arena_leaderboard.csv) · [Fits and matchups](outputs/arena_results.json) · [Audit](outputs/audit_report.json) · [Reproduction](../README.md#reproduce)

The scenario CSV is header-only. We have not assumed a dollar value for quality or a fixed cost of waiting. Browse [Gemini](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/gemini), [Qwen](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/qwen), [Claude](https://spoj.github.io/anecdata-arena/llm/#llm/quality/family/claude), [Kimi](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/kimi) or [DeepSeek](https://spoj.github.io/anecdata-arena/llm/#llm/quality/family/deepseek) to see individual releases against the full field.
