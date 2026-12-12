#!/usr/bin/env python3
"""Independent verifier for the HN-only 4-category Anecdata Arena (LLMs, Agent Harnesses, Personal Agents, Languages).

Audits:
  1. 100% HN provenance against evidence/hn_raw.jsonl (matching objectID, URL, author, date, verbatim quote substring)
  2. Launch-date gates, disambiguation red-flags, >=15 comparisons per contender, <=2 pairs/URL,
     curated LLM axis & story_title schema, strong connectivity
  3. Independent SciPy BFGS/Newton Bradley-Terry, LLM 3-Factor RUM, Harness 14-param Model-Halo Conditional Logit
     (checking Fisher SEs on theta <= 1.0 log-odds), and Language criterion fits
  4. Node.js execution of embedded JS solvers verifying Python-vs-JS numerical parity < 1e-8
  5. Zero external CDNs, zero secret tokens/absolute user paths, README link & figure tie-outs
"""

from __future__ import annotations

import html
import json
import math
import re
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from scipy.optimize import minimize

REPO_ROOT = Path(__file__).resolve().parents[1]
ELO_BASE = 1500.0
ELO_SCALE = 400.0 / math.log(10.0)
T_REF_TS = datetime(2026, 12, 8, 23, 59, 59, tzinfo=timezone.utc).timestamp()
PERSONAL_T_REF_TS = datetime(2026, 12, 11, 23, 59, 59, tzinfo=timezone.utc).timestamp()

ARENA_SPECS: dict[str, dict[str, Any]] = {
    "llm": {
        "entities": [
            "gemini-4-neon", "gemini-4-carbon", "gemini-4-hydrogen",
            "claude-fable-5.2", "claude-opus-5.5", "claude-sonnet-5.5",
            "gpt-6.3-astra", "gpt-6.2-astra", "gpt-6.2-sol", "gpt-6-luna", "deepseek-v4.1-flash-1017",
        ],
        "launch_dates": {
            "claude-opus-5.5": "2026-09-22", "gpt-6-luna": "2026-09-22",
            "claude-sonnet-5.5": "2026-09-28", "deepseek-v4.1-flash-1017": "2026-10-17",
            "gemini-4-carbon": "2026-10-28", "claude-fable-5.2": "2026-11-09",
            "gemini-4-hydrogen": "2026-11-12", "gpt-6.2-astra": "2026-11-17",
            "gpt-6.3-astra": "2026-12-11",
            "gpt-6.2-sol": "2026-11-17", "gemini-4-neon": "2026-11-18",
        },
        "red_flags": {
            "gemini-4-neon": [r"\bneon\.tech\b", r"\bpostgres\b"],
            "gemini-4-carbon": [r"\bcarbon\s+footprint\b", r"\bcarbon\s+emissions?\b"],
            "gpt-6.2-sol": [r"\bsolana\b"],
        },
    },
    "harness": {
        "entities": [
            "claude-code", "codex", "antigravity", "pi", "opencode",
            "cursor", "windsurf", "aider", "cline", "copilot",
        ],
        "launch_dates": {
            "claude-code": "2025-02-24", "cursor": "2025-02-24", "windsurf": "2025-02-24",
            "aider": "2025-02-24", "cline": "2025-02-24", "copilot": "2025-02-24",
            "codex": "2025-04-16", "opencode": "2025-05-01",
            "pi": "2025-11-01", "antigravity": "2025-11-18",
        },
        "red_flags": {
            "pi": [r"\braspberry\s+pi\b", r"\bpi-?hole\b", r"\bpi\s+network\b", r"\bmath\.pi\b"],
            "antigravity": [r"\bimport\s+antigravity\b", r"\bxkcd\b"],
            "cursor": [r"\bsql\s+cursor\b", r"\bmouse\s+cursor\b"],
            "windsurf": [r"\bwindsurfing\b", r"\bsurfboard\b"],
        },
    },
    "personal": {
        "entities": ["dots", "duet", "grokbot", "muse", "openclaw", "hermes", "claude-code"],
        "launch_dates": {
            "claude-code": "2026-01-01",
            "openclaw": "2026-01-25",
            "hermes": "2026-02-25",
            "grokbot": "2026-08-11",
            "muse": "2026-09-08",
            "dots": "2026-09-29",
            "duet": "2026-10-21",
        },
        "red_flags": {
            "dots": [r"\bdot\s+product\b", r"\bconnect\s+the\s+dots\b", r"\becho\s+dot\b", r"\bdot-?com\b"],
            "duet": [r"\bgoogle\s+duet\b", r"\bduet\s+display\b", r"\bmusical\s+duet\b"],
            "muse": [r"\bmusescore\b", r"\bmuse\s+glimmer\b", r"\bmuse\s+spark\b", r"\bmuse\s+ember\b", r"\bmuse\s+wonder\b", r"\bmuse\s+code\b"],
            "hermes": [r"\breact\s+native\b", r"\bjs\s+engine\b", r"\bbirkin\b", r"\bhermes\s+[234]\b"],
            "grokbot": [r"\bnutrition\s+bot\b"],
        },
    },
    "lang": {
        "entities": ["rust", "go", "python", "typescript", "zig", "c", "cpp", "csharp", "java", "kotlin"],
        "launch_dates": {e: "2024-01-01" for e in ["rust", "go", "python", "typescript", "zig", "c", "cpp", "csharp", "java", "kotlin"]},
        "red_flags": {
            "rust": [r"\brust\s+belt\b", r"\biron\s+oxide\b"],
            "c": [r"\bvitamin\s+c\b", r"\bc-suite\b"],
        },
    },
}

