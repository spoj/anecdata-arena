# Anecdata Arena

**Weighted Bradley-Terry preference rankings built from organic, hands-on developer comparisons — not sponsored hype or synthetic benchmarks.**

Anecdata Arena aggregates verbatim head-to-head comparisons from organic developer communities (Hacker News, Reddit, and official developer forums), discounts high-reach influencer/media commentary (`0.20×`), caps prolific authors at one net vote per model pair, and fits exact Bradley-Terry linear ratings with author-clustered bootstrap confidence intervals — plus a **Two-Step 3-Factor Random Utility Model** that decomposes observed preference into **untimed pure capability**, **effective task cost/quota friction**, and **wall-clock serving latency**.

- **Live Interactive Explorer (GitHub Pages):** **[https://spoj.github.io/anecdata-arena/](https://spoj.github.io/anecdata-arena/)** (also available at **[https://spoj.github.io/anecdata-arena/llm/](https://spoj.github.io/anecdata-arena/llm/)**)
- **Full LLM Arena Technical Report:** [llm/README.md](llm/README.md)

The repository is structured by domain category, starting with **`llm/`** (December 2026 10-model frontier & fast-tier LLM leaderboard) and ready to host future arenas as sibling directories.

---

## LLM Arena Snapshot (Dec 2026 · 10 Models · 1,318 Verified Comparisons)

Corpus window: **2026-09-22 → 2026-12-08** · **1,318** verbatim pairwise quotes (**562** HN · **569** Reddit · **187** Web/Forums/Indie/Media) · **1,291** net author-pair votes · **793** unique authors · **89.5%** organic forum share · **43 / 45** unordered pairs covered · strongly connected directed win graph (exact unpenalized $\lambda=0$ MLE finite with $\|\nabla \mathcal{L}_0\|_\infty = 1.8 \times 10^{-14}$).

| Rank | Model | Arena Elo (95% CI) | Log-Odds $\beta$ | $P(\#1)$ | HN-Only Elo | Pure Untimed $\alpha$ Elo | Eff. Cost ($p \cdot v$) | Latency ($1000 v/\text{tps}$) |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| **#1** | **Gemini 4 Neon** | **1674.5** `[1632.7, 1721.2]` | `+1.004` | **97.1%** | 1785.0 (`#1`) | 1686.6 (`#2`) | $15.75/M | 9.7s |
| **#2** | **Gemini 4 Carbon** | **1588.4** `[1536.0, 1645.3]` | `+0.509` | 0.6% | 1639.7 (`#2`) | **1696.9** (`#1`) | $34.00/M* | 44.7s |
| **#3** | **Claude Opus 5.5** | **1586.2** `[1558.5, 1617.0]` | `+0.496` | 0.0% | 1568.3 (`#4`) | 1615.9 (`#4`) | $24.00/M | 14.5s |
| **#4** | **Gemini 4 Hydrogen** | **1580.0** `[1504.7, 1663.4]` | `+0.461` | 2.3% | 1629.9 (`#3`) | 1588.7 (`#5`) | $6.75/M | 6.0s |
| **#5** | **Claude Fable 5.2** | **1550.0** `[1511.2, 1593.1]` | `+0.288` | 0.0% | 1521.3 (`#5`) | 1650.9 (`#3`) | $74.00/M | 19.5s |
| **#6** | **DeepSeek-V4.1-Flash (1017)** | **1430.8** `[1364.4, 1489.5]` | `-0.399` | 0.0% | 1370.3 (`#9`) | 1275.9 (`#9`) | $1.20/M | 7.3s |
| **#7** | **GPT-6.2 Astra** | **1421.2** `[1369.8, 1472.3]` | `-0.453` | 0.0% | 1445.7 (`#6`) | 1489.3 (`#6`) | $62.00/M | 35.2s |
| **#8** | **GPT-6.2 Sol** | **1417.0** `[1359.9, 1470.0]` | `-0.478` | 0.0% | 1395.5 (`#7`) | 1360.6 (`#8`) | $11.50/M | 19.2s |
| **#9** | **Claude Sonnet 5.5** | **1414.0** `[1360.3, 1464.3]` | `-0.495` | 0.0% | 1373.7 (`#8`) | 1385.7 (`#7`) | $10.00/M | 9.3s |
| **#10** | **GPT-6 Luna** | **1337.9** `[1259.5, 1404.3]` | `-0.933` | 0.0% | 1270.5 (`#10`) | 1249.6 (`#10`) | $0.48/M | 10.3s |

\* *Gemini 4 Carbon ran at an introductory `$2/$10` promo (`$17.00` effective) before `2026-12-01` and `$4/$20` (`$34.00` effective) after; Step 2 date-matches each quote (`n = 151` promo-window rows).*

---

## Key Highlights

1. **Two-Step Uncontaminated 3-Factor Quality / Cost / Latency Decomposition:**
   - **Step 1 (`n = 668` pure untimed quality quotes, $\lambda = 0.05$):** Removing cost/quota and latency complaints restores **100% strict within-lab monotonicity across all 3 frontier labs**:
     - Google: **Carbon (`1696.9`) > Neon (`1686.6`) > Hydrogen (`1588.7`)**
     - Anthropic: **Fable 5.2 (`1650.9`) > Opus 5.5 (`1615.9`) > Sonnet 5.5 (`1385.7`)**
     - OpenAI: **Astra (`1489.3`) > Sol (`1360.6`) > Luna (`1249.6`)**
   - **Step 2 (`n = 650` friction-salient quotes, holding $\alpha^{\text{pure}}$ fixed):** Developers penalize **effective per-task cost** (`p · v`) by **$\gamma_{\text{cost}} = +0.452$** (`95% CI [+0.265, +0.686]`, **−54.4 Elo per 2× task cost**, $p = 6.1 \times 10^{-15}$) and **wall-clock latency** (`1000 · v / tps`) by **$\gamma_{\text{lat}} = +0.634$** (`95% CI [+0.130, +1.176]`, **−76.3 Elo per 2× wait time**, $p = 2.4 \times 10^{-4}$), with joint likelihood-ratio **$\chi^2(2) = 94.15$ ($p = 3.60 \times 10^{-21}$)**.
   - Why Neon beats Carbon (`+86` observed Elo) and Opus beats Fable (`+36` observed Elo): Neon combines near-flagship raw quality (`1686.6`) with fast `9.7s` latency and `$15.75` effective task cost, whereas Carbon (`44.7s` at `38 tok/s`) and Fable (`$74.00` effective task cost at `$40/M × 1.85×` thinking verbosity) pay steep everyday friction penalties.

2. **Hacker News–Only Signal Retention & Cross-Platform Generalization:**
   - Using **Hacker News alone (`n = 562`, `333` authors)** retains **$r = 0.973$** (`Spearman ρ = 0.915`) with the full multi-platform primary rating and **$r = 0.975$** with Strict Organic, at the cost of **`1.65×` wider median 95% CIs** (`175.9` vs `106.6` Elo).
   - **Out-of-sample cross-platform prediction:** Parameters fitted strictly on **HN** predict decisive **Reddit** pairs at **`62.4%` accuracy (`Brier = 0.2215`)** — within **`0.8` percentage points** of Reddit's own in-sample fit (`63.2%`, `Brier = 0.2051`). Conversely, Reddit predicts HN at **`67.6%` (`Brier = 0.1926`)** vs HN in-sample `71.3%` (`Brier = 0.1798`).

3. **Zero-CDN Self-Contained Interactive Explorer:**
   - Re-fits the exact Bradley-Terry Newton-Raphson MLE live in vanilla JavaScript (verified against Python to `< 1e-15` in `--self-test`), includes 1-click platform presets (`All Default`, `HN-Only`, `Reddit-Only`, `Pure Organic`, `Organic + Indie`, `Unweighted All-Web`), a 10×10 head-to-head matrix, a live 3-factor pricing & serving-speed counterfactual calculator, and a searchable verbatim evidence table with source links.

---

## Repository Layout

```text
anecdata-arena/
├── README.md                              # Project overview (this file)
├── LICENSE                                # MIT License
├── docs/
│   ├── .nojekyll                          # GitHub Pages static marker
│   ├── index.html                         # Live interactive LLM Arena explorer (root page)
│   └── llm/
│       └── index.html                     # Identical explorer served at /llm/
└── llm/
    ├── README.md                          # Full LLM Arena statistical report & methodology
    ├── data/
    │   ├── pairs_hn.jsonl                 # 562 verified Hacker News pairwise comparisons
    │   ├── pairs_reddit.jsonl             # 569 verified Reddit pairwise comparisons
    │   ├── pairs_web.jsonl                # 187 verified dev forum, indie blog & media/influencer pairs
    │   └── pairs_merged_deduped.jsonl     # 1,318 merged, tagged & driver-classified rows
    ├── evidence/
    │   ├── hn_raw.jsonl                   # Raw Algolia HN API source archive
    │   ├── reddit_raw.jsonl               # Raw Arctic Shift Reddit archive
    │   └── web_raw.jsonl                  # Raw web, forum, indie & influencer archive
    ├── outputs/
    │   ├── arena_results.json             # Complete structured BT fits, bootstraps, OOS & 3-factor RUM
    │   ├── arena_leaderboard.csv          # Flat 10-model leaderboard across regimes, domains & RUM
    │   └── audit_report.json              # Independent verifier audit report
    └── scripts/
        ├── fit_bradley_terry.py           # BT fitting pipeline, 3-factor RUM & HTML generator
        ├── harvest_hn.py                  # Hacker News Algolia harvester
        ├── harvest_reddit.py              # Reddit Arctic Shift harvester & validator
        ├── harvest_web.py                 # Web/forum/indie/influencer harvester & validator
        └── verify_arena.py                # Independent statistical, provenance & parity auditor
```

---

## Reproducing Locally

All scripts use portable repo-relative paths and run cleanly via [`uv`](https://docs.astral.sh/uv/) (Python 3.11+ with `numpy` and `scipy`; optional `node` for JS syntax and Python-vs-JS numerical parity checks):

```bash
# 1. Run unit tests, finite-difference gradient/Hessian checks & Python-vs-JS parity (no writes)
uv run --with numpy --with scipy python llm/scripts/fit_bradley_terry.py --self-test

# 2. Re-fit all regimes, 2,000x author-clustered bootstraps, 3-factor RUM & rebuild docs HTML
uv run --with numpy --with scipy python llm/scripts/fit_bradley_terry.py

# 3. Validate individual harvester datasets against raw evidence archives
uv run python llm/scripts/harvest_reddit.py --validate
uv run --with requests --with beautifulsoup4 python llm/scripts/harvest_web.py validate

# 4. Run full independent verification audit
uv run --with numpy --with scipy python llm/scripts/verify_arena.py
```

---

## License

MIT License — see [LICENSE](LICENSE).
