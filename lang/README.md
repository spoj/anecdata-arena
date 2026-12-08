# Programming Languages Anecdata Arena (HN-Only · 2024–2026)

10 major programming languages ranked strictly from **409 verbatim Hacker News practitioner comparisons** (`266` unique authors, `2024-01-03 → 2026-12-02`), sliceable by primary decision criterion: **Velocity & Ergonomics** (`n = 107`), **Safety & Maintainability** (`n = 98`), **Performance & Control** (`n = 21`), and **Overall** (`n = 183`).

- **Data:** [data/pairs_hn.jsonl](data/pairs_hn.jsonl) · **Raw HN Evidence:** [evidence/hn_raw.jsonl](evidence/hn_raw.jsonl)
- **Outputs:** [outputs/arena_results.json](outputs/arena_results.json) · [outputs/arena_leaderboard.csv](outputs/arena_leaderboard.csv)
- **Harvester:** [scripts/harvest_hn.py](scripts/harvest_hn.py) · **Pipeline:** [../scripts/build_arena.py](../scripts/build_arena.py)

## Leaderboard

| Rank | Language | All-Criteria Elo (95% CI) | Velocity | Performance | Safety | 1y Decay | Quotes |
|---:|---|---:|---:|---:|---:|---:|---:|
| 01 | **Zig** | **1625.4** `[1518.5, 1735.2]` | 1674.7 | — | 1448.0 | 1627.0 | 49 |
| 02 | **Rust** | **1612.2** `[1549.5, 1679.0]` | 1342.0 | 2082.2 | 1918.3 | 1603.2 | 187 |
| 03 | **Go** | **1604.4** `[1531.4, 1683.6]` | 1699.9 | 1345.7 | 1606.1 | 1615.3 | 124 |
| 04 | **TypeScript** | **1526.9** `[1396.1, 1674.2]` | 1860.5 | — | 1538.3 | 1526.0 | 35 |
| 05 | **C** | **1508.9** `[1381.8, 1625.2]` | 1465.2 | 1623.8 | 922.1 | 1525.8 | 64 |
| 06 | **C#** | **1500.1** `[1400.4, 1595.9]` | 1350.0 | 1609.2 | 1639.9 | 1484.2 | 58 |
| 07 | **Kotlin** | **1476.9** `[1345.0, 1605.1]` | 1452.7 | — | 1802.5 | 1464.6 | 47 |
| 08 | **C++** | **1410.0** `[1324.2, 1493.8]` | 1205.9 | 1891.6 | 1398.4 | 1403.0 | 91 |
| 09 | **Java** | **1400.6** `[1314.0, 1481.9]` | 1368.7 | 1032.3 | 1491.7 | 1424.8 | 91 |
| 10 | **Python** | **1334.3** `[1231.3, 1421.7]` | 1580.4 | 915.3 | 1234.8 | 1326.3 | 72 |

*Note: `—` denotes zero direct quotes for that language inside the `Performance & Control` slice (`n = 21`).*
