# Personal Agents Anecdata Arena (HN-Only · 2026)

7 personal / always-on AI agents ranked strictly from **149 verbatim Hacker News practitioner comparisons** (`116` unique authors, `2026-01-26 → 2026-12-07`, `21/21` pairs covered), comparing the 4 managed cloud offerings (**OpenAI Dots**, **Claude Duet**, **Grok Bot**, **Meta Muse**) alongside the 3 most prominent HN self-hosted / DIY alternatives (**OpenClaw**, **Hermes Agent**, **Claude Code (DIY)**).

- **Data:** [data/pairs_hn.jsonl](data/pairs_hn.jsonl) · **Raw HN Evidence:** [evidence/hn_raw.jsonl](evidence/hn_raw.jsonl)
- **Outputs:** [outputs/arena_results.json](outputs/arena_results.json) · [outputs/arena_leaderboard.csv](outputs/arena_leaderboard.csv)
- **Harvester:** [scripts/harvest_hn.py](scripts/harvest_hn.py) · **Pipeline:** [../scripts/build_arena.py](../scripts/build_arena.py)

## Design

- **Criterion Slicing:** Each hands-on comparison is classified by its primary driver: **Capability & Autonomy** (`n = 24`), **Setup & Polish** (`n = 41`), **Privacy & Trust** (`n = 18`), or **Overall** (`n = 66`).
- **Deployment Views:** Unified 7-contender Bradley-Terry (`n = 149`, `139` net author-pair votes) plus strict within-tier subgraphs isolating **Managed Cloud** (`n = 27`: Dots, Duet, Grok Bot, Muse) and **Self-Hosted / DIY** (`n = 88`: OpenClaw, Hermes Agent, Claude Code DIY), alongside `n = 34` cross-tier comparisons.
- **Recency & Sample Caveat:** Supports optional 90-day exponential decay relative to `2026-12-11`. Claude Duet exited waitlist preview on `2026-12-10`, so its early-adopter HN sample (`n = 17`, `14` authors) carries wider confidence intervals than older peers.

## Leaderboard (`All Criteria · All 2026`)

| Rank | Agent | Tier | All-Criteria Elo (95% CI) | Capability | Setup & Polish | Privacy & Trust | 90d Decay | Tier-Only | Quotes |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| 01 | **Grok Bot** | Managed | **1606.9** `[1475.4, 1767.3]` | 1427.4 | 1953.7 | 1051.8 | 1604.1 | 1498.0 | 25 |
| 02 | **Hermes Agent** | Self-Hosted | **1579.8** `[1490.6, 1682.2]` | 1615.7 | 1589.3 | 1892.6 | 1558.1 | 1618.1 | 51 |
| 03 | **OpenAI Dots** | Managed | **1566.0** `[1440.4, 1733.9]` | 1516.1 | 1640.2 | 1592.5 | 1559.5 | 1571.8 | 26 |
| 04 | **Claude Code (DIY)** | Self-Hosted | **1526.7** `[1415.8, 1642.6]` | 1494.0 | 1176.3 | 2064.2 | 1564.7 | 1541.4 | 74 |
| 05 | **Meta Muse** | Managed | **1503.4** `[1359.8, 1652.7]` | 1507.9 | 1849.0 | 1345.2 | 1498.4 | 1490.1 | 20 |
| 06 | **Claude Duet** | Managed | **1394.5** `[1058.7, 1570.3]` | 1341.7 | 1175.8 | 1081.6 | 1400.8 | 1440.1 | 17 |
| 07 | **OpenClaw** | Self-Hosted | **1322.7** `[1206.5, 1431.6]` | 1597.3 | 1115.7 | 1472.1 | 1314.4 | 1340.5 | 85 |
