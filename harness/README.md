# Agent Harness Anecdata Arena (HN-Only · 2025–2026)

10 coding agent harnesses ranked strictly from **503 verbatim Hacker News practitioner comparisons** (`328` unique authors, `2025-02-24 → 2026-12-06`), addressing the two core statistical confounders of harness comparisons: **rapid evolution over time** and **bundled 1P model preference**.

- **Data:** [data/pairs_hn.jsonl](data/pairs_hn.jsonl) · **Raw HN Evidence:** [evidence/hn_raw.jsonl](evidence/hn_raw.jsonl)
- **Outputs:** [outputs/arena_results.json](outputs/arena_results.json) · [outputs/arena_leaderboard.csv](outputs/arena_leaderboard.csv)
- **Harvester:** [scripts/harvest_hn.py](scripts/harvest_hn.py) · **Pipeline:** [../scripts/build_arena.py](../scripts/build_arena.py)

## Econometric Design

1. **Exponential Time Decay:** Each comparison at age $\Delta t$ days relative to `2026-12-08` receives weight $w(\Delta t) = 2^{-\Delta t / \tau_{1/2}}$ across $\tau_{1/2} \in \{90\text{d}, 180\text{d}, 365\text{d}, \infty\}$. Multi-comment author-pair groups collapse to a single net vote weighted by their most recent quote.
2. **Model-Preference De-confounding:** Every quote is classified as `same_model` (`n = 59`), `harness_ux` (`n = 241`), or `bundled` (`n = 203`). Multi-model/BYOK harnesses (`Pi`, `OpenCode`, `Cursor`, `Windsurf`, `Aider`, `Cline`, `Copilot`) bridge across ecosystems so a 14-parameter Conditional Logit ($\lambda_\beta = 0.02, \lambda_\theta = 0.25$) separates pure harness utility $\beta$ from bundled ecosystem halo $\theta$ (`180d`: `google +320.7 Elo`, `openai +186.5 Elo`, `anthropic +127.1 Elo`, `oss_other +94.6 Elo` vs agnostic baseline).

## Leaderboard (`180d` Half-Life Default)

| Rank | Harness | Model-Adj 180d (95% CI) | Raw 180d | Model Δ | Same-Model / UX 180d | 90d | All-time | Quotes |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 01 | **Pi** | **1782.6** `[1701.5, 1892.6]` | 1770.0 | +12.6 | 1798.3 | 1802.7 | 1786.8 | 82 |
| 02 | **OpenCode** | **1691.2** `[1583.9, 1810.1]` | 1673.5 | +17.7 | 1693.0 | 1719.8 | 1688.7 | 74 |
| 03 | **Claude Code** | **1591.5** `[1511.0, 1675.8]` | 1604.3 | -12.8 | 1587.7 | 1637.4 | 1565.3 | 257 |
| 04 | **Cline** | **1536.7** `[1426.4, 1657.4]` | 1513.4 | +23.3 | 1512.7 | 1542.9 | 1527.8 | 66 |
| 05 | **Cursor** | **1499.5** `[1407.7, 1582.3]` | 1459.9 | +39.6 | 1519.0 | 1552.0 | 1453.1 | 152 |
| 06 | **Codex** | **1494.4** `[1375.4, 1613.0]` | 1531.3 | -36.9 | 1493.8 | 1497.2 | 1526.1 | 125 |
| 07 | **Aider** | **1441.2** `[1309.7, 1583.2]` | 1436.3 | +4.9 | 1454.2 | 1335.2 | 1498.2 | 41 |
| 08 | **GitHub Copilot** | **1353.3** `[1238.1, 1444.5]` | 1321.2 | +32.2 | 1359.2 | 1342.2 | 1337.4 | 95 |
| 09 | **Windsurf** | **1327.1** `[1190.0, 1443.0]` | 1280.9 | +46.2 | 1363.8 | 1211.0 | 1379.7 | 52 |
| 10 | **Antigravity** | **1282.5** `[1106.3, 1450.1]` | 1409.2 | -126.8 | 1218.2 | 1359.6 | 1236.9 | 62 |
