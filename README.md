# Anecdata Arena

**Bradley-Terry preference rankings from verbatim Hacker News practitioner comparisons.**

Anecdata Arena harvests hands-on head-to-head comparisons strictly from organic Hacker News comments (`news.ycombinator.com/item?id=...`), caps every author at 1 net vote per contender pair, verifies 100% verbatim quote provenance against archived Algolia JSONL evidence, and fits domain-appropriate econometric models for each product category.

- **Live Explorer (GitHub Pages):** **[https://spoj.github.io/anecdata-arena/](https://spoj.github.io/anecdata-arena/)**
  - [LLMs](https://spoj.github.io/anecdata-arena/llm/) · [Agent Harnesses](https://spoj.github.io/anecdata-arena/harness/) · [Programming Languages](https://spoj.github.io/anecdata-arena/lang/)
- **Category Reports:** [llm/README.md](llm/README.md) · [harness/README.md](harness/README.md) · [lang/README.md](lang/README.md)

---

## 1. LLMs (`llm/` · 562 HN Comparisons · 333 Authors · Sep–Dec 2026)

Decomposed strictly along **3 axes: Quality, Speed, and Cost** (Two-Step Random Utility Model; no quality sub-axes). Removing cost/quota and latency complaints isolates pure untimed quality (`n = 261`), while friction-salient quotes (`n = 301`) estimate effective task-cost elasticity ($\gamma_{\text{cost}} = +0.314$, $p = 1.8 \times 10^{-4}$) and wall-clock latency elasticity ($\gamma_{\text{lat}} = +1.001$, $p = 4.5 \times 10^{-5}$).

| Rank | Model | Observed HN Elo (95% CI) | Pure Quality Elo | Task Cost · Wait | Quotes |
|---:|---|---:|---:|---:|---:|
| 01 | **Gemini 4 Neon** | **1785.0** `[1705.8, 1883.5]` | 1788.9 | $15.8 · 9.7s | 117 |
| 02 | **Gemini 4 Carbon** | **1639.7** `[1559.1, 1741.2]` | 1775.9 | $34.0 · 44.7s | 74 |
| 03 | **Gemini 4 Hydrogen** | **1629.9** `[1461.6, 1785.9]` | 1531.4 | $6.8 · 6.0s | 27 |
| 04 | **Claude Opus 5.5** | **1568.3** `[1525.6, 1616.8]` | 1605.2 | $24.0 · 14.5s | 319 |
| 05 | **Claude Fable 5.2** | **1521.3** `[1467.2, 1583.5]` | 1589.8 | $74.0 · 19.5s | 170 |
| 06 | **GPT-6.2 Astra** | **1445.7** `[1361.2, 1528.5]` | 1498.6 | $62.0 · 35.2s | 109 |
| 07 | **GPT-6.2 Sol** | **1395.5** `[1288.3, 1490.5]` | 1356.7 | $11.5 · 19.2s | 79 |
| 08 | **Claude Sonnet 5.5** | **1373.7** `[1279.2, 1450.8]` | 1358.1 | $10.0 · 9.3s | 94 |
| 09 | **DeepSeek-V4.1-Flash** | **1370.3** `[1286.8, 1447.1]` | 1252.8 | $1.2 · 7.3s | 87 |
| 10 | **GPT-6 Luna** | **1270.5** `[1129.6, 1376.1]` | 1242.7 | $0.5 · 10.3s | 48 |

---

## 2. Agent Harnesses (`harness/` · 549 HN Comparisons · 339 Authors · Feb 2025–Dec 2026)

No artificial feature sub-axes. Combines **exponential recency decay** ($w(\Delta t) = 2^{-\Delta t / \tau_{1/2}}$, default $\tau_{1/2} = 180\text{d}$) with a **14-parameter Joint Conditional Logit** separating pure harness preference $\beta$ from bundled 1P model halo $\theta$ via multi-model bridge quotes (`74` same-model, `269` pure harness-UX, `206` bundled).

| Rank | Harness | Model-Adj 180d Elo (95% CI) | Raw 180d | Model Δ | Same-Model/UX 180d | 90d → All | Quotes |
|---:|---|---:|---:|---:|---:|---:|---:|
| 01 | **Pi** | **1774.9** `[1691.4, 1877.2]` | 1749.5 | +25.4 | 1791.5 | 1800.8 / 1772.2 | 85 |
| 02 | **OpenCode** | **1669.7** `[1570.5, 1785.2]` | 1643.6 | +26.1 | 1677.6 | 1705.0 / 1660.0 | 80 |
| 03 | **Claude Code** | **1613.3** `[1546.9, 1683.0]` | 1596.3 | +17.0 | 1617.9 | 1662.3 / 1582.3 | 276 |
| 04 | **Codex** | **1526.3** `[1415.5, 1637.8]` | 1533.1 | -6.8 | 1518.6 | 1525.5 / 1561.7 | 134 |
| 05 | **Cline** | **1524.8** `[1419.0, 1628.1]` | 1504.7 | +20.1 | 1506.5 | 1541.7 / 1515.1 | 75 |
| 06 | **Cursor** | **1506.5** `[1415.8, 1584.7]` | 1466.4 | +40.1 | 1540.8 | 1546.8 / 1465.5 | 172 |
| 07 | **Aider** | **1470.9** `[1362.8, 1584.8]` | 1461.1 | +9.8 | 1496.6 | 1390.5 / 1515.5 | 51 |
| 08 | **Windsurf** | **1346.2** `[1223.3, 1455.9]` | 1297.2 | +49.0 | 1376.1 | 1222.5 / 1390.8 | 60 |
| 09 | **GitHub Copilot** | **1335.2** `[1226.3, 1418.2]` | 1309.7 | +25.5 | 1341.4 | 1316.5 / 1327.1 | 104 |
| 10 | **Antigravity** | **1232.1** `[1119.2, 1348.5]` | 1438.3 | -206.1 | 1133.0 | 1288.4 / 1209.7 | 61 |

---

## 3. Programming Languages (`lang/` · 491 HN Comparisons · 292 Authors · Jan 2024–Dec 2026)

Hands-on HN language comparisons sliced by practitioner criterion: **Velocity & Ergonomics** (`n = 132`), **Safety & Maintainability** (`n = 105`), **Performance & Control** (`n = 28`), and **Overall** (`n = 226`).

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

---

## Reproducing & Verifying

```bash
# Fit all 3 HN-only arenas and rebuild docs/ HTML
uv run --with numpy --with scipy python scripts/build_arena.py

# Independent SciPy + provenance + Node.js numerical parity verification
uv run --with numpy --with scipy python scripts/verify_all.py
```

MIT License — see [LICENSE](LICENSE).
