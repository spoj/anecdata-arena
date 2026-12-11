# Anecdata Arena

**Bradley-Terry preference rankings from verbatim Hacker News practitioner comparisons.**

Anecdata Arena harvests hands-on head-to-head comparisons strictly from organic Hacker News comments (`news.ycombinator.com/item?id=...`), caps every author at 1 net vote per contender pair, verifies 100% verbatim quote provenance against archived Algolia JSONL evidence, and fits domain-appropriate econometric models for each product category.

- **Live Explorer (GitHub Pages):** **[https://spoj.github.io/anecdata-arena/](https://spoj.github.io/anecdata-arena/)**
  - [LLMs](https://spoj.github.io/anecdata-arena/llm/) · [Agent Harnesses](https://spoj.github.io/anecdata-arena/harness/) · [Personal Agents](https://spoj.github.io/anecdata-arena/personal/) · [Programming Languages](https://spoj.github.io/anecdata-arena/lang/)
- **Category Reports:** [llm/README.md](llm/README.md) · [harness/README.md](harness/README.md) · [personal/README.md](personal/README.md) · [lang/README.md](lang/README.md)

---

## 1. LLMs (`llm/` · 384 HN Comparisons · 263 Authors · Sep–Dec 2026)

Decomposed strictly along **3 axes: Quality, Speed, and Cost** (Two-Step Random Utility Model; no quality sub-axes) using curated per-quote axis labels. Isolating pure untimed quality (`n = 283`) separates capability from speed/cost-driven quotes (`n = 101`: `52` cost, `24` speed, `25` speed + cost), yielding effective task-cost elasticity ($\gamma_{\text{cost}} = +0.852$, $p = 4.9 \times 10^{-9}$) and wall-clock latency elasticity ($\gamma_{\text{lat}} = +3.128$, $p = 9.9 \times 10^{-9}$).

| Rank | Model | Observed HN Elo (95% CI) | Pure Quality Elo | Task Cost · Wait | Quotes |
|---:|---|---:|---:|---:|---:|
| 01 | **Gemini 4 Neon** | **1771.8** `[1686.3, 1892.6]` | 1808.2 | $15.8 · 9.7s | 90 |
| 02 | **Gemini 4 Hydrogen** | **1655.5** `[1466.5, 1845.9]` | 1620.9 | $6.8 · 6.0s | 21 |
| 03 | **Gemini 4 Carbon** | **1585.3** `[1478.6, 1703.3]` | 1814.1 | $34.0 · 44.7s | 50 |
| 04 | **Claude Opus 5.5** | **1563.6** `[1512.1, 1621.8]` | 1578.6 | $24.0 · 14.5s | 229 |
| 05 | **Claude Fable 5.2** | **1459.8** `[1387.8, 1532.5]` | 1555.8 | $74.0 · 19.5s | 120 |
| 06 | **Claude Sonnet 5.5** | **1431.6** `[1319.9, 1540.7]` | 1417.4 | $10.0 · 9.3s | 46 |
| 07 | **DeepSeek-V4.1-Flash** | **1417.6** `[1312.2, 1517.2]` | 1276.7 | $1.2 · 7.3s | 55 |
| 08 | **GPT-6.2 Astra** | **1407.0** `[1314.6, 1496.9]` | 1438.4 | $62.0 · 35.2s | 75 |
| 09 | **GPT-6.2 Sol** | **1403.1** `[1274.8, 1514.9]` | 1375.9 | $11.5 · 19.2s | 52 |
| 10 | **GPT-6 Luna** | **1304.7** `[1130.9, 1424.4]` | 1113.9 | $0.5 · 10.3s | 30 |

---

## 2. Agent Harnesses (`harness/` · 503 HN Comparisons · 328 Authors · Feb 2025–Dec 2026)

No artificial feature sub-axes. Combines **exponential recency decay** ($w(\Delta t) = 2^{-\Delta t / \tau_{1/2}}$, default $\tau_{1/2} = 180\text{d}$) with a **14-parameter Joint Conditional Logit** separating pure harness preference $\beta$ from bundled 1P model halo $\theta$ via multi-model bridge quotes (`59` same-model, `241` pure harness-UX, `203` bundled).

| Rank | Harness | Model-Adj 180d Elo (95% CI) | Raw 180d | Model Δ | Same-Model/UX 180d | 90d → All | Quotes |
|---:|---|---:|---:|---:|---:|---:|---:|
| 01 | **Pi** | **1782.6** `[1701.5, 1892.6]` | 1770.0 | +12.6 | 1798.3 | 1802.7 / 1786.8 | 82 |
| 02 | **OpenCode** | **1691.2** `[1583.9, 1810.1]` | 1673.5 | +17.7 | 1693.0 | 1719.8 / 1688.7 | 74 |
| 03 | **Claude Code** | **1591.5** `[1511.0, 1675.8]` | 1604.3 | -12.8 | 1587.7 | 1637.4 / 1565.3 | 257 |
| 04 | **Cline** | **1536.7** `[1426.4, 1657.4]` | 1513.4 | +23.3 | 1512.7 | 1542.9 / 1527.8 | 66 |
| 05 | **Cursor** | **1499.5** `[1407.7, 1582.3]` | 1459.9 | +39.6 | 1519.0 | 1552.0 / 1453.1 | 152 |
| 06 | **Codex** | **1494.4** `[1375.4, 1613.0]` | 1531.3 | -36.9 | 1493.8 | 1497.2 / 1526.1 | 125 |
| 07 | **Aider** | **1441.2** `[1309.7, 1583.2]` | 1436.3 | +4.9 | 1454.2 | 1335.2 / 1498.2 | 41 |
| 08 | **GitHub Copilot** | **1353.3** `[1238.1, 1444.5]` | 1321.2 | +32.2 | 1359.2 | 1342.2 / 1337.4 | 95 |
| 09 | **Windsurf** | **1327.1** `[1190.0, 1443.0]` | 1280.9 | +46.2 | 1363.8 | 1211.0 / 1379.7 | 52 |
| 10 | **Antigravity** | **1282.5** `[1106.3, 1450.1]` | 1409.2 | -126.8 | 1218.2 | 1359.6 / 1236.9 | 62 |

---

## 3. Personal Agents (`personal/` · 149 HN Comparisons · 116 Authors · Jan–Dec 2026)

Always-on personal AI agents comparing the 4 managed cloud platforms (**OpenAI Dots**, **Claude Duet**, **Grok Bot**, **Meta Muse**) against the 3 most prominent HN self-hosted / DIY alternatives (**OpenClaw**, **Hermes Agent**, **Claude Code (DIY)**), sliced by **Capability & Autonomy** (`n = 24`), **Setup & Polish** (`n = 41`), **Privacy & Trust** (`n = 18`), and **Overall** (`n = 66`), plus within-tier **Managed Cloud** (`n = 27`) vs **Self-Hosted / DIY** (`n = 88`) subgraphs and optional 90-day recency decay.

| Rank | Agent | Tier | All-Criteria Elo (95% CI) | Capability | Polish | Trust | Tier-Only | Quotes |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 01 | **Grok Bot** | Managed | **1606.9** `[1475.4, 1767.3]` | 1427.4 | 1953.7 | 1051.8 | 1498.0 | 25 |
| 02 | **Hermes Agent** | Self-Hosted | **1579.8** `[1490.6, 1682.2]` | 1615.7 | 1589.3 | 1892.6 | 1618.1 | 51 |
| 03 | **OpenAI Dots** | Managed | **1566.0** `[1440.4, 1733.9]` | 1516.1 | 1640.2 | 1592.5 | 1571.8 | 26 |
| 04 | **Claude Code (DIY)** | Self-Hosted | **1526.7** `[1415.8, 1642.6]` | 1494.0 | 1176.3 | 2064.2 | 1541.4 | 74 |
| 05 | **Meta Muse** | Managed | **1503.4** `[1359.8, 1652.7]` | 1507.9 | 1849.0 | 1345.2 | 1490.1 | 20 |
| 06 | **Claude Duet** | Managed | **1394.5** `[1058.7, 1570.3]` | 1341.7 | 1175.8 | 1081.6 | 1440.1 | 17 |
| 07 | **OpenClaw** | Self-Hosted | **1322.7** `[1206.5, 1431.6]` | 1597.3 | 1115.7 | 1472.1 | 1340.5 | 85 |

---

## 4. Programming Languages (`lang/` · 409 HN Comparisons · 266 Authors · Jan 2024–Dec 2026)

Hands-on HN language comparisons sliced by practitioner criterion: **Velocity & Ergonomics** (`n = 107`), **Safety & Maintainability** (`n = 98`), **Performance & Control** (`n = 21`), and **Overall** (`n = 183`).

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

---

## Reproducing & Verifying

```bash
# Fit all 4 HN-only arenas and rebuild docs/ HTML
uv run --with numpy --with scipy python scripts/build_arena.py

# Independent SciPy + provenance + Node.js numerical parity verification
uv run --with numpy --with scipy python scripts/verify_all.py
```

MIT License — see [LICENSE](LICENSE).
