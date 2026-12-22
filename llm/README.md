# Language models on Hacker News

**7,075 comments** by 3,613 authors in 2,079 discussions give 10,286 direct comparisons. [Explore all 335 releases](https://spoj.github.io/anecdata-arena/llm/), including 123 with direct evidence but no overall rank. For progress in the work itself, use [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/time), not All.

## Two ways to rank

**Conservative** is the default. Its score is **estimated Elo − 1.96 × model standard error**. The standard error comes from the fitted Bradley–Terry model (`elo_se_fisher`), not from resampling authors. A less precise estimate gets a larger penalty. This is a sorting rule, not a guaranteed lower bound. We sort before rounding and break ties by estimated rank.

| View | Conservative leader | Score | Estimated rank |
| --- | --- | ---: | ---: |
| [All](https://spoj.github.io/anecdata-arena/llm/#llm/all) | Gemini 4 Neon | 1,840 | 3 |
| [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality) | GPT-6.3 Astra | 2,047 | 1 |
| [Choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference) | GPT-5.6 Luna | 1,621 | 4 |
| [Speed](https://spoj.github.io/anecdata-arena/llm/#llm/speed) | Claude Haiku 4.5 | 1,634 | 2 |
| [Cost](https://spoj.github.io/anecdata-arena/llm/#llm/cost) | DeepSeek V4 Flash | 1,963 | 6 |

[GPT-6.3 Astra](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra) now leads [Gemini 4 Neon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-neon) on **Quality** in both orders, by 46 Conservative points and 27 estimated Elo. Astra won 13 of its 15 new quality comparisons. None was against Neon. Their [only direct comparison](https://news.ycombinator.com/item?id=50895315) favored Neon.

**Estimated** orders models by fitted Elo, without the penalty. Both orders use exactly the same comments, weights and eligible models. The timeline, head-to-head estimates, resampled ranks, first-place shares and discussion checks always use estimated Elo. The following tables and downloaded fits report that order.

| View | Comments | Comparisons | Authors | Ranked | Estimated leader | Rank range | First | Usable draws |
| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| [All](https://spoj.github.io/anecdata-arena/llm/#llm/all?sort=estimated) | 7,075 | 10,286 | 3,613 | 212 | MiniMax-M4 | 1–7 | 44.3% | 1,769 / 2,000 |
| [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality?sort=estimated) | 5,044 | 7,290 | 2,798 | 185 | GPT-6.3 Astra | 1–6 | 29.7% | 1,732 / 2,000 |
| [Choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference?sort=estimated) | 1,202 | 1,410 | 932 | 84 | Gemini 4 Neon | 1–7 | 59.0% | 1,901 / 2,000 |
| [Speed](https://spoj.github.io/anecdata-arena/llm/#llm/speed?sort=estimated) | 1,020 | 1,339 | 758 | 93 | Claude 3.5 Sonnet | 1–19 | 19.5% | 1,893 / 2,000 |
| [Cost](https://spoj.github.io/anecdata-arena/llm/#llm/cost?sort=estimated) | 1,705 | 2,405 | 1,106 | 115 | Gemini 1.5 Flash | 1–5 | 43.3% | 1,813 / 2,000 |

Each row answers a different question. A comment can appear in more than one row. A model with a handful of wins can land near the top, so check its authors, discussions and range before drawing a conclusion. **First** is the share of usable author resamples in which the model finished first, not the probability it is the best model.

## Claude 5.6 on Quality

[Opus 5.6](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-opus-5.6) enters at **#15** and [Sonnet 5.6](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-sonnet-5.6) at **#30** in the Conservative ranking. The [launch discussion](https://news.ycombinator.com/item?id=50995718) accounts for 16 of 18 Opus comparisons and seven of eight Sonnet comparisons. Without it, neither meets the five-author threshold. Astra still leads Neon by 24 Conservative points if we omit the discussion and reapply that threshold.

- Opus 5.6 [beat Opus 5.5 four times with one tie](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-opus-5.6/claude-opus-5.5). All five comments came from the launch discussion.
- [Astra beat Opus 5.6 by 5–1](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra/claude-opus-5.6). The tasks varied: [one author](https://news.ycombinator.com/item?id=50997939) preferred Opus’s results on coding games, while [another](https://news.ycombinator.com/item?id=51002104) got better 3D work from Astra in equal time.
- [Opus beat Sonnet 3–1](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-opus-5.6/claude-sonnet-5.6). These are raw counts. In the fit, [one author’s four-model puzzle test](https://news.ycombinator.com/item?id=50998302) splits its weight six ways.

## One comment, different answers

[One reviewer](https://news.ycombinator.com/item?id=46303642) got better results from GPT-5.2 on complex reviews but used Opus 4.5 by default because it was faster. That gives GPT-5.2 a quality win and Opus a speed win, a choice win and the primary verdict. It says nothing about price.

| GPT-5.2 vs Claude Opus 4.5 | Wins | Losses | Ties |
| --- | ---: | ---: | ---: |
| [All](https://spoj.github.io/anecdata-arena/llm/#llm/all/gpt-5.2/claude-opus-4.5) | 17 | 21 | 3 |
| [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-5.2/claude-opus-4.5) | 14 | 16 | 3 |
| [Choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference/gpt-5.2/claude-opus-4.5) | 3 | 4 | 0 |
| [Speed](https://spoj.github.io/anecdata-arena/llm/#llm/speed/gpt-5.2/claude-opus-4.5) | 1 | 7 | 0 |
| [Cost](https://spoj.github.io/anecdata-arena/llm/#llm/cost/gpt-5.2/claude-opus-4.5) | 4 | 0 | 0 |

These are direct counts for GPT-5.2, before weighting. All takes an explicit choice if available, then falls back to quality, speed and cost, in that order, skipping mixed or unclear results. Across the corpus that yielded 1,410 primary verdicts on choice, 6,693 on quality, 611 on speed and 1,572 on cost. We did not import a previous winner or give any releases special treatment.

## Quality by estimated Elo

[GPT-6.3 Astra](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra?sort=estimated) leads [Gemini 4 Neon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-neon?sort=estimated) by 27 Elo. The middle 95% of resampled differences runs from −174 to +211. Their [direct tally](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra/gemini-4-neon) is 0–1–0 (wins, losses, ties for GPT-6.3 Astra).

13 of the leader’s 74 comparisons come from [one discussion](https://news.ycombinator.com/item?id=50899404). Removing it puts the leader at rank 1. We could compare the same group in 1,713 of 1,713 discussion omissions.

| Rank | Quality | Comparisons | Authors | Threads | Elo | Rank range | First |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | [GPT-6.3 Astra](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra?sort=estimated) | 74 | 52 | 25 | 2,193 | 1–6 | 29.7% |
| 2 | [Gemini 4 Neon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-neon?sort=estimated) | 59 | 41 | 18 | 2,166 | 1–8 | 17.3% |
| 3 | [Gemini 4 Carbon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-carbon?sort=estimated) | 30 | 24 | 11 | 2,163 | 1–10 | 16.3% |
| 4 | [Muse Ember 1.1](https://spoj.github.io/anecdata-arena/llm/#llm/quality/muse-ember-1.1?sort=estimated) | 8 | 5 | 3 | 2,049 | 1–19 | 2.8% |
| 5 | [Claude Sonnet 5.6](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-sonnet-5.6?sort=estimated) | 8 | 5 | 2 | 2,019 | 1–130 | 3.1% |
| 6 | [Claude Fable 5.2](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-fable-5.2?sort=estimated) | 122 | 79 | 49 | 2,016 | 4–16 | 0.0% |
| 7 | [Gemini 4 Argon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-argon?sort=estimated) | 53 | 31 | 13 | 1,990 | 5–21 | 0.0% |
| 8 | [Gemini 4 Hydrogen](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-hydrogen?sort=estimated) | 32 | 14 | 9 | 1,990 | 4–24 | 0.3% |
| 9 | [Claude Opus 5.6](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-opus-5.6?sort=estimated) | 18 | 11 | 2 | 1,983 | 2–44 | 1.2% |
| 10 | [Claude Opus 5.5](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-opus-5.5?sort=estimated) | 585 | 377 | 202 | 1,982 | 7–16 | 0.0% |
| 11 | [Mistral 5 Flash](https://spoj.github.io/anecdata-arena/llm/#llm/quality/mistral-5-flash?sort=estimated) | 12 | 8 | 3 | 1,964 | 1–66 | 3.9% |
| 12 | [DeepSeek V4.1 Flash 1214](https://spoj.github.io/anecdata-arena/llm/#llm/quality/deepseek-v4.1-flash-1214?sort=estimated) | 31 | 20 | 11 | 1,928 | 5–46 | 0.3% |

## All by estimated Elo

[MiniMax-M4](https://spoj.github.io/anecdata-arena/llm/#llm/all/minimax-m4?sort=estimated) leads [Muse Ember 1.1](https://spoj.github.io/anecdata-arena/llm/#llm/all/muse-ember-1.1?sort=estimated) by 74 Elo. The middle 95% of resampled differences runs from −275 to +472. Nobody in this view compared the two directly. The estimate comes from other opponents.

6 of the leader’s 11 comparisons come from [one discussion](https://news.ycombinator.com/item?id=50747624). Removing it puts the leader at rank 1. We could compare the same group in 2,079 of 2,079 discussion omissions.

| Rank | All | Comparisons | Authors | Threads | Elo | Rank range | First |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | [MiniMax-M4](https://spoj.github.io/anecdata-arena/llm/#llm/all/minimax-m4?sort=estimated) | 11 | 8 | 4 | 2,208 | 1–7 | 44.3% |
| 2 | [Muse Ember 1.1](https://spoj.github.io/anecdata-arena/llm/#llm/all/muse-ember-1.1?sort=estimated) | 12 | 8 | 3 | 2,134 | 1–7 | 13.3% |
| 3 | [Gemini 4 Neon](https://spoj.github.io/anecdata-arena/llm/#llm/all/gemini-4-neon?sort=estimated) | 81 | 55 | 22 | 1,976 | 3–13 | 0.1% |
| 4 | [Cursor Composer 2](https://spoj.github.io/anecdata-arena/llm/#llm/all/cursor-composer-2?sort=estimated) | 9 | 7 | 6 | 1,944 | 1–68 | 18.8% |
| 5 | [DeepSeek V4.1 Flash 1214](https://spoj.github.io/anecdata-arena/llm/#llm/all/deepseek-v4.1-flash-1214?sort=estimated) | 51 | 32 | 13 | 1,936 | 3–20 | 0.4% |
| 6 | [GPT-6.3 Astra](https://spoj.github.io/anecdata-arena/llm/#llm/all/gpt-6.3-astra?sort=estimated) | 97 | 65 | 27 | 1,927 | 4–16 | 0.0% |
| 7 | [Gemini 1.5 Flash](https://spoj.github.io/anecdata-arena/llm/#llm/all/gemini-1.5-flash?sort=estimated) | 19 | 9 | 8 | 1,878 | 1–108 | 7.0% |
| 8 | [Claude Sonnet 5.6](https://spoj.github.io/anecdata-arena/llm/#llm/all/claude-sonnet-5.6?sort=estimated) | 9 | 6 | 2 | 1,849 | 3–147 | 0.5% |
| 9 | [MiMo-V2.5](https://spoj.github.io/anecdata-arena/llm/#llm/all/mimo-v2.5?sort=estimated) | 27 | 17 | 21 | 1,845 | 4–50 | 0.2% |
| 10 | [GPT-6.1 Terra](https://spoj.github.io/anecdata-arena/llm/#llm/all/gpt-6.1-terra?sort=estimated) | 24 | 22 | 11 | 1,837 | 5–53 | 0.1% |
| 11 | [Mistral 5 Nano](https://spoj.github.io/anecdata-arena/llm/#llm/all/mistral-5-nano?sort=estimated) | 8 | 6 | 3 | 1,834 | 1–136 | 2.9% |
| 12 | [Mistral 5 Flash](https://spoj.github.io/anecdata-arena/llm/#llm/all/mistral-5-flash?sort=estimated) | 18 | 11 | 3 | 1,823 | 5–80 | 0.3% |

## Who counts?

- We searched comments posted from January 1, 2025 through December 22, 2026 at 05:45 UTC (exclusive). We applied the same screen across the period, not a quota by month, family or launch. [Monthly coverage](history/README.md) separates the date of the comment from the release dates of its subjects.
- Sol shortlisted plausible comparisons. Luna read the comments without thread context. Astra read the entire shortlist with context. A separate check saw candidate pairs but not proposed winners. An answer needs corroboration, a dated release identity and a public HN source. Model readings can be wrong. [Evidence and review rules](data/README.md).
- 611 comments contribute more than two pairs. Each comment splits one unit across its eligible pairs in each view. After capping each author’s contribution to a pair at one, All has 6,555.6 units of weight. There is no time decay.
- All eligible pairs enter the fit. Each view ranks only the largest connected group where every release has at least five distinct authors comparing it to others in that group. We chose this threshold after testing how often resampling left a connected group, without using who won. Ranges cover the middle 95% of author resamples that keep the same group connected.
- Elo is relative to a particular fit. Bradley–Terry uses a ridge penalty of 0.02 for All, 0.05 for Quality and 0.08 for the narrower cost, speed and choice questions. Direct counts include pairs with no Elo. The speed and cost views reflect what authors reported, not provider list prices or independent measurements.

## Data

[Leaderboard CSV](outputs/arena_leaderboard.csv) · [Fits and matchups](outputs/arena_results.json) · [Audit](outputs/audit_report.json) · [Reproduction](../README.md#reproduce)

The scenario CSV is header-only. We have not assumed a dollar value for quality or a fixed cost of waiting. Browse [Gemini](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/gemini), [Qwen](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/qwen), [Claude](https://spoj.github.io/anecdata-arena/llm/#llm/quality/family/claude), [Kimi](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/kimi) or [DeepSeek](https://spoj.github.io/anecdata-arena/llm/#llm/quality/family/deepseek) to see individual releases against the full field.
