# Language models on Hacker News

**7,090 comments** by 3,621 authors in 2,083 discussions give 10,301 direct comparisons. [Explore all 336 releases](https://spoj.github.io/anecdata-arena/llm/), including 124 with direct evidence but no overall rank. For progress in the work itself, use [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality/time), not All.

## Two ways to rank

**Conservative** is the default. Its score is **estimated Elo − 1.96 × model standard error**. The standard error comes from the fitted Bradley–Terry model (`elo_se_fisher`), not from resampling authors. A less precise estimate gets a larger penalty. This is a sorting rule, not a guaranteed lower bound. We sort before rounding and break ties by estimated rank.

| View | Conservative leader | Score | Estimated rank |
| --- | --- | ---: | ---: |
| [All](https://spoj.github.io/anecdata-arena/llm/#llm/all) | Gemini 4 Neon | 1,847 | 3 |
| [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality) | GPT-6.3 Astra | 2,050 | 1 |
| [Choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference) | GPT-5.6 Luna | 1,622 | 4 |
| [Speed](https://spoj.github.io/anecdata-arena/llm/#llm/speed) | Claude Haiku 4.5 | 1,634 | 2 |
| [Cost](https://spoj.github.io/anecdata-arena/llm/#llm/cost) | DeepSeek V4 Flash | 1,963 | 6 |

[GPT-6.3 Astra](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra) now leads [Gemini 4 Neon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-neon) on **Quality** in both orders, by 39 Conservative points and 19 estimated Elo. The Conservative gap narrowed from 46 after one more win each: [Astra on an implementation](https://news.ycombinator.com/item?id=51004332) and [Neon on slides](https://news.ycombinator.com/item?id=51003873). Their [only direct comparison](https://news.ycombinator.com/item?id=50895315) favored Neon.

**Estimated** orders models by fitted Elo, without the penalty. Both orders use exactly the same comments, weights and eligible models. The timeline, head-to-head estimates, resampled ranks, first-place shares and discussion checks always use estimated Elo. The following tables and downloaded fits report that order.

| View | Comments | Comparisons | Authors | Ranked | Estimated leader | Rank range | First | Usable draws |
| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| [All](https://spoj.github.io/anecdata-arena/llm/#llm/all?sort=estimated) | 7,090 | 10,301 | 3,621 | 212 | Muse Ember 1.1 | 1–7 | 23.1% | 1,757 / 2,000 |
| [Quality](https://spoj.github.io/anecdata-arena/llm/#llm/quality?sort=estimated) | 5,051 | 7,297 | 2,803 | 185 | GPT-6.3 Astra | 1–6 | 28.3% | 1,742 / 2,000 |
| [Choice](https://spoj.github.io/anecdata-arena/llm/#llm/preference?sort=estimated) | 1,209 | 1,417 | 936 | 85 | Gemini 4 Neon | 1–7 | 60.0% | 1,876 / 2,000 |
| [Speed](https://spoj.github.io/anecdata-arena/llm/#llm/speed?sort=estimated) | 1,021 | 1,340 | 759 | 93 | Claude 3.5 Sonnet | 1–19 | 19.8% | 1,875 / 2,000 |
| [Cost](https://spoj.github.io/anecdata-arena/llm/#llm/cost?sort=estimated) | 1,706 | 2,406 | 1,106 | 115 | Gemini 1.5 Flash | 1–5 | 43.2% | 1,813 / 2,000 |

Each row answers a different question. A comment can appear in more than one row. A model with a handful of wins can land near the top, so check its authors, discussions and range before drawing a conclusion. **First** is the share of usable author resamples in which the model finished first, not the probability it is the best model.

The latest update added 15 comparisons, seven with a clear quality judgment. **All** changed leaders on estimated Elo. Muse Ember 1.1 overtook MiniMax-M4 after [one author favored Kimi K3.1 Pro over M4](https://news.ycombinator.com/item?id=51002572). Muse and M4 each have only 12 comparisons from eight authors. [Claude Mythos 5.2](https://spoj.github.io/anecdata-arena/llm/#llm/preference/claude-mythos-5.2) has its first comparison: a switch to Astra, not a verdict on quality.

## Claude 5.6 on Quality

[Opus 5.6](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-opus-5.6) ranks **#14** and [Sonnet 5.6](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-sonnet-5.6) at **#33** in the Conservative ranking. The [launch discussion](https://news.ycombinator.com/item?id=50995718) accounts for 16 of 21 Opus comparisons and seven of eight Sonnet comparisons. Without it, neither meets the five-author threshold. Astra still leads Neon by 17 Conservative points if we omit the discussion and reapply that threshold.

- Opus 5.6 [leads Opus 5.5 by five wins to two, with one tie](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-opus-5.6/claude-opus-5.5). In the launch discussion it won four and tied once. Elsewhere, [one author liked 5.6’s creativity](https://news.ycombinator.com/item?id=51002310), but two favored 5.5 for [completing a revision](https://news.ycombinator.com/item?id=51003623) or [fewer refusals](https://news.ycombinator.com/item?id=51004753). On [All](https://spoj.github.io/anecdata-arena/llm/#llm/all/claude-opus-5.6/claude-opus-5.5) the tally is 5–5 with one tie.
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

These are direct counts for GPT-5.2, before weighting. All takes an explicit choice if available, then falls back to quality, speed and cost, in that order, skipping mixed or unclear results. Across the corpus that yielded 1,417 primary verdicts on choice, 6,700 on quality, 611 on speed and 1,573 on cost. We did not import a previous winner or give any releases special treatment.

## Quality by estimated Elo

[GPT-6.3 Astra](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra?sort=estimated) leads [Gemini 4 Neon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-neon?sort=estimated) by 19 Elo. The middle 95% of resampled differences runs from −184 to +206. Their [direct tally](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra/gemini-4-neon) is 0–1–0 (wins, losses, ties for GPT-6.3 Astra).

13 of the leader’s 75 comparisons come from [one discussion](https://news.ycombinator.com/item?id=50899404). Removing it puts the leader at rank 1. We could compare the same group in 1,716 of 1,716 discussion omissions.

| Rank | Quality | Comparisons | Authors | Threads | Elo | Rank range | First |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | [GPT-6.3 Astra](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gpt-6.3-astra?sort=estimated) | 75 | 52 | 25 | 2,195 | 1–6 | 28.3% |
| 2 | [Gemini 4 Neon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-neon?sort=estimated) | 60 | 42 | 19 | 2,176 | 1–7 | 18.5% |
| 3 | [Gemini 4 Carbon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-carbon?sort=estimated) | 30 | 24 | 11 | 2,167 | 1–10 | 20.1% |
| 4 | [Muse Ember 1.1](https://spoj.github.io/anecdata-arena/llm/#llm/quality/muse-ember-1.1?sort=estimated) | 8 | 5 | 3 | 2,050 | 1–20 | 2.6% |
| 5 | [Claude Fable 5.2](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-fable-5.2?sort=estimated) | 122 | 79 | 49 | 2,018 | 4–16 | 0.0% |
| 6 | [Claude Sonnet 5.6](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-sonnet-5.6?sort=estimated) | 8 | 5 | 2 | 1,998 | 2–139 | 1.5% |
| 7 | [Gemini 4 Hydrogen](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-hydrogen?sort=estimated) | 32 | 14 | 9 | 1,993 | 4–23 | 0.2% |
| 8 | [Gemini 4 Argon](https://spoj.github.io/anecdata-arena/llm/#llm/quality/gemini-4-argon?sort=estimated) | 53 | 31 | 13 | 1,993 | 4–20 | 0.0% |
| 9 | [Claude Opus 5.5](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-opus-5.5?sort=estimated) | 589 | 381 | 206 | 1,984 | 7–16 | 0.0% |
| 10 | [Mistral 5 Flash](https://spoj.github.io/anecdata-arena/llm/#llm/quality/mistral-5-flash?sort=estimated) | 12 | 8 | 3 | 1,963 | 1–65 | 4.6% |
| 11 | [Claude Opus 5.6](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-opus-5.6?sort=estimated) | 21 | 14 | 5 | 1,949 | 4–49 | 0.4% |
| 12 | [Claude Fable 5.1](https://spoj.github.io/anecdata-arena/llm/#llm/quality/claude-fable-5.1?sort=estimated) | 111 | 83 | 54 | 1,927 | 9–24 | 0.0% |

## All by estimated Elo

[Muse Ember 1.1](https://spoj.github.io/anecdata-arena/llm/#llm/all/muse-ember-1.1?sort=estimated) leads [MiniMax-M4](https://spoj.github.io/anecdata-arena/llm/#llm/all/minimax-m4?sort=estimated) by 79 Elo. The middle 95% of resampled differences runs from −381 to +420. Nobody in this view compared the two directly. The estimate comes from other opponents.

7 of the leader’s 12 comparisons come from [one discussion](https://news.ycombinator.com/item?id=50925648). Removing it puts the leader at rank 2. We could compare the same group in 2,083 of 2,083 discussion omissions.

| Rank | All | Comparisons | Authors | Threads | Elo | Rank range | First |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | [Muse Ember 1.1](https://spoj.github.io/anecdata-arena/llm/#llm/all/muse-ember-1.1?sort=estimated) | 12 | 8 | 3 | 2,136 | 1–7 | 23.1% |
| 2 | [MiniMax-M4](https://spoj.github.io/anecdata-arena/llm/#llm/all/minimax-m4?sort=estimated) | 12 | 8 | 5 | 2,056 | 1–13 | 16.1% |
| 3 | [Gemini 4 Neon](https://spoj.github.io/anecdata-arena/llm/#llm/all/gemini-4-neon?sort=estimated) | 82 | 56 | 23 | 1,983 | 2–13 | 0.6% |
| 4 | [Cursor Composer 2](https://spoj.github.io/anecdata-arena/llm/#llm/all/cursor-composer-2?sort=estimated) | 9 | 7 | 6 | 1,947 | 1–62 | 24.8% |
| 5 | [GPT-6.3 Astra](https://spoj.github.io/anecdata-arena/llm/#llm/all/gpt-6.3-astra?sort=estimated) | 102 | 69 | 30 | 1,931 | 3–15 | 0.1% |
| 6 | [DeepSeek V4.1 Flash 1214](https://spoj.github.io/anecdata-arena/llm/#llm/all/deepseek-v4.1-flash-1214?sort=estimated) | 52 | 32 | 13 | 1,923 | 3–21 | 0.5% |
| 7 | [Gemini 1.5 Flash](https://spoj.github.io/anecdata-arena/llm/#llm/all/gemini-1.5-flash?sort=estimated) | 19 | 9 | 8 | 1,880 | 1–103 | 10.2% |
| 8 | [MiMo-V2.5](https://spoj.github.io/anecdata-arena/llm/#llm/all/mimo-v2.5?sort=estimated) | 27 | 17 | 21 | 1,846 | 4–54 | 0.1% |
| 9 | [Claude Sonnet 5.6](https://spoj.github.io/anecdata-arena/llm/#llm/all/claude-sonnet-5.6?sort=estimated) | 9 | 6 | 2 | 1,843 | 3–162 | 0.7% |
| 10 | [GPT-6.1 Terra](https://spoj.github.io/anecdata-arena/llm/#llm/all/gpt-6.1-terra?sort=estimated) | 24 | 22 | 11 | 1,838 | 4–49 | 0.1% |
| 11 | [Mistral 5 Nano](https://spoj.github.io/anecdata-arena/llm/#llm/all/mistral-5-nano?sort=estimated) | 8 | 6 | 3 | 1,831 | 1–120 | 4.9% |
| 12 | [Mistral 5 Flash](https://spoj.github.io/anecdata-arena/llm/#llm/all/mistral-5-flash?sort=estimated) | 19 | 12 | 4 | 1,829 | 5–68 | 0.3% |

## Who counts?

- We searched comments posted from January 1, 2025 through December 22, 2026 at 17:00 UTC (exclusive). We applied the same screen across the period, not a quota by month, family or launch. [Monthly coverage](history/README.md) separates the date of the comment from the release dates of its subjects.
- Sol shortlisted plausible comparisons. Luna read the comments without thread context. Astra read the entire shortlist with context. A separate check saw candidate pairs but not proposed winners. An answer needs corroboration, a dated release identity and a public HN source. Model readings can be wrong. [Evidence and review rules](data/README.md).
- 611 comments contribute more than two pairs. Each comment splits one unit across its eligible pairs in each view. After capping each author’s contribution to a pair at one, All has 6,569.6 units of weight. There is no time decay.
- All eligible pairs enter the fit. Each view ranks only the largest connected group where every release has at least five distinct authors comparing it to others in that group. We chose this threshold after testing how often resampling left a connected group, without using who won. Ranges cover the middle 95% of author resamples that keep the same group connected.
- Elo is relative to a particular fit. Bradley–Terry uses a ridge penalty of 0.02 for All, 0.05 for Quality and 0.08 for the narrower cost, speed and choice questions. Direct counts include pairs with no Elo. The speed and cost views reflect what authors reported, not provider list prices or independent measurements.

## Data

[Leaderboard CSV](outputs/arena_leaderboard.csv) · [Fits and matchups](outputs/arena_results.json) · [Audit](outputs/audit_report.json) · [Reproduction](../README.md#reproduce)

The scenario CSV is header-only. We have not assumed a dollar value for quality or a fixed cost of waiting. Browse [Gemini](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/gemini), [Qwen](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/qwen), [Claude](https://spoj.github.io/anecdata-arena/llm/#llm/quality/family/claude), [Kimi](https://spoj.github.io/anecdata-arena/llm/#llm/all/family/kimi) or [DeepSeek](https://spoj.github.io/anecdata-arena/llm/#llm/quality/family/deepseek) to see individual releases against the full field.
