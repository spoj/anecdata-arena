# LLM Anecdata Arena (HN-Only · Dec 2026)

10 frontier & fast-tier LLMs ranked strictly from **562 verbatim Hacker News practitioner comparisons** (`333` unique authors, `559` author-pair deduplicated net votes, `2026-09-22 → 2026-12-07`), decomposed along **3 axes: Quality, Speed, and Cost** (zero quality sub-axes).

- **Data:** [data/pairs_hn.jsonl](data/pairs_hn.jsonl) · **Raw HN Evidence:** [evidence/hn_raw.jsonl](evidence/hn_raw.jsonl)
- **Outputs:** [outputs/arena_results.json](outputs/arena_results.json) · [outputs/arena_leaderboard.csv](outputs/arena_leaderboard.csv)
- **Harvester:** [scripts/harvest_hn.py](scripts/harvest_hn.py) · **Pipeline:** [../scripts/build_arena.py](../scripts/build_arena.py)

## Key Empirical Results

| Rank | Model | Observed HN Elo (95% CI) | Pure Quality Elo | Interactive Free | Balanced API | Cost-Sensitive | Quotes |
|---:|---|---:|---:|---:|---:|---:|---:|
| 01 | **Gemini 4 Neon** | **1785.0** `[1705.8, 1883.5]` | 1788.9 | 1805.0 | 1797.2 | 1836.0 | 117 |
| 02 | **Gemini 4 Carbon** | **1639.7** `[1559.1, 1741.2]` | 1775.9 | 1728.1 | 1703.5 | 1515.8 | 74 |
| 03 | **Gemini 4 Hydrogen** | **1629.9** `[1461.6, 1785.9]` | 1531.4 | 1567.7 | 1578.3 | 1708.6 | 27 |
| 04 | **Claude Opus 5.5** | **1568.3** `[1525.6, 1616.8]` | 1605.2 | 1604.7 | 1587.7 | 1560.4 | 319 |
| 05 | **Claude Fable 5.2** | **1521.3** `[1467.2, 1583.5]` | 1589.8 | 1576.8 | 1535.4 | 1432.0 | 170 |
| 06 | **GPT-6.2 Astra** | **1445.7** `[1361.2, 1528.5]` | 1498.6 | 1460.7 | 1423.2 | 1247.3 | 109 |
| 07 | **GPT-6.2 Sol** | **1395.5** `[1288.3, 1490.5]` | 1356.7 | 1344.3 | 1343.3 | 1303.0 | 79 |
| 08 | **Claude Sonnet 5.5** | **1373.7** `[1279.2, 1450.8]` | 1358.1 | 1375.8 | 1377.9 | 1436.8 | 94 |
| 09 | **DeepSeek-V4.1-Flash** | **1370.3** `[1286.8, 1447.1]` | 1252.8 | 1280.8 | 1329.0 | 1490.0 | 87 |
| 10 | **GPT-6 Luna** | **1270.5** `[1129.6, 1376.1]` | 1242.7 | 1256.2 | 1324.5 | 1470.1 | 48 |

- **Step 1 (`n = 261` pure quality quotes, $\lambda = 0.05$):** Removes speed and cost/quota friction, bringing Carbon (`1775.9`) nearly level with Neon (`1788.9`) and Fable (`1589.8`) nearly level with Opus (`1605.2`), while stripping fast/cheap boosts from Hydrogen (`1629.9 → 1531.4`) and DeepSeek-V4.1-Flash (`1370.3 → 1252.8`).
- **Step 2 (`n = 301` friction quotes, Carbon pre-Dec-1 `$10/M` promo date-matched):** $\hat{\gamma}_{\text{cost}} = +0.314$ (`-37.8 Elo` per 2× effective task cost, $p = 1.8 \times 10^{-4}$) and $\hat{\gamma}_{\text{lat}} = +1.001$ (`-120.4 Elo` per 2× wall-clock wait time, $p = 4.5 \times 10^{-5}$).
