# LLM Anecdata Arena (HN-Only · Dec 2026)

The December 12 refresh adds **76 comparisons** and tracks **11 models**. The sample now covers 460 comparisons from 307 Hacker News authors between September 23 and December 12, 2026. Repeated comparisons from one author of the same two models count as one net vote, leaving 454 votes.

- **Data:** [data/pairs_hn.jsonl](data/pairs_hn.jsonl) · **Raw HN Evidence:** [evidence/hn_raw.jsonl](evidence/hn_raw.jsonl)
- **Outputs:** [outputs/arena_results.json](outputs/arena_results.json) · [outputs/arena_leaderboard.csv](outputs/arena_leaderboard.csv)
- **Harvester:** [scripts/harvest_hn.py](scripts/harvest_hn.py) · **Pipeline:** [../scripts/build_arena.py](../scripts/build_arena.py)

## Astra 6.3

GPT-6.3 Astra ranks **second in observed preference** and **third in quality**. The estimate rests on 15 comparisons from 12 comments by 11 authors in the [launch thread](https://news.ycombinator.com/item?id=50857431) and [Fable discussion](https://news.ycombinator.com/item?id=50859326). Its 95% interval spans 1,459–2,215 Elo. Nobody in the sample compared it directly with Neon or Carbon.

Three authors preferred 6.3 to 6.2 and one preferred 6.2. The latter author posted twice, so the five comparisons contribute four votes. The sample also includes five wins against Fable, two wins and one loss against Opus, a loss against Hydrogen and a near-tie with Luna based on a reader’s assessment of rendered examples. Across those five opponents, 6.3 has 14 net votes.

Comments about earlier Astra use in a 6.3 thread stay with 6.2 when the author identifies that version. For example, [one comparison of subscription limits](https://news.ycombinator.com/item?id=50860597) has a [follow-up clarifying the version](https://news.ycombinator.com/item?id=50860787). The sample excludes predictions, vendor announcements and summaries of benchmark scores. Some comparisons use the thread or parent comment to resolve a model name.

For the speed and cost scenarios, [OpenAI’s announcement](https://openai.com/index/introducing-gpt-6-3-astra/) gives a price of $40 per million output tokens and a 25% serving speed increase. Applying that increase to the arena’s 6.2 baseline of 44 tokens/s gives **an estimated 55 tokens/s**. The calculation keeps the 6.2 verbosity assumption of 1.55×. Neither input affects observed preference or the quality-only ranking.

## Key Empirical Results

| Rank | Model | Observed HN Elo (95% CI) | Pure Quality Elo | Interactive Free | Balanced API | Cost-Sensitive | Quotes |
|---:|---|---:|---:|---:|---:|---:|---:|
| 01 | **Gemini 4 Neon** | **1723.7** `[1639.9, 1818.9]` | 1770.8 | 1799.9 | 1793.9 | 1995.0 | 123 |
| 02 | **GPT-6.3 Astra** | **1657.5** `[1459.4, 2215.2]` | 1670.4 | 1630.1 | 1584.0 | 1088.1 | 15 |
| 03 | **Gemini 4 Hydrogen** | **1641.1** `[1474.4, 1816.6]` | 1641.5 | 1702.0 | 1720.9 | 2264.4 | 25 |
| 04 | **Gemini 4 Carbon** | **1599.5** `[1489.3, 1719.8]` | 1827.7 | 1757.2 | 1728.8 | 1070.2 | 55 |
| 05 | **Claude Opus 5.5** | **1539.5** `[1479.6, 1588.7]` | 1547.7 | 1550.8 | 1532.6 | 1484.2 | 261 |
| 06 | **Claude Fable 5.2** | **1445.4** `[1373.8, 1507.4]` | 1529.0 | 1512.7 | 1461.4 | 1131.1 | 143 |
| 07 | **GPT-6.2 Astra** | **1409.8** `[1308.3, 1489.1]` | 1438.3 | 1383.4 | 1337.3 | 728.9 | 91 |
| 08 | **DeepSeek-V4.1-Flash** | **1408.5** `[1292.4, 1509.0]` | 1234.4 | 1282.1 | 1351.7 | 1998.6 | 64 |
| 09 | **Claude Sonnet 5.5** | **1398.5** `[1275.2, 1488.8]` | 1381.9 | 1413.5 | 1420.9 | 1695.0 | 52 |
| 10 | **GPT-6.2 Sol** | **1368.5** `[1239.0, 1468.4]` | 1343.4 | 1328.1 | 1331.5 | 1227.1 | 59 |
| 11 | **GPT-6 Luna** | **1308.1** `[1140.1, 1417.7]` | 1115.1 | 1140.2 | 1237.0 | 1817.4 | 32 |

## How to read the estimates

1. **Quality.** A regularized Bradley–Terry fit (λ = 0.05) uses the 343 comparisons judged on quality alone. Carbon and Neon lead this view. The observed ranking includes all 460 comparisons. Its intervals use 2,000 bootstrap resamples grouped by author.
2. **Speed and cost.** Holding quality fixed, the model uses the 117 remaining comparisons (65 cost, 25 speed, 27 both) and accounts for Carbon’s promotional price before December 1. The estimated coefficients are 0.843 for cost (p = 2.2 × 10⁻⁹) and 3.277 for wait time (p = 7.5 × 10⁻¹⁰). At full weight, doubling modeled task cost reduces relative preference by about 101.5 Elo and doubling wait time by 394.6 Elo.
