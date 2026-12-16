# Decision models

[Open the explorer](https://spoj.github.io/anecdata-arena/decision/) · [Matchup CSV](outputs/matchups.csv) · [Results](outputs/arena_results.json) · [Reports](data/reports_hn.jsonl) · [Models and baselines](data/models.json) · [HN evidence](evidence/hn_raw.jsonl)

Decision models pick from a set of answers or assign a score. In these reports they decide which emails need attention, whether a citation supports a claim and when to ask a person for help.

**Jev appears in 40 of 47 comparisons between decision models.** Only five of the 19 matchups have reports from more than one author. Several models have no opponents in common, so we show direct results and leave the field unranked.

## What people found

These five matchups have more than one author each. Each result shows **wins · losses · ties for Jev**. A dash means no one gave a verdict on that question. Select a pair to read the comments.

| Opponent | Authors | Quality | Speed | Cost | Choice |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Cloudflare Clef](https://spoj.github.io/anecdata-arena/decision/#decision/direct/jev/clef) | 10 | 5 · 2 · 1 | 6 · 0 · 0 | 4 · 0 · 0 | 1 · 0 · 0 |
| [OpenAI Decisions](https://spoj.github.io/anecdata-arena/decision/#decision/direct/jev/openai-decisions) | 9 | 7 · 0 · 0 | 5 · 0 · 0 | 5 · 0 · 0 | 1 · 0 · 0 |
| [Laya](https://spoj.github.io/anecdata-arena/decision/#decision/direct/jev/laya) | 8 | 7 · 0 · 0 | 0 · 1 · 0 | — | 0 · 1 · 0 |
| [Gemini Decision 1](https://spoj.github.io/anecdata-arena/decision/#decision/direct/jev/gemini-decision-1) | 3 | 1 · 2 · 0 | 1 · 1 · 0 | 3 · 0 · 0 | 1 · 0 · 0 |
| [Mercury Decide](https://spoj.github.io/anecdata-arena/decision/#decision/direct/jev/mercury-decide) | 2 | 1 · 1 · 0 | 1 · 0 · 0 | — | — |

**Gemini Decision 1 and Jev changed places with the task.** [One tester](https://news.ycombinator.com/item?id=50461867) reported that Gemini’s probabilities better matched the outcomes and its median response was over 100 ms faster. The run cost twice as much. [Another](https://news.ycombinator.com/item?id=50653140) got better precision, speed and cost from Jev when distinguishing questions from meal entries. A [third reader](https://news.ycombinator.com/item?id=50487756) recommended Jev for value but preferred Gemini’s accuracy. They gave no test details.

**Clef was slower in all six speed comparisons.** In [one test of 250 cases](https://news.ycombinator.com/item?id=49926169), Clef edged Jev on accuracy at 5.2 times the cost. In [chat moderation](https://news.ycombinator.com/item?id=49929048), the author found Clef caught less hate speech. A [different developer](https://news.ycombinator.com/item?id=50030411) said Clef fixed about one in five prior errors without introducing any that they could recall.

**Gemini Decision 2 has no independent verdict here yet.** Its [launch discussion](https://news.ycombinator.com/item?id=50911482) includes a [price reaction](https://spoj.github.io/anecdata-arena/decision/#decision/notes/gemini-decision-2) without an actual bill. We left it unscored. A developer comparing their own product and a link to an off-site review also supplied no independent HN judgment.

## What counts

The December 16 snapshot covers 85 Hacker News comments by 75 people in 38 discussions from September 19 through December 16, 2026.

- [Head-to-head](https://spoj.github.io/anecdata-arena/decision/#decision/direct) contains 47 comparisons of two decision models from 41 comments by 36 authors.
- [Against baselines](https://spoj.github.io/anecdata-arena/decision/#decision/baseline) adds nine comparisons with other tools, including general LLMs doing the same work. On [citation checking](https://news.ycombinator.com/item?id=49981222), Jev caught 49 of 56 unsupported citations, GLM-5.3 Flash caught 47 and Qwen3.5 397B caught 50. The author cautioned that the error bars overlap.
- [Field notes](https://spoj.github.io/anecdata-arena/decision/#decision/notes) collects 37 reports without a pairwise verdict. These include a [self-hosted email classifier](https://news.ycombinator.com/item?id=50913838) and a [tone test](https://news.ycombinator.com/item?id=50704005) where allowing “neither” changed nearly every answer.

We searched Hacker News by product name and discussion, then checked selected comments, dates, authors and parent chains against the HN API. We excluded vendor performance claims, third-party benchmark summaries and duplicate descriptions of the same trial. The sample includes personal recommendations as well as tests. Readers choose what to try and report. The searches and interpretation of each comment also shape these counts.

The 56 comparisons come from 48 comments by 42 authors in 26 threads. A comment can supply two distinct pairs. Each pair counts once even if the author judged several criteria. We count at most one judgment per author, pair and criterion. Quality includes accuracy, reliability and how well probabilities match outcomes. Speed covers time to a result. Cost covers reported expense. Choice requires a stated preference, recommendation or switch. Only explicit parity earns a tie. We omit missing or ambiguous judgments.

Some authors identify only a product family. Jev includes named and unspecified revisions. We distinguish Clef Flash from Clef, separate the two Gemini releases, and keep OpenAI Decisions separate from regular GPT-6 Luna. Jeff and Kev have separate entries for trials with an unspecified size. Counts describe the tested setups, including the hardware, prompts and serving method that each person used.

[Build and verify](../README.md#reproduce) from the saved source comments. In the CSV, counts of comments, authors and threads refer to the entire matchup. Each row gives one criterion from the first model’s perspective. The explorer shows the original excerpts and links to Hacker News.