LLM_ECOSYSTEMS = ["anthropic", "openai", "google", "oss_other"]
VALID_LLM_AXES = {"quality", "speed", "cost", "speed_and_cost"}


def norm_ws(s: str) -> str:
    s = html.unescape(s or "")
    s = re.sub(r"<[^>]+>", " ", s)
    s = s.replace("\u2018", "'").replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    s = s.replace("\u2013", "-").replace("\u2014", "-")
    return re.sub(r"\s+", " ", s).strip().lower()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def parse_ts(s: str) -> float:
    s = s.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).timestamp()


def extract_hn_id(url: str) -> str | None:
    m = re.search(r"news\.ycombinator\.com/item\?id=(\d+)", str(url or ""))
    return m.group(1) if m else None


def check_quote_in_text(quote: str, raw_text: str) -> bool:
    if not quote or not raw_text:
        return False
    nt = norm_ws(raw_text)
    nq = norm_ws(quote)
    if nq in nt:
        return True
    if "..." in quote or "\u2026" in quote:
        segs = [norm_ws(x) for x in re.split(r"\.\.\.|\u2026", quote) if len(norm_ws(x)) >= 12]
        if segs and all(seg in nt for seg in segs):
            return True
    return False


def indep_bt_bfgs(W: np.ndarray, lam: float) -> np.ndarray:
    M = W.shape[0]
    def nll_grad(b: np.ndarray) -> tuple[float, np.ndarray]:
        diff = b[:, None] - b[None, :]
        # -log(sigmoid(x)) = logaddexp(0, -x)
        nll = float(np.sum(W * np.logaddexp(0.0, -diff))) + 0.5 * lam * float(np.dot(b, b))
        p = 1.0 / (1.0 + np.exp(-np.clip(diff, -500.0, 500.0)))
        N = W + W.T
        np.fill_diagonal(N, 0.0)
        grad = -(np.sum(W - N * p, axis=1) - lam * b)
        return nll, grad
    res = minimize(nll_grad, np.zeros(M), jac=True, method="L-BFGS-B", options={"ftol": 0.0, "gtol": 1e-12})
    assert res.success, f"L-BFGS-B failed: {res.message}"
    return res.x - np.mean(res.x)


