# LLM Anecdata Arena (HN-Only · Dec 2026)

The December 12 update through 14:11 UTC adds **15 comparisons** from 11 new comments. The sample now covers **475 comparisons across 11 models** from 316 Hacker News authors between September 23 and December 12, 2026. Repeated comparisons from one author of the same two models count as one net vote, leaving 468 votes.

- **Data:** [data/pairs_hn.jsonl](data/pairs_hn.jsonl) · **Raw HN Evidence:** [evidence/hn_raw.jsonl](evidence/hn_raw.jsonl)
- **Outputs:** [outputs/arena_results.json](outputs/arena_results.json) · [outputs/arena_leaderboard.csv](outputs/arena_leaderboard.csv)
- **Harvester:** [scripts/harvest_hn.py](scripts/harvest_hn.py) · **Pipeline:** [../scripts/build_arena.py](../scripts/build_arena.py)

## Astra 6.3

GPT-6.3 Astra remains **second in observed preference** and **third in quality**. Its sample grew from 15 to 25 comparisons, drawn from 19 comments by 18 authors in the [launch thread](https://news.ycombinator.com/item?id=50857431) and [Fable discussion](https://news.ycombinator.com/item?id=50859326). Its 95% interval narrowed to 1,528–1,914 Elo. The ranking relative to Neon and Carbon still relies entirely on comparisons with other models.

All five new comparisons with 6.2 favored 6.3, including reports on [rendering a house](https://news.ycombinator.com/item?id=50863943) and [subscription usage](https://news.ycombinator.com/item?id=50865324). After counting one vote per author for each pair, Astra 6.3 leads 6.2 by **8–1**, Fable by **6–1** and Opus by **4–2**. It also has one loss to Hydrogen and one tie with Luna, for a total of 24 net votes.

The results depend on the task. One author [made progress on a game port](https://news.ycombinator.com/item?id=50865282) with 6.3 after both Fable and Opus failed. Another [reported that 6.3 stopped with an unmet goal](https://news.ycombinator.com/item?id=50864237) while Fable kept working. That comparison credits Fable for persistence. Its final result was still pending.

Comments about earlier Astra use in a 6.3 thread stay with 6.2 when the author identifies that version. For example, [one comparison of subscription limits](https://news.ycombinator.com/item?id=50860597) has a [follow-up clarifying the version](https://news.ycombinator.com/item?id=50860787). The sample excludes predictions, vendor announcements and summaries of benchmark scores. Some comparisons use the thread or parent comment to resolve a model name.

For the speed and cost scenarios, [OpenAI’s announcement](https://openai.com/index/introducing-gpt-6-3-astra/) gives a price of $40 per million output tokens and a 25% serving speed increase. Applying that increase to the arena’s 6.2 baseline of 44 tokens/s gives **an estimated 55 tokens/s**. The calculation keeps the 6.2 verbosity assumption of 1.55×. Neither input affects observed preference or the quality-only ranking.

## Key Empirical Results

| Rank | Model | Observed HN Elo (95% CI) | Pure Quality Elo | Interactive Free | Balanced API | Cost-Sensitive | Quotes |
|---:|---|---:|---:|---:|---:|---:|---:|
| 01 | **Gemini 4 Neon** | **1721.1** `[1648.3, 1816.7]` | 1766.8 | 1796.3 | 1790.4 | 1992.8 | 125 |
| 02 | **GPT-6.3 Astra** | **1674.5** `[1528.0, 1914.3]` | 1679.7 | 1638.8 | 1593.0 | 1097.0 | 25 |
| 03 | **Gemini 4 Hydrogen** | **1641.1** `[1484.9, 1829.2]` | 1640.7 | 1702.1 | 1720.9 | 2266.3 | 25 |
| 04 | **Gemini 4 Carbon** | **1598.7** `[1491.2, 1718.5]` | 1826.2 | 1754.8 | 1726.5 | 1065.9 | 55 |
| 05 | **Claude Opus 5.5** | **1540.8** `[1489.2, 1589.0]` | 1547.9 | 1551.1 | 1532.9 | 1485.3 | 268 |
| 06 | **Claude Fable 5.2** | **1445.5** `[1377.9, 1508.6]` | 1527.3 | 1510.8 | 1459.8 | 1130.6 | 146 |
| 07 | **DeepSeek-V4.1-Flash** | **1408.4** `[1296.9, 1504.9]` | 1234.2 | 1282.6 | 1351.8 | 1998.3 | 64 |
| 08 | **GPT-6.2 Astra** | **1406.4** `[1315.1, 1483.4]` | 1438.2 | 1382.5 | 1336.7 | 727.5 | 97 |
| 09 | **Claude Sonnet 5.5** | **1397.8** `[1289.3, 1496.7]` | 1381.4 | 1413.5 | 1420.9 | 1696.0 | 52 |
| 10 | **GPT-6.2 Sol** | **1359.4** `[1245.9, 1454.8]` | 1342.6 | 1327.2 | 1330.5 | 1225.4 | 61 |
| 11 | **GPT-6 Luna** | **1306.4** `[1151.8, 1419.4]` | 1115.0 | 1140.5 | 1236.7 | 1814.9 | 32 |

## How to read the estimates

1. **Quality.** A regularized Bradley–Terry fit (λ = 0.05) uses the 354 comparisons judged on quality alone. Carbon and Neon lead this view. The observed ranking includes all 475 comparisons. Its intervals use 2,000 bootstrap resamples grouped by author.
2. **Speed and cost.** Holding quality fixed, the model uses the 121 remaining comparisons (67 cost, 26 speed, 28 both) and accounts for Carbon’s promotional price before December 1. The estimated coefficients are 0.836 for cost (p = 2.7 × 10⁻⁹) and 3.298 for wait time (p = 5.6 × 10⁻¹⁰). At full weight, doubling modeled task cost reduces relative preference by about 100.7 Elo and doubling wait time by 397.1 Elo.
