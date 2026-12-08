# Agent Harness Anecdata Arena (HN-Only · 2025–2026)

10 coding agent harnesses ranked strictly from **549 verbatim Hacker News practitioner comparisons** (`339` unique authors, `2025-02-24 → 2026-12-08`), addressing the two core statistical confounders of harness comparisons: **rapid evolution over time** and **bundled 1P model preference**.

- **Data:** [data/pairs_hn.jsonl](data/pairs_hn.jsonl) · **Raw HN Evidence:** [evidence/hn_raw.jsonl](evidence/hn_raw.jsonl)
- **Outputs:** [outputs/arena_results.json](outputs/arena_results.json) · [outputs/arena_leaderboard.csv](outputs/arena_leaderboard.csv)
- **Harvester:** [scripts/harvest_hn.py](scripts/harvest_hn.py) · **Pipeline:** [../scripts/build_arena.py](../scripts/build_arena.py)

## Econometric Design

1. **Exponential Time Decay:** Each comparison at age $\Delta t$ days relative to `2026-12-08` receives weight $w(\Delta t) = 2^{-\Delta t / \tau_{1/2}}$ across $\tau_{1/2} \in \{90\text{d}, 180\text{d}, 365\text{d}, \infty\}$. Multi-comment author-pair groups collapse to a single net vote weighted by their most recent quote.
2. **Model-Preference De-confounding:** Every quote is classified as `same_model` (`n = 74`), `harness_ux` (`n = 269`), or `bundled` (`n = 206`). Multi-model/BYOK harnesses (`Pi`, `OpenCode`, `Cursor`, `Windsurf`, `Aider`, `Cline`, `Copilot`) bridge across ecosystems so a 14-parameter Conditional Logit ($\lambda_\beta = 0.02, \lambda_\theta = 0.25$) separates pure harness utility $\beta$ from bundled ecosystem halo $\theta$ (`180d`: `google +415.0 Elo`, `openai +151.1 Elo`, `oss_other +115.6 Elo`, `anthropic +92.5 Elo` vs agnostic baseline).

## Leaderboard (`180d` Half-Life Default)

| Rank | Harness | Model-Adj 180d (95% CI) | Raw 180d | Model Δ | Same-Model / UX 180d | 90d | All-time | Quotes |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 01 | **Pi** | **1774.9** `[1691.4, 1877.2]` | 1749.5 | +25.4 | 1791.5 | 1800.8 | 1772.2 | 85 |
| 02 | **OpenCode** | **1669.7** `[1570.5, 1785.2]` | 1643.6 | +26.1 | 1677.6 | 1705.0 | 1660.0 | 80 |
| 03 | **Claude Code** | **1613.3** `[1546.9, 1683.0]` | 1596.3 | +17.0 | 1617.9 | 1662.3 | 1582.3 | 276 |
| 04 | **Codex** | **1526.3** `[1415.5, 1637.8]` | 1533.1 | -6.8 | 1518.6 | 1525.5 | 1561.7 | 134 |
| 05 | **Cline** | **1524.8** `[1419.0, 1628.1]` | 1504.7 | +20.1 | 1506.5 | 1541.7 | 1515.1 | 75 |
| 06 | **Cursor** | **1506.5** `[1415.8, 1584.7]` | 1466.4 | +40.1 | 1540.8 | 1546.8 | 1465.5 | 172 |
| 07 | **Aider** | **1470.9** `[1362.8, 1584.8]` | 1461.1 | +9.8 | 1496.6 | 1390.5 | 1515.5 | 51 |
| 08 | **Windsurf** | **1346.2** `[1223.3, 1455.9]` | 1297.2 | +49.0 | 1376.1 | 1222.5 | 1390.8 | 60 |
| 09 | **GitHub Copilot** | **1335.2** `[1226.3, 1418.2]` | 1309.7 | +25.5 | 1341.4 | 1316.5 | 1327.1 | 104 |
| 10 | **Antigravity** | **1232.1** `[1119.2, 1348.5]` | 1438.3 | -206.1 | 1133.0 | 1288.4 | 1209.7 | 61 |