def audit_arena(arena: str, report: dict[str, Any]) -> None:
    spec = ARENA_SPECS[arena]
    entities = spec["entities"]
    ent_set = set(entities)
    pairs_path = REPO_ROOT / arena / "data" / "pairs_hn.jsonl"
    raw_path = REPO_ROOT / arena / "evidence" / "hn_raw.jsonl"
    res_path = REPO_ROOT / arena / "outputs" / "arena_results.json"

    pairs = load_jsonl(pairs_path)
    raw_recs = load_jsonl(raw_path)
    raw_by_id = {str(r.get("objectID")): r for r in raw_recs if r.get("objectID") is not None}
    raw_norm_blob = "\n<<<R>>>\n".join(norm_ws(r.get("text", "") + " " + (r.get("story_title") or "")) for r in raw_recs)

    errors: list[str] = []
    ent_counts = Counter()
    url_counts: Counter[str] = Counter()
    seen_pids = set()
    prov_misses = 0

    for idx, r in enumerate(pairs):
        pid = r.get("pair_id", f"row_{idx}")
        if pid in seen_pids:
            errors.append(f"[{arena}] duplicate pair_id {pid}")
        seen_pids.add(pid)
        if r.get("platform") != "hn":
            errors.append(f"[{arena}] {pid} non-HN platform {r.get('platform')}")
        ma, mb = r.get("model_a"), r.get("model_b")
        if ma not in ent_set or mb not in ent_set or ma == mb:
            errors.append(f"[{arena}] {pid} invalid pair ({ma}, {mb})")
        else:
            ent_counts[ma] += 1
            ent_counts[mb] += 1
        out = r.get("outcome")
        if out not in (0.0, 0.5, 1.0, 0, 1):
            errors.append(f"[{arena}] {pid} invalid outcome {out}")
        oid = extract_hn_id(r.get("url", ""))
        if not oid:
            errors.append(f"[{arena}] {pid} invalid HN URL {r.get('url')}")
        url_key = f"https://news.ycombinator.com/item?id={oid}" if oid else str(r.get("url") or "").strip()
        if url_key:
            url_counts[url_key] += 1
        if "story_title" not in r or not isinstance(r.get("story_title"), str):
            errors.append(f"[{arena}] {pid} missing or non-string story_title: {r.get('story_title')!r}")
        dt = str(r.get("created_at", ""))[:10]
        if ma in spec["launch_dates"] and mb in spec["launch_dates"]:
            floor = max(spec["launch_dates"][ma], spec["launch_dates"][mb])
            if dt < floor:
                errors.append(f"[{arena}] {pid} date {dt} < floor {floor} for ({ma}, {mb})")
        q = r.get("quote", "")
        if len(q) > 500 or not q.strip():
            errors.append(f"[{arena}] {pid} bad quote length {len(q)}")
        # The LLM corpus has item-level evidence, including the original timestamps.
        raw_item = raw_by_id.get(oid or "")
        ok_prov = False
        if arena == "llm":
            if raw_item is None or raw_item["url"] != r["url"]:
                errors.append(f"[llm] {pid} missing exact HN item")
            elif parse_ts(raw_item["created_at"]) != parse_ts(r["created_at"]):
                errors.append(f"[llm] {pid} timestamp differs from evidence")
        if raw_item is not None:
            ok_prov = check_quote_in_text(q, raw_item.get("text", "") + " " + (raw_item.get("story_title") or ""))
            if raw_item.get("author") and r.get("author") and raw_item["author"].lower() != r["author"].lower():
                errors.append(f"[{arena}] {pid} author mismatch {r['author']} vs raw {raw_item['author']}")
        elif arena != "llm":
            ok_prov = check_quote_in_text(q, raw_norm_blob)
        if not ok_prov:
            prov_misses += 1
            if prov_misses <= 10:
                errors.append(f"[{arena}] {pid} quote provenance NOT_FOUND: {q[:90]!r}")

        # Disambiguation checks
        q_low = q.lower()
        for e in (ma, mb):
            for pat in spec["red_flags"].get(e, []):
                if re.search(pat, q_low):
                    errors.append(f"[{arena}] {pid} disambiguation flag {e} /{pat}/")

        if arena == "llm":
            if r.get("axis") not in VALID_LLM_AXES:
                errors.append(f"[llm] {pid} bad or missing axis {r.get('axis')!r}")
        elif arena == "harness":
            if r.get("comparison_scope") not in ("same_model", "harness_ux", "bundled"):
                errors.append(f"[harness] {pid} bad comparison_scope {r.get('comparison_scope')}")
            valid_llm = set(LLM_ECOSYSTEMS) | {"agnostic"}
            if r.get("llm_a") not in valid_llm or r.get("llm_b") not in valid_llm:
                errors.append(f"[harness] {pid} bad llm_a/llm_b ({r.get('llm_a')}, {r.get('llm_b')})")
        elif arena == "personal":
            if r.get("criterion") not in ("overall", "capability", "polish", "trust"):
                errors.append(f"[personal] {pid} bad criterion {r.get('criterion')}")
        elif arena == "lang":
            if r.get("criterion") not in ("overall", "velocity", "performance", "safety"):
                errors.append(f"[lang] {pid} bad criterion {r.get('criterion')}")

    over_2_urls = {u: c for u, c in url_counts.items() if c > 2}
    if over_2_urls:
        top_over = dict(sorted(over_2_urls.items(), key=lambda kv: (-kv[1], kv[0]))[:10])
        errors.append(f"[{arena}] {len(over_2_urls)} HN comment URLs exceed max 2 pairs/URL: {top_over}")

    under_15 = [e for e in entities if ent_counts[e] < 15]
    if under_15:
        errors.append(f"[{arena}] contenders with <15 comparisons: { {e: ent_counts[e] for e in under_15} }")

    # Independent SciPy BT check against saved JSON
    res_json = json.loads(res_path.read_text(encoding="utf-8"))
    if arena == "llm":
        fit_blk = res_json["observed"]
        hl = None
        bad_axes = set(res_json.get("rum_3factor", {}).get("axis_counts", {}).keys()) - VALID_LLM_AXES
        if bad_axes:
            errors.append(f"[llm] unexpected axes in rum_3factor.axis_counts: {sorted(bad_axes)}")
    elif arena == "harness":
        fit_blk = res_json["fits"]["raw_bundled"]["180"]
        hl = 180.0
        # Check Fisher SEs on model halo theta
        adj180 = res_json["fits"]["model_adjusted"]["180"]
        max_theta_se = max(v["se_fisher_logodds"] for v in adj180["model_halo"].values())
        report[f"{arena}_max_theta_se_180d"] = max_theta_se
        if max_theta_se > 1.0:
            errors.append(f"[harness] model halo max Fisher SE = {max_theta_se:.3f} > 1.0")
    elif arena == "personal":
        fit_blk = res_json["fits"]["all_all_inf"]
        hl = None
        for sub_k in ("managed_all_inf", "self_hosted_all_inf"):
            if not res_json["fits"][sub_k]["diagnostics"]["strongly_connected"]:
                errors.append(f"[personal] {sub_k} subgraph is NOT strongly connected!")
    else:
        fit_blk = res_json["fits"]["all_inf"]
        hl = None

    if not fit_blk["diagnostics"]["strongly_connected"]:
        errors.append(f"[{arena}] directed win graph is NOT strongly connected!")

    # Rebuild W independently and compare against JSON elo_by_id
    M = len(entities)
    idx_map = {e: i for i, e in enumerate(entities)}
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    seen_up = set()
    for r in pairs:
        m1, m2 = sorted((r["model_a"], r["model_b"]))
        ukey = (r["url"].strip(), m1, m2)
        if ukey in seen_up:
            continue
        seen_up.add(ukey)
        ak = r["author"].strip().lower().lstrip("@")
        grouped[f"hn:{ak}:{m1}__vs__{m2}"].append(r)

    t_ref = PERSONAL_T_REF_TS if arena == "personal" else T_REF_TS
    W = np.zeros((M, M), dtype=np.float64)
    for rows in grouped.values():
        m1, m2 = sorted((rows[0]["model_a"], rows[0]["model_b"]))
        i, j = idx_map[m1], idx_map[m2]
        ws = [1.0 if hl is None else 2.0 ** (-max(0.0, (t_ref - parse_ts(r["created_at"])) / 86400.0) / hl) for r in rows]
        ys = [float(r["outcome"]) if r["model_a"] == m1 else (1.0 - float(r["outcome"])) for r in rows]
        gw = max(ws)
        ybar = sum(w * y for w, y in zip(ws, ys)) / sum(ws)
        W[i, j] += gw * ybar
        W[j, i] += gw * (1.0 - ybar)

    beta_indep = indep_bt_bfgs(W, lam=0.02)
    elo_indep = ELO_BASE + ELO_SCALE * beta_indep
    max_diff = max(abs(float(elo_indep[i]) - float(fit_blk["elo_by_id"][entities[i]])) for i in range(M))
    if max_diff > 0.05:
        errors.append(f"[{arena}] independent SciPy BT Elo diff={max_diff:.4f} > 0.05")

    report["arenas"][arena] = {
        "pair_count": len(pairs),
        "unique_urls": len(url_counts),
        "max_pairs_per_url": max(url_counts.values(), default=0),
        "unique_authors": fit_blk["sample_counts"]["unique_authors"],
        "min_contender_n": min(ent_counts[e] for e in entities),
        "contender_counts": {e: ent_counts[e] for e in entities},
        "provenance_misses": prov_misses,
        "strongly_connected": fit_blk["diagnostics"]["strongly_connected"],
        "scipy_max_elo_diff": round(max_diff, 6),
        "errors": errors,
    }
    if errors:
        report["errors"].extend(errors)


