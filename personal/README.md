# Personal agents: who would you leave running?

[Browse the comparisons](https://spoj.github.io/anecdata-arena/personal/#personal/all) · [How we selected and scored them](data/README.md) · [Download the rankings](outputs/arena_leaderboard.csv)

**Meta Muse leads overall, but the head-to-head case is thin.** Muse and [Grok Bot](https://spoj.github.io/anecdata-arena/personal/#personal/all/muse/grokbot) split four direct comparisons 2–2. Muse leads Grok Bot by 95 estimated Elo, but the middle 95% of that gap across author resamples runs from −152 to +382. There’s just [one Muse–Hermes comparison](https://news.ycombinator.com/item?id=49952269). The rest of the ranking depends on how each agent did against other opponents.

[Hermes Agent vs OpenClaw](https://spoj.github.io/anecdata-arena/personal/#personal/all/hermes/openclaw) has a clearer result: 21 for Hermes, one for OpenClaw and two ties from 23 authors. The resampled gap runs from +196 to +477 Elo in favor of Hermes. [One switcher](https://news.ycombinator.com/item?id=47785939) said Hermes needed fewer repairs while managing reminders and automations. [Another author](https://news.ycombinator.com/item?id=48586545) found Hermes more polished but OpenClaw more capable. That comment counts for opposite sides in **Setup** and **Capability**.

## Change the question

| View | Comparisons | Authors | Ranked | Conservative leader | Estimated leader | Estimated leader first in resamples |
| --- | ---: | ---: | ---: | --- | --- | ---: |
| [All](https://spoj.github.io/anecdata-arena/personal/#personal/all) | 216 | 166 | 12 | Meta Muse | Meta Muse | 38% |
| [Capability](https://spoj.github.io/anecdata-arena/personal/#personal/capability) | 94 | 83 | 6 | Hermes Agent | Hermes Agent | 81% |
| [Choice](https://spoj.github.io/anecdata-arena/personal/#personal/preference) | 79 | 63 | 4 | Hermes Agent | Hermes Agent | 86% |
| [Setup](https://spoj.github.io/anecdata-arena/personal/#personal/polish) | 79 | 66 | 8 | Grok Bot | Meta Muse | 63% |
| [Trust](https://spoj.github.io/anecdata-arena/personal/#personal/trust) | 37 | 29 | 2 | Claude Code (DIY) | Claude Code (DIY) | 100% |

**All** uses the first clear answer per comparison: 79 choices, then 75 capability, 38 setup and 24 trust judgments. The other views overlap: 62 comparisons answer more than one question and nine favor different agents on different questions. Setup includes everyday friction and maintenance.

- **Choice** and **Capability** both favor Hermes, but only four agents qualify for the Choice ranking. A missing rank is not a loss. When [two agents have no direct comparison](https://spoj.github.io/anecdata-arena/personal/#personal/all/instinct/hermes), the explorer links the comments that connect them through other opponents.
- **Trust** ranks just two agents. [Six comments favored Claude Code over OpenClaw and two called it even](https://spoj.github.io/anecdata-arena/personal/#personal/trust/claude-code/openclaw). This measures willingness to delegate or share data, not actual security.
- **Gemini Agent** has [five comparisons from four authors](https://spoj.github.io/anecdata-arena/personal/#personal/all/gemini-agent), short of the five-author minimum. One author [stayed with Duet for multi-account access](https://news.ycombinator.com/item?id=50894501).

## How stable is the overall ranking?

The explorer defaults to **Conservative**, which subtracts 1.96 model standard errors from estimated Elo. The [Estimated order](https://spoj.github.io/anecdata-arena/personal/#personal/all?sort=estimated) below and all rank ranges use Elo without that penalty. We rank 12 of 19 assistants. Counts are unweighted and include comparisons with unranked opponents.

| Rank | Agent | Comparisons | Authors | Threads | Elo | Rank range |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | Meta Muse | 24 | 21 | 11 | 1670 | 1–5 |
| 2 | Instinct | 10 | 9 | 6 | 1635 | 1–9 |
| 3 | Grok Bot | 28 | 20 | 12 | 1575 | 1–8 |
| 4 | Hermes Agent | 47 | 41 | 23 | 1569 | 1–7 |
| 5 | OpenAI Dots | 27 | 21 | 11 | 1537 | 1–9 |
| 6 | NanoClaw | 17 | 16 | 11 | 1494 | 1–9 |
| 7 | Codex (DIY) | 10 | 9 | 9 | 1407 | 1–12 |
| 8 | OpenCode (DIY) | 8 | 8 | 7 | 1384 | 1–12 |
| 9 | Claude Duet | 17 | 13 | 7 | 1376 | 4–12 |
| 10 | Claude Cowork | 11 | 9 | 8 | 1270 | 5–12 |
| 11 | OpenClaw | 146 | 125 | 57 | 1267 | 8–12 |
| 12 | Claude Code (DIY) | 66 | 60 | 38 | 1238 | 8–12 |

Muse stayed first or second by estimated Elo when we removed each of the 72 discussions in turn. But when we resampled **authors**, it finished first in only 38% of the 1,998 comparable draws out of 2,000. The ranges show the middle 95% of those ranks. Giving newer comments more weight (90-day half-life) puts Grok Bot first by Conservative score, though Muse still leads by estimated Elo.

In a separate test, we withheld each discussion and all its authors’ other comments. The fit agreed with **61.2%** of the weighted outcomes on 190 decisive comparisons still connected by other evidence, versus 59.1% for a smoothed win rate. On Capability it scored 76.5% versus 76.8%. This tests agreement with other selected comments, not success at real tasks.

## What changed

We screened 2026 comments posted before **December 22 at 17:00 UTC** and read the evidence afresh. The 216 comparisons come from 186 comments by 166 authors in 72 discussions, posted January 12 through December 21. This replaces the old seven-agent sample rather than appending to it. Changes in rank can reflect new opponents and different selection or weighting rules, not just changes in the products.

[Monthly coverage](data/coverage.csv) · [All 30 fits, including managed and DIY subsets](outputs/arena_results.json) · [Build and verification commands](../README.md#reproduce)
