# Personal agents

[Explorer](https://spoj.github.io/anecdata-arena/personal/) · [Comparisons](data/pairs_hn.jsonl) · [Evidence](evidence/hn_raw.jsonl) · [CSV](outputs/arena_leaderboard.csv) · [Full results](outputs/arena_results.json)

**Grok Bot leads, with a first-place finish in 48% of author resamples.** Grok Bot, Hermes Agent and OpenAI Dots each range from first to fifth. Grok Bot stayed first in 59 of 60 runs with one discussion removed. Hermes led the other run.

Between January 26 and December 7, 2026, 116 authors made 149 comparisons in 133 comments across 60 threads. The ranking gives each author at most one vote per pair, leaving 139 votes.

| Rank | Agent | Comparisons | Authors | Threads | Elo | Rank range |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | Grok Bot | 25 | 18 | 13 | 1607 | 1–5 |
| 2 | Hermes Agent | 51 | 46 | 25 | 1580 | 1–5 |
| 3 | OpenAI Dots | 26 | 19 | 9 | 1566 | 1–5 |
| 4 | Claude Code (DIY) | 74 | 65 | 43 | 1527 | 1–6 |
| 5 | Meta Muse | 20 | 17 | 10 | 1503 | 1–6 |
| 6 | Claude Duet | 17 | 14 | 6 | 1394 | 2–7 |
| 7 | OpenClaw | 85 | 76 | 41 | 1323 | 5–7 |

## Where the evidence gets thin

All includes 66 general comparisons plus the three topics below. Each narrower fit uses a ridge penalty of 0.08, compared with 0.02 for All.

| Question | Comparisons | Leader | Comparisons involving the leader | Comparable resamples out of 1,000 |
| --- | ---: | --- | ---: | ---: |
| Capability | 24 | Hermes Agent | 6 | 904 |
| Setup and polish | 41 | Grok Bot | 7 | 335 |
| Privacy and trust | 18 | Claude Code (DIY) | 9 | 486 |

Only 335 setup resamples retained enough links to compare all seven agents. The first-place share for setup describes just those runs. Check the [underlying comments](https://spoj.github.io/anecdata-arena/personal/#personal/polish/grokbot) before relying on the order.

The full results also contain 27 comparisons within managed services, 88 within self-hosted or DIY setups and fits with a 90-day half-life relative to December 11, 2026. The remaining 34 comparisons cross deployment types. Rankings are withheld where the comparison network is disconnected.

The rank range covers the middle 95% of 2,000 author resamples. [How to read these results](../README.md#how-it-works) · [Collect](scripts/harvest_hn.py) · [Build and verify](../README.md#reproduce)
