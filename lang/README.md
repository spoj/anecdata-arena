# Programming languages

[Explorer](https://spoj.github.io/anecdata-arena/lang/) · [Comparisons](data/pairs_hn.jsonl) · [Evidence](evidence/hn_raw.jsonl) · [CSV](outputs/arena_leaderboard.csv) · [Full results](outputs/arena_results.json)

**Zig leads, but it finished first in only 47% of author resamples.** Its range overlaps substantially with Rust and Go. The choice of question matters. TypeScript leads on ease of use, while Rust leads on performance and safety.

From January 3, 2024 through December 2, 2026, 266 authors made 409 comparisons in 308 comments across 251 discussions. The ranking averages repeated comparisons by the same author for each pair, leaving 383 votes.

| Rank | Language | Comparisons | Authors | Threads | Elo | Rank range |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | Zig | 49 | 34 | 36 | 1625 | 1–5 |
| 2 | Rust | 187 | 144 | 135 | 1612 | 1–4 |
| 3 | Go | 124 | 94 | 85 | 1604 | 1–5 |
| 4 | TypeScript | 35 | 27 | 30 | 1527 | 1–9 |
| 5 | C | 64 | 48 | 52 | 1509 | 2–9 |
| 6 | C# | 58 | 44 | 49 | 1500 | 2–8 |
| 7 | Kotlin | 47 | 37 | 35 | 1477 | 2–10 |
| 8 | C++ | 91 | 79 | 77 | 1410 | 5–10 |
| 9 | Java | 91 | 79 | 72 | 1401 | 6–10 |
| 10 | Python | 72 | 60 | 61 | 1334 | 8–10 |

## What the narrower views measure

- **Ease of use** includes 107 comparisons about development speed and ergonomics. Nine involve TypeScript.
- **Performance** includes just 21 comparisons of speed and control over resources. [Rust won all six of its comparisons](https://spoj.github.io/anecdata-arena/lang/#lang/performance/rust) from five authors. Changing the ridge penalty from 0.02 to 0.32 changes its Elo from about 2,446 to 1,808 with the same evidence. The six wins are more informative than the precise score.
- **Safety** includes 98 comparisons of safety and maintainability, 51 involving Rust.

All also includes 183 general preferences. It uses a ridge penalty of 0.02, and each narrower view uses 0.08. A language without a comparison on a topic gets no rank for that topic. The downloads include a second set of fits with a 365-day half-life relative to December 8, 2026.

The rank range covers the middle 95% of 2,000 author resamples. [How to read these results](../README.md#how-it-works) · [Collect](scripts/harvest_hn.py) · [Build and verify](../README.md#reproduce)
