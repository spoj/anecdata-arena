# LLM Anecdata Arena (Dec 2026)

A reproducible, evidence-backed **10-model linear LLM preference rating** fitted via weighted Bradley-Terry MLE to **1,318** verbatim hands-on developer comparisons collected across Hacker News, Reddit, official developer forums, independent engineering blogs, and downweighted (`0.20×`) YouTube/X/commercial media commentary.

- **Interactive Arena Explorer:** [../docs/index.html](../docs/index.html) · Live GitHub Pages: **[https://spoj.github.io/anecdata-arena/llm/](https://spoj.github.io/anecdata-arena/llm/)**
- **Structured Outputs:** [outputs/arena_results.json](outputs/arena_results.json) · [outputs/arena_leaderboard.csv](outputs/arena_leaderboard.csv) · [data/pairs_merged_deduped.jsonl](data/pairs_merged_deduped.jsonl)

---

## 1. Corpus Overview

| Metric | Value | Notes |
|---|---:|---|
| **Total Verified Pairwise Quotes** | **1,318** | `1,227` decisive wins/losses · `91` explicit ties (`6.9%`) |
| **Source File Breakdown** | `562` HN · `569` Reddit · `187` Web | Zero cross-file `(url, pair)` collisions after URL normalization |
| **Net Author-Pair Votes** | **1,291** | Max `1.0` net vote per `(platform, author, pair)`; `27` repeat author-pair quotes capped |
| **Unique Human Authors** | **793** | `748` organic forum · `16` indie/low-follow · `29` influencer/media |
| **Organic Forum Share** | **89.5%** (`1,179 / 1,318`) | HN (`562`), Reddit (`569`), Google AI Forum (`25`), GitHub (`11`), OpenAI Forum (`10`), Cursor Forum (`2`) |
| **Indie / Low-Follow Share** | **4.6%** (`61 / 1,318`) | Independent engineering blogs (`0.85×` default weight) |
| **Influencer / Commercial Media** | **5.9%** (`78 / 1,318`) | Media blogs (`50`), YouTube (`25`), X influencers (`3`) (`0.20×` default weight) |
| **Date Window (UTC)** | `2026-09-22` → `2026-12-08` | Per-model launch-date gates enforced on every row |
| **Pairwise Coverage** | **43 / 45** unordered pairs | Only `(Neon, Luna)` and `(Carbon, Luna)` have zero direct quotes |
| **Directed Win Graph** | **Strongly Connected** | Exact unpenalized $\lambda=0$ MLE is finite across all 6 regimes |
| **Primary Fit Calibration ($\lambda=0.02$)** | McFadden $R^2 = 0.0970$ | Weighted Brier `0.1967` · Directional accuracy `65.6%` · $\|\nabla \mathcal{L}\|_\infty = 1.5 \times 10^{-11}$ |

---

## 2. Primary 10-Model Leaderboard (Downweighted `1.0 / 0.85 / 0.20`)

Fitted via Newton-Raphson with weak L2 ridge stabilization ($\lambda = 0.02$, zero-sum $\sum \beta_i = 0$, Arena Elo $R_i = 1500 + \frac{400}{\ln 10}\beta_i$). Confidence intervals and rank probabilities come from **`B = 2,000` author-clustered bootstrap** resamples over all `793` unique `(platform, author)` clusters.

| Rank | Model | Vendor | Arena Elo (95% CI) | Log-Odds $\beta$ | Rel. Strength $e^\beta$ | $P(\#1)$ | Exp. Rank | Weighted Win Rate ($W$) | Quotes / Authors | Exact MLE ($\lambda=0$) |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **#1** | **Gemini 4 Neon** | Google DeepMind | **1674.5** `[1632.7, 1721.2]` | `+1.004` | `2.73×` | **97.1%** | `1.03` | `68.8%` (`357.4`) | `383 / 255` | `1674.5` |
| **#2** | **Gemini 4 Carbon** | Google DeepMind | **1588.4** `[1536.0, 1645.3]` | `+0.509` | `1.66×` | `0.6%` | `3.01` | `53.0%` (`178.5`) | `205 / 143` | `1588.5` |
| **#3** | **Claude Opus 5.5** | Anthropic | **1586.2** `[1558.5, 1617.0]` | `+0.496` | `1.64×` | `0.0%` | `3.02` | `59.7%` (`614.5`) | `641 / 520` | `1586.2` |
| **#4** | **Gemini 4 Hydrogen** | Google DeepMind | **1580.0** `[1504.7, 1663.4]` | `+0.461` | `1.59×` | `2.3%` | `3.38` | `53.9%` (`91.1`) | `105 / 79` | `1580.2` |
| **#5** | **Claude Fable 5.2** | Anthropic | **1550.0** `[1511.2, 1593.1]` | `+0.288` | `1.33×` | `0.0%` | `4.57` | `50.6%` (`328.4`) | `346 / 280` | `1550.1` |
| **#6** | **DeepSeek-V4.1-Flash (1017)** | DeepSeek | **1430.8** `[1364.4, 1489.5]` | `-0.399` | `0.67×` | `0.0%` | `7.19` | `38.3%` (`151.2`) | `161 / 121` | `1430.7` |
| **#7** | **GPT-6.2 Astra** | OpenAI | **1421.2** `[1369.8, 1472.3]` | `-0.453` | `0.64×` | `0.0%` | `7.46` | `32.3%` (`259.8`) | `274 / 207` | `1421.2` |
| **#8** | **GPT-6.2 Sol** | OpenAI | **1417.0** `[1359.9, 1470.0]` | `-0.478` | `0.62×` | `0.0%` | `7.68` | `34.4%` (`213.8`) | `231 / 172` | `1416.9` |
| **#9** | **Claude Sonnet 5.5** | Anthropic | **1414.0** `[1360.3, 1464.3]` | `-0.495` | `0.61×` | `0.0%` | `7.81` | `36.4%` (`172.2`) | `195 / 147` | `1414.0` |
| **#10** | **GPT-6 Luna** | OpenAI | **1337.9** `[1259.5, 1404.3]` | `-0.933` | `0.39×` | `0.0%` | `9.86` | `31.1%` (`89.8`) | `95 / 81` | `1337.7` |

**Three clear empirical tiers:**
1. **Uncontested #1:** **Gemini 4 Neon** (`1674.5` Elo, `97.1%` bootstrap probability of `#1`), leading the #2–#4 pack by **+86 to +95 Elo** (`62.9%` empirical win rate over Opus 5.5 across `131` direct quotes, `69.5%` over Fable 5.2 across `68` quotes, and `79.2%` over Astra across `54` quotes).
2. **Tight Upper Frontier (#2–#5):** **Gemini 4 Carbon** (`1588.4`), **Claude Opus 5.5** (`1586.2`), **Gemini 4 Hydrogen** (`1580.0`), and **Claude Fable 5.2** (`1550.0`) sit within a 38-Elo band, with overlapping bootstrap CIs for #2–#4 (expected ranks `3.01`, `3.02`, and `3.38`).
3. **Value & Mid-Tier Pack (#6–#10):** **DeepSeek-V4.1-Flash (1017)** (`1430.8`), **GPT-6.2 Astra** (`1421.2`), **GPT-6.2 Sol** (`1417.0`), and **Claude Sonnet 5.5** (`1414.0`) cluster tightly (`17` Elo spread) roughly `120+` Elo below Fable 5.2, ahead of ultra-budget **GPT-6 Luna** (`1337.9`, `expected rank 9.86`).

---

## 3. Two-Step Uncontaminated 3-Factor Quality / Cost / Latency Decomposition

Observed developer preferences conflate three distinct utility dimensions: **untimed output quality ($\alpha_i^{\text{pure}}$)**, **effective per-task cost ($p_i v_i$, accounting for thinking-token verbosity $v_i$)**, and **wall-clock latency ($\text{lat}_i = 1000 v_i / \text{tps}_i$)**.

### Why Two-Step BLP / Murphy-Topel Instead of 1-Step Pooled?
In a naive 1-step 12-parameter pooled MLE (`pricing_rum.pooled_1step_diagnostic`), nonlinear 5-hour subscription quota walls on Fable 5.2 and severe `38 tok/s` stall complaints on Carbon leak into their intercepts, breaking within-lab monotonicity (`Neon 1696.5 > Carbon 1664.8` and `Opus 1628.7 > Fable 1627.3`, `all_three_labs = False`).

Separating the corpus by explicit quote decision drivers (`668` **pure untimed quality** quotes vs `650` **friction-salient** quotes: `331` cost + latency, `216` cost/quota, `91` speed/latency, `12` implicit daily workflow; mean weights $\bar{C} = 39.7\%$, $\bar{L} = 24.0\%$) solves this cleanly:

- **Step 1 (Uncontaminated Pure Untimed Quality $\alpha^{\text{pure}}$, $\lambda=0.05$ on `n = 668` pure quotes):**
  - Achieves **100% strict within-lab monotonicity across all 3 frontier labs**:
    - **Google:** Carbon (`1696.9`) > Neon (`1686.6`) > Hydrogen (`1588.7`)
    - **Anthropic:** Fable 5.2 (`1650.9`) > Opus 5.5 (`1615.9`) > Sonnet 5.5 (`1385.7`)
    - **OpenAI:** Astra (`1489.3`) > Sol (`1360.6`) > Luna (`1249.6`)
- **Step 2 (Cost & Latency Elasticities on `n = 650` friction quotes holding $\alpha^{\text{pure}}$ fixed, with date-matched `$10/M` pre-Dec-1 Carbon promo across `151` rows):**
  - **Effective Cost Elasticity $\gamma_{\text{cost}}$:** **`+0.4517`** (two-step author-clustered bootstrap `95% CI [+0.2652, +0.6862]`, $P(\gamma_{\text{cost}} > 0) = 100.0\%$, partial $\text{LR } \chi^2(1) = 60.87$, $p = 6.09 \times 10^{-15}$) $\implies$ **−54.4 Elo per 2× effective task cost**.
  - **Wall-Clock Latency Elasticity $\gamma_{\text{lat}}$:** **`+0.6336`** (`95% CI [+0.1302, +1.1755]`, $P(\gamma_{\text{lat}} > 0) = 99.2\%$, partial $\text{LR } \chi^2(1) = 13.47$, $p = 2.43 \times 10^{-4}$) $\implies$ **−76.3 Elo per 2× wait time**.
  - **Joint 2-df Likelihood-Ratio Test:** **$\text{LR } \chi^2(2) = 94.15$ ($p = 3.60 \times 10^{-21}$)**.

### Per-Model Decomposition, Counterfactuals & 50/50 Indifference Prices

Structural 3-factor counterfactual utility:
$$u_i(p_i, \text{tps}_i;\; s_{\text{cost}}, s_{\text{lat}}) = \alpha_i^{\text{pure}} - s_{\text{cost}} \gamma_{\text{cost}} \ln(p_i v_i) - s_{\text{lat}} \gamma_{\text{lat}} \ln\!\left(\frac{1000 v_i}{\text{tps}_i}\right)$$

| Model | List Out $/1M | Verbosity $v_i$ | Speed (tok/s) | Eff. Cost $p_i v_i$ | Latency (s/1k) | Observed Elo | Pure Untimed $\alpha$ Elo (95% CI) | Free API + Interactive Elo | Fable/Astra @$20 (Market) | Carbon @95 t/s (Market) | 50/50 Indiff. $/1M vs Opus ($20, Inter.) | 50/50 Indiff. $/1M vs Neon ($15, Inter.) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Gemini 4 Carbon** | $20.00* | `1.70×` | `38` | $34.00* | `44.7s` | 1588.4 | **1696.9** `[1625.5, 1784.8]` | 1666.7 | 1627.2 | 1653.3 | **$27.07** | $6.31 |
| **Gemini 4 Neon** | $15.00 | `1.05×` | `108` | $15.75 | `9.7s` | **1674.5** | 1686.6 `[1626.3, 1762.6]` | **1696.7** | **1681.2** | **1683.2** | **$64.29** | $15.00 (Anchor) |
| **Claude Fable 5.2** | $40.00 | `1.85×` | `95` | $74.00 | `19.5s` | 1550.0 | 1650.9 `[1597.5, 1717.4]` | 1642.7 | 1600.5 | 1580.8 | **$18.32** | $4.27 |
| **Claude Opus 5.5** | $20.00 | `1.20×` | `83` | $24.00 | `14.5s` | 1586.2 | 1615.9 `[1576.8, 1666.7]` | 1615.6 | 1587.0 | 1588.9 | $20.00 (Anchor) | $4.67 |
| **Gemini 4 Hydrogen** | $7.50 | `0.90×` | `150` | $6.75 | `6.0s` | 1580.0 | 1588.7 `[1472.2, 1710.6]` | 1611.5 | 1622.5 | 1624.4 | **$25.33** | $5.91 |
| **GPT-6.2 Astra** | $40.00 | `1.55×` | `44` | $62.00 | `35.2s` | 1421.2 | 1489.3 `[1413.5, 1564.9]` | 1465.4 | 1428.8 | 1409.1 | $2.28 | $0.53 |
| **Claude Sonnet 5.5** | $10.00 | `1.00×` | `107` | $10.00 | `9.3s` | 1414.0 | 1385.7 `[1304.6, 1459.4]` | 1396.9 | 1395.5 | 1397.5 | $1.48 | $0.34 |
| **GPT-6.2 Sol** | $10.00 | `1.15×` | `60` | $11.50 | `19.2s` | 1417.0 | 1360.6 `[1274.5, 1440.2]` | 1352.8 | 1347.1 | 1349.0 | $0.73 | $0.17 |
| **DeepSeek-V4.1-Flash** | $1.20 | `1.00×` | `137` | $1.20 | `7.3s` | 1430.8 | 1275.9 `[1134.0, 1383.0]` | 1293.6 | 1358.3 | 1360.2 | $0.40 | $0.09 |
| **GPT-6 Luna** | $0.50 | `0.95×` | `92` | $0.48 | `10.3s` | 1337.9 | 1249.6 `[1085.0, 1370.8]` | 1258.2 | 1351.8 | 1353.7 | $0.27 | $0.06 |

\* *Carbon intro promo `$10.00/M` (`$17.00` eff.) before `2026-12-01`.*

**Pricing & Latency Takeaways:**
- **Gemini 4 Carbon** leads pure untimed capability (`1696.9`), but its `44.7s` latency drops it behind Neon even if the API were completely free (`1666.7` vs `1696.7` under Free API + Interactive Patience). Speeding Carbon up `2.5×` to `95 tok/s` recovers **`+65` Elo** (`1653.3`).
- **Claude Fable 5.2** beats Opus 5.5 in pure capability (`1650.9` vs `1615.9`, `+35` Elo), yet its `$40/M × 1.85× = $74/M` effective cost pushes it behind Opus in everyday usage (`1550.0` vs `1586.2`). At half price (`$20/M`), Fable overtakes Opus (`1600.5` vs `1587.0` at market mix); its cost-aware 50/50 indifference list price vs Opus `$20` is **`$18.32/M`** interactive (`$20.25/M` untimed).
- **Gemini 4 Neon** (`$15/M` list vs **`$64.29/M`** indifference price against Opus `$20`) and **Gemini 4 Hydrogen** (`$7.50/M` vs **`$25.33/M`**) are sharply underpriced relative to Anthropic and OpenAI peers.

---

## 4. Regime Sensitivity, Influencer Distortion & HN-Only Signal Retention

### All Weight & Single-Platform Regimes ($\lambda = 0.02$, Author-Pair Deduped)

| Model | Primary (`0.20×` Inf) | Strict Organic (`n=1,179`) | Organic + Indie (`n=1,240`) | Unweighted All (`n=1,318`) | HN-Only (`n=562`) | Reddit-Only (`n=569`) | $\Delta(\text{HN} - \text{Prim})$ | $\Delta(\text{Unw} - \text{Org})$ | No Author-Dedup |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Gemini 4 Neon** | **1674.5** | 1680.0 | 1674.2 | 1674.6 | **1785.0** (`#1`) | **1638.7** (`#1`) | `+110.6` | `-5.4` | 1672.8 |
| **Gemini 4 Carbon** | **1588.4** | 1590.8 | 1589.8 | 1583.5 | 1639.7 (`#2`) | 1557.4 (`#3`) | `+51.3` | `-7.3` | 1586.4 |
| **Claude Opus 5.5** | **1586.2** | 1585.7 | 1585.7 | 1588.0 | 1568.3 (`#4`) | 1583.8 (`#2`) | `-17.9` | `+2.3` | 1584.9 |
| **Gemini 4 Hydrogen** | **1580.0** | 1569.9 | 1579.1 | 1584.7 | 1629.9 (`#3`) | 1544.9 (`#5`) | `+49.9` | `+14.8` | 1578.5 |
| **Claude Fable 5.2** | **1550.0** | 1546.3 | 1548.9 | 1554.6 | 1521.3 (`#5`) | 1555.8 (`#4`) | `-28.7` | `+8.3` | 1550.1 |
| **DeepSeek-V4.1-Flash** | **1430.8** | 1434.8 | 1432.0 | 1425.8 | 1370.3 (`#9`) | 1484.3 (`#6`) | `-60.5` | `-8.9` | 1431.1 |
| **GPT-6.2 Astra** | **1421.2** | 1425.9 | 1420.5 | 1423.0 | 1445.7 (`#6`) | 1396.2 (`#10`) | `+24.4` | `-2.8` | 1420.9 |
| **GPT-6.2 Sol** | **1417.0** | 1416.0 | 1413.8 | 1428.2 | 1395.5 (`#7`) | 1430.1 (`#7`) | `-21.4` | `+12.2` | 1417.1 |
| **Claude Sonnet 5.5** | **1414.0** | 1410.9 | 1415.2 | 1410.5 | 1373.7 (`#8`) | 1406.4 (`#8`) | `-40.3` | `-0.4` | 1418.6 |
| **GPT-6 Luna** | **1337.9** | 1339.8 | 1340.7 | 1327.0 | 1270.5 (`#10`) | 1402.4 (`#9`) | `-67.4` | `-12.8` | 1339.6 |

- **Influencer / Media Divergence:** In the isolated `influencer_only` slice (`n = 78` quotes, `70` votes, `29` sources), **GPT-6.2 Sol** jumps to `#5` (`1617.6` Elo vs `1416.0` organic) and **Claude Fable 5.2** rises to `#2` (`1685.7`). Because organic forums represent `89.5%` of the corpus, even unweighted inclusion (`1.0×` all tiers) shifts models by at most `+14.8` Elo (`Hydrogen`) and `+12.2` Elo (`Sol`), while `0.20×` downweighting caps the Primary-vs-Organic shift cleanly.
- **Anti-Brigading Check:** Disabling author-pair deduplication (`No Author-Dedup`) changes every model by $\le 4.6$ Elo, confirming rankings are driven by broad consensus across `793` unique developers rather than repeat posters.

### HN-Only Signal Retention & Cross-Platform Generalization

Can Hacker News alone recover the broader multi-platform developer consensus?

| Diagnostic | Observed Result | Interpretation |
|---|---|---|
| **HN-Only vs Full Primary Correlation** | **Pearson $r = 0.973$** ($p = 2.17 \times 10^{-6}$) · **Spearman $\rho = 0.915$** ($p = 2.04 \times 10^{-4}$) | Preserves the macro hierarchy (`#1` Neon, `#2` Carbon, top-5 vs bottom-5 split `100%` intact) |
| **HN-Only vs Strict Organic** | **Pearson $r = 0.975$** · **Spearman $\rho = 0.915$** | Near-identical linear structure |
| **HN-Only vs Reddit-Only** | **Pearson $r = 0.885$** ($p = 6.54 \times 10^{-4}$) · **Spearman $\rho = 0.782$** | High cross-community agreement with clear community tilts (HN favors Gemini +50–111 Elo & Astra +24; Reddit favors DeepSeek +114 & Luna +132 vs HN) |
| **Bootstrap 95% CI Width Ratio** | **`1.65×` wider** (`175.9` Elo median HN-only vs `106.6` Elo Primary) | Multi-platform pooling tightens uncertainty roughly proportional to $\sqrt{N}$ (`1,291` vs `559` votes) |
| **Out-of-Sample: HN → Reddit** | **`62.4%` accuracy · `0.2215` Brier** (on `527.0` decisive Reddit votes) | Within **`0.8` pp** of Reddit's own in-sample fit (`63.2%`, `0.2051` Brier) |
| **Out-of-Sample: Reddit → HN** | **`67.6%` accuracy · `0.1926` Brier** (on `513.0` decisive HN votes) | Within **`3.7` pp** of HN's own in-sample fit (`71.3%`, `0.1798` Brier) |
| **Out-of-Sample: HN → All Non-HN** | **`62.3%` accuracy · `0.2224` Brier** (`610.85` effective weight) | Generalizes cleanly across Reddit + Dev Forums + Indie + Media |

---

## 5. Task Domain Sub-Fits ($\lambda = 0.10$)

Domain sub-fits use primary tier weights (`1.0 / 0.85 / 0.20`) with $\lambda = 0.10$ ridge shrinkage and within-domain author-pair deduplication.

| Model | Coding (`n=503`) | Reasoning & Arch (`n=226`) | Speed & Value (`n=239`) | Overall (`n=305`) | Writing / Gen (`n=45`) |
|---|---:|---:|---:|---:|---:|
| **Gemini 4 Neon** | **1720.3** (`#1`, `n=144`) | 1717.4 (`#4`, `n=60`) | 1575.0 (`#6`, `n=55`) | **1790.7** (`#1`, `n=107`) | 1776.7 (`#2`, `n=17`) |
| **Gemini 4 Carbon** | 1610.3 (`#4`, `n=65`) | **2108.1** (`#1`, `n=39`) | 1239.8 (`#9`, `n=40`) | 1596.4 (`#4`, `n=46`) | 1631.5 (`#3`, `n=15`) |
| **Claude Opus 5.5** | 1619.7 (`#2`, `n=269`) | 1602.3 (`#6`, `n=114`) | 1596.2 (`#4`, `n=97`) | 1698.5 (`#3`, `n=139`) | 1309.9 (`#7`, `n=22`) |
| **Gemini 4 Hydrogen** | 1610.3 (`#3`, `n=28`) | 1712.0 (`#5`, `n=14`) | 1671.0 (`#3`, `n=35`) | 1507.2 (`#6`, `n=24`) | 1622.7 (`#4`, `n=4`) |
| **Claude Fable 5.2** | 1590.6 (`#5`, `n=111`) | 1738.2 (`#2`, `n=75`) | 954.6 (`#10`, `n=49`) | 1713.5 (`#2`, `n=100`) | 1516.8 (`#5`, `n=11`) |
| **DeepSeek-V4.1-Flash** | 1355.0 (`#9`, `n=67`) | 906.8 (`#9`, `n=22`) | **1831.6** (`#1`, `n=42`) | 1326.6 (`#9`, `n=30`) | `—` (`n=0`) |
| **GPT-6.2 Astra** | 1379.2 (`#7`, `n=107`) | 1732.5 (`#3`, `n=45`) | 1296.1 (`#8`, `n=40`) | 1510.7 (`#5`, `n=72`) | 1187.6 (`#9`, `n=10`) |
| **GPT-6.2 Sol** | 1365.3 (`#8`, `n=93`) | 1502.7 (`#7`, `n=34`) | 1530.9 (`#7`, `n=49`) | 1461.0 (`#7`, `n=49`) | 1250.2 (`#8`, `n=6`) |
| **Claude Sonnet 5.5** | 1471.6 (`#6`, `n=86`) | 1112.4 (`#8`, `n=36`) | 1589.2 (`#5`, `n=45`) | 1406.9 (`#8`, `n=26`) | 1829.5 (`#1`, `n=2`*) |
| **GPT-6 Luna** | 1277.8 (`#10`, `n=36`) | 867.6 (`#10`, `n=13`) | 1715.7 (`#2`, `n=26`) | 988.6 (`#10`, `n=17`) | 1375.1 (`#6`, `n=3`) |

\* *`writing_general` is small (`n = 45`), so single-digit per-model counts (e.g., Sonnet 5.5 `n = 2`) have wide uncertainty.*

**Domain Highlights:**
- **Coding (`n = 503`):** Gemini 4 Neon dominates (`1720.3`), followed by Claude Opus 5.5 (`1619.7`), Hydrogen (`1610.3`), Carbon (`1610.3`), and Fable 5.2 (`1590.6`).
- **Reasoning & Architecture (`n = 226`):** The heavy reasoning flagships separate cleanly — **Gemini 4 Carbon (`2108.1`)**, **Claude Fable 5.2 (`1738.2`)**, and **GPT-6.2 Astra (`1732.5`)** sweep the top 3.
- **Speed & Value (`n = 239`):** The exact inverse of reasoning — **DeepSeek-V4.1-Flash (`1831.6`)**, **GPT-6 Luna (`1715.7`)**, and **Gemini 4 Hydrogen (`1671.0`)** sweep the top 3 while `$40/M` Fable 5.2 (`954.6`) and slow Carbon (`1239.8`) drop to the bottom.

---

## 6. Most-Contested Head-to-Head Matchups (Primary Fit)

| Matchup ($A$ vs $B$) | Direct Quotes ($W\text{–}T\text{–}L$, $n$) | Empirical $A$ Win Rate | BT Fitted $P(A \succ B)$ | Residual |
|---|---:|---:|---:|---:|
| **Gemini 4 Neon** vs **Claude Opus 5.5** | `78–9–44` (`n=131`) | `62.9%` | `62.4%` | `+0.5 pp` |
| **Claude Fable 5.2** vs **Claude Opus 5.5** | `53–7–56` (`n=116`) | `49.5%` | `44.8%` | `+4.6 pp` |
| **Claude Opus 5.5** vs **Claude Sonnet 5.5** | `59–3–17` (`n=79`) | `79.1%` | `72.9%` | `+6.2 pp` |
| **Claude Opus 5.5** vs **GPT-6.2 Astra** | `58–3–14` (`n=75`) | `78.6%` | `72.1%` | `+6.5 pp` |
| **Claude Opus 5.5** vs **DeepSeek-V4.1-Flash** | `49–4–18` (`n=71`) | `71.5%` | `71.0%` | `+0.5 pp` |
| **Gemini 4 Neon** vs **Claude Fable 5.2** | `44–3–21` (`n=68`) | `69.5%` | `67.2%` | `+2.3 pp` |
| **Claude Opus 5.5** vs **GPT-6.2 Sol** | `42–4–16` (`n=62`) | `72.7%` | `72.6%` | `+0.1 pp` |
| **Claude Fable 5.2** vs **GPT-6.2 Astra** | `33–5–23` (`n=61`) | `57.4%` | `67.7%` | `-10.3 pp` |
| **Gemini 4 Carbon** vs **Claude Opus 5.5** | `31–5–20` (`n=56`) | `60.2%` | `50.3%` | `+9.9 pp` |
| **Gemini 4 Neon** vs **GPT-6.2 Astra** | `40–5–9` (`n=54`) | `79.2%` | `81.1%` | `-1.9 pp` |

---

## 7. Methodology & Limitations

- **Provenance & Verbatim Grounding:** Every extracted pair in `data/pairs_{hn,reddit,web}.jsonl` links to a real timestamped comment/post archived verbatim in `evidence/{hn,reddit,web}_raw.jsonl`. Reddit harvesting uses the public Arctic Shift API (since direct Reddit JSON endpoints return HTTP 403), HN uses the Algolia HN Search API, and Web pairs cover official dev forums, GitHub issues/discussions, independent blogs, and tagged YouTube/X/media sources.
- **Mathematical Specification:** Fractional half-win tie relaxation ($y_k \in \{0, 0.5, 1\}$), zero-sum centered Newton-Raphson solver verified against SciPy (`L-BFGS-B` & `root(method="hybr")`) and vanilla JS to `< 1e-15`, author-pair capping (`effective_vote_weight = w_group / count`), and `B = 2,000` author-clustered bootstrap resamples.
- **Limitations:**
  1. **Self-selection & community skew:** Organic posts skew toward coding/agentic developers who care about API costs and IDE responsiveness (`HN` tilts toward Google models, while `Reddit` tilts toward DeepSeek/budget models).
  2. **Sparse extreme-tier direct matchups:** Two cross-tier pairs (`Neon vs Luna` and `Carbon vs Luna`) have zero direct comparisons and are linked transitively through shared opponents (Opus, Hydrogen, Sol, DeepSeek).
  3. **Rule-based driver classification:** The `668` pure vs `650` friction split relies on transparent keyword rules on verbatim quotes + notes; implicit speed/price priors that an author never wrote down cannot be observed directly.
  4. **Subscription vs API framing:** List output token prices (`$/1M`) approximate marginal quota burn for subscription users (e.g., 5-hour Claude Max / Pro caps), so effective task cost $p_i v_i$ is a log-linear proxy rather than a hard step-function cap.

---

## 8. Files & Reproduction

- **Data:** [data/pairs_hn.jsonl](data/pairs_hn.jsonl) · [data/pairs_reddit.jsonl](data/pairs_reddit.jsonl) · [data/pairs_web.jsonl](data/pairs_web.jsonl) · [data/pairs_merged_deduped.jsonl](data/pairs_merged_deduped.jsonl)
- **Raw Archives:** [evidence/hn_raw.jsonl](evidence/hn_raw.jsonl) · [evidence/reddit_raw.jsonl](evidence/reddit_raw.jsonl) · [evidence/web_raw.jsonl](evidence/web_raw.jsonl)
- **Outputs:** [outputs/arena_results.json](outputs/arena_results.json) · [outputs/arena_leaderboard.csv](outputs/arena_leaderboard.csv) · [../docs/index.html](../docs/index.html)
- **Scripts:** [scripts/fit_bradley_terry.py](scripts/fit_bradley_terry.py) · [scripts/harvest_hn.py](scripts/harvest_hn.py) · [scripts/harvest_reddit.py](scripts/harvest_reddit.py) · [scripts/harvest_web.py](scripts/harvest_web.py)

From the repository root:

```bash
uv run --with numpy --with scipy python llm/scripts/fit_bradley_terry.py --self-test
uv run --with numpy --with scipy python llm/scripts/fit_bradley_terry.py
```
