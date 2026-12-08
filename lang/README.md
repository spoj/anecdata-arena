# Programming Languages Anecdata Arena (HN-Only · 2024–2026)

10 major programming languages ranked strictly from **491 verbatim Hacker News practitioner comparisons** (`292` unique authors, `2024-01-01 → 2026-12-08`), sliceable by primary decision criterion: **Velocity & Ergonomics** (`n = 132`), **Safety & Maintainability** (`n = 105`), **Performance & Control** (`n = 28`), and **Overall** (`n = 226`).

- **Data:** [data/pairs_hn.jsonl](data/pairs_hn.jsonl) · **Raw HN Evidence:** [evidence/hn_raw.jsonl](evidence/hn_raw.jsonl)
- **Outputs:** [outputs/arena_results.json](outputs/arena_results.json) · [outputs/arena_leaderboard.csv](outputs/arena_leaderboard.csv)
- **Harvester:** [scripts/harvest_hn.py](scripts/harvest_hn.py) · **Pipeline:** [../scripts/build_arena.py](../scripts/build_arena.py)

## Leaderboard

| Rank | Language | All-Criteria Elo (95% CI) | Velocity | Performance | Safety | 1y Decay | Quotes |
|---:|---|---:|---:|---:|---:|---:|---:|
| 01 | **Rust** | **1595.0** `[1542.5, 1654.9]` | 1380.6 | 2042.6 | 1903.8 | 1578.7 | 239 |
| 02 | **Go** | **1593.5** `[1531.6, 1657.4]` | 1700.3 | 1464.2 | 1604.4 | 1596.5 | 150 |
| 03 | **Zig** | **1581.9** `[1488.0, 1674.8]` | 1644.3 | 1102.5 | 1470.9 | 1576.0 | 65 |
| 04 | **TypeScript** | **1554.5** `[1426.6, 1689.2]` | 1856.2 | — | 1491.5 | 1571.2 | 38 |
| 05 | **C#** | **1518.4** `[1425.2, 1608.8]` | 1387.3 | 1645.6 | 1696.4 | 1504.1 | 63 |
| 06 | **Kotlin** | **1504.2** `[1382.7, 1618.3]` | 1459.6 | — | 1795.9 | 1494.3 | 51 |
| 07 | **C** | **1485.7** `[1374.3, 1583.1]` | 1420.4 | 1661.1 | 900.0 | 1490.0 | 74 |
| 08 | **Java** | **1440.9** `[1355.0, 1515.9]` | 1393.4 | 1362.4 | 1491.6 | 1476.2 | 110 |
| 09 | **C++** | **1373.5** `[1286.6, 1450.1]` | 1227.5 | 1747.9 | 1363.4 | 1349.4 | 107 |
| 10 | **Python** | **1352.5** `[1256.8, 1429.4]` | 1530.2 | 973.7 | 1282.0 | 1363.6 | 85 |

*Note: `—` denotes zero direct quotes for that language inside the `Performance & Control` slice (`n = 28`).*
