# LLM Anecdata Arena (HN-Only · Dec 2026)

10 frontier & fast-tier LLMs ranked strictly from **384 verbatim Hacker News practitioner comparisons** (`263` unique authors, `383` author-pair deduplicated net votes, `2026-09-23 → 2026-12-07`), decomposed along **3 axes: Quality, Speed, and Cost** (zero quality sub-axes) using curated per-quote axis labels.

- **Data:** [data/pairs_hn.jsonl](data/pairs_hn.jsonl) · **Raw HN Evidence:** [evidence/hn_raw.jsonl](evidence/hn_raw.jsonl)
- **Outputs:** [outputs/arena_results.json](outputs/arena_results.json) · [outputs/arena_leaderboard.csv](outputs/arena_leaderboard.csv)
- **Harvester:** [scripts/harvest_hn.py](scripts/harvest_hn.py) · **Pipeline:** [../scripts/build_arena.py](../scripts/build_arena.py)

## Key Empirical Results

| Rank | Model | Observed HN Elo (95% CI) | Pure Quality Elo | Interactive Free | Balanced API | Cost-Sensitive | Quotes |
|---:|---|---:|---:|---:|---:|---:|---:|
| 01 | **Gemini 4 Neon** | **1771.8** `[1686.3, 1892.6]` | 1808.2 | 1834.8 | 1824.2 | 1963.5 | 90 |
| 02 | **Gemini 4 Hydrogen** | **1655.5** `[1466.5, 1845.9]` | 1620.9 | 1681.2 | 1695.7 | 2164.0 | 21 |
| 03 | **Gemini 4 Carbon** | **1585.3** `[1478.6, 1703.3]` | 1814.1 | 1734.7 | 1701.1 | 1026.2 | 50 |
| 04 | **Claude Opus 5.5** | **1563.6** `[1512.1, 1621.8]` | 1578.6 | 1577.7 | 1554.5 | 1456.0 | 229 |
| 05 | **Claude Fable 5.2** | **1459.8** `[1387.8, 1532.5]` | 1555.8 | 1534.2 | 1477.5 | 1104.7 | 120 |
| 06 | **Claude Sonnet 5.5** | **1431.6** `[1319.9, 1540.7]` | 1417.4 | 1446.8 | 1449.7 | 1661.4 | 46 |
| 07 | **DeepSeek-V4.1-Flash** | **1417.6** `[1312.2, 1517.2]` | 1276.7 | 1323.3 | 1389.3 | 1968.9 | 55 |
| 08 | **GPT-6.2 Astra** | **1407.0** `[1314.6, 1496.9]` | 1438.4 | 1375.6 | 1324.1 | 691.4 | 75 |
| 09 | **GPT-6.2 Sol** | **1403.1** `[1274.8, 1514.9]` | 1375.9 | 1355.4 | 1354.1 | 1209.0 | 52 |
| 10 | **GPT-6 Luna** | **1304.7** `[1130.9, 1424.4]` | 1113.9 | 1136.3 | 1229.9 | 1754.8 | 30 |

- **Step 1 (`n = 283` curated pure-quality quotes, $\lambda = 0.05$):** Removes speed and cost/quota friction, lifting Carbon (`1585.3 → 1814.1`) just ahead of Neon (`1808.2`) and narrowing Fable (`1555.8`) toward Opus (`1578.6`), while stripping fast/cheap boosts from DeepSeek-V4.1-Flash (`1417.6 → 1276.7`) and GPT-6 Luna (`1304.7 → 1113.9`).
- **Step 2 (`n = 101` speed/cost-driven quotes: `52` cost, `24` speed, `25` speed + cost; Carbon pre-Dec-1 `$10/M` promo date-matched):** $\hat{\gamma}_{\text{cost}} = +0.852$ (`-102.6 Elo` per 2× effective task cost, $p = 4.9 \times 10^{-9}$) and $\hat{\gamma}_{\text{lat}} = +3.128$ (`-376.6 Elo` per 2× wall-clock wait time, $p = 9.9 \times 10^{-9}$).
