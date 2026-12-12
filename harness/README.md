# Coding harnesses

[Explorer](https://spoj.github.io/anecdata-arena/harness/) · [Comparisons](data/pairs_hn.jsonl) · [Evidence](evidence/hn_raw.jsonl) · [CSV](outputs/arena_leaderboard.csv) · [Full results](outputs/arena_results.json)

**Pi finished first in 92% of author resamples** and kept the lead after omitting any one of the 259 discussions. The direct [Pi and OpenCode matchup](https://spoj.github.io/anecdata-arena/harness/#harness/adjusted/pi/opencode) was much closer, at 11–10. Among the five [same-model comparisons](https://spoj.github.io/anecdata-arena/harness/#harness/same_model/pi/opencode), OpenCode led 4–1.

From February 24, 2025 through December 6, 2026, 328 authors made 503 comparisons in 378 comments. That leaves 475 votes after averaging repeated comparisons of the same pair by the same author.

| Rank | Harness | Comparisons | Authors | Threads | Elo | Rank range |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | Pi | 82 | 66 | 55 | 1783 | 1–2 |
| 2 | OpenCode | 74 | 58 | 62 | 1691 | 1–3 |
| 3 | Claude Code | 257 | 203 | 175 | 1592 | 2–5 |
| 4 | Cline | 66 | 53 | 46 | 1537 | 3–7 |
| 5 | Cursor | 152 | 120 | 91 | 1500 | 3–7 |
| 6 | Codex | 125 | 104 | 96 | 1494 | 3–8 |
| 7 | Aider | 41 | 38 | 39 | 1441 | 3–9 |
| 8 | GitHub Copilot | 95 | 76 | 64 | 1353 | 7–10 |
| 9 | Windsurf | 52 | 37 | 33 | 1327 | 7–10 |
| 10 | Antigravity | 62 | 50 | 41 | 1282 | 7–10 |

## What was compared?

- **Adjusted** ranks all 503 comparisons while estimating an additional effect for each model family in bundled comparisons. This adjustment depends on which tools, models and users overlap. It cannot isolate the effect of a harness on its own.
- **As used** ranks the same reports with each tool and model taken together. Pi leads this view too.
- **Same model** uses the 59 comparisons where authors held the model fixed. OpenCode leads with just 11 comparisons from ten authors. It finished first in 69% of the 1,480 resamples that could rank all ten tools.
- **Interface** uses 241 comparisons about workflow and usability. Pi leads on this question. The other 203 comparisons describe a bundled experience.

## Weighting

Each 180 days of age halves a comparison’s weight relative to December 8, 2026. When an author repeats a matchup, we average the verdicts with those weights and give the group the weight of its latest comment. The adjusted fit uses penalties of 0.02 for tools and 0.25 for model families. The two narrower fits use 0.08.

The downloads also include other half-lives, all-time fits and the historical combined set of 300 same-model and interface comparisons. The two separate fits are under `scope_fits_180` in the JSON.

The rank range covers the middle 95% of 2,000 author resamples. [How to read these results](../README.md#how-it-works) · [Collect](scripts/harvest_hn.py) · [Build and verify](../README.md#reproduce)