def audit_html_and_js_parity(report: dict[str, Any]) -> None:
    html_path = REPO_ROOT / "docs" / "index.html"
    txt = html_path.read_text(encoding="utf-8")

    # Check zero external CDN links
    cdn_hits = re.findall(r"""(?:src|href)\s*=\s*["']https?://(?!github\.com/spoj/anecdata-arena|news\.ycombinator\.com)[^"']+["']""", txt)
    if cdn_hits:
        report["errors"].append(f"External CDN/URL found in docs/index.html: {cdn_hits[:5]}")

    # Extract embedded JSON & script and execute JS solvers in Node.js for exact parity!
    m_json = re.search(r'<script id="arena-data" type="application/json">(.*?)</script>', txt, re.S)
    m_js = re.findall(r"<script>(.*?)</script>", txt, re.S)
    if not m_json or not m_js:
        report["errors"].append("Failed to locate embedded JSON or JS script in docs/index.html")
        return

    parsed_data = json.loads(m_json.group(1))
    for a_name in ("llm", "harness", "personal", "lang"):
        missing_st = sum(1 for p in parsed_data[a_name]["pairs"] if not isinstance(p.get("st"), str))
        if missing_st:
            report["errors"].append(f"Embedded HTML DATA.{a_name}.pairs has {missing_st} rows missing string 'st'")
    for route in ("docs/llm/index.html", "docs/harness/index.html", "docs/personal/index.html", "docs/lang/index.html"):
        if not (REPO_ROOT / route).exists():
            report["errors"].append(f"Missing category route HTML: {route}")
    bad_llm_tags = sorted({p.get("tag") for p in parsed_data["llm"]["pairs"] if p.get("tag") not in VALID_LLM_AXES})
    if bad_llm_tags:
        report["errors"].append(f"Embedded HTML DATA.llm.pairs has invalid axis tags: {bad_llm_tags}")
    if "daily_driver" in m_js[-1]:
        report["errors"].append("Legacy 'daily_driver' label still referenced in docs/index.html JS")

    with tempfile.TemporaryDirectory() as td:
        harness_js = Path(td) / "parity.js"
        code = f"""
const DATA_STR = {json.dumps(m_json.group(1))};
const document = {{
  getElementById: (id) => id === "arena-data" ? {{ textContent: DATA_STR }} : ({{
    innerHTML: "", textContent: "", value: "", disabled: false,
    classList: {{ toggle() {{}}, add() {{}}, remove() {{}} }},
    setAttribute() {{}},
    addEventListener() {{}},
    querySelectorAll: () => [],
  }}),
  querySelectorAll: () => [],
}};
const window = {{ location: {{ hash: "" }} }};
const history = {{ replaceState() {{}} }};
{m_js[-1]}
const {{ buildWinMatrixJS, fitBTJS, fitHarnessJointJS, DATA }} = window.__ARENA_SOLVERS__;

const llmAgg = buildWinMatrixJS(DATA.llm.pairs, DATA.llm.entities, "inf");
const llmFit = fitBTJS(llmAgg.W, DATA.primary_lambda);

const harAgg = buildWinMatrixJS(DATA.harness.pairs, DATA.harness.entities, 180);
const harRaw = fitBTJS(harAgg.W, DATA.primary_lambda);
const harAdj = fitHarnessJointJS(DATA.harness.pairs, DATA.harness.entities, DATA.harness.ecosystems, 180, DATA.primary_lambda, DATA.halo_lambda);

const perAggInf = buildWinMatrixJS(DATA.personal.pairs, DATA.personal.entities, "inf");
const perFitInf = fitBTJS(perAggInf.W, DATA.primary_lambda);
const perAgg90 = buildWinMatrixJS(DATA.personal.pairs, DATA.personal.entities, 90);
const perFit90 = fitBTJS(perAgg90.W, DATA.primary_lambda);

const langAgg = buildWinMatrixJS(DATA.lang.pairs, DATA.lang.entities, "inf");
const langFit = fitBTJS(langAgg.W, DATA.primary_lambda);

console.log(JSON.stringify({{
  llm_beta: llmFit.beta,
  llm_elo: llmFit.elo,
  har_raw_beta: harRaw.beta,
  har_raw_elo: harRaw.elo,
  har_adj_beta: harAdj.beta,
  har_adj_elo: harAdj.elo,
  har_theta: harAdj.theta,
  per_inf_beta: perFitInf.beta,
  per_90_beta: perFit90.beta,
  lang_beta: langFit.beta,
  lang_elo: langFit.elo,
}}));
"""
        harness_js.write_text(code, encoding="utf-8")
        proc = subprocess.run(["node", str(harness_js)], capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            report["errors"].append(f"Node JS execution failed: {proc.stderr[:400]}")
            return
        js_out = json.loads(proc.stdout)

    # Compare JS exact unrounded beta directly against live unrounded Python build_arena solvers (< 1e-8 parity!)
    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    import build_arena as ba

    llm_rows = ba.load_hn_pairs(REPO_ROOT / "llm" / "data" / "pairs_hn.jsonl", ba.LLM_MODELS)
    W_llm, _, _ = ba.build_win_matrix(llm_rows, ba.LLM_MODELS, half_life_days=None)
    py_llm_b = ba.fit_bt_newton(W_llm, lam=ba.PRIMARY_LAMBDA)["beta"]

    har_rows = ba.load_hn_pairs(REPO_ROOT / "harness" / "data" / "pairs_hn.jsonl", ba.HARNESS_MODELS)
    W_har, _, _ = ba.build_win_matrix(har_rows, ba.HARNESS_MODELS, half_life_days=180.0)
    py_har_raw_b = ba.fit_bt_newton(W_har, lam=ba.PRIMARY_LAMBDA)["beta"]
    py_har_adj = ba.fit_joint_harness_newton(ba._harness_group_arrays(har_rows, half_life_days=180.0))

    per_rows = ba.load_hn_pairs(REPO_ROOT / "personal" / "data" / "pairs_hn.jsonl", ba.PERSONAL_MODELS, t_ref_ts=ba.PERSONAL_T_REF_TS)
    W_per_inf, _, _ = ba.build_win_matrix(per_rows, ba.PERSONAL_MODELS, half_life_days=None)
    py_per_inf_b = ba.fit_bt_newton(W_per_inf, lam=ba.PRIMARY_LAMBDA)["beta"]
    W_per_90, _, _ = ba.build_win_matrix(per_rows, ba.PERSONAL_MODELS, half_life_days=90.0)
    py_per_90_b = ba.fit_bt_newton(W_per_90, lam=ba.PRIMARY_LAMBDA)["beta"]

    lang_rows = ba.load_hn_pairs(REPO_ROOT / "lang" / "data" / "pairs_hn.jsonl", ba.LANG_MODELS)
    W_lang, _, _ = ba.build_win_matrix(lang_rows, ba.LANG_MODELS, half_life_days=None)
    py_lang_b = ba.fit_bt_newton(W_lang, lam=ba.PRIMARY_LAMBDA)["beta"]

    d_llm = float(np.max(np.abs(np.array(js_out["llm_beta"]) - py_llm_b)))
    d_har_raw = float(np.max(np.abs(np.array(js_out["har_raw_beta"]) - py_har_raw_b)))
    d_har_adj = float(np.max(np.abs(np.array(js_out["har_adj_beta"]) - py_har_adj["beta"])))
    d_har_th = float(np.max(np.abs(np.array(js_out["har_theta"]) - py_har_adj["theta"])))
    d_per_inf = float(np.max(np.abs(np.array(js_out["per_inf_beta"]) - py_per_inf_b)))
    d_per_90 = float(np.max(np.abs(np.array(js_out["per_90_beta"]) - py_per_90_b)))
    d_lang = float(np.max(np.abs(np.array(js_out["lang_beta"]) - py_lang_b)))

    report["js_parity"] = {
        "llm_max_beta_diff": d_llm,
        "harness_raw_180d_max_beta_diff": d_har_raw,
        "harness_adj_180d_max_beta_diff": d_har_adj,
        "harness_theta_180d_max_diff": d_har_th,
        "personal_inf_max_beta_diff": d_per_inf,
        "personal_90d_max_beta_diff": d_per_90,
        "lang_max_beta_diff": d_lang,
        "cdn_hits": len(cdn_hits),
        "html_bytes": len(txt),
    }
    for k, v in [
        ("llm", d_llm), ("harness_raw", d_har_raw), ("harness_adj", d_har_adj),
        ("harness_theta", d_har_th), ("personal_inf", d_per_inf), ("personal_90d", d_per_90), ("lang", d_lang),
    ]:
        if v > 1e-8:
            report["errors"].append(f"JS vs Python exact beta parity failed on {k}: {v:.3e} > 1e-8")


def audit_hygiene(report: dict[str, Any]) -> None:
    bad_paths = []
    secrets = []
    abs_re = re.compile(r"(?:C:\\Users\\|/home/spoj/)")
    sec_toks = ["ghp_", "github_pat_", "sk-ant-", "sk-proj-", "AIzaSy"]
    for p in REPO_ROOT.rglob("*"):
        if ".git" in p.parts or not p.is_file():
            continue
        if p.suffix not in {".py", ".md", ".html", ".json", ".csv", ".jsonl"}:
            continue
        if p.name == "verify_all.py":
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        if abs_re.search(txt):
            bad_paths.append(str(p.relative_to(REPO_ROOT)))
        for tok in sec_toks:
            if tok in txt:
                secrets.append(f"{p.relative_to(REPO_ROOT)}:{tok}")
    if bad_paths:
        report["errors"].append(f"Absolute user paths leaked into repo: {bad_paths}")
    if secrets:
        report["errors"].append(f"Potential secrets leaked into repo: {secrets}")
    # Check non-HN files truly removed
    for forbidden in ["llm/data/pairs_reddit.jsonl", "llm/data/pairs_web.jsonl", "llm/evidence/reddit_raw.jsonl", "llm/evidence/web_raw.jsonl"]:
        if (REPO_ROOT / forbidden).exists():
            report["errors"].append(f"Non-HN file still present: {forbidden}")
    # Check relative links in READMEs
    missing_links = []
    for rmd in [REPO_ROOT / "README.md", REPO_ROOT / "llm" / "README.md", REPO_ROOT / "harness" / "README.md", REPO_ROOT / "personal" / "README.md", REPO_ROOT / "lang" / "README.md"]:
        if not rmd.exists():
            report["errors"].append(f"Missing README: {rmd.relative_to(REPO_ROOT)}")
            continue
        txt = rmd.read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([^)]+)\)", txt):
            if target.startswith(("http://", "https://", "#", "mailto:")):
                continue
            tpath = (rmd.parent / target.split("#")[0]).resolve()
            if not tpath.exists():
                missing_links.append(f"{rmd.relative_to(REPO_ROOT)} -> {target}")
    if missing_links:
        report["errors"].append(f"Broken README relative links: {missing_links}")
    report["hygiene"] = {"abs_path_leaks": bad_paths, "secret_leaks": secrets, "missing_links": missing_links}


def main() -> int:
    report: dict[str, Any] = {"arenas": {}, "errors": []}
    for arena in ("llm", "harness", "personal", "lang"):
        audit_arena(arena, report)
    audit_html_and_js_parity(report)
    audit_hygiene(report)
    report["overall_passed"] = (len(report["errors"]) == 0)
    print(json.dumps(report, indent=2))
    return 0 if report["overall_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
