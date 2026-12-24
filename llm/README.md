# Language models on Hacker News

**7,130 comments** by 3,640 authors in 2,098 discussions give 10,355 direct comparisons. [Explore all 338 releases](https://spoj.github.io/anecdata-arena/llm/), including 126 with direct evidence but no overall rank. For progress in the work itself, use [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/time), not All.

## Two ways to rank

**Conservative** is the default. Its score is **estimated Elo − 1.96 × model standard error**. The standard error comes from the fitted Bradley–Terry model (`elo_se_fisher`), not from resampling authors. A less precise estimate gets a larger penalty. This is a sorting rule, not a guaranteed lower bound. We sort before rounding and break ties by estimated rank.

| View | Conservative leader | Score | Estimated rank |
| --- | --- | ---: | ---: |
| [All](https://spoj.github.io/anecdata-arena/llm/#llm/all) | Gemini 4 Neon | 1,838 | 3 |
| [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality) | GPT-6.3 Astra | 2,035 | 1 |
| [Choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference) | GPT-5.6 Luna | 1,618 | 4 |
| [Speed](https://spoj.github.io/anecdata-arena/llm/#llm/speed) | Claude Haiku 4.5 | 1,634 | 2 |
| [Cost](https://spoj.github.io/anecdata-arena/llm/#llm/cost) | DeepSeek V4 Flash | 1,963 | 6 |

[GPT-6.3 Astra](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra) leads on **Quality** in both orders. [Gemini 4 Neon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-neon) is second by Conservative score, 37 points behind. By estimated Elo, [Gemini 4 Carbon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-carbon) edges Neon by less than one point. Astra’s estimated lead over Neon is 16 Elo, with a resampled range of −174 to +191. Their [one scored head-to-head test on quality](https://news.ycombinator.com/item?id=50895315) favored Neon. A [new comparison of monthly plans](https://news.ycombinator.com/item?id=51033705) counts as a tie on cost only: the readers disagreed on quality.

**Estimated** orders models by fitted Elo, without the penalty. Both orders use exactly the same comments, weights and eligible models. The timeline, head-to-head estimates, resampled ranks, first-place shares and discussion checks always use estimated Elo. The following tables and downloaded fits report that order.

| View | Comments | Comparisons | Authors | Ranked | Estimated leader | Rank range | First | Usable draws |
| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| [All](https://spoj.github.io/anecdata-arena/llm/#llm/all?sort=estimated) | 7,130 | 10,355 | 3,640 | 212 | Muse Ember 1.1 | 1–6 | 27.2% | 1,790 / 2,000 |
| [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality?sort=estimated) | 5,083 | 7,341 | 2,818 | 187 | GPT-6.3 Astra | 1–7 | 20.0% | 1,747 / 2,000 |
| [Choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference?sort=estimated) | 1,218 | 1,427 | 942 | 85 | Gemini 4 Neon | 1–7 | 59.4% | 1,881 / 2,000 |
| [Speed](https://spoj.github.io/anecdata-arena/llm/#llm/speed?sort=estimated) | 1,027 | 1,346 | 762 | 93 | Claude 3.5 Sonnet | 1–16 | 19.8% | 1,854 / 2,000 |
| [Cost](https://spoj.github.io/anecdata-arena/llm/#llm/cost?sort=estimated) | 1,713 | 2,414 | 1,111 | 115 | Gemini 1.5 Flash | 1–5 | 41.6% | 1,819 / 2,000 |

Each row answers a different question. A comment can appear in more than one row. A model with a handful of wins can land near the top, so check its authors, discussions and range before drawing a conclusion. **First** is the share of usable author resamples in which the model finished first, not the probability it is the best model.

The latest update added **54 comparisons from 40 comments**, including 44 comparisons on Quality. [MiniMax-M4](https://spoj.github.io/anecdata-arena/llm/#llm/quality/minimax-m4) and [GLM-5.4](https://spoj.github.io/anecdata-arena/llm/#llm/quality/glm-5.4) now qualify for that ranking. Two releases have their first evidence but no rank yet:

- [One author](https://news.ycombinator.com/item?id=51033423) found [Kimi K3.1 Pro smarter](https://spoj.github.io/anecdata-arena/llm/#llm/quality/kimi-k3.1-pro/kimi-k3.2-flash) but K3.2 Flash [faster](https://spoj.github.io/anecdata-arena/llm/#llm/speed/kimi-k3.1-pro/kimi-k3.2-flash) and [cheaper](https://spoj.github.io/anecdata-arena/llm/#llm/cost/kimi-k3.1-pro/kimi-k3.2-flash). [Another](https://news.ycombinator.com/item?id=51020768) would still choose Pro for larger tasks.
- In [the developer’s test](https://news.ycombinator.com/item?id=51025868), [a version of Inkling-2-Small trained for Infer-Climb](https://spoj.github.io/anecdata-arena/llm/#llm/quality/infer-climb-inkling2s-v4-ceiling) wrote GPU kernels that ran faster on average than those from Opus 5.5 or Neon across nine tasks. This counts for Quality, not model response speed.

## Claude 5.6 on Quality

[Opus 5.6](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-opus-5.6) rose from **#14 to #11** in the Conservative ranking despite five wins, ten losses and two ties in the new comparisons. Its estimated Elo fell by 31, but the uncertainty penalty shrank by 67 points as the author count doubled from 14 to 28.

- Against [Opus 5.5](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-opus-5.6/claude-opus-5.5), 5.6 has eight wins, seven losses and three ties. [One developer](https://news.ycombinator.com/item?id=51029989) said 5.6 caught mistakes that 5.5 had missed in repeated code reviews. [Another](https://news.ycombinator.com/item?id=51031413) said 5.6 more often proposed changes without understanding the codebase. All three [explicit choices](https://spoj.github.io/anecdata-arena/llm/#llm/preference/claude-opus-5.6/claude-opus-5.5) went to 5.5, putting **5.5 ahead 10–8 with three ties** on [All](https://spoj.github.io/anecdata-arena/llm/#llm/all/claude-opus-5.6/claude-opus-5.5).
- [Astra leads Opus 5.6 by 7–1](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra/claude-opus-5.6). [Opus 5.6 leads Sonnet 5.6 by 4–1](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-opus-5.6/claude-sonnet-5.6), including [a PDF parsing problem](https://news.ycombinator.com/item?id=51022628) where Opus supplied a workaround.
- The [launch discussion](https://news.ycombinator.com/item?id=50995718) supplied 16 of 38 Opus comparisons and seven of nine for [Sonnet 5.6](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-sonnet-5.6). Removing it and reapplying the five-author rule puts Opus at #24. Sonnet, now #56, would have only two authors left and no rank.

## One comment, different answers

[One reviewer](https://news.ycombinator.com/item?id=46303642) got better results from GPT-5.2 on complex reviews but used Opus 4.5 by default because it was faster. That gives GPT-5.2 a quality win and Opus a speed win, a choice win and the primary verdict. It says nothing about price.

| GPT-5.2 vs Claude Opus 4.5 | Wins | Losses | Ties |
| --- | ---: | ---: | ---: |
| [All](https://spoj.github.io/anecdata-arena/llm/#llm/all/gpt-5.2/claude-opus-4.5) | 17 | 21 | 3 |
| [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-5.2/claude-opus-4.5) | 14 | 16 | 3 |
| [Choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference/gpt-5.2/claude-opus-4.5) | 3 | 4 | 0 |
| [Speed](https://spoj.github.io/anecdata-arena/llm/#llm/speed/gpt-5.2/claude-opus-4.5) | 1 | 7 | 0 |
| [Cost](https://spoj.github.io/anecdata-arena/llm/#llm/cost/gpt-5.2/claude-opus-4.5) | 4 | 0 | 0 |

These are direct counts for GPT-5.2, before weighting. All takes an explicit choice if available, then falls back to quality, speed and cost, in that order, skipping mixed or unclear results. Across the corpus that yielded 1,427 primary verdicts on choice, 6,740 on quality, 614 on speed and 1,574 on cost. We did not import a previous winner or give any releases special treatment.

## Quality by estimated Elo

[GPT-6.3 Astra](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra?sort=estimated) leads [Gemini 4 Carbon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-carbon?sort=estimated) by 15 Elo. The middle 95% of resampled differences runs from −197 to +225. Nobody in this view compared the two directly. The estimate comes from other opponents.

13 of the leader’s 79 comparisons come from [one discussion](https://news.ycombinator.com/item?id=50899404). Removing it puts the leader at rank 1. We could compare the same group in 1,730 of 1,730 discussion omissions.

| Rank | Quality | Comparisons | Authors | Threads | Elo | Rank range | First |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | [GPT-6.3 Astra](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra?sort=estimated) | 79 | 55 | 28 | 2,174 | 1–7 | 20.0% |
| 2 | [Gemini 4 Carbon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-carbon?sort=estimated) | 30 | 24 | 11 | 2,159 | 1–10 | 20.4% |
| 3 | [Gemini 4 Neon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-neon?sort=estimated) | 62 | 43 | 20 | 2,158 | 1–8 | 15.8% |
| 4 | [Muse Ember 1.1](https://spoj.github.io/anecdata-arena/llm/#llm/quality/muse-ember-1.1?sort=estimated) | 8 | 5 | 3 | 2,048 | 1–21 | 3.3% |
| 5 | [Claude Fable 5.2](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-fable-5.2?sort=estimated) | 123 | 80 | 50 | 2,012 | 4–17 | 0.0% |
| 6 | [Mistral 5 Flash](https://spoj.github.io/anecdata-arena/llm/#llm/quality/mistral-5-flash?sort=estimated) | 18 | 12 | 6 | 1,991 | 1–32 | 2.9% |
| 7 | [Gemini 4 Argon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-argon?sort=estimated) | 53 | 31 | 13 | 1,988 | 5–22 | 0.0% |
| 8 | [Gemini 4 Hydrogen](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-hydrogen?sort=estimated) | 32 | 14 | 9 | 1,987 | 4–25 | 0.2% |
| 9 | [MiniMax-M4](https://spoj.github.io/anecdata-arena/llm/#llm/quality/minimax-m4?sort=estimated) | 7 | 5 | 4 | 1,982 | 1–79 | 8.9% |
| 10 | [Claude Opus 5.5](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-opus-5.5?sort=estimated) | 606 | 395 | 213 | 1,979 | 7–16 | 0.0% |
| 11 | [Claude Fable 5.1](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-fable-5.1?sort=estimated) | 111 | 83 | 54 | 1,924 | 9–25 | 0.0% |
| 12 | [GPT-6 Astra](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6-astra?sort=estimated) | 147 | 84 | 61 | 1,919 | 9–27 | 0.0% |

## All by estimated Elo

[Muse Ember 1.1](https://spoj.github.io/anecdata-arena/llm/#llm/all/muse-ember-1.1?sort=estimated) leads [MiniMax-M4](https://spoj.github.io/anecdata-arena/llm/#llm/all/minimax-m4?sort=estimated) by 90 Elo. The middle 95% of resampled differences runs from −361 to +417. Nobody in this view compared the two directly. The estimate comes from other opponents.

7 of the leader’s 13 comparisons come from [one discussion](https://news.ycombinator.com/item?id=50925648). Removing it puts the leader at rank 1. We could compare the same group in 2,098 of 2,098 discussion omissions.

| Rank | All | Comparisons | Authors | Threads | Elo | Rank range | First |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | [Muse Ember 1.1](https://spoj.github.io/anecdata-arena/llm/#llm/all/muse-ember-1.1?sort=estimated) | 13 | 9 | 4 | 2,169 | 1–6 | 27.2% |
| 2 | [MiniMax-M4](https://spoj.github.io/anecdata-arena/llm/#llm/all/minimax-m4?sort=estimated) | 13 | 9 | 6 | 2,079 | 1–10 | 17.6% |
| 3 | [Gemini 4 Neon](https://spoj.github.io/anecdata-arena/llm/#llm/all/gemini-4-neon?sort=estimated) | 85 | 58 | 25 | 1,970 | 3–13 | 0.3% |
| 4 | [Cursor Composer 2](https://spoj.github.io/anecdata-arena/llm/#llm/all/cursor-composer-2?sort=estimated) | 9 | 7 | 6 | 1,945 | 1–63 | 23.9% |
| 5 | [GPT-6.3 Astra](https://spoj.github.io/anecdata-arena/llm/#llm/all/gpt-6.3-astra?sort=estimated) | 108 | 73 | 35 | 1,924 | 4–16 | 0.0% |
| 6 | [DeepSeek V4.1 Flash 1214](https://spoj.github.io/anecdata-arena/llm/#llm/all/deepseek-v4.1-flash-1214?sort=estimated) | 54 | 34 | 15 | 1,901 | 3–24 | 0.1% |
| 7 | [Gemini 1.5 Flash](https://spoj.github.io/anecdata-arena/llm/#llm/all/gemini-1.5-flash?sort=estimated) | 19 | 9 | 8 | 1,878 | 1–113 | 9.6% |
| 8 | [Mistral 5 Flash](https://spoj.github.io/anecdata-arena/llm/#llm/all/mistral-5-flash?sort=estimated) | 27 | 16 | 7 | 1,876 | 4–35 | 0.2% |
| 9 | [MiMo-V2.5](https://spoj.github.io/anecdata-arena/llm/#llm/all/mimo-v2.5?sort=estimated) | 27 | 17 | 21 | 1,846 | 4–51 | 0.3% |
| 10 | [Mistral 5 Nano](https://spoj.github.io/anecdata-arena/llm/#llm/all/mistral-5-nano?sort=estimated) | 8 | 6 | 3 | 1,840 | 1–139 | 5.3% |
| 11 | [GPT-6.1 Terra](https://spoj.github.io/anecdata-arena/llm/#llm/all/gpt-6.1-terra?sort=estimated) | 24 | 22 | 11 | 1,835 | 4–46 | 0.2% |
| 12 | [Muse Spark 1.1](https://spoj.github.io/anecdata-arena/llm/#llm/all/muse-spark-1.1?sort=estimated) | 15 | 11 | 6 | 1,795 | 3–132 | 1.0% |

## Who counts?

- We searched comments posted from January 1, 2025 through December 24, 2026 at 14:00 UTC (exclusive). We applied the same screen across the period, not a quota by month, family or launch. [Monthly coverage](history/README.md) separates the date of the comment from the release dates of its subjects.
- Sol shortlisted plausible comparisons. Luna read the comments without thread context. Astra read the entire shortlist with context. A separate check saw candidate pairs but not proposed winners. An answer needs corroboration, a dated release identity and a public HN source. Model readings can be wrong. [Evidence and review rules](data/README.md).
- 615 comments contribute more than two pairs. Each comment splits one unit across its eligible pairs in each view. After capping each author’s contribution to a pair at one, All has 6,606.6 units of weight. There is no time decay.
- All eligible pairs enter the fit. Each view ranks only the largest connected group where every release has at least five distinct authors comparing it to others in that group. We chose this threshold after testing how often resampling left a connected group, without using who won. Ranges cover the middle 95% of author resamples that keep the same group connected.
- Elo is relative to a particular fit. Bradley–Terry uses a ridge penalty of 0.02 for All, 0.05 for Quality and 0.08 for the narrower cost, speed and choice questions. Direct counts include pairs with no Elo. The speed and cost views reflect what authors reported, not provider list prices or independent measurements.

## Data

[Leaderboard CSV](outputs/arena_leaderboard.csv) · [Fits and matchups](outputs/arena_results.json) · [Audit](outputs/audit_report.json) · [Reproduction](../README.md#reproduce)

The scenario CSV is header-only. We have not assumed a dollar value for quality or a fixed cost of waiting. Browse [Gemini](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/gemini), [Qwen](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/qwen), [Claude](https://spoj.github.io/anecdata-arena/llm/#llm/quality/family/claude), [Kimi](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/kimi) or [DeepSeek](https://spoj.github.io/anecdata-arena/llm/#llm/quality/family/deepseek) to see individual releases against the full field.
