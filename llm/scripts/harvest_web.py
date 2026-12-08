"""Web harvester for the LLM Anecdata Arena (Dec 2026).

Harvests raw evidence across three source buckets into `evidence/web_raw.jsonl`:
  - Bucket A (`organic_forum`, weight 1.0): Cursor Forum, OpenAI Community,
    Google AI Developers Forum, GitHub Issues.
  - Bucket B (`indie_low_follow`, weight 0.85): Genuine indie developer blogs,
    personal engineering logs, and Substacks.
  - Bucket C (`influencer_or_media`, weight 0.20): YouTube AI review channels
    (metadata + description + transcript), high-follower AI influencers, and
    commercial AI media/roundup blogs.

Also provides inspection and strict self-validation against `llm/data/pairs_web.jsonl`.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

LLM_ROOT = Path(__file__).resolve().parents[1]
BASE_DIR = LLM_ROOT
RAW_PATH = LLM_ROOT / "evidence" / "web_raw.jsonl"
PAIRS_PATH = LLM_ROOT / "data" / "pairs_web.jsonl"

UA_RESEARCH = "llm-anecdata-research/1.0"
UA_BROWSER = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
)

CANONICAL_MODELS = {
    "gemini-4-neon",
    "gemini-4-carbon",
    "gemini-4-hydrogen",
    "claude-fable-5.2",
    "claude-opus-5.5",
    "claude-sonnet-5.5",
    "gpt-6.2-astra",
    "gpt-6.2-sol",
    "gpt-6-luna",
    "deepseek-v4.1-flash-1017",
}

MODEL_LAUNCH_GATES = {
    "claude-opus-5.5": "2026-09-22T00:00:00Z",
    "gpt-6-luna": "2026-09-22T00:00:00Z",
    "claude-sonnet-5.5": "2026-09-28T00:00:00Z",
    "deepseek-v4.1-flash-1017": "2026-10-17T00:00:00Z",
    "gemini-4-carbon": "2026-10-28T00:00:00Z",
    "claude-fable-5.2": "2026-11-09T00:00:00Z",
    "gemini-4-hydrogen": "2026-11-12T00:00:00Z",
    "gpt-6.2-astra": "2026-11-17T00:00:00Z",
    "gpt-6.2-sol": "2026-11-17T00:00:00Z",
    "gemini-4-neon": "2026-11-18T00:00:00Z",
}

NON_LLM_RED_FLAGS = {
    "gemini-4-carbon": re.compile(
        r"\b(carbon\s+footprint|carbon\s+emissions|carbon\s+fiber|carbon\s+black|carbon\s+design|c\+\+\s+successor|co2\s+emissions|macos\s+carbon)\b",
        re.I,
    ),
    "gemini-4-hydrogen": re.compile(
        r"\b(hydrogen\s+fuel|green\s+hydrogen|hydrogen\s+car|shopify\s+hydrogen|hydrogenos|h2\s+fuel|fuel\s+cell)\b",
        re.I,
    ),
    "claude-sonnet-5.5": re.compile(
        r"\b(sonnet\s*(3\.5|3\.7|4\.0|4\.5|4\.6|5\.0)\b|shakespearean\s+sonnet)",
        re.I,
    ),
    "gpt-6-luna": re.compile(
        r"\b(terra\s+luna|amazon\s+luna|lunar\s+orbit|gpt-?5\.6[-\s]+luna)\b",
        re.I,
    ),
    "deepseek-v4.1-flash-1017": re.compile(
        r"\b(deepseek[-\s]*(v3(\.[12])?|r1)\b)",
        re.I,
    ),
    "gpt-6.2-astra": re.compile(r"\b(astra\s+linux|astrazeneca|opel\s+astra|datastax\s+astra)\b", re.I),
    "gpt-6.2-sol": re.compile(r"\b(solana|\$sol\b)\b", re.I),
    "gemini-4-neon": re.compile(r"\b(neon\s+postgres|neon\s+serverless|neon\s+sign)\b", re.I),
}

ALLOWED_PLATFORMS = {
    "cursor_forum",
    "openai_forum",
    "google_forum",
    "github",
    "indie_blog",
    "x_low_follow",
    "x_influencer",
    "youtube_influencer",
    "media_blog",
}

TIER_RULES = {
    "organic_forum": (False, 1.0, {"cursor_forum", "openai_forum", "google_forum", "github"}),
    "indie_low_follow": (False, 0.85, {"indie_blog", "x_low_follow"}),
    "influencer_or_media": (True, 0.20, {"x_influencer", "youtube_influencer", "media_blog"}),
}


def normalize_ws(text: str) -> str:
    text = html.unescape(text or "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def html_to_text(raw_html: str) -> str:
    soup = BeautifulSoup(raw_html or "", "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "nav", "footer", "form", "select", "aside"]):
        tag.decompose()
    text = soup.get_text("\n")
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if ln]
    return "\n".join(lines)


def iso_utc(dt_str: str | None) -> str:
    if not dt_str:
        return ""
    s = dt_str.strip()
    if s.endswith("Z"):
        return s
    try:
        if len(s) == 10 and re.match(r"^\d{4}-\d{2}-\d{2}$", s):
            return f"{s}T00:00:00Z"
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        return s


def detect_models_in_text(text: str, context_hint: str = "") -> set[str]:
    """Loose detector for candidate discovery only (manual audit required for final pairs)."""
    combined = f"{context_hint}\n{text}"
    found = set()
    if re.search(r"\b(gemini\s*4\s*neon|4\s*neon|gemini-4-neon)\b", combined, re.I) or (
        re.search(r"\bneon\b", text, re.I)
        and re.search(r"\b(gemini|opus|fable|astra|gpt-?6\.2|claude|antigravity)\b", combined, re.I)
    ):
        found.add("gemini-4-neon")
    if re.search(r"\b(opus\s*5\.5|opus\s*55|claude\s*5\.5\s*opus|claude-opus-5-5)\b", combined, re.I):
        found.add("claude-opus-5.5")
    if re.search(r"\b(fable\s*5\.2|fable\s*52|claude\s*fable|claude-fable-5-2)\b", combined, re.I) or (
        re.search(r"\bfable\b", text, re.I)
        and re.search(r"\b(claude|anthropic|opus\s*5\.5|gemini\s*4|gpt-?6\.2|astra)\b", combined, re.I)
    ):
        found.add("claude-fable-5.2")
    if re.search(r"\b(gpt-?6\.2[-\s]*astra|6\.2[-\s]*astra|astra\s*6\.2|astra\s*62)\b", combined, re.I) or (
        re.search(r"\bastra\b", text, re.I)
        and re.search(r"\b(gpt-?6\.2|6\.2|openai|codex|chatgpt|opus\s*5\.5|fable\s*5\.2|gemini\s*4\s*neon)\b", combined, re.I)
    ):
        found.add("gpt-6.2-astra")
    if re.search(r"\b(gpt-?6\.2[-\s]*sol|6\.2[-\s]*sol|sol\s*6\.2|sol\s*62)\b", combined, re.I) or (
        re.search(r"\bsol\b", text, re.I)
        and re.search(r"\b(gpt-?6\.2|6\.2|astra|codex|opus\s*5\.5|fable\s*5\.2|gemini\s*4\s*neon)\b", combined, re.I)
    ):
        found.add("gpt-6.2-sol")
    return found


def harvest_discourse_forum(
    base_url: str,
    platform: str,
    queries: list[str],
    topic_ids_to_expand: list[int],
) -> list[dict[str, Any]]:
    headers = {"User-Agent": UA_RESEARCH}
    records: dict[str, dict[str, Any]] = {}
    post_ids_from_search: list[tuple[int, int, str]] = []

    print(f"[{platform}] Running {len(queries)} search queries...", flush=True)
    for q in queries:
        try:
            r = requests.get(f"{base_url}/search.json", params={"q": q}, headers=headers, timeout=15)
            if r.status_code != 200:
                print(f"  WARN {platform} q={q!r} HTTP {r.status_code}", flush=True)
                continue
            d = r.json()
            topics = {t["id"]: t.get("title", "") for t in d.get("topics", [])}
            for p in d.get("posts", []):
                dt = p.get("created_at", "")
                if dt < "2026-11-01":
                    continue
                post_ids_from_search.append((p["id"], p["topic_id"], topics.get(p["topic_id"], "")))
            time.sleep(0.25)
        except Exception as e:
            print(f"  ERR {platform} q={q!r}: {e}", flush=True)

    # Fetch exact full post text for search hits (deduped)
    seen_pids: set[int] = set()
    unique_hits = []
    for pid, tid, title in post_ids_from_search:
        if pid not in seen_pids:
            seen_pids.add(pid)
            unique_hits.append((pid, tid, title))

    print(f"[{platform}] Fetching full text for {len(unique_hits)} unique search-hit posts...", flush=True)
    for pid, tid, title in unique_hits:
        try:
            r = requests.get(f"{base_url}/posts/{pid}.json", headers=headers, timeout=15)
            if r.status_code != 200:
                continue
            p = r.json()
            dt = iso_utc(p.get("created_at", ""))
            if dt < "2026-11-01":
                continue
            raw_text = normalize_ws(p.get("raw") or html_to_text(p.get("cooked", "")))
            if not raw_text:
                continue
            pnum = p.get("post_number", 1)
            slug = p.get("topic_slug", "topic")
            url = f"{base_url}/t/{slug}/{tid}/{pnum}"
            raw_id = f"web_raw_{platform}_{pid}"
            records[raw_id] = {
                "raw_id": raw_id,
                "platform": platform,
                "source_tier": "organic_forum",
                "url": url,
                "author": p.get("username", "unknown"),
                "author_meta": f"{platform} user (topic_id={tid}, post #{pnum})",
                "created_at": dt,
                "title": title,
                "text": raw_text,
            }
            time.sleep(0.15)
        except Exception as e:
            print(f"  ERR {platform} post {pid}: {e}", flush=True)

    # Expand key discussion topics to capture full threads / replies
    print(f"[{platform}] Expanding {len(topic_ids_to_expand)} full topics...", flush=True)
    for tid in topic_ids_to_expand:
        try:
            r = requests.get(f"{base_url}/t/{tid}.json", headers=headers, timeout=15)
            if r.status_code != 200:
                continue
            td = r.json()
            title = td.get("title", "")
            slug = td.get("slug", "topic")
            stream = td.get("post_stream", {})
            posts = list(stream.get("posts", []))
            all_ids = stream.get("stream", [])
            # If topic is large, also fetch last 40 posts (most recent post-Nov-1 replies!)
            loaded_ids = {p["id"] for p in posts}
            tail_ids = [pid for pid in all_ids[-50:] if pid not in loaded_ids]
            for i in range(0, len(tail_ids), 20):
                batch = tail_ids[i : i + 20]
                params = [("post_ids[]", str(x)) for x in batch]
                r2 = requests.get(f"{base_url}/t/{tid}/posts.json", params=params, headers=headers, timeout=15)
                if r2.status_code == 200:
                    posts.extend(r2.json().get("post_stream", {}).get("posts", []))
                time.sleep(0.2)

            for p in posts:
                dt = iso_utc(p.get("created_at", ""))
                if dt < "2026-11-01":
                    continue
                pid = p["id"]
                raw_id = f"web_raw_{platform}_{pid}"
                if raw_id in records:
                    continue
                raw_text = normalize_ws(html_to_text(p.get("cooked", "")))
                if not raw_text:
                    continue
                models = detect_models_in_text(raw_text, title)
                if not models:
                    continue
                pnum = p.get("post_number", 1)
                records[raw_id] = {
                    "raw_id": raw_id,
                    "platform": platform,
                    "source_tier": "organic_forum",
                    "url": f"{base_url}/t/{slug}/{tid}/{pnum}",
                    "author": p.get("username", "unknown"),
                    "author_meta": f"{platform} user (topic_id={tid}, post #{pnum})",
                    "created_at": dt,
                    "title": title,
                    "text": raw_text,
                }
            time.sleep(0.25)
        except Exception as e:
            print(f"  ERR {platform} topic {tid}: {e}", flush=True)

    print(f"[{platform}] Collected {len(records)} post-Nov-1 raw posts.", flush=True)
    return list(records.values())


def harvest_github() -> list[dict[str, Any]]:
    headers = {"User-Agent": UA_RESEARCH, "Accept": "application/vnd.github+json"}
    issue_targets = [
        ("navikt", "copilot", 3540),
        ("lushly-dev", "afd", 2372),
        ("panopticon-scanner", "panopticon", 3768),
        ("tannerpolley", "agentic-pse", 88),
        ("yusufkaracan", "build-workflow", 4),
        ("kriss-spy", "digital-theo", 4),
        ("pollography", "the-random-maker-theory", 72),
        ("anthropics", "claude-code", 111242),
        ("anthropics", "claude-code", 112006),
        ("anthropics", "claude-code", 114924),
        ("anthropics", "claude-code", 112844),
        ("nightly-labs", "openbot", 16315),
    ]

    # Also run 3 targeted GitHub searches in openai/codex and anthropics/claude-code
    search_queries = [
        'repo:openai/codex "6.2" "Opus" created:>=2026-11-01',
        'repo:openai/codex "6.2" "Fable" created:>=2026-11-01',
        'repo:openai/codex "6.2-sol" "6.2-astra" created:>=2026-11-01',
        'repo:openai/codex "Astra" "Sol" created:>=2026-11-01',
    ]
    seen_targets = set(issue_targets)
    for q in search_queries:
        try:
            r = requests.get(
                "https://api.github.com/search/issues",
                params={"q": q, "per_page": 8},
                headers=headers,
                timeout=15,
            )
            if r.status_code == 200:
                for it in r.json().get("items", []):
                    if it.get("comments", 0) > 200:
                        continue
                    m = re.match(r"https://github\.com/([^/]+)/([^/]+)/(?:issues|pull)/(\d+)", it["html_url"])
                    if m:
                        key = (m.group(1), m.group(2), int(m.group(3)))
                        if key not in seen_targets:
                            seen_targets.add(key)
                            issue_targets.append(key)
            else:
                print(f"  WARN github search {q!r} HTTP {r.status_code}", flush=True)
            time.sleep(6.5)
        except Exception as e:
            print(f"  ERR github search {q!r}: {e}", flush=True)

    records: list[dict[str, Any]] = []
    print(f"[github] Fetching {len(issue_targets)} issues and their comments...", flush=True)
    for owner, repo, num in issue_targets:
        try:
            r = requests.get(
                f"https://api.github.com/repos/{owner}/{repo}/issues/{num}",
                headers=headers,
                timeout=15,
            )
            if r.status_code != 200:
                print(f"  WARN github {owner}/{repo}#{num} HTTP {r.status_code}", flush=True)
                continue
            it = r.json()
            dt = iso_utc(it.get("created_at", ""))
            title = it.get("title", "")
            body = normalize_ws(it.get("body") or "")
            if dt >= "2026-11-01" and body:
                records.append(
                    {
                        "raw_id": f"web_raw_github_{owner}_{repo}_{num}_issue",
                        "platform": "github",
                        "source_tier": "organic_forum",
                        "url": it["html_url"],
                        "author": (it.get("user") or {}).get("login", "unknown"),
                        "author_meta": f"GitHub issue author ({owner}/{repo}#{num})",
                        "created_at": dt,
                        "title": title,
                        "text": f"{title}\n\n{body}",
                    }
                )
            if it.get("comments", 0) > 0:
                r2 = requests.get(
                    f"https://api.github.com/repos/{owner}/{repo}/issues/{num}/comments",
                    params={"per_page": 30},
                    headers=headers,
                    timeout=15,
                )
                if r2.status_code == 200:
                    for c in r2.json():
                        cdt = iso_utc(c.get("created_at", ""))
                        cbody = normalize_ws(c.get("body") or "")
                        if cdt >= "2026-11-01" and cbody:
                            records.append(
                                {
                                    "raw_id": f"web_raw_github_{owner}_{repo}_{num}_c{c['id']}",
                                    "platform": "github",
                                    "source_tier": "organic_forum",
                                    "url": c["html_url"],
                                    "author": (c.get("user") or {}).get("login", "unknown"),
                                    "author_meta": f"GitHub issue commenter ({owner}/{repo}#{num})",
                                    "created_at": cdt,
                                    "title": title,
                                    "text": cbody,
                                }
                            )
            time.sleep(0.5)
        except Exception as e:
            print(f"  ERR github {owner}/{repo}#{num}: {e}", flush=True)

    print(f"[github] Collected {len(records)} raw GitHub items.", flush=True)
    return records


def extract_publish_date_and_author(soup: BeautifulSoup, html_text: str) -> tuple[str, str]:
    pub = ""
    author = ""
    # JSON-LD check
    for sc in soup.find_all("script", attrs={"type": "application/ld+json"}):
        try:
            data = json.loads(sc.string or "")
            items = data if isinstance(data, list) else [data]
            for obj in items:
                if not isinstance(obj, dict):
                    continue
                if "@graph" in obj and isinstance(obj["@graph"], list):
                    items.extend(obj["@graph"])
                if not pub:
                    for k in ("datePublished", "dateCreated", "uploadDate"):
                        if isinstance(obj.get(k), str) and obj[k]:
                            pub = obj[k]
                            break
                if not author and "author" in obj:
                    a = obj["author"]
                    if isinstance(a, dict) and a.get("name"):
                        author = str(a["name"])
                    elif isinstance(a, list) and a and isinstance(a[0], dict) and a[0].get("name"):
                        author = str(a[0]["name"])
                    elif isinstance(a, str):
                        author = a
        except Exception:
            pass

    if not pub:
        for attr in (
            {"property": "article:published_time"},
            {"name": "publish-date"},
            {"name": "date"},
            {"itemprop": "datePublished"},
        ):
            tag = soup.find("meta", attrs=attr)
            if tag and tag.get("content"):
                pub = tag["content"]
                break
    if not pub:
        t = soup.find("time")
        if t and t.get("datetime"):
            pub = t["datetime"]
    if not pub:
        m = re.search(r'"datePublished"\s*:\s*"([^"]+)"', html_text)
        if m:
            pub = m.group(1)

    if not author:
        for attr in ({"name": "author"}, {"property": "article:author"}):
            tag = soup.find("meta", attrs=attr)
            if tag and tag.get("content"):
                author = tag["content"]
                break

    return iso_utc(pub), author.strip()


def harvest_articles(targets: list[dict[str, str]]) -> list[dict[str, Any]]:
    headers = {"User-Agent": UA_BROWSER, "Accept-Language": "en-US,en;q=0.9"}
    records: list[dict[str, Any]] = []
    print(f"[articles] Fetching {len(targets)} indie & media articles...", flush=True)
    for t in targets:
        url = t["url"]
        try:
            r = requests.get(url, headers=headers, timeout=15, allow_redirects=True)
            if r.status_code != 200:
                print(f"  WARN HTTP {r.status_code} {url}", flush=True)
                continue
            ctype = (r.headers.get("content-type") or "").lower()
            if "charset=" not in ctype:
                try:
                    r.content.decode("utf-8")
                    r.encoding = "utf-8"
                except UnicodeDecodeError:
                    r.encoding = r.apparent_encoding or "utf-8"
            soup = BeautifulSoup(r.text, "html.parser")
            title = normalize_ws(soup.title.string if soup.title and soup.title.string else "")
            pub, detected_author = extract_publish_date_and_author(soup, r.text)
            author = t.get("author") or detected_author or urlparse(r.url).netloc
            created_at = pub or t.get("fallback_date", "")

            # Prefer <article> or <main> content if rich enough
            main_el = soup.find("article") or soup.find("main") or soup.body
            body_text = normalize_ws(html_to_text(str(main_el))) if main_el else normalize_ws(html_to_text(r.text))
            if len(body_text) < 200:
                body_text = normalize_ws(html_to_text(r.text))

            records.append(
                {
                    "raw_id": f"web_raw_{t['platform']}_{t['slug']}",
                    "platform": t["platform"],
                    "source_tier": t["source_tier"],
                    "url": r.url,
                    "author": author,
                    "author_meta": t["author_meta"],
                    "created_at": created_at,
                    "title": title,
                    "text": body_text[:30000],
                }
            )
            print(f"  OK {t['slug']} | {created_at[:10]} | {author} | len={len(body_text)}", flush=True)
            time.sleep(0.3)
        except Exception as e:
            print(f"  ERR {url}: {e}", flush=True)
    return records


def harvest_youtube(video_ids: list[str]) -> list[dict[str, Any]]:
    from youtube_transcript_api import YouTubeTranscriptApi

    headers = {"User-Agent": UA_BROWSER, "Accept-Language": "en-US,en;q=0.9"}
    ytt = YouTubeTranscriptApi()
    records: list[dict[str, Any]] = []
    print(f"[youtube] Fetching {len(video_ids)} YouTube review videos + transcripts...", flush=True)
    for vid in video_ids:
        url = f"https://www.youtube.com/watch?v={vid}"
        try:
            r = requests.get(url, headers=headers, timeout=15)
            if r.status_code != 200:
                print(f"  WARN YT {vid} HTTP {r.status_code}", flush=True)
                continue
            html_text = r.text
            m = re.search(r"var ytInitialPlayerResponse\s*=\s*(\{.*?\});", html_text)
            if not m:
                print(f"  WARN YT {vid} no player JSON", flush=True)
                continue
            d = json.loads(m.group(1))
            vd = d.get("videoDetails", {})
            mf = d.get("microformat", {}).get("playerMicroformatRenderer", {})
            m_sub = re.search(
                r'"subscriberCountText":\{"accessibility":\{"accessibilityData":\{"label":"([^"]+)"',
                html_text,
            )
            subs = m_sub.group(1) if m_sub else "unknown subscribers"
            pub = iso_utc(mf.get("publishDate") or mf.get("uploadDate") or "")
            author = vd.get("author", "unknown")
            title = vd.get("title", "")
            views = vd.get("viewCount", "")
            desc = normalize_ws(vd.get("shortDescription", ""))

            transcript_text = ""
            try:
                tr = ytt.fetch(vid, languages=["en"])
                transcript_text = normalize_ws(" ".join(seg.text for seg in tr))
            except Exception as te:
                print(f"  NOTE YT {vid} transcript unavailable: {te}", flush=True)

            combined_text = f"TITLE: {title}\n\nDESCRIPTION:\n{desc}"
            if transcript_text:
                combined_text += f"\n\nTRANSCRIPT:\n{transcript_text}"

            records.append(
                {
                    "raw_id": f"web_raw_youtube_influencer_{vid}",
                    "platform": "youtube_influencer",
                    "source_tier": "influencer_or_media",
                    "url": url,
                    "author": author,
                    "author_meta": f"YouTube AI channel ({subs}, {views} views)",
                    "created_at": pub,
                    "title": title,
                    "text": combined_text[:45000],
                }
            )
            print(
                f"  OK YT {vid} | {pub[:10]} | {author} ({subs}) | desc={len(desc)} tr={len(transcript_text)}",
                flush=True,
            )
            time.sleep(0.4)
        except Exception as e:
            print(f"  ERR YT {vid}: {e}", flush=True)
    return records


def cmd_fetch_all() -> None:
    all_records: list[dict[str, Any]] = []

    # --- Bucket A: Organic Developer Forums ---
    cursor_queries = [
        'Neon Opus after:2026-11-01',
        'Neon Fable after:2026-11-01',
        'Fable Opus after:2026-11-01',
        'Astra Opus after:2026-11-01',
        'Astra Fable after:2026-11-01',
        'Astra Sol after:2026-11-01',
        'Sol Opus after:2026-11-01',
        '"Gemini 4 Neon" after:2026-11-01',
        '"Fable 5.2" after:2026-11-01',
        '"GPT-6.2" after:2026-11-01',
        '"Opus 5.5" better OR prefer OR worse OR switch after:2026-11-01',
    ]
    cursor_topics = [174450, 172012, 155053, 169876, 177890, 177760, 178583, 169779, 179515]
    all_records.extend(
        harvest_discourse_forum("https://forum.cursor.com", "cursor_forum", cursor_queries, cursor_topics)
    )

    openai_queries = [
        'Astra Claude after:2026-11-01',
        'Astra Opus after:2026-11-01',
        'Astra Fable after:2026-11-01',
        'Astra Neon after:2026-11-01',
        'Sol Claude after:2026-11-01',
        'Sol Opus after:2026-11-01',
        'Sol Neon after:2026-11-01',
        'Sol Fable after:2026-11-01',
        'Astra Sol better OR prefer OR worse OR switch after:2026-11-01',
        '"Fable 5.2" after:2026-11-01',
        '"Gemini 4 Neon" after:2026-11-01',
        '"Opus 5.5" after:2026-11-01',
    ]
    openai_topics = [1425040, 1419489, 1417531, 1423159, 1411466, 1419938, 1418294, 1421621, 1422276, 1422616, 1419981, 1421474, 1409401]
    all_records.extend(
        harvest_discourse_forum("https://community.openai.com", "openai_forum", openai_queries, openai_topics)
    )

    google_queries = [
        'Neon Opus better OR worse OR prefer OR coding OR quality after:2026-11-01',
        'Neon Fable after:2026-11-01',
        'Neon Astra after:2026-11-01',
        'Neon Sol after:2026-11-01',
        '"Fable 5.2" after:2026-11-01',
        '"6.2 Astra" after:2026-11-01',
        '"6.2 Sol" after:2026-11-01',
        '"Opus 5.5" better OR prefer OR worse OR switch after:2026-11-01',
        '"Gemini 4 Neon" better OR worse OR prefer OR switch after:2026-11-01',
    ]
    google_topics = [210067, 202301, 201295, 208583, 207294, 203236, 202469, 204511, 205763]
    all_records.extend(
        harvest_discourse_forum("https://discuss.ai.google.dev", "google_forum", google_queries, google_topics)
    )

    all_records.extend(harvest_github())

    # --- Bucket B: Genuine Indie / Low-Follower Blogs & Engineering Logs ---
    indie_targets = [
        {
            "slug": "smithstephen_knowledge",
            "url": "https://www.smithstephen.com/p/putting-fable-52-gpt-62-astra-and",
            "platform": "indie_blog",
            "source_tier": "indie_low_follow",
            "author": "Stephen Smith",
            "author_meta": "Indie personal Substack (smithstephen.com, practitioner hands-on evaluation)",
        },
        {
            "slug": "omidsaffari_neon_claude",
            "url": "https://omidsaffari.com/blog/gemini-4-neon-vs-claude",
            "platform": "indie_blog",
            "source_tier": "indie_low_follow",
            "author": "Omid Saffari",
            "author_meta": "Personal engineering blog (omidsaffari.com, individual developer)",
        },
        {
            "slug": "aleksei_astra_sol_opus",
            "url": "https://www.alekseialeinikov.com/en/blog/topics/ai/gpt-6-2-astra-sol-vs-claude-opus-5-5",
            "platform": "indie_blog",
            "source_tier": "indie_low_follow",
            "author": "Aleksei Aleinikov",
            "author_meta": "Personal software engineering blog (alekseialeinikov.com, individual developer)",
        },
        {
            "slug": "flaviocopes_neon",
            "url": "https://flaviocopes.com/gemini-4-neon-review/",
            "platform": "indie_blog",
            "source_tier": "indie_low_follow",
            "author": "Flavio Copes",
            "author_meta": "Independent developer blog (flaviocopes.com, hands-on dev log)",
        },
        {
            "slug": "devto_shinpr_neon_opus",
            "url": "https://dev.to/shinpr/where-gemini-4-neon-fits-next-to-claude-opus-55-lij",
            "platform": "indie_blog",
            "source_tier": "indie_low_follow",
            "author": "shinpr",
            "author_meta": "DEV.to independent practitioner post (@shinpr)",
        },
        {
            "slug": "fixter_prod_bug",
            "url": "https://fixter.dev/blog/gpt-6-2-astra-sol-vs-claude-fable-5-2",
            "platform": "indie_blog",
            "source_tier": "indie_low_follow",
            "author": "",
            "author_meta": "Small developer blog (fixter.dev, real production bug head-to-head test)",
        },
        {
            "slug": "parthskills_3way",
            "url": "https://parthskills.com/blog/gemini-4-neon-vs-gpt-6-2-astra-vs-claude-fable-5-2/",
            "platform": "indie_blog",
            "source_tier": "indie_low_follow",
            "author": "",
            "author_meta": "Indie developer blog (parthskills.com)",
        },
        {
            "slug": "generativehistory_astra",
            "url": "https://generativehistory.substack.com/p/gpt-62-astra-solves-a-historical",
            "platform": "indie_blog",
            "source_tier": "indie_low_follow",
            "author": "",
            "author_meta": "Niche indie Substack (generativehistory.substack.com, historian practitioner)",
        },
        {
            "slug": "shikshita_fable52",
            "url": "https://shikshita.substack.com/p/fable-52-is-here-use-it-without-burning",
            "platform": "indie_blog",
            "source_tier": "indie_low_follow",
            "author": "",
            "author_meta": "Indie practitioner Substack (shikshita.substack.com)",
        },
        {
            "slug": "wrightmode_fable_opus",
            "url": "https://www.wrightmode.com/blog/claude-fable-5-2-vs-opus-5-5",
            "platform": "indie_blog",
            "source_tier": "indie_low_follow",
            "author": "",
            "author_meta": "Small practitioner blog (wrightmode.com)",
        },
        {
            "slug": "buda_fable_opus",
            "url": "https://buda.im/zh-TW/blog/claude-fable-5-2-vs-opus-5-5",
            "platform": "indie_blog",
            "source_tier": "indie_low_follow",
            "author": "",
            "author_meta": "Personal tech blog (buda.im)",
        },
    ]

    # --- Bucket C: Commercial AI Media & High-Follower Influencer Blogs ---
    media_targets = [
        {
            "slug": "oneusefulthing_mollick",
            "url": "https://www.oneusefulthing.org/p/fable-52-and-jagged-agi",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Ethan Mollick",
            "author_meta": "Major AI influencer & Substack author (One Useful Thing, >300k X followers)",
        },
        {
            "slug": "lennysnewsletter_video_stack",
            "url": "https://www.lennysnewsletter.com/p/my-ai-video-stack-5-workflows-with",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "",
            "author_meta": "High-profile product/AI newsletter (Lenny's Newsletter, >800k subscribers)",
        },
        {
            "slug": "mindstudio_neon_opus_62",
            "url": "https://www.mindstudio.ai/blog/gemini-4-neon-vs-claude-opus-gpt-6-2",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "MindStudio Editorial",
            "author_meta": "Commercial AI SaaS blog (mindstudio.ai)",
        },
        {
            "slug": "mindstudio_astra_fable",
            "url": "https://www.mindstudio.ai/blog/gpt-6-2-astra-vs-claude-fable",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "MindStudio Editorial",
            "author_meta": "Commercial AI SaaS blog (mindstudio.ai)",
        },
        {
            "slug": "bito_sol_astra_opus",
            "url": "https://bito.ai/blog/gpt-6-2-sol-astra-vs-claude-opus-fable-gpt-6-1-sol/",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Bito Editorial",
            "author_meta": "Commercial AI coding tool blog (bito.ai)",
        },
        {
            "slug": "coderabbit_sol_astra",
            "url": "https://www.coderabbit.ai/blog/gpt-6-2-sol-and-astra-review",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "CodeRabbit Editorial",
            "author_meta": "Commercial AI code review vendor blog (coderabbit.ai)",
        },
        {
            "slug": "goremy_3way",
            "url": "https://goremy.ai/blog/articles/gpt-6-2-astra-vs-gemini-4-neon-vs-claude-fable-5-2",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Goremy AI",
            "author_meta": "Commercial AI review & comparison blog (goremy.ai)",
        },
        {
            "slug": "offloop_sol_astra",
            "url": "https://offloop.org/learn/gpt-6-2-sol-and-astra-review",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Offloop Editorial",
            "author_meta": "Commercial AI review blog (offloop.org)",
        },
        {
            "slug": "chaseai_neon_opus",
            "url": "https://chaseai.io/blog/gemini-4-neon-vs-opus-5-5-tested",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Chase AI",
            "author_meta": "AI YouTuber / commercial review site (chaseai.io)",
        },
        {
            "slug": "gradually_fable_sol",
            "url": "https://www.gradually.ai/en/llm-comparison/claude-fable-5.2-vs-gpt-6.2-sol/",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Gradually AI",
            "author_meta": "Commercial AI comparison site (gradually.ai)",
        },
        {
            "slug": "eesel_gpt62_sol",
            "url": "https://www.eesel.ai/blog/gpt-6-2-sol",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "eesel AI",
            "author_meta": "Commercial AI SaaS blog (eesel.ai)",
        },
        {
            "slug": "beam_fable_opus",
            "url": "https://beam.ai/agentic-insights/claude-fable-5-2-vs-opus-5-5",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Beam AI",
            "author_meta": "Commercial AI agent platform blog (beam.ai)",
        },
        {
            "slug": "mean_ceo_x_roundup",
            "url": "https://mean.ceo/tpost/gpt-6-2-reviews",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "mean.ceo",
            "author_meta": "AI influencer review aggregator citing X threads (mean.ceo)",
        },
        {
            "slug": "enjoy_dev_astra",
            "url": "https://enjoy.dev/blog/gpt-6-2-astra-reviews/",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Enjoy Agentic Industries",
            "author_meta": "Commercial AI review blog citing X influencer testers (enjoy.dev)",
        },
        {
            "slug": "linas_neon_playbook",
            "url": "https://linas.substack.com/p/gemini-4-neon-playbook",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Linas Beliunas",
            "author_meta": "High-follower AI newsletter/LinkedIn influencer (linas.substack.com)",
        },
    ]

    all_records.extend(harvest_articles(indie_targets + media_targets))

    # --- Bucket C: YouTube AI Influencers (10k-430k subscribers) ---
    yt_videos = [
        "n-LwSQq3xYE",  # David Ondrej (429k subs)
        "o1vr-A4_uo0",  # Mark Santos (207k subs)
        "pSGKvqaJQcw",  # ByteGrad (203k subs)
        "BKS1oG4RN4E",  # Luke Byrne / AI Luke (121k subs)
        "vEa9nbeRVeI",  # MrFuture Insights (61.3k subs)
        "BU8RyeEj11Q",  # Moe Lueker (50k subs)
        "6Bi7h6SJaQs",  # Dom the AI Tutor (24.4k subs)
        "ehX4Jn_ufIs",  # Reco Jefferson (10.9k subs)
    ]
    all_records.extend(harvest_youtube(yt_videos))

    # Deduplicate by raw_id and write evidence/web_raw.jsonl
    RAW_PATH.parent.mkdir(parents=True, exist_ok=True)
    deduped = {}
    for rec in all_records:
        deduped[rec["raw_id"]] = rec
    with RAW_PATH.open("w", encoding="utf-8") as f:
        for rec in deduped.values():
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    by_plat: dict[str, int] = {}
    for rec in deduped.values():
        by_plat[rec["platform"]] = by_plat.get(rec["platform"], 0) + 1
    print(f"\nDONE! Wrote {len(deduped)} raw items to {RAW_PATH}")
    print("By platform:", json.dumps(by_plat, indent=2))


def cmd_inspect(platform_filter: str | None = None) -> None:
    if not RAW_PATH.exists():
        print("No web_raw.jsonl yet.")
        return
    rows = [json.loads(ln) for ln in RAW_PATH.read_text(encoding="utf-8").splitlines() if ln.strip()]
    for rec in rows:
        if platform_filter and rec["platform"] != platform_filter:
            continue
        models = detect_models_in_text(rec["text"], rec.get("title", ""))
        if len(models) < 2 and rec["source_tier"] == "organic_forum":
            continue
        print("=" * 90)
        print(
            f"RAW_ID: {rec['raw_id']} | {rec['platform']} ({rec['source_tier']}) | "
            f"{rec['created_at']} | @{rec['author']} | models={sorted(models)}"
        )
        print(f"URL: {rec['url']}")
        print(f"META: {rec['author_meta']}")
        print(f"TITLE: {rec.get('title', '')}")
        # Print relevant snippet or first 1400 chars
        txt = rec["text"]
        if len(txt) <= 1800:
            print(txt)
        else:
            print(txt[:1800] + f"\n... [total {len(txt)} chars]")


def cmd_validate() -> None:
    if not RAW_PATH.exists() or not PAIRS_PATH.exists():
        print("Missing raw or pairs file.")
        sys.exit(1)

    raw_rows = [json.loads(ln) for ln in RAW_PATH.read_text(encoding="utf-8").splitlines() if ln.strip()]
    raw_by_url = {}
    all_raw_texts = []
    for r in raw_rows:
        raw_by_url.setdefault(r["url"], []).append(r)
        all_raw_texts.append((r["raw_id"], r["url"], r["text"]))

    pair_lines = [ln for ln in PAIRS_PATH.read_text(encoding="utf-8").splitlines() if ln.strip()]
    errors = []
    seen_ids = set()
    tier_counts: dict[str, int] = {}
    plat_counts: dict[str, int] = {}
    model_counts: dict[str, int] = {m: 0 for m in CANONICAL_MODELS}
    pair_matrix: dict[str, int] = {}

    for idx, ln in enumerate(pair_lines, 1):
        try:
            p = json.loads(ln)
        except Exception as e:
            errors.append(f"Line {idx}: invalid JSON: {e}")
            continue

        pid = p.get("pair_id", "")
        if not pid or pid in seen_ids:
            errors.append(f"Line {idx}: duplicate or empty pair_id {pid!r}")
        seen_ids.add(pid)

        plat = p.get("platform")
        tier = p.get("source_tier")
        if plat not in ALLOWED_PLATFORMS:
            errors.append(f"{pid}: disallowed platform {plat!r}")
        if tier not in TIER_RULES:
            errors.append(f"{pid}: invalid source_tier {tier!r}")
        else:
            exp_inf, exp_w, exp_plats = TIER_RULES[tier]
            if p.get("is_influencer") is not exp_inf:
                errors.append(f"{pid}: is_influencer={p.get('is_influencer')} expected {exp_inf}")
            if abs(float(p.get("weight_default", -1)) - exp_w) > 1e-9:
                errors.append(f"{pid}: weight_default={p.get('weight_default')} expected {exp_w}")
            if plat not in exp_plats:
                errors.append(f"{pid}: platform {plat!r} does not match tier {tier!r}")
            if exp_inf and not p.get("influencer_reason"):
                errors.append(f"{pid}: influencer missing influencer_reason")
            if not exp_inf and p.get("influencer_reason") is not None:
                errors.append(f"{pid}: non-influencer should have influencer_reason=null")

        ma, mb = p.get("model_a"), p.get("model_b")
        if ma not in CANONICAL_MODELS or mb not in CANONICAL_MODELS or ma == mb:
            errors.append(f"{pid}: invalid models {ma!r} vs {mb!r}")
        else:
            model_counts[ma] += 1
            model_counts[mb] += 1
            k = " vs ".join(sorted([ma, mb]))
            pair_matrix[k] = pair_matrix.get(k, 0) + 1

        if p.get("outcome") not in (0.0, 0.5, 1.0):
            errors.append(f"{pid}: invalid outcome {p.get('outcome')!r}")
        if p.get("strength") not in ("strong_win", "slight_win", "split_tie"):
            errors.append(f"{pid}: invalid strength {p.get('strength')!r}")
        if p.get("task_domain") not in (
            "overall",
            "coding",
            "reasoning_architecture",
            "speed_value",
            "writing_general",
        ):
            errors.append(f"{pid}: invalid task_domain {p.get('task_domain')!r}")

        dt = p.get("created_at", "")
        if not dt or dt < "2026-09-22T00:00:00Z":
            errors.append(f"{pid}: created_at {dt!r} violates global temporal gate >= 2026-09-22T00:00:00Z")
        elif ma in MODEL_LAUNCH_GATES and mb in MODEL_LAUNCH_GATES:
            min_pair_dt = max(MODEL_LAUNCH_GATES[ma], MODEL_LAUNCH_GATES[mb])
            if dt < min_pair_dt:
                errors.append(f"{pid}: created_at {dt!r} < launch gate {min_pair_dt} for ({ma}, {mb})")

        q = p.get("quote", "")
        if not q or len(q) > 450:
            errors.append(f"{pid}: quote empty or >450 chars (len={len(q)})")
        for m_id in (ma, mb):
            rf = NON_LLM_RED_FLAGS.get(m_id)
            if rf and rf.search(q):
                errors.append(f"{pid}: red-flag non-LLM or wrong-version match for {m_id} in quote")

        url = p.get("url", "")
        if not url.startswith("http"):
            errors.append(f"{pid}: bad url {url!r}")

        # Strict verbatim provenance check against evidence/web_raw.jsonl
        matched_raw = False
        url_candidates = raw_by_url.get(url, [])
        for rr in url_candidates:
            if q in rr["text"]:
                matched_raw = True
                break
        if not matched_raw:
            errors.append(f"{pid}: quote NOT exact substring of raw record for url={url}")

        if not p.get("author"):
            errors.append(f"{pid}: empty author")

        tier_counts[tier] = tier_counts.get(tier, 0) + 1
        plat_counts[plat] = plat_counts.get(plat, 0) + 1

    print(f"Validated {len(pair_lines)} pairs against {len(raw_rows)} raw evidence records.")
    print("Tier breakdown:", json.dumps(tier_counts, indent=2))
    print("Platform breakdown:", json.dumps(plat_counts, indent=2))
    print("Model appearances:", json.dumps(model_counts, indent=2))
    print("Pair matrix:", json.dumps(dict(sorted(pair_matrix.items())), indent=2))
    if errors:
        print(f"\nFAIL: {len(errors)} errors found:")
        for e in errors:
            print("  -", e)
        sys.exit(1)
    else:
        print("\nPASS: 0 errors! All schema, temporal, tier, and verbatim provenance checks succeeded.")


def harvest_x_oembed(targets: list[dict[str, str]]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    print(f"[x_oembed] Fetching {len(targets)} official X oEmbed posts...", flush=True)
    for t in targets:
        try:
            r = requests.get(
                "https://publish.twitter.com/oembed",
                params={"url": t["url"]},
                headers={"User-Agent": UA_RESEARCH},
                timeout=15,
            )
            if r.status_code != 200:
                print(f"  WARN oembed {t['url']} HTTP {r.status_code}", flush=True)
                continue
            d = r.json()
            txt = normalize_ws(html_to_text(d.get("html", "")))
            records.append(
                {
                    "raw_id": f"web_raw_{t['platform']}_{t['slug']}",
                    "platform": t["platform"],
                    "source_tier": t["source_tier"],
                    "url": t["url"],
                    "author": t.get("author") or d.get("author_name", "unknown"),
                    "author_meta": t["author_meta"],
                    "created_at": t["created_at"],
                    "title": f"X post by {t.get('author') or d.get('author_name', '')}",
                    "text": txt,
                }
            )
            print(f"  OK X {t['slug']} | {t['created_at'][:10]} | {t.get('author')}", flush=True)
            time.sleep(0.25)
        except Exception as e:
            print(f"  ERR oembed {t['url']}: {e}", flush=True)
    return records


def harvest_github_html_issue(owner: str, repo: str, num: int, author: str, created_at: str) -> dict[str, Any] | None:
    url = f"https://github.com/{owner}/{repo}/issues/{num}"
    try:
        r = requests.get(url, headers={"User-Agent": UA_BROWSER}, timeout=15)
        if r.status_code != 200:
            print(f"  WARN GH HTML {url} HTTP {r.status_code}", flush=True)
            return None
        r.encoding = "utf-8"
        soup = BeautifulSoup(r.text, "html.parser")
        title = normalize_ws(soup.title.string if soup.title and soup.title.string else "")
        main_el = soup.find("main") or soup.body
        body = normalize_ws(html_to_text(str(main_el)))
        return {
            "raw_id": f"web_raw_github_{owner}_{repo}_{num}_issue",
            "platform": "github",
            "source_tier": "organic_forum",
            "url": url,
            "author": author,
            "author_meta": f"GitHub issue author ({owner}/{repo}#{num})",
            "created_at": created_at,
            "title": title,
            "text": body[:30000],
        }
    except Exception as e:
        print(f"  ERR GH HTML {url}: {e}", flush=True)
        return None


def cmd_enrich() -> None:
    """Incrementally enrich evidence/web_raw.jsonl with clean UTF-8 refreshes, X oEmbed, extra YouTube/media/indie/forum items."""
    existing: dict[str, dict[str, Any]] = {}
    if RAW_PATH.exists():
        for ln in RAW_PATH.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                rec = json.loads(ln)
                existing[rec["raw_id"]] = rec

    # Reclassify commercial/team blogs previously under indie_blog to media_blog
    for old_slug in ("parthskills_3way", "buda_fable_opus", "fixter_prod_bug"):
        old_id = f"web_raw_indie_blog_{old_slug}"
        if old_id in existing:
            rec = existing.pop(old_id)
            rec["raw_id"] = f"web_raw_media_blog_{old_slug}"
            rec["platform"] = "media_blog"
            rec["source_tier"] = "influencer_or_media"
            existing[rec["raw_id"]] = rec

    new_records: list[dict[str, Any]] = []

    # Refresh mojibake articles + fetch new indie & media articles cleanly in UTF-8
    articles = [
        {
            "slug": "flaviocopes_neon",
            "url": "https://flaviocopes.com/gemini-4-neon-review/",
            "platform": "indie_blog",
            "source_tier": "indie_low_follow",
            "author": "Flavio Copes",
            "author_meta": "Independent developer blog (flaviocopes.com, hands-on dev log)",
        },
        {
            "slug": "flaviocopes_neon_vs_opus",
            "url": "https://flaviocopes.com/gemini-4-neon-vs-opus-5-5/",
            "platform": "indie_blog",
            "source_tier": "indie_low_follow",
            "author": "Flavio Copes",
            "author_meta": "Independent developer blog (flaviocopes.com, hands-on coding test)",
        },
        {
            "slug": "flaviocopes_coding_models",
            "url": "https://flaviocopes.com/ai-coding-models/",
            "platform": "indie_blog",
            "source_tier": "indie_low_follow",
            "author": "Flavio Copes",
            "author_meta": "Independent developer blog (flaviocopes.com, hands-on coding models guide)",
        },
        {
            "slug": "aleksei_neon_opus",
            "url": "https://www.alekseialeinikov.com/en/blog/topics/ai/gemini-4-neon-vs-claude-opus-5-5-hydrogen-carbon",
            "platform": "indie_blog",
            "source_tier": "indie_low_follow",
            "author": "Aleksei Aleinikov",
            "author_meta": "Personal software engineering blog (alekseialeinikov.com, Senior Cloud Platform Engineer)",
        },
        {
            "slug": "enjoy_dev_astra",
            "url": "https://enjoy.dev/blog/gpt-6-2-astra-reviews/",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Enjoy Agentic Industries",
            "author_meta": "Commercial AI review blog citing X influencer testers (enjoy.dev)",
        },
        {
            "slug": "gradually_fable_sol",
            "url": "https://www.gradually.ai/en/llm-comparison/claude-fable-5.2-vs-gpt-6.2-sol/",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Gradually AI",
            "author_meta": "Commercial AI comparison site (gradually.ai)",
        },
        {
            "slug": "thenewstack_sol_opus",
            "url": "https://thenewstack.io/gpt-6-2-sol-vs-claude-opus-5-5/",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Jessica Wachtel (The New Stack)",
            "author_meta": "Commercial tech media publication (The New Stack; Insight Partners invests in OpenAI & Anthropic)",
        },
        {
            "slug": "lenny_claire_25task",
            "url": "https://www.lennysnewsletter.com/p/gemini-4-neon-beat-gpt-62-and-claude",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Claire Vo (Lenny's Newsletter)",
            "author_meta": "High-profile AI/product newsletter & podcast (Lenny's Newsletter, >800k subscribers)",
        },
        {
            "slug": "lenny_claire_fable52",
            "url": "https://www.lennysnewsletter.com/p/claude-fable-52-review-fast-creative",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Claire Vo (Lenny's Newsletter)",
            "author_meta": "High-profile AI/product newsletter & podcast (Lenny's Newsletter, >800k subscribers)",
        },
    ]
    new_records.extend(harvest_articles(articles))

    # Official X oEmbed tweets (high-follower AI influencers)
    x_targets = [
        {
            "slug": "danshipper_2122754729012777052",
            "url": "https://x.com/danshipper/status/2122754729012777052",
            "platform": "x_influencer",
            "source_tier": "influencer_or_media",
            "author": "Dan Shipper (@danshipper)",
            "author_meta": "High-follower X AI influencer & Every CEO (~150k+ X followers)",
            "created_at": "2026-11-17T18:00:00Z",
        },
        {
            "slug": "theo_2122757647170703550",
            "url": "https://x.com/theo/status/2122757647170703550",
            "platform": "x_influencer",
            "source_tier": "influencer_or_media",
            "author": "Theo Browne (@theo)",
            "author_meta": "High-follower X/YouTube dev influencer (t3.gg, >400k YT subs, >250k X followers)",
            "created_at": "2026-11-17T18:10:00Z",
        },
        {
            "slug": "mattshumer_2122752192226406421",
            "url": "https://x.com/mattshumer_/status/2122752192226406421",
            "platform": "x_influencer",
            "source_tier": "influencer_or_media",
            "author": "Matt Shumer (@mattshumer_)",
            "author_meta": "High-follower X AI influencer (>200k X followers)",
            "created_at": "2026-11-17T17:50:00Z",
        },
        {
            "slug": "emollick_2122755693191287009",
            "url": "https://x.com/emollick/status/2122755693191287009",
            "platform": "x_influencer",
            "source_tier": "influencer_or_media",
            "author": "Ethan Mollick (@emollick)",
            "author_meta": "High-follower X AI influencer & Wharton professor (>300k X followers)",
            "created_at": "2026-11-17T18:05:00Z",
        },
    ]
    new_records.extend(harvest_x_oembed(x_targets))

    # Extra high-subscriber YouTube AI reviewers (skip already-fetched)
    extra_yt = [v for v in ["_Z6ABLADiUQ", "ycF6TVRgawE", "ZEK0_ZhNEhI"] if f"web_raw_youtube_influencer_{v}" not in existing]
    if extra_yt:
        new_records.extend(harvest_youtube(extra_yt))

    # Extra GitHub public HTML issue (no API quota cost)
    gh_rec = harvest_github_html_issue("lushly-dev", "afd", 1563, "Falkicon", "2026-11-19T02:18:52Z")
    if gh_rec:
        new_records.append(gh_rec)

    # Extra Discourse megathread high-signal posts by exact post_id
    megathread_posts = [
        ("https://forum.cursor.com", "cursor_forum", [537418, 542032, 540987, 545259, 550139, 554701]),
        ("https://community.openai.com", "openai_forum", [2028441, 2018871, 2019339, 2020016, 1990344, 2009051]),
        ("https://discuss.ai.google.dev", "google_forum", [386523, 386830, 388284, 389355, 389745, 391951, 390747, 389194]),
    ]
    for base, pname, pids in megathread_posts:
        for pid in pids:
            try:
                r = requests.get(f"{base}/posts/{pid}.json", headers={"User-Agent": UA_RESEARCH}, timeout=15)
                if r.status_code != 200:
                    continue
                p = r.json()
                dt = iso_utc(p.get("created_at", ""))
                if dt < "2026-11-01":
                    continue
                raw_text = normalize_ws(p.get("raw") or html_to_text(p.get("cooked", "")))
                if not raw_text:
                    continue
                tid = p["topic_id"]
                pnum = p.get("post_number", 1)
                slug = p.get("topic_slug", "topic")
                new_records.append(
                    {
                        "raw_id": f"web_raw_{pname}_{pid}",
                        "platform": pname,
                        "source_tier": "organic_forum",
                        "url": f"{base}/t/{slug}/{tid}/{pnum}",
                        "author": p.get("username", "unknown"),
                        "author_meta": f"{pname} user (topic_id={tid}, post #{pnum})",
                        "created_at": dt,
                        "title": slug.replace("-", " "),
                        "text": raw_text,
                    }
                )
                time.sleep(0.15)
            except Exception as e:
                print(f"  ERR megathread {pname} {pid}: {e}", flush=True)

    # Extra Discourse threads
    new_records.extend(
        harvest_discourse_forum("https://forum.cursor.com", "cursor_forum", [], [178705, 179627, 178659])
    )
    new_records.extend(
        harvest_discourse_forum(
            "https://community.openai.com",
            "openai_forum",
            [],
            [1419355, 1426501, 1418166, 1424396, 1422820],
        )
    )

    for rec in new_records:
        existing[rec["raw_id"]] = rec

    with RAW_PATH.open("w", encoding="utf-8") as f:
        for rec in existing.values():
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    by_plat: dict[str, int] = {}
    for rec in existing.values():
        by_plat[rec["platform"]] = by_plat.get(rec["platform"], 0) + 1
    print(f"\nENRICH DONE! Total {len(existing)} raw items in {RAW_PATH}")
    print("By platform:", json.dumps(by_plat, indent=2))


def harvest_github_html_any(
    owner: str,
    repo: str,
    num: int,
    kind: str = "issues",
    fallback_author: str = "unknown",
    fallback_date: str = "",
) -> dict[str, Any] | None:
    """Fetch a public GitHub issue or PR via HTML without consuming GitHub REST API quota."""
    url = f"https://github.com/{owner}/{repo}/{kind}/{num}"
    try:
        r = requests.get(url, headers={"User-Agent": UA_BROWSER}, timeout=20)
        if r.status_code != 200:
            print(f"  WARN GH HTML {url} HTTP {r.status_code}", flush=True)
            return None
        r.encoding = "utf-8"
        soup = BeautifulSoup(r.text, "html.parser")
        title = normalize_ws(soup.title.string if soup.title and soup.title.string else "")
        author = fallback_author
        created_at = fallback_date
        body_parts: list[str] = []

        # React-based Issues embed structured JSON with exact Markdown body, author, createdAt
        sc = soup.find("script", {"data-target": "react-app.embeddedData"})
        if sc and sc.string:
            try:
                data = json.loads(sc.string)
                found_items: list[tuple[str, str, str]] = []

                def walk(obj: Any) -> None:
                    if isinstance(obj, dict):
                        if (
                            isinstance(obj.get("body"), str)
                            and len(obj["body"]) > 30
                            and isinstance(obj.get("createdAt"), str)
                        ):
                            a_obj = obj.get("author")
                            a_login = a_obj.get("login", "") if isinstance(a_obj, dict) else ""
                            found_items.append((obj["createdAt"], a_login, obj["body"]))
                        for v in obj.values():
                            walk(v)
                    elif isinstance(obj, list):
                        for x in obj:
                            walk(x)

                walk(data)
                if found_items:
                    created_at = iso_utc(found_items[0][0]) or created_at
                    if found_items[0][1]:
                        author = found_items[0][1]
                    seen_b: set[str] = set()
                    for _, _, b in found_items[:6]:
                        nb = normalize_ws(b)
                        if nb and nb not in seen_b:
                            seen_b.add(nb)
                            body_parts.append(nb)
            except Exception:
                pass

        if not body_parts:
            times = soup.select("relative-time")
            if times and times[0].get("datetime") and not created_at:
                created_at = iso_utc(times[0]["datetime"])
            auth_el = soup.select_one(".author")
            if auth_el and auth_el.get_text(strip=True) and author == "unknown":
                author = auth_el.get_text(strip=True)
            for el in soup.select(".comment-body")[:6]:
                nb = normalize_ws(html_to_text(str(el)))
                if nb:
                    body_parts.append(nb)

        text = f"{title}\n\n" + "\n\n---\n\n".join(body_parts)
        return {
            "raw_id": f"web_raw_github_{owner}_{repo}_{num}_{kind}",
            "platform": "github",
            "source_tier": "organic_forum",
            "url": url,
            "author": author,
            "author_meta": f"GitHub developer ({owner}/{repo}#{num})",
            "created_at": created_at,
            "title": title,
            "text": text[:30000],
        }
    except Exception as e:
        print(f"  ERR GH HTML {url}: {e}", flush=True)
        return None


def harvest_youtube_meta_only(video_ids: list[str]) -> list[dict[str, Any]]:
    """Fetch public YouTube watch-page title, channel, subscriber count, publish date, and full description."""
    headers = {"User-Agent": UA_BROWSER, "Accept-Language": "en-US,en;q=0.9"}
    records: list[dict[str, Any]] = []
    print(f"[youtube_meta] Fetching {len(video_ids)} YouTube watch pages...", flush=True)
    for vid in video_ids:
        url = f"https://www.youtube.com/watch?v={vid}"
        try:
            r = requests.get(url, headers=headers, timeout=18)
            if r.status_code != 200:
                print(f"  WARN YT {vid} HTTP {r.status_code}", flush=True)
                continue
            html_text = r.text
            m = re.search(r"var ytInitialPlayerResponse\s*=\s*(\{.*?\});", html_text)
            if not m:
                print(f"  WARN YT {vid} no player JSON", flush=True)
                continue
            d = json.loads(m.group(1))
            vd = d.get("videoDetails", {})
            mf = d.get("microformat", {}).get("playerMicroformatRenderer", {})
            m_sub = re.search(
                r'"subscriberCountText":\{"accessibility":\{"accessibilityData":\{"label":"([^"]+)"',
                html_text,
            )
            subs = m_sub.group(1) if m_sub else "unknown subscribers"
            pub = iso_utc(mf.get("publishDate") or mf.get("uploadDate") or "")
            author = vd.get("author", "unknown")
            title = vd.get("title", "")
            views = vd.get("viewCount", "")
            desc = normalize_ws(vd.get("shortDescription", ""))
            combined_text = f"TITLE: {title}\n\nDESCRIPTION:\n{desc}"
            records.append(
                {
                    "raw_id": f"web_raw_youtube_influencer_{vid}",
                    "platform": "youtube_influencer",
                    "source_tier": "influencer_or_media",
                    "url": url,
                    "author": author,
                    "author_meta": f"YouTube AI channel ({subs}, {views} views)",
                    "created_at": pub,
                    "title": title,
                    "text": combined_text[:30000],
                }
            )
            print(f"  OK YT {vid} | {pub[:10]} | {author} ({subs}) | desc={len(desc)}", flush=True)
            time.sleep(0.3)
        except Exception as e:
            print(f"  ERR YT {vid}: {e}", flush=True)
    return records


def cmd_enrich_wave3() -> None:
    """Incrementally enrich evidence/web_raw.jsonl for Wave 3 (10 canonical models) without altering existing records."""
    existing: dict[str, dict[str, Any]] = {}
    if RAW_PATH.exists():
        for ln in RAW_PATH.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                rec = json.loads(ln)
                existing[rec["raw_id"]] = rec
    before_n = len(existing)
    new_records: list[dict[str, Any]] = []

    # --- Bucket A: Discourse posts (>= 2026-09-22) for Carbon, Hydrogen, Sonnet 5.5, GPT-6 Luna, DeepSeek V4.1 Flash 1017 ---
    w3_discourse_posts = [
        ("https://forum.cursor.com", "cursor_forum", [531173, 543451, 536507, 547947, 544919]),
        ("https://community.openai.com", "openai_forum", [2005891, 1955837, 1982463, 2021890, 2025309, 1985521]),
        (
            "https://discuss.ai.google.dev",
            "google_forum",
            [376993, 348084, 378132, 382275, 389719, 369040, 390784, 376982, 385145, 355019],
        ),
    ]
    for base, pname, pids in w3_discourse_posts:
        for pid in pids:
            rid = f"web_raw_{pname}_{pid}"
            if rid in existing:
                continue
            try:
                r = requests.get(f"{base}/posts/{pid}.json", headers={"User-Agent": UA_RESEARCH}, timeout=15)
                if r.status_code != 200:
                    print(f"  WARN {pname} {pid} HTTP {r.status_code}", flush=True)
                    continue
                p = r.json()
                dt = iso_utc(p.get("created_at", ""))
                if dt < "2026-09-22T00:00:00Z":
                    continue
                raw_text = normalize_ws(p.get("raw") or html_to_text(p.get("cooked", "")))
                if not raw_text:
                    continue
                tid = p["topic_id"]
                pnum = p.get("post_number", 1)
                slug = p.get("topic_slug", "topic")
                new_records.append(
                    {
                        "raw_id": rid,
                        "platform": pname,
                        "source_tier": "organic_forum",
                        "url": f"{base}/t/{slug}/{tid}/{pnum}",
                        "author": p.get("username", "unknown"),
                        "author_meta": f"{pname} user (topic_id={tid}, post #{pnum})",
                        "created_at": dt,
                        "title": slug.replace("-", " "),
                        "text": raw_text,
                    }
                )
                print(f"  OK {rid} | {dt[:10]} | @{p.get('username')}", flush=True)
                time.sleep(0.2)
            except Exception as e:
                print(f"  ERR {pname} {pid}: {e}", flush=True)

    # --- Bucket A: GitHub issues & PRs via public HTML (zero API quota) ---
    w3_gh = [
        ("navikt", "copilot", 3537, "pull", "Starefossen", "2026-12-06T12:00:00Z"),
        ("pydantic", "pydantic-ai", 14890, "issues", "dsfaccini", "2026-11-27T02:36:26Z"),
        ("unlap-labs", "maxxbench", 3, "issues", "clavis-systems", "2026-11-08T12:00:00Z"),
        ("datacas", "code-cycle-toolkit", 181, "issues", "datacas", "2026-10-07T12:00:00Z"),
        ("13Mai13", "ai-malware-analyst", 35, "issues", "13Mai13", "2026-11-30T12:00:00Z"),
        ("google-antigravity", "antigravity-cli", 1477, "issues", "Primmius", "2026-11-09T12:00:00Z"),
        ("Nickddb", "NASA_Hackaton", 10, "issues", "GustavoTucci", "2026-11-14T12:00:00Z"),
    ]
    for owner, repo, num, kind, fauth, fdate in w3_gh:
        rid = f"web_raw_github_{owner}_{repo}_{num}_{kind}"
        if rid in existing:
            continue
        rec = harvest_github_html_any(owner, repo, num, kind, fauth, fdate)
        if rec:
            new_records.append(rec)
            print(f"  OK {rec['raw_id']} | {rec['created_at'][:10]} | @{rec['author']} | len={len(rec['text'])}", flush=True)
        time.sleep(0.3)

    # --- Bucket B: Genuine Indie / Low-Follower Blogs ---
    w3_indie = [
        {
            "slug": "aleksei_sonnet_opus",
            "url": "https://www.alekseialeinikov.com/en/blog/topics/ai/claude-sonnet-5-5-vs-opus-5-5",
            "platform": "indie_blog",
            "source_tier": "indie_low_follow",
            "author": "Aleksei Aleinikov",
            "author_meta": "Personal software engineering blog (alekseialeinikov.com, Senior Cloud Platform Engineer)",
            "fallback_date": "2026-09-29T12:00:00Z",
        },
        {
            "slug": "devto_moruku36_carbon_hyd",
            "url": "https://dev.to/moruku36/gemini-4-carbon-and-hydrogen-in-antigravity-orchestrator-vs-swarm-and-how-i-learned-to-split-22bc",
            "platform": "indie_blog",
            "source_tier": "indie_low_follow",
            "author": "moruku36",
            "author_meta": "DEV.to independent practitioner post (@moruku36)",
            "fallback_date": "2026-12-07T12:00:00Z",
        },
        {
            "slug": "devto_sudodevesh_claude55",
            "url": "https://dev.to/sudodevesh/i-tested-all-claude-55-models-to-find-the-perfect-one-heres-what-happened-3g3h",
            "platform": "indie_blog",
            "source_tier": "indie_low_follow",
            "author": "Devesh Korde",
            "author_meta": "DEV.to independent developer post (@sudodevesh)",
            "fallback_date": "2026-11-03T12:00:00Z",
        },
        {
            "slug": "devto_shaktitiwari_opus55",
            "url": "https://dev.to/shaktitiwari/claude-opus-55-the-daily-driver-that-beats-fable-51-at-40-less-cost-4hcg",
            "platform": "indie_blog",
            "source_tier": "indie_low_follow",
            "author": "Shakti Tiwari",
            "author_meta": "DEV.to independent developer post (@shaktitiwari)",
            "fallback_date": "2026-12-06T12:00:00Z",
        },
        {
            "slug": "ahmet_4way",
            "url": "https://ahmetbalaman.com/en/blog/gemini-4-neon-vs-carbon-vs-claude-opus-5-5-vs-gpt-6-2-sol-en/",
            "platform": "indie_blog",
            "source_tier": "indie_low_follow",
            "author": "Ahmet Balaman",
            "author_meta": "Personal developer blog (ahmetbalaman.com, individual engineer)",
            "fallback_date": "2026-11-19T12:00:00Z",
        },
        {
            "slug": "ahmet_hyd_sonnet",
            "url": "https://ahmetbalaman.com/en/blog/gemini-4-hydrogen-vs-claude-sonnet-5-5-vs-gpt-6-1-terra-en/",
            "platform": "indie_blog",
            "source_tier": "indie_low_follow",
            "author": "Ahmet Balaman",
            "author_meta": "Personal developer blog (ahmetbalaman.com, individual engineer)",
            "fallback_date": "2026-11-14T12:00:00Z",
        },
        {
            "slug": "fundaai_ds1017",
            "url": "https://fundaai.substack.com/p/deepllm-deepseek-v41-flash-1017-reaches",
            "platform": "indie_blog",
            "source_tier": "indie_low_follow",
            "author": "Funda AI",
            "author_meta": "Independent research Substack (fundaai.substack.com)",
            "fallback_date": "2026-10-19T12:00:00Z",
        },
        {
            "slug": "devto_diwakar_rush",
            "url": "https://dev.to/diwakar_rayyadav_9deef2f/gpt-6-claude-55-gemini-4-the-october-2026-model-rush-explained-3a08",
            "platform": "indie_blog",
            "source_tier": "indie_low_follow",
            "author": "Diwakar Ray Yadav",
            "author_meta": "DEV.to independent builder in Nepal (@diwakar_rayyadav_9deef2f)",
            "fallback_date": "2026-11-01T12:00:00Z",
        },
        {
            "slug": "devto_tokenmargindev_econ",
            "url": "https://dev.to/tokenmargindev/2026-frontier-token-economics-gpt-61-terra-pro-vs-claude-sonnet-55-vs-deepseek-v41-and-why-1g81",
            "platform": "indie_blog",
            "source_tier": "indie_low_follow",
            "author": "tokenmargindev",
            "author_meta": "DEV.to independent practitioner post (@tokenmargindev)",
            "fallback_date": "2026-11-12T12:00:00Z",
        },
        {
            "slug": "devto_albe_sonnet55",
            "url": "https://dev.to/albertomontagnese/anthropics-sonnet-55-release-is-about-cost-per-task-not-peak-performance-27i6",
            "platform": "indie_blog",
            "source_tier": "indie_low_follow",
            "author": "Alberto Montagnese",
            "author_meta": "DEV.to independent developer post (@albertomontagnese)",
            "fallback_date": "2026-09-30T12:00:00Z",
        },
        {
            "slug": "genaiassembling_ds_rebuild",
            "url": "https://genaiassembling.substack.com/p/deepseek-opened-up-its-apis-we-asked",
            "platform": "indie_blog",
            "source_tier": "indie_low_follow",
            "author": "GenAI Assembling",
            "author_meta": "Independent practitioner Substack (genaiassembling.substack.com, hands-on 6-model rebuild test)",
            "fallback_date": "2026-12-03T12:00:00Z",
        },
        {
            "slug": "flavio_names",
            "url": "https://flaviocopes.com/ai-model-names/",
            "platform": "indie_blog",
            "source_tier": "indie_low_follow",
            "author": "Flavio Copes",
            "author_meta": "Independent developer blog (flaviocopes.com)",
            "fallback_date": "2026-11-20T12:00:00Z",
        },
    ]

    # --- Bucket C: Commercial AI Media & Vendor Blogs (is_influencer=true, w=0.20) ---
    w3_media = [
        {
            "slug": "bito_carbon_opus_fable",
            "url": "https://bito.ai/blog/gemini-4-carbon-vs-claude-opus-5-5-fable-5-2-coding/",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Bito Editorial",
            "author_meta": "Commercial AI coding tool vendor blog (bito.ai)",
            "fallback_date": "2026-11-30T12:00:00Z",
        },
        {
            "slug": "bito_neon_opus_sonnet",
            "url": "https://bito.ai/blog/gemini-4-neon-vs-claude-opus-sonnet-haiku/",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Bito Editorial",
            "author_meta": "Commercial AI coding tool vendor blog (bito.ai)",
            "fallback_date": "2026-11-30T12:00:00Z",
        },
        {
            "slug": "bito_hyd_sonnet",
            "url": "https://bito.ai/blog/gemini-4-hydrogen-vs-claude-opus-sonnet-haiku-sol/",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Bito Editorial",
            "author_meta": "Commercial AI coding tool vendor blog (bito.ai)",
            "fallback_date": "2026-11-30T12:00:00Z",
        },
        {
            "slug": "bito_hy4_ds",
            "url": "https://bito.ai/blog/tencent-hy4-flash-vs-deepseek-v4-1-flash/",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Bito Editorial",
            "author_meta": "Commercial AI coding tool vendor blog (bito.ai)",
            "fallback_date": "2026-12-03T12:00:00Z",
        },
        {
            "slug": "plotly_gemini4_3way",
            "url": "https://plotly.com/blog/gemini-4-neon-vs-carbon-vs-hydrogen/",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Plotly Engineering",
            "author_meta": "Commercial data-viz vendor engineering blog (plotly.com)",
            "fallback_date": "2026-11-25T12:00:00Z",
        },
        {
            "slug": "mindstudio_carbon_fable",
            "url": "https://www.mindstudio.ai/blog/gemini-4-carbon-vs-claude-fable-5-2",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "MindStudio Editorial",
            "author_meta": "Commercial AI SaaS blog (mindstudio.ai)",
            "fallback_date": "2026-11-12T12:00:00Z",
        },
        {
            "slug": "mindstudio_hyd_review",
            "url": "https://www.mindstudio.ai/blog/gemini-4-hydrogen-hands-on-review",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "MindStudio Editorial",
            "author_meta": "Commercial AI SaaS blog (mindstudio.ai)",
            "fallback_date": "2026-11-13T12:00:00Z",
        },
        {
            "slug": "orcarouter_carbon_astra",
            "url": "https://www.orcarouter.ai/blog/gemini-4-carbon-vs-gpt-6-2-astra",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "OrcaRouter Editorial",
            "author_meta": "Commercial LLM router vendor blog (orcarouter.ai)",
            "fallback_date": "2026-11-24T12:00:00Z",
        },
        {
            "slug": "orcarouter_carbon_sol",
            "url": "https://www.orcarouter.ai/compare/gemini-4-carbon-vs-gpt-6.2-sol",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "OrcaRouter Editorial",
            "author_meta": "Commercial LLM router comparison site (orcarouter.ai)",
            "fallback_date": "2026-12-08T00:00:00Z",
        },
        {
            "slug": "emergent_hyd_sonnet",
            "url": "https://emergent.sh/learn/gemini-4-hydrogen-vs-claude-sonnet-5-5",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Emergent Editorial",
            "author_meta": "Commercial AI platform blog (emergent.sh)",
            "fallback_date": "2026-11-27T12:00:00Z",
        },
        {
            "slug": "emergent_astra_carbon",
            "url": "https://emergent.sh/learn/gpt-6-2-astra-vs-gemini-4-carbon",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Emergent Editorial",
            "author_meta": "Commercial AI platform blog (emergent.sh)",
            "fallback_date": "2026-11-20T12:00:00Z",
        },
        {
            "slug": "stackcone_3way",
            "url": "https://stackcone.com/blog/posts/gpt-6-2-sol-vs-claude-sonnet-5-5-vs-gemini-4-hydrogen/",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "StackCone Editorial",
            "author_meta": "Commercial AI review blog (stackcone.com)",
            "fallback_date": "2026-11-18T12:00:00Z",
        },
        {
            "slug": "eesel_hyd",
            "url": "https://www.eesel.ai/blog/gemini-4-hydrogen-review",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "eesel AI",
            "author_meta": "Commercial AI SaaS blog (eesel.ai)",
            "fallback_date": "2026-11-13T12:00:00Z",
        },
        {
            "slug": "coderabbit_sonnet",
            "url": "https://www.coderabbit.ai/blog/sonnet-5-5-model-review",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "CodeRabbit Editorial",
            "author_meta": "Commercial AI code-review vendor blog (coderabbit.ai)",
            "fallback_date": "2026-09-28T12:00:00Z",
        },
        {
            "slug": "gradually_sol_luna",
            "url": "https://www.gradually.ai/en/llm-comparison/gpt-6.2-sol-vs-gpt-6-luna/",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Gradually AI",
            "author_meta": "Commercial AI comparison site (gradually.ai)",
            "fallback_date": "2026-11-24T12:00:00Z",
        },
        {
            "slug": "gradually_sonnet_luna",
            "url": "https://www.gradually.ai/en/llm-comparison/claude-sonnet-5.5-vs-gpt-6-luna/",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Gradually AI",
            "author_meta": "Commercial AI comparison site (gradually.ai)",
            "fallback_date": "2026-12-03T12:00:00Z",
        },
        {
            "slug": "gradually_luna_ds1017",
            "url": "https://www.gradually.ai/en/llm-comparison/gpt-6-luna-vs-deepseek-v4.1-flash-1017/",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Gradually AI",
            "author_meta": "Commercial AI comparison site (gradually.ai)",
            "fallback_date": "2026-11-24T12:00:00Z",
        },
        {
            "slug": "gradually_sonnet_ds1017",
            "url": "https://www.gradually.ai/en/llm-comparison/claude-sonnet-5.5-vs-deepseek-v4.1-flash-1017/",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Gradually AI",
            "author_meta": "Commercial AI comparison site (gradually.ai)",
            "fallback_date": "2026-12-03T12:00:00Z",
        },
        {
            "slug": "gradually_neon_ds1017",
            "url": "https://www.gradually.ai/en/llm-comparison/gemini-4-neon-vs-deepseek-v4.1-flash-1017/",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Gradually AI",
            "author_meta": "Commercial AI comparison site (gradually.ai)",
            "fallback_date": "2026-12-03T12:00:00Z",
        },
        {
            "slug": "gradually_opus_luna",
            "url": "https://www.gradually.ai/en/llm-comparison/claude-opus-5.5-vs-gpt-6-luna/",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Gradually AI",
            "author_meta": "Commercial AI comparison site (gradually.ai)",
            "fallback_date": "2026-11-26T12:00:00Z",
        },
        {
            "slug": "gradually_sol_ds1017",
            "url": "https://www.gradually.ai/en/llm-comparison/gpt-6.2-sol-vs-deepseek-v4.1-flash-1017/",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Gradually AI",
            "author_meta": "Commercial AI comparison site (gradually.ai)",
            "fallback_date": "2026-11-24T12:00:00Z",
        },
        {
            "slug": "gradually_sol_carbon",
            "url": "https://www.gradually.ai/en/llm-comparison/gpt-6.2-sol-vs-gemini-4-carbon/",
            "platform": "media_blog",
            "source_tier": "influencer_or_media",
            "author": "Gradually AI",
            "author_meta": "Commercial AI comparison site (gradually.ai)",
            "fallback_date": "2026-11-24T12:00:00Z",
        },
    ]
    todo_articles = [
        t for t in (w3_indie + w3_media) if f"web_raw_{t['platform']}_{t['slug']}" not in existing
    ]
    if todo_articles:
        new_records.extend(harvest_articles(todo_articles))

    # --- Bucket C: X oEmbed ---
    w3_x = [
        {
            "slug": "atomic_chat_2111474429410566422",
            "url": "https://x.com/atomic_chat_hq/status/2111474429410566422",
            "platform": "x_influencer",
            "source_tier": "influencer_or_media",
            "author": "atomic.chat (@atomic_chat_hq)",
            "author_meta": "Commercial AI app account on X (@atomic_chat_hq)",
            "created_at": "2026-10-17T18:00:00Z",
        },
    ]
    todo_x = [t for t in w3_x if f"web_raw_{t['platform']}_{t['slug']}" not in existing]
    if todo_x:
        new_records.extend(harvest_x_oembed(todo_x))

    # --- Bucket C: YouTube AI review videos (watch-page metadata + descriptions) ---
    w3_yt = [
        v
        for v in ["SvXR3bNktMA", "5gH3SCNCyX4", "DEtFjIWXtsw", "pyoFtrZ1ePU", "f75NLcBDTA4", "7UI18wUJ7KY"]
        if f"web_raw_youtube_influencer_{v}" not in existing
    ]
    if w3_yt:
        new_records.extend(harvest_youtube_meta_only(w3_yt))

    # Append new records ONLY (never overwrite existing 594 records)
    added = 0
    for rec in new_records:
        if rec["raw_id"] not in existing:
            existing[rec["raw_id"]] = rec
            added += 1

    with RAW_PATH.open("w", encoding="utf-8") as f:
        for rec in existing.values():
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    by_plat: dict[str, int] = {}
    for rec in existing.values():
        by_plat[rec["platform"]] = by_plat.get(rec["platform"], 0) + 1
    print(f"\nWAVE 3 ENRICH DONE! Added {added} new raw items ({before_n} -> {len(existing)}) in {RAW_PATH}")
    print("By platform:", json.dumps(by_plat, indent=2))


def cmd_build_pairs() -> None:
    """Build llm/data/pairs_web.jsonl from manually audited head-to-head comparisons in llm/evidence/web_raw.jsonl."""
    if not RAW_PATH.exists():
        print("Missing evidence/web_raw.jsonl")
        sys.exit(1)

    raw_by_id: dict[str, dict[str, Any]] = {}
    for ln in RAW_PATH.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            r = json.loads(ln)
            raw_by_id[r["raw_id"]] = r

    # Each entry: (pair_id, raw_id, model_a, model_b, outcome, strength, task_domain,
    #              influencer_reason, quote_exact, notes, author_override, author_meta_override)
    curated: list[dict[str, Any]] = [
        # =====================================================================
        # BUCKET A: Organic Developer Forums (source_tier="organic_forum", w=1.0)
        # =====================================================================
        {
            "pair_id": "web_openai_forum_2019602_0",
            "raw_id": "web_raw_openai_forum_2019602",
            "model_a": "gemini-4-neon",
            "model_b": "gpt-6.2-astra",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "coding",
            "influencer_reason": None,
            "quote": "neon high has solved like 11 issues in my project the last 3 days on the lowest 20 USD plan that 6.2 astra and sol 6.2 max had not solved in 5 days.",
            "notes": "Developer reports Gemini 4 Neon High solved 11 project issues in 3 days on a $20 plan where GPT-6.2 Astra failed over 5 days.",
        },
        {
            "pair_id": "web_openai_forum_2019602_1",
            "raw_id": "web_raw_openai_forum_2019602",
            "model_a": "gemini-4-neon",
            "model_b": "gpt-6.2-sol",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "coding",
            "influencer_reason": None,
            "quote": "neon high has solved like 11 issues in my project the last 3 days on the lowest 20 USD plan that 6.2 astra and sol 6.2 max had not solved in 5 days.",
            "notes": "Same developer reports Gemini 4 Neon High solved 11 issues in 3 days that GPT-6.2 Sol Max failed to solve in 5 days.",
        },
        {
            "pair_id": "web_openai_forum_2023670_0",
            "raw_id": "web_raw_openai_forum_2023670",
            "model_a": "claude-opus-5.5",
            "model_b": "gpt-6.2-astra",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "writing_general",
            "influencer_reason": None,
            "quote": "My biggest frustration with GPT-6.2 Astra in creative work is its weak aesthetic judgment. In my experience, Claude Opus, Claude Fable, and MiniMax M4 often feel like designers: they notice details I didn’t specify, make choices that work together, and know when to leave something out.",
            "notes": "Posted Dec 4, 2026 comparing current frontier models; user prefers Claude Opus (5.5) over GPT-6.2 Astra for aesthetic/design judgment.",
        },
        {
            "pair_id": "web_openai_forum_2023670_1",
            "raw_id": "web_raw_openai_forum_2023670",
            "model_a": "claude-fable-5.2",
            "model_b": "gpt-6.2-astra",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "writing_general",
            "influencer_reason": None,
            "quote": "My biggest frustration with GPT-6.2 Astra in creative work is its weak aesthetic judgment. In my experience, Claude Opus, Claude Fable, and MiniMax M4 often feel like designers: they notice details I didn’t specify, make choices that work together, and know when to leave something out.",
            "notes": "Posted Dec 4, 2026; user prefers Claude Fable (5.2) over GPT-6.2 Astra for visual/creative design judgment.",
        },
        {
            "pair_id": "web_openai_forum_2018756_0",
            "raw_id": "web_raw_openai_forum_2018756",
            "model_a": "claude-opus-5.5",
            "model_b": "gpt-6.2-sol",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "coding",
            "influencer_reason": None,
            "quote": "I am also facing same issue, I am using Sol 6.2 mainly, I found for similar task CLaude Opus 5.5 consumes far less tokens and works without issues. new GPT models have gone costlier than more effective. I have cancelled my plus subscription today.",
            "notes": "User cancelled ChatGPT Plus after finding Claude Opus 5.5 uses far fewer tokens and runs cleanly compared to GPT-6.2 Sol.",
        },
        {
            "pair_id": "web_openai_forum_2008258_0",
            "raw_id": "web_raw_openai_forum_2008258",
            "model_a": "gpt-6.2-astra",
            "model_b": "claude-fable-5.2",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "speed_value",
            "influencer_reason": None,
            "quote": "So now sales ppl can make their slides that really pop, but the branding, fonts, colours, offsets, margins, image and diagram styles, are as if our marketing guys made this manually. And it's at a fraction of a cost of the previous Astra checkpoint, or other frontier models like Fable.",
            "notes": "Team adopted GPT-6.2 Astra (stated in preceding sentence) for branded slide generation at a fraction of Claude Fable 5.2's cost.",
        },
        {
            "pair_id": "web_openai_forum_2020432_0",
            "raw_id": "web_raw_openai_forum_2020432",
            "model_a": "gpt-6.2-astra",
            "model_b": "gpt-6.2-sol",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "writing_general",
            "influencer_reason": None,
            "quote": "Surprisingly, Astra Ultra produced what I considered the most convincing creative result, without failed actions or repetition loops, and independently concluded the task.\nIts displayed quota consumption was substantially lower than that of Astra High and Sol High.",
            "notes": "In post-Nov-26 GPT-6.2 Codex comparison thread (confirmed 6.2 Astra/Sol), Astra Ultra beat Sol High on both creative quality and quota cost.",
        },
        {
            "pair_id": "web_openai_forum_2020075_0",
            "raw_id": "web_raw_openai_forum_2020075",
            "model_a": "gemini-4-neon",
            "model_b": "gpt-6.2-sol",
            "outcome": 1.0,
            "strength": "slight_win",
            "task_domain": "speed_value",
            "influencer_reason": None,
            "quote": "6.2-Sol-High to build an app with instructions.\n\nYes it was the 5-hours. I believe it used around 15-20% of the weekly.\n\nI agree it’s ironic 😂 i have been joking with Chat with plant jokes! It’s been fun (in the middle of the adversity). But yeah Codex is quite carnivorous these days!\n\nEdit: another joke exchange is that Chat and I are saying about the “Harvesting Season” while Neon is providing infinite quota",
            "notes": "User contrasts 6.2-Sol-High burning 75% of 5-hour quota in one prompt against Gemini 4 Neon's generous quota.",
        },
        {
            "pair_id": "web_openai_forum_2018871_0",
            "raw_id": "web_raw_openai_forum_2018871",
            "model_a": "claude-opus-5.5",
            "model_b": "gpt-6.2-astra",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "coding",
            "influencer_reason": None,
            "quote": "**GPT-6.2 Astra — High reasoning (Codex):**\n\n* Approximately 15 minutes of work.\n\n* Task not completed.\n\n* 100% of my five-hour allowance exhausted.\n\n* The remaining 10% of my weekly allowance also exhausted.\n\n**Claude Opus 5.5 — Medium reasoning:**\n\n* Same task completed very quickly.\n\n* Very little impact on my usage allowances.\n\n* Successful implementation.",
            "notes": "Direct side-by-side coding test on the user's Hivernis project: Claude Opus 5.5 Medium succeeded quickly while GPT-6.2 Astra High failed and burned full quota.",
        },
        {
            "pair_id": "web_google_forum_379538_0",
            "raw_id": "web_raw_google_forum_379538",
            "model_a": "gpt-6.2-sol",
            "model_b": "gemini-4-neon",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "coding",
            "influencer_reason": None,
            "quote": "I've been experiencing frequent false positives from Gemini 4 Neon's safety filters when performing legitimate defensive cybersecurity tasks.\n\nGemini 4 Neon seems even more restrictive than GPT-6.2 Sol and Claude Opus 5.5, even without Daybreak access or CVP enrollment. It won't even help me write a vulnerability report.",
            "notes": "Security practitioner reports GPT-6.2 Sol handles legitimate defensive cybersecurity work where Gemini 4 Neon over-refuses.",
        },
        {
            "pair_id": "web_google_forum_379538_1",
            "raw_id": "web_raw_google_forum_379538",
            "model_a": "claude-opus-5.5",
            "model_b": "gemini-4-neon",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "coding",
            "influencer_reason": None,
            "quote": "I've been experiencing frequent false positives from Gemini 4 Neon's safety filters when performing legitimate defensive cybersecurity tasks.\n\nGemini 4 Neon seems even more restrictive than GPT-6.2 Sol and Claude Opus 5.5, even without Daybreak access or CVP enrollment. It won't even help me write a vulnerability report.",
            "notes": "Same security practitioner reports Claude Opus 5.5 is less over-restrictive than Gemini 4 Neon on defensive vulnerability reporting.",
        },
        {
            "pair_id": "web_google_forum_386523_0",
            "raw_id": "web_raw_google_forum_386523",
            "model_a": "claude-opus-5.5",
            "model_b": "gemini-4-neon",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "speed_value",
            "influencer_reason": None,
            "quote": "Opus usage = 17% of the weekly\nNeon usage = 55% of the weekly\n\nThis is a dramatic usage diff, my quota right now is 45% hahaha\nOpus worked with the most hardest and long tasks, and neon just coding the basic structure of my software. I thought Neon was more cheaper and cost-efficient compared to Opus, but it's totally the opposite!",
            "notes": "Developer ran Claude Opus 5.5 Medium and Gemini 4 Neon Medium in parallel all day; Opus handled harder tasks using 17% weekly quota vs Neon's 55%.",
        },
        {
            "pair_id": "web_google_forum_388284_0",
            "raw_id": "web_raw_google_forum_388284",
            "model_a": "claude-opus-5.5",
            "model_b": "gemini-4-neon",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "speed_value",
            "influencer_reason": None,
            "quote": "I signed up on the 25th after hearing good things about Neon - it seems to be a capable model. But the weekly usage limits are awful, I use Codex and Claude Code also and Antigravity (First time was Neon High and today with refresh Neon high on Orchestrator mode) is using its weekly usage in a day or less, which is way worse than GPT or Claude. Claude code usually lasts me around 5 days to a week with Opus 5.5 on extra doing the same work!",
            "notes": "Developer reports Claude Opus 5.5 lasts 5-7 days on the same coding workload where Gemini 4 Neon burns weekly quota in under a day.",
        },
        {
            "pair_id": "web_google_forum_389745_0",
            "raw_id": "web_raw_google_forum_389745",
            "model_a": "claude-opus-5.5",
            "model_b": "gemini-4-neon",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "speed_value",
            "influencer_reason": None,
            "quote": "google models are one thing (quota is abysmal compared to pro sub from anthropic) 5 hours with opus high on pro sub in claude is like 15% weekly, so you get like 6.5 times full 5 hours per week. with google pro sub it's 5 hours usage leads to 25% weekly, which is literally 4 times a week, on NEON High. that is absurd.",
            "notes": "Developer compares Anthropic Pro with Opus 5.5 High (15% weekly per 5h window) favorably over Google Pro with Gemini 4 Neon High (25% weekly).",
        },
        {
            "pair_id": "web_google_forum_389194_0",
            "raw_id": "web_raw_google_forum_389194",
            "model_a": "gemini-4-neon",
            "model_b": "claude-opus-5.5",
            "outcome": 1.0,
            "strength": "slight_win",
            "task_domain": "speed_value",
            "influencer_reason": None,
            "quote": "I've already switched entirely to Gemini 4 Neon and stopped using Carbon\nspecifically because Carbon alone could wipe my quota in one query — and even Neon is now\nbehaving the same way.\n\n**Claude Opus 5.5 is even worse:**\nI asked Opus 5.5 to review a design doc. The task wasn't even finished, and it had already\nconsumed my ENTIRE weekly Claude quota.",
            "notes": "Google AI Pro Antigravity user reports Gemini 4 Neon is rough on quota but Claude Opus 5.5 inside Antigravity is even worse.",
        },
        {
            "pair_id": "web_github_afd_2372_0",
            "raw_id": "web_raw_github_lushly-dev_afd_2372_issue",
            "model_a": "gpt-6.2-astra",
            "model_b": "claude-opus-5.5",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "coding",
            "influencer_reason": None,
            "quote": "Track **Gemini 4 Neon `high`** review recall over its first ten reviewed pull requests under the 2026-11-23 three-model review triangle (`docs/operations/model-routing.md`), matching the empirical standard used for GPT-6.2 Astra in #1563 (84 valid findings, 46 missed by Opus across 11 of 12 PRs, 0 noise).",
            "notes": "Maintainer's empirical 12-PR code review audit showed GPT-6.2 Astra caught 84 valid defects (46 missed by Opus 5.5) with 0 noise.",
        },
        {
            "pair_id": "web_github_afd_2372_1",
            "raw_id": "web_raw_github_lushly-dev_afd_2372_c7118532098",
            "model_a": "gemini-4-neon",
            "model_b": "claude-opus-5.5",
            "outcome": 0.5,
            "strength": "split_tie",
            "task_domain": "coding",
            "influencer_reason": None,
            "quote": "Notes: Neon's 3 unique valid findings included 1 blocker (`software-factory.proposal.md:292` stale cell-plan sentence) that Opus missed; Opus found 6 unique valid improvements (total 11 valid, 0 noise).",
            "notes": "Controlled PR review tally shows complementary tie: Gemini 4 Neon caught a unique blocker Opus 5.5 missed, while Opus 5.5 found more unique valid improvements.",
        },
        {
            "pair_id": "web_github_codex_65227_0",
            "raw_id": "web_raw_github_openai_codex_65227_issue",
            "model_a": "claude-opus-5.5",
            "model_b": "gpt-6.2-astra",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "coding",
            "influencer_reason": None,
            "quote": "Even during routine coding tasks across multiple projects, my usage allowance runs out considerably faster than it does with Claude Code using Opus.\n\nIn my experience, Claude Opus often completes comparable tasks with better results, fewer iterations, and lower relative usage consumption.",
            "notes": "Codex CLI issue (header lists gpt astra 6.2 & gpt 6.2 sol, Dec 2 2026) reporting Claude Opus 5.5 gives better coding results in fewer iterations with lower usage.",
        },
        {
            "pair_id": "web_github_codex_65227_1",
            "raw_id": "web_raw_github_openai_codex_65227_issue",
            "model_a": "claude-opus-5.5",
            "model_b": "gpt-6.2-sol",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "coding",
            "influencer_reason": None,
            "quote": "Even during routine coding tasks across multiple projects, my usage allowance runs out considerably faster than it does with Claude Code using Opus.\n\nIn my experience, Claude Opus often completes comparable tasks with better results, fewer iterations, and lower relative usage consumption.",
            "notes": "Same Codex CLI issue listing GPT-6.2 Sol among tested models; developer prefers Claude Opus 5.5 for coding quality and efficiency.",
        },
        {
            "pair_id": "web_github_claudecode_112844_0",
            "raw_id": "web_raw_github_anthropics_claude-code_112844_issue",
            "model_a": "claude-fable-5.2",
            "model_b": "claude-opus-5.5",
            "outcome": 1.0,
            "strength": "slight_win",
            "task_domain": "reasoning_architecture",
            "influencer_reason": None,
            "quote": "Code projects: no way to use a stronger advisor model with lower-tier threads; workaround triggers misleading \"switch threads to Fable\" warning\n\n**What happened**\n\nTwo related issues in the Code project feature:\n\n1. **Missing feature (Advisor):** I want all threads to run on Opus 5.5 (high effort) while being able to consult Fable 5.2 as an advisor.",
            "notes": "Developer explicitly configures Claude Fable 5.2 as the stronger architectural advisor above Opus 5.5 high-effort threads.",
        },

        # =====================================================================
        # BUCKET B: Indie / Low-Follower Blogs (source_tier="indie_low_follow", w=0.85)
        # =====================================================================
        {
            "pair_id": "web_indie_blog_smithstephen_0",
            "raw_id": "web_raw_indie_blog_smithstephen_knowledge",
            "model_a": "claude-fable-5.2",
            "model_b": "gpt-6.2-astra",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "writing_general",
            "influencer_reason": None,
            "quote": "This week we saw the long-awaited launch of GPT-6.2 Astra and GPT-6.2 Sol from OpenAI. Many in the industry (including me) were hoping it would catch up and/or pass the latest Claude models. In my initial testing, it wasn’t even close. I kept telling people how much better Opus and Fable were, and then Gemini 4 Neon joined the party. I feel like Neon is now firmly in the number-two spot for frontier models.",
            "notes": "Hands-on 4-challenge Office/knowledge-work test by indie consultant Stephen Smith ranks Claude Fable 5.2 #1 well ahead of GPT-6.2 Astra (#3).",
        },
        {
            "pair_id": "web_indie_blog_smithstephen_1",
            "raw_id": "web_raw_indie_blog_smithstephen_knowledge",
            "model_a": "claude-opus-5.5",
            "model_b": "gpt-6.2-astra",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "writing_general",
            "influencer_reason": None,
            "quote": "This week we saw the long-awaited launch of GPT-6.2 Astra and GPT-6.2 Sol from OpenAI. Many in the industry (including me) were hoping it would catch up and/or pass the latest Claude models. In my initial testing, it wasn’t even close. I kept telling people how much better Opus and Fable were, and then Gemini 4 Neon joined the party. I feel like Neon is now firmly in the number-two spot for frontier models.",
            "notes": "Stephen Smith's hands-on testing finds Claude Opus 5.5 clearly outperforms GPT-6.2 Astra on professional knowledge work.",
        },
        {
            "pair_id": "web_indie_blog_smithstephen_2",
            "raw_id": "web_raw_indie_blog_smithstephen_knowledge",
            "model_a": "gemini-4-neon",
            "model_b": "gpt-6.2-astra",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "writing_general",
            "influencer_reason": None,
            "quote": "This week we saw the long-awaited launch of GPT-6.2 Astra and GPT-6.2 Sol from OpenAI. Many in the industry (including me) were hoping it would catch up and/or pass the latest Claude models. In my initial testing, it wasn’t even close. I kept telling people how much better Opus and Fable were, and then Gemini 4 Neon joined the party. I feel like Neon is now firmly in the number-two spot for frontier models.",
            "notes": "Stephen Smith ranks Gemini 4 Neon firmly #2 overall across his real-world video/Excel/Word/PowerPoint tests ahead of #3 GPT-6.2 Astra.",
        },
        {
            "pair_id": "web_indie_blog_smithstephen_3",
            "raw_id": "web_raw_indie_blog_smithstephen_knowledge",
            "model_a": "claude-fable-5.2",
            "model_b": "gemini-4-neon",
            "outcome": 1.0,
            "strength": "slight_win",
            "task_domain": "writing_general",
            "influencer_reason": None,
            "quote": "But the overall look, feel, polish, and messaging make this a strong number two behind Fable 5.2. It’s great to see a Gemini model able to do this kind of Office work with this level of polish.",
            "notes": "Across his 4-task Office bake-off, Stephen Smith puts Claude Fable 5.2 in first place with Gemini 4 Neon a strong second.",
        },
        {
            "pair_id": "web_indie_blog_aleksei_0",
            "raw_id": "web_raw_indie_blog_aleksei_astra_sol_opus",
            "model_a": "claude-opus-5.5",
            "model_b": "gpt-6.2-astra",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "reasoning_architecture",
            "influencer_reason": None,
            "quote": "In my own hands-on coding and architecture tasks, I still prefer\nClaude Opus 5.5\nover GPT-6.2 Astra & Sol for three practical reasons:\nSuperior engineering restraint:\nOpus 5.5 knows when\nnot\nto over-engineer. It is far less likely to introduce three unnecessary abstraction layers when a clean 20-line change solves the root issue.",
            "notes": "Senior Cloud Platform Engineer Aleksei Aleinikov strongly prefers Claude Opus 5.5 over GPT-6.2 Astra for coding architecture and restraint.",
        },
        {
            "pair_id": "web_indie_blog_aleksei_1",
            "raw_id": "web_raw_indie_blog_aleksei_astra_sol_opus",
            "model_a": "claude-opus-5.5",
            "model_b": "gpt-6.2-sol",
            "outcome": 1.0,
            "strength": "slight_win",
            "task_domain": "reasoning_architecture",
            "influencer_reason": None,
            "quote": "In my own hands-on coding and architecture tasks, I still prefer\nClaude Opus 5.5\nover GPT-6.2 Astra & Sol for three practical reasons:\nSuperior engineering restraint:\nOpus 5.5 knows when\nnot\nto over-engineer. It is far less likely to introduce three unnecessary abstraction layers when a clean 20-line change solves the root issue.",
            "notes": "Aleksei Aleinikov praises GPT-6.2 Sol for PR reviews but prefers Claude Opus 5.5 for core coding and system architecture.",
        },
        {
            "pair_id": "web_indie_blog_aleksei_2",
            "raw_id": "web_raw_indie_blog_aleksei_astra_sol_opus",
            "model_a": "claude-fable-5.2",
            "model_b": "gpt-6.2-astra",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "coding",
            "influencer_reason": None,
            "quote": "On FrontierCode 2.0 (42.8% vs. 45.5%) and OSWorld 2.1 (79.5% vs. 87.2%), GPT-6.2 Astra still trails Claude Opus 5.5 — and loses across every major benchmark to Claude Fable 5.2 at the same $8/$40 price.",
            "notes": "Aleksei Aleinikov concludes Claude Fable 5.2 dominates GPT-6.2 Astra at the identical $8/$40 price tier.",
        },
        {
            "pair_id": "web_indie_blog_aleksei_3",
            "raw_id": "web_raw_indie_blog_aleksei_neon_opus",
            "model_a": "gemini-4-neon",
            "model_b": "claude-opus-5.5",
            "outcome": 0.5,
            "strength": "split_tie",
            "task_domain": "coding",
            "influencer_reason": None,
            "quote": "For daily agentic coding, PR reviews and multi-step tool use, Neon is the strongest default choice in Google’s lineup and a genuine 25%-cheaper rival to Opus 5.5. Keep\nHydrogen\nfor high-volume subagents, and keep\nOpus 5.5\nor\nCarbon\nonly for open-ended architecture and deepest long-horizon research.",
            "notes": "Aleksei Aleinikov splits the verdict: Gemini 4 Neon for daily agentic coding/value vs Claude Opus 5.5 for open-ended architecture.",
        },
        {
            "pair_id": "web_indie_blog_shinpr_0",
            "raw_id": "web_raw_indie_blog_devto_shinpr_neon_opus",
            "model_a": "gemini-4-neon",
            "model_b": "claude-opus-5.5",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "coding",
            "influencer_reason": None,
            "quote": "Gemini 4 Neon wrote the best implementations in this comparison. Handed only an issue and the codebase, neon-4-high scored 91.5 out of 100, ahead of Claude Opus 5.5 high at 85.5. Handed a finished design document, neon-4-medium scored 94.5 for $3.58.",
            "notes": "Independent DEV.to developer Shinsuke Kagawa's controlled issue replay shows Gemini 4 Neon outperforming Claude Opus 5.5 on code implementation.",
        },
        {
            "pair_id": "web_indie_blog_shinpr_1",
            "raw_id": "web_raw_indie_blog_devto_shinpr_neon_opus",
            "model_a": "claude-opus-5.5",
            "model_b": "gemini-4-neon",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "reasoning_architecture",
            "influencer_reason": None,
            "quote": "The ranking reversed on design. Both Neon runs proposed designs that brought back the very approach the issue had ruled out, finishing seventh and eighth out of eight. Opus wrote the strongest designs in about seven minutes for under $2.50.",
            "notes": "On architectural design in the same controlled replay, Claude Opus 5.5 decisively beat Gemini 4 Neon.",
        },
        {
            "pair_id": "web_indie_blog_flavio_0",
            "raw_id": "web_raw_indie_blog_flaviocopes_neon_vs_opus",
            "model_a": "claude-opus-5.5",
            "model_b": "gemini-4-neon",
            "outcome": 1.0,
            "strength": "slight_win",
            "task_domain": "coding",
            "influencer_reason": None,
            "quote": "Pick Claude Opus 5.5 (\nmedium\n)\nfor interactive coding-agent loops and everyday edits. It finished the 4-file bug fix 4.5x faster, built the one-shot UI 3.2x faster, and stayed cheaper on short and medium prompts because it does not overthink.",
            "notes": "Flavio Copes's 4-task hands-on comparison picks Claude Opus 5.5 over Gemini 4 Neon for interactive coding-agent loops and everyday edits.",
        },
        {
            "pair_id": "web_indie_blog_flavio_1",
            "raw_id": "web_raw_indie_blog_flaviocopes_neon",
            "model_a": "claude-fable-5.2",
            "model_b": "gemini-4-neon",
            "outcome": 1.0,
            "strength": "slight_win",
            "task_domain": "speed_value",
            "influencer_reason": None,
            "quote": "Where I would still switch away:\nfor API workloads with short prompts where every cent matters, Neon’s 2,385-token thinking habit makes Opus 5.5 ($2.74 per SimpleBench run vs Neon’s $7.99) or Fable 5.2 ($5.15) cheaper in practice than their token prices suggest.",
            "notes": "Flavio Copes notes Claude Fable 5.2 beats Gemini 4 Neon on practical per-run cost for short reasoning prompts despite higher list pricing.",
        },
        {
            "pair_id": "web_indie_blog_omidsaffari_0",
            "raw_id": "web_raw_indie_blog_omidsaffari_neon_claude",
            "model_a": "claude-opus-5.5",
            "model_b": "gemini-4-neon",
            "outcome": 1.0,
            "strength": "slight_win",
            "task_domain": "coding",
            "influencer_reason": None,
            "quote": "That makes Neon the first pick for repeated document reads, while Opus earns its place on a coding agent that finishes the fix in fewer attempts.\nGemini 4 Neon vs Claude by job\nYou run coding agents all day.\nKeep Opus as the default in an established Claude Code workflow.",
            "notes": "Omid Saffari recommends Claude Opus 5.5 as the daily coding agent default over Gemini 4 Neon.",
        },
        {
            "pair_id": "web_indie_blog_omidsaffari_1",
            "raw_id": "web_raw_indie_blog_omidsaffari_neon_claude",
            "model_a": "gemini-4-neon",
            "model_b": "claude-fable-5.2",
            "outcome": 1.0,
            "strength": "slight_win",
            "task_domain": "speed_value",
            "influencer_reason": None,
            "quote": "At equal token counts,\nGemini 4 Neon\ncosts 25% less than\nClaude Opus 5.5\nand 62.5% less than\nClaude Fable 5.2\non the standard API. That makes Neon the first pick for repeated document reads",
            "notes": "Omid Saffari prefers Gemini 4 Neon over Claude Fable 5.2 for long-file ingestion and API cost efficiency.",
        },
        {
            "pair_id": "web_indie_blog_omidsaffari_2",
            "raw_id": "web_raw_indie_blog_omidsaffari_neon_claude",
            "model_a": "claude-fable-5.2",
            "model_b": "claude-opus-5.5",
            "outcome": 1.0,
            "strength": "slight_win",
            "task_domain": "reasoning_architecture",
            "influencer_reason": None,
            "quote": "Keep Opus as the default in an established Claude Code workflow. Try Neon first on pull request reviews you can check against known defects. Reserve Fable for the migration that still fails your acceptance tests with Opus at higher effort.",
            "notes": "Omid Saffari escalates to Claude Fable 5.2 over Opus 5.5 for the hardest migrations where Opus fails acceptance tests.",
        },
        {
            "pair_id": "web_indie_blog_wrightmode_0",
            "raw_id": "web_raw_indie_blog_wrightmode_fable_opus",
            "model_a": "claude-opus-5.5",
            "model_b": "claude-fable-5.2",
            "outcome": 1.0,
            "strength": "slight_win",
            "task_domain": "overall",
            "influencer_reason": None,
            "quote": "For most business work, start with Opus 5.5. Save Claude Fable 5.2 for big one-off jobs, like a whole website, a client dashboard or the full plan for a launch. I gave both models the exact same business prompt. Fable built a polished, joined-up studio app in 4 minutes 20 seconds. Opus 5.5 took 4 minutes 32 seconds, built a page with seven tabs to Fable's six, and honestly? It kept right up.",
            "notes": "Small-business indie tester Brooke Wright ran both on the same prompt and recommends Claude Opus 5.5 for everyday work over faster-draining Fable 5.2.",
        },
        {
            "pair_id": "web_indie_blog_shikshita_0",
            "raw_id": "web_raw_indie_blog_shikshita_fable52",
            "model_a": "claude-opus-5.5",
            "model_b": "claude-fable-5.2",
            "outcome": 1.0,
            "strength": "slight_win",
            "task_domain": "speed_value",
            "influencer_reason": None,
            "quote": "The problem is that Claude Fable 5.2 costs twice as much as Opus 5.5 per token and uses up your plan faster than any other Claude model.\nRunning it on everyday tasks means ending up with barely any usage for the hardest jobs which it is most suited for!\nThe fix is simple. Let Fable write the plan and a handoff brief. Then paste the brief into a new Opus 5.5 chat that does the building.",
            "notes": "Indie Substack writer Shikshita Juyal favors Opus 5.5 for execution efficiency while keeping Fable 5.2 strictly for upfront planning.",
        },

        # =====================================================================
        # BUCKET C: Influencers & Commercial AI Media (source_tier="influencer_or_media", w=0.20)
        # Target: 10-25 clear verdicts across diverse YouTube, X, and media voices (25 total)
        # =====================================================================
        {
            "pair_id": "web_youtube_influencer_nLwSQq3xYE_0",
            "raw_id": "web_raw_youtube_influencer_n-LwSQq3xYE",
            "model_a": "claude-fable-5.2",
            "model_b": "gemini-4-neon",
            "outcome": 1.0,
            "strength": "slight_win",
            "task_domain": "coding",
            "influencer_reason": "YouTube AI channel (429k subscribers, sponsored links)",
            "quote": "So Fable wins this one, Neon in the second, and way behind Astra.",
            "notes": "David Ondrej's head-to-head build test places Claude Fable 5.2 first and Gemini 4 Neon second.",
        },
        {
            "pair_id": "web_youtube_influencer_nLwSQq3xYE_1",
            "raw_id": "web_raw_youtube_influencer_n-LwSQq3xYE",
            "model_a": "gemini-4-neon",
            "model_b": "gpt-6.2-astra",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "coding",
            "influencer_reason": "YouTube AI channel (429k subscribers, sponsored links)",
            "quote": "So Fable wins this one, Neon in the second, and way behind Astra.",
            "notes": "David Ondrej ranks Gemini 4 Neon clearly ahead of GPT-6.2 Astra in his Cloudroom comparison.",
        },
        {
            "pair_id": "web_youtube_influencer_o1vrA4uo0_0",
            "raw_id": "web_raw_youtube_influencer_o1vr-A4_uo0",
            "model_a": "claude-fable-5.2",
            "model_b": "gemini-4-neon",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "overall",
            "influencer_reason": "YouTube AI channel (207k subscribers)",
            "quote": "I don't think that Neon is the model that does it. Cloud Fable 5.2 is still first and GPT 6.2 Astra still scores higher overall for less money",
            "notes": "Mark Santos concludes Claude Fable 5.2 ('Cloud Fable 5.2' in YT auto-captions) remains #1 ahead of Gemini 4 Neon.",
        },
        {
            "pair_id": "web_youtube_influencer_o1vrA4uo0_1",
            "raw_id": "web_raw_youtube_influencer_o1vr-A4_uo0",
            "model_a": "gpt-6.2-astra",
            "model_b": "gemini-4-neon",
            "outcome": 1.0,
            "strength": "slight_win",
            "task_domain": "overall",
            "influencer_reason": "YouTube AI channel (207k subscribers)",
            "quote": "I don't think that Neon is the model that does it. Cloud Fable 5.2 is still first and GPT 6.2 Astra still scores higher overall for less money",
            "notes": "Mark Santos notes GPT-6.2 Astra still beats Gemini 4 Neon on overall score per dollar.",
        },
        {
            "pair_id": "web_youtube_influencer_o1vrA4uo0_2",
            "raw_id": "web_raw_youtube_influencer_o1vr-A4_uo0",
            "model_a": "claude-fable-5.2",
            "model_b": "gpt-6.2-sol",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "overall",
            "influencer_reason": "YouTube AI channel (207k subscribers)",
            "quote": "Now, if the bill really matters for you, then GPT 6.2 Soul is still far the cheapest model. And if you want the best result and money doesn't really matter, Cloud Fable 5.2 is still number one if you're using the max effort.",
            "notes": "Mark Santos ranks Claude Fable 5.2 #1 for peak output quality while noting GPT-6.2 Sol ('Soul' in captions) as the cheapest budget tier.",
        },
        {
            "pair_id": "web_youtube_influencer_pSGKvqaJQcw_0",
            "raw_id": "web_raw_youtube_influencer_pSGKvqaJQcw",
            "model_a": "gpt-6.2-sol",
            "model_b": "gpt-6.2-astra",
            "outcome": 1.0,
            "strength": "slight_win",
            "task_domain": "speed_value",
            "influencer_reason": "YouTube AI/dev channel (203k subscribers, Agora sponsor)",
            "quote": "And especially if you are on the cheaper plans, you may just want to default to using 6.2 Sol all the time. And that's fine. I think with 6.2 Sol high, you still get a lot of work done. It's really good. But should you use fast or ultra fast in that case? Well, we saw that 6.2 Sol is about 25% of the price of Astra, right?",
            "notes": "ByteGrad recommends defaulting to GPT-6.2 Sol High over GPT-6.2 Astra to stretch weekly Codex quota at ~25% of Astra's cost.",
        },
        {
            "pair_id": "web_youtube_influencer_BKS1oG4RN4E_0",
            "raw_id": "web_raw_youtube_influencer_BKS1oG4RN4E",
            "model_a": "gemini-4-neon",
            "model_b": "claude-fable-5.2",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "overall",
            "influencer_reason": "YouTube AI channel (121k subscribers, affiliate links & paid Skool)",
            "quote": "If I had to pick one of these four jobs, I would definitely pick Neon. I'd still show a client Fable's version of the site first. The difference for me was getting into the game, hearing the better opening and the short, and seeing how much quicker Neon was on literally everything.",
            "notes": "In a 4-task blind test, AI Luke picks Gemini 4 Neon overall over Claude Fable 5.2 for speed, game build, and short editing.",
        },
        {
            "pair_id": "web_youtube_influencer_vEa9nbeRVeI_0",
            "raw_id": "web_raw_youtube_influencer_vEa9nbeRVeI",
            "model_a": "gemini-4-neon",
            "model_b": "claude-fable-5.2",
            "outcome": 1.0,
            "strength": "slight_win",
            "task_domain": "speed_value",
            "influencer_reason": "YouTube AI channel (61.3k subscribers)",
            "quote": "If the work is the hardest thing your team will ship this quarter, pick Fable 5.2. It wins the reasoning tests and the authors pick and it's number one on the index. But for everything else, the everyday build, the prototype, the 10th iteration, Neon is the default. Nearly as smart, four times cheaper per task and usually done first.",
            "notes": "MrFuture Insights recommends Gemini 4 Neon as the everyday default over Claude Fable 5.2 at ~4x lower cost per task.",
        },
        {
            "pair_id": "web_youtube_influencer_BU8RyeEj11Q_0",
            "raw_id": "web_raw_youtube_influencer_BU8RyeEj11Q",
            "model_a": "gemini-4-neon",
            "model_b": "claude-opus-5.5",
            "outcome": 1.0,
            "strength": "slight_win",
            "task_domain": "coding",
            "influencer_reason": "YouTube AI channel (50k subscribers, Hostinger sponsor)",
            "quote": "🏆 RESULTS (spoilers, watch the reveal first):\n1. Room D, the AI team (Claude Code + Codex): 17.5 hours of agent time, $211.79\n2. Room F, Gemini 4 Neon: 56.8 minutes, $19.04\n3. Room A, Claude Opus 5.5 (high): 41.0 minutes, $12.52\n4. Room E, GPT-6.2 Astra (high): 25.4 minutes, $3.51\n5. Room C, Claude Fable 5.2 (medium): 20.4 minutes, $14.89\n6. Room B, GPT-6.2 Sol (extra high): 24.3 minutes, $0.96",
            "notes": "Moe Lueker's blind 3D escape-room bake-off ranks Gemini 4 Neon (#2) ahead of Claude Opus 5.5 (#3).",
        },
        {
            "pair_id": "web_youtube_influencer_BU8RyeEj11Q_1",
            "raw_id": "web_raw_youtube_influencer_BU8RyeEj11Q",
            "model_a": "gemini-4-neon",
            "model_b": "gpt-6.2-sol",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "coding",
            "influencer_reason": "YouTube AI channel (50k subscribers, Hostinger sponsor)",
            "quote": "🏆 RESULTS (spoilers, watch the reveal first):\n1. Room D, the AI team (Claude Code + Codex): 17.5 hours of agent time, $211.79\n2. Room F, Gemini 4 Neon: 56.8 minutes, $19.04\n3. Room A, Claude Opus 5.5 (high): 41.0 minutes, $12.52\n4. Room E, GPT-6.2 Astra (high): 25.4 minutes, $3.51\n5. Room C, Claude Fable 5.2 (medium): 20.4 minutes, $14.89\n6. Room B, GPT-6.2 Sol (extra high): 24.3 minutes, $0.96",
            "notes": "In the same blind 5-model game build test, Gemini 4 Neon (#2) decisively beat GPT-6.2 Sol (#6).",
        },
        {
            "pair_id": "web_youtube_influencer_BU8RyeEj11Q_2",
            "raw_id": "web_raw_youtube_influencer_BU8RyeEj11Q",
            "model_a": "claude-opus-5.5",
            "model_b": "gpt-6.2-astra",
            "outcome": 1.0,
            "strength": "slight_win",
            "task_domain": "coding",
            "influencer_reason": "YouTube AI channel (50k subscribers, Hostinger sponsor)",
            "quote": "🏆 RESULTS (spoilers, watch the reveal first):\n1. Room D, the AI team (Claude Code + Codex): 17.5 hours of agent time, $211.79\n2. Room F, Gemini 4 Neon: 56.8 minutes, $19.04\n3. Room A, Claude Opus 5.5 (high): 41.0 minutes, $12.52\n4. Room E, GPT-6.2 Astra (high): 25.4 minutes, $3.51\n5. Room C, Claude Fable 5.2 (medium): 20.4 minutes, $14.89\n6. Room B, GPT-6.2 Sol (extra high): 24.3 minutes, $0.96",
            "notes": "In Moe Lueker's blind 3D escape-room test, Claude Opus 5.5 (#3) placed ahead of GPT-6.2 Astra (#4).",
        },
        {
            "pair_id": "web_youtube_influencer_BU8RyeEj11Q_3",
            "raw_id": "web_raw_youtube_influencer_BU8RyeEj11Q",
            "model_a": "gpt-6.2-astra",
            "model_b": "gpt-6.2-sol",
            "outcome": 1.0,
            "strength": "slight_win",
            "task_domain": "coding",
            "influencer_reason": "YouTube AI channel (50k subscribers, Hostinger sponsor)",
            "quote": "🏆 RESULTS (spoilers, watch the reveal first):\n1. Room D, the AI team (Claude Code + Codex): 17.5 hours of agent time, $211.79\n2. Room F, Gemini 4 Neon: 56.8 minutes, $19.04\n3. Room A, Claude Opus 5.5 (high): 41.0 minutes, $12.52\n4. Room E, GPT-6.2 Astra (high): 25.4 minutes, $3.51\n5. Room C, Claude Fable 5.2 (medium): 20.4 minutes, $14.89\n6. Room B, GPT-6.2 Sol (extra high): 24.3 minutes, $0.96",
            "notes": "In Moe Lueker's blind 5-model game build test, GPT-6.2 Astra (#4) outranked GPT-6.2 Sol (#6).",
        },
        {
            "pair_id": "web_youtube_influencer_ehX4JnufIs_0",
            "raw_id": "web_raw_youtube_influencer_ehX4Jn_ufIs",
            "model_a": "gpt-6.2-sol",
            "model_b": "claude-opus-5.5",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "speed_value",
            "influencer_reason": "YouTube AI channel (10.9k subscribers)",
            "quote": "I use Sol 6.2 in Codex for most of my coding now. In the Artificial Analysis max-effort comparison, it costs $1.01 per task versus $10.04 for Opus 5.5. I can keep Sol working all day on client projects, and I’ll show you the actual code and output so you can see where it holds up.",
            "notes": "YouTuber Reco Jefferson switched his daily Codex coding workflow to GPT-6.2 Sol over Claude Opus 5.5 for ~10x better cost efficiency.",
        },
        {
            "pair_id": "web_x_influencer_danshipper_0",
            "raw_id": "web_raw_x_influencer_danshipper_2122754729012777052",
            "model_a": "claude-fable-5.2",
            "model_b": "gpt-6.2-astra",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "overall",
            "influencer_reason": "High-follower X AI influencer & Every CEO (~150k+ X followers)",
            "quote": "OpenAI just launched Astra 6.2 and Sol 6.2!!\nWe've been testing them for the last few weeks\n@every\nand, unfortunately, these models aren't great. Overall a disappointing release compared to Fable 5.2.",
            "notes": "Dan Shipper's launch-day X verdict after weeks of pre-release testing rates Claude Fable 5.2 clearly ahead of GPT-6.2 Astra.",
        },
        {
            "pair_id": "web_x_influencer_danshipper_1",
            "raw_id": "web_raw_x_influencer_danshipper_2122754729012777052",
            "model_a": "claude-fable-5.2",
            "model_b": "gpt-6.2-sol",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "overall",
            "influencer_reason": "High-follower X AI influencer & Every CEO (~150k+ X followers)",
            "quote": "OpenAI just launched Astra 6.2 and Sol 6.2!!\nWe've been testing them for the last few weeks\n@every\nand, unfortunately, these models aren't great. Overall a disappointing release compared to Fable 5.2.",
            "notes": "Dan Shipper similarly judges GPT-6.2 Sol disappointing compared to Claude Fable 5.2 after pre-release testing at Every.",
        },
        {
            "pair_id": "web_media_blog_chaseai_0",
            "raw_id": "web_raw_media_blog_chaseai_neon_opus",
            "model_a": "claude-opus-5.5",
            "model_b": "gemini-4-neon",
            "outcome": 1.0,
            "strength": "slight_win",
            "task_domain": "overall",
            "influencer_reason": "AI YouTuber (193k subs) & commercial AI course site (chaseai.io)",
            "quote": "I ran five blind head-to-head tests between the two, same prompts, same harnesses, and the honest verdict is this: by the raw numbers they're on par, Opus still has a slight edge on output quality, but Neon wins on speed and cost badly enough that it forces the conversation.",
            "notes": "Chase Hannegan (Chase AI) ran 5 blind head-to-head tests and keeps Claude Opus 5.5 slightly ahead overall for quality while praising Neon's speed/cost.",
        },
        {
            "pair_id": "web_media_blog_lenny_claire_0",
            "raw_id": "web_raw_media_blog_lenny_claire_25task",
            "model_a": "gemini-4-neon",
            "model_b": "claude-opus-5.5",
            "outcome": 1.0,
            "strength": "slight_win",
            "task_domain": "overall",
            "influencer_reason": "Major AI/product newsletter & podcast (Lenny's Newsletter, >800k subs)",
            "quote": "Gemini 4 Neon beat GPT-6.2 and Claude in my 25-task AI benchmark\n🎙️ My late-2026 How I AI bench: GPT-6.2 disappointed me, Opus 5.5 is my least annoying daily driver, and Gemini 4 Neon is now my top pick",
            "notes": "Claire Vo's blind 25-task benchmark ranks Gemini 4 Neon as her overall top pick ahead of Claude Opus 5.5.",
        },
        {
            "pair_id": "web_media_blog_lenny_claire_1",
            "raw_id": "web_raw_media_blog_lenny_claire_25task",
            "model_a": "gemini-4-neon",
            "model_b": "gpt-6.2-astra",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "overall",
            "influencer_reason": "Major AI/product newsletter & podcast (Lenny's Newsletter, >800k subs)",
            "quote": "Gemini 4 Neon beat GPT-6.2 and Claude in my 25-task AI benchmark\n🎙️ My late-2026 How I AI bench: GPT-6.2 disappointed me, Opus 5.5 is my least annoying daily driver, and Gemini 4 Neon is now my top pick",
            "notes": "In the same blind 25-task benchmark comparing Astra/Sol/Fable/Opus/Neon, Gemini 4 Neon decisively outperformed GPT-6.2 Astra.",
        },
        {
            "pair_id": "web_media_blog_thenewstack_0",
            "raw_id": "web_raw_media_blog_thenewstack_sol_opus",
            "model_a": "gpt-6.2-sol",
            "model_b": "gpt-6.2-astra",
            "outcome": 1.0,
            "strength": "slight_win",
            "task_domain": "coding",
            "influencer_reason": "Commercial tech media publication (The New Stack)",
            "quote": "Both models scored a perfect 110 out of 110. Each one fixed all 20 bugs, finished the feature, and flagged the library’s three wrong tests without editing them. Sol even caught the one rule that tripped up its bigger sibling, GPT-6.2 Astra, on this same test.",
            "notes": "The New Stack's billing-library coding benchmark reports GPT-6.2 Sol caught a rule that tripped up GPT-6.2 Astra.",
        },
        {
            "pair_id": "web_media_blog_thenewstack_1",
            "raw_id": "web_raw_media_blog_thenewstack_sol_opus",
            "model_a": "gpt-6.2-sol",
            "model_b": "claude-opus-5.5",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "speed_value",
            "influencer_reason": "Commercial tech media publication (The New Stack)",
            "quote": "With identical scores, the difference is the bill. Opus 5.5 cost 97 cents and took three and a half minutes. Sol cost 16 cents and took a minute and a half. For coding work like this, Opus 5.5’s extra reasoning didn’t find anything that Sol missed.",
            "notes": "On identical 110/110 coding scores, The New Stack highlights GPT-6.2 Sol beating Claude Opus 5.5 dramatically on cost ($0.16 vs $0.97) and speed.",
        },
        {
            "pair_id": "web_media_blog_bito_0",
            "raw_id": "web_raw_media_blog_bito_sol_astra_opus",
            "model_a": "claude-opus-5.5",
            "model_b": "claude-fable-5.2",
            "outcome": 1.0,
            "strength": "slight_win",
            "task_domain": "coding",
            "influencer_reason": "Commercial AI coding tool vendor blog (bito.ai)",
            "quote": "At high effort GPT-6.2 Astra scored 77.5% overall and GPT-6.2 Sol 76.5%, both behind Claude Opus 5.5 (85.0%) and Fable 5.2 (83.1%). Sol got within a point of Astra for about a quarter of the cost, $2.22 per hard session against $8.19, and edged out GPT-6.1 Sol (74.8%).",
            "notes": "Bito's multi-turn agentic coding benchmark ranks Claude Opus 5.5 (85.0%) slightly ahead of Claude Fable 5.2 (83.1%).",
        },
        {
            "pair_id": "web_media_blog_bito_1",
            "raw_id": "web_raw_media_blog_bito_sol_astra_opus",
            "model_a": "claude-opus-5.5",
            "model_b": "gpt-6.2-astra",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "coding",
            "influencer_reason": "Commercial AI coding tool vendor blog (bito.ai)",
            "quote": "At high effort GPT-6.2 Astra scored 77.5% overall and GPT-6.2 Sol 76.5%, both behind Claude Opus 5.5 (85.0%) and Fable 5.2 (83.1%). Sol got within a point of Astra for about a quarter of the cost, $2.22 per hard session against $8.19, and edged out GPT-6.1 Sol (74.8%).",
            "notes": "Bito's agentic coding benchmark finds Claude Opus 5.5 (85.0%) decisively beats GPT-6.2 Astra (77.5%) at lower cost per session.",
        },
        {
            "pair_id": "web_media_blog_mindstudio_0",
            "raw_id": "web_raw_media_blog_mindstudio_neon_opus_62",
            "model_a": "claude-fable-5.2",
            "model_b": "gemini-4-neon",
            "outcome": 1.0,
            "strength": "slight_win",
            "task_domain": "coding",
            "influencer_reason": "Commercial AI SaaS media blog (mindstudio.ai)",
            "quote": "placed second out of 18 models on the KingBench 4 coding benchmark, scoring 37.9 out of 60 (63.2%). It beat Claude Opus 5.5 (34.7), GPT-6.2 Astra (33.9 and 33.6 across two runs), GPT-6.1 Soul (33.0), and both Argon and Carbon from its own Gemini 4 family. Only Claude Fable 5.2 (42) scored higher, and Neon did it while costing a fraction of what Fable’s API run cost.",
            "notes": "MindStudio's KingBench 4 coding roundup puts Claude Fable 5.2 (42/60) #1 ahead of Gemini 4 Neon (37.9/60).",
        },
        {
            "pair_id": "web_media_blog_enjoy_0",
            "raw_id": "web_raw_media_blog_enjoy_dev_astra",
            "model_a": "claude-opus-5.5",
            "model_b": "gpt-6.2-astra",
            "outcome": 1.0,
            "strength": "strong_win",
            "task_domain": "coding",
            "influencer_reason": "Commercial AI review blog quoting high-follower X dev influencer Theo (enjoy.dev)",
            "quote": "For long, unattended coding, several testers would. Theo wrote, “I would not choose this over Opus 5.5 for my work as a developer,” and Epoch AI scored Astra 17 points below Claude Fable 5.2 on its real-work tasks.",
            "notes": "Enjoy.dev review citing Theo's direct head-to-head verdict choosing Claude Opus 5.5 over GPT-6.2 Astra for developer coding.",
        },
        {
            "pair_id": "web_media_blog_beam_0",
            "raw_id": "web_raw_media_blog_beam_fable_opus",
            "model_a": "claude-opus-5.5",
            "model_b": "claude-fable-5.2",
            "outcome": 1.0,
            "strength": "slight_win",
            "task_domain": "overall",
            "influencer_reason": "Commercial AI agent platform blog (beam.ai)",
            "quote": "Our view: Fable 5.2 is not a new default. It is the model for the hardest step in a workflow, the one where a wrong answer is expensive and the work is long and open-ended. Everywhere else, Opus 5.5, Sonnet 5.5 or Haiku 5.5 still do the job for less.",
            "notes": "Beam AI editorial review concludes Claude Opus 5.5 remains the better everyday default over expensive Claude Fable 5.2.",
        },
        # =====================================================================
        # WAVE 3 (10-Model Expansion): +125 Audited Pairs Across Buckets A, B, C
        # =====================================================================
        {
            "pair_id": 'web_google_forum_390709_0',
            "raw_id": 'web_raw_google_forum_390709',
            "model_a": 'gemini-4-carbon',
            "model_b": 'claude-opus-5.5',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'reasoning_architecture',
            "influencer_reason": None,
            "quote": 'After comparing both auditors, I standardized on **`Carbon Medium`** as my primary blind auditor. On the first pass of the 15-card system, `Carbon Medium` again returned **`FAIL`**, uncovering **12 deeply subtle architectural flaws** by cross-referencing raw logs and unrelated production services:',
            "notes": 'Live ISP operator ran an apples-to-apples blind audit comparing Opus 5.5 Medium and Carbon Medium and standardized on Gemini 4 Carbon as primary auditor.',
        },
        {
            "pair_id": 'web_google_forum_390709_1',
            "raw_id": 'web_raw_google_forum_390709',
            "model_a": 'gemini-4-carbon',
            "model_b": 'gpt-6.2-astra',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'coding',
            "influencer_reason": None,
            "quote": 'In contrast, while I also tried models like **GP Astra 6.2** and **GP 6.2 Sol** — and found them accurate in isolation — they felt noticeably lazier, less obedient to strict constraints, and less practical for sustained, multi-step operational work compared to Gemini.',
            "notes": 'Same ISP operator deploying Neon and Carbon found GPT-6.2 Astra lazier and less adherent to strict constraints for sustained multi-step operations.',
        },
        {
            "pair_id": 'web_google_forum_390709_2',
            "raw_id": 'web_raw_google_forum_390709',
            "model_a": 'gemini-4-neon',
            "model_b": 'gpt-6.2-sol',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'coding',
            "influencer_reason": None,
            "quote": 'In contrast, while I also tried models like **GP Astra 6.2** and **GP 6.2 Sol** — and found them accurate in isolation — they felt noticeably lazier, less obedient to strict constraints, and less practical for sustained, multi-step operational work compared to Gemini.',
            "notes": 'Same ISP operator using Gemini 4 Neon as planner/executor found GPT-6.2 Sol less obedient to strict constraints during sustained operational engineering.',
        },
        {
            "pair_id": 'web_google_forum_375920_0',
            "raw_id": 'web_raw_google_forum_375920',
            "model_a": 'gpt-6.2-astra',
            "model_b": 'gemini-4-carbon',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'speed_value',
            "influencer_reason": None,
            "quote": '* **Actual:** `$16.69` (intro `$2/$10`) / **`$33.39`** (standard `$4/$20`) — `7.79M` uncached input vs `1.74M` cached, `94K` output.\n* **Counterfactual (same 46 calls if cache had held):** `$3.03` / `$6.07` → **5.5× cost blowup purely from cache misses**.\n* **Reference:** Identical task run in parallel on GPT-6.2 Astra cost **`$3.10`**.',
            "notes": 'Empirical Antigravity CLI telemetry (3,060 calls) showed Gemini 4 Carbon High suffered a mid-turn cache collapse costing $16.69-$33.39 vs $3.10 on GPT-6.2 Astra for the identical task.',
        },
        {
            "pair_id": 'web_google_forum_375920_1',
            "raw_id": 'web_raw_google_forum_375920',
            "model_a": 'gemini-4-hydrogen',
            "model_b": 'gemini-4-carbon',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'speed_value',
            "influencer_reason": None,
            "quote": '* `gemini-4-hydrogen-high`: **99.5%** hit rate (`568/571`)\n * `gemini-4-neon-medium`: **96.6%** hit rate (`569/589`)\n * `gemini-4-carbon-high`: **87.6%** avg, collapsing to **34.8%** (`16/46`) in this long run.',
            "notes": 'On the same Antigravity CLI tool setup, Gemini 4 Hydrogen High maintained a 99.5% cache hit rate vs Gemini 4 Carbon High averaging 87.6% and collapsing to 34.8%.',
        },
        {
            "pair_id": 'web_google_forum_375920_2',
            "raw_id": 'web_raw_google_forum_375920',
            "model_a": 'gemini-4-neon',
            "model_b": 'gemini-4-carbon',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'speed_value',
            "influencer_reason": None,
            "quote": '* `gemini-4-neon-medium`: **96.6%** hit rate (`569/589`)\n * `gemini-4-carbon-high`: **87.6%** avg, collapsing to **34.8%** (`16/46`) in this long run.',
            "notes": 'Same CLI telemetry showed Gemini 4 Neon Medium achieved a 96.6% cache hit rate vs Gemini 4 Carbon High dropping to 87.6% average and 34.8% on a long run.',
        },
        {
            "pair_id": 'web_google_forum_386830_0',
            "raw_id": 'web_raw_google_forum_386830',
            "model_a": 'claude-opus-5.5',
            "model_b": 'gemini-4-carbon',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'speed_value',
            "influencer_reason": None,
            "quote": 'For comparison, Opus only burns about 4–6% of its 5-hour window for this exact same amount of work. Losing 100% of a completely fresh quota in 6 minutes on medium just from ingesting project docs feels unusable.',
            "notes": 'Paid Google AI Pro developer reports Gemini 4 Carbon Medium exhausted 100% of a fresh 5-hour quota in 6 minutes vs Claude Opus 5.5 burning only 4-6% for identical project-doc review.',
        },
        {
            "pair_id": 'web_google_forum_389194_1',
            "raw_id": 'web_raw_google_forum_389194',
            "model_a": 'gemini-4-neon',
            "model_b": 'gemini-4-carbon',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'speed_value',
            "influencer_reason": None,
            "quote": "I've already switched entirely to Gemini 4 Neon and stopped using Carbon\nspecifically because Carbon alone could wipe my quota in one query — and even Neon is now\nbehaving the same way.",
            "notes": 'Daily Antigravity user switched completely from Gemini 4 Carbon to Gemini 4 Neon because Carbon wiped their quota in a single query.',
        },
        {
            "pair_id": 'web_google_forum_369040_0',
            "raw_id": 'web_raw_google_forum_369040',
            "model_a": 'claude-opus-5.5',
            "model_b": 'gemini-4-carbon',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'coding',
            "influencer_reason": None,
            "quote": "and Argon and Carbon tout a 1MM+ context window equivalent to that of Opus 5.5 and Fable 5.1, that the more efficient Gemini models (per Gemini's public collateral comparing the per task and per token cost), were auto-compacting seemingly every other turn, while Opus's context window lasted 25+ turns for the identical task.",
            "notes": 'Google AI Ultra and Claude Code subscriber found Opus 5.5 maintained coherent context across 25+ turns while Gemini 4 Carbon auto-compacted every other turn on the same coding task.',
        },
        {
            "pair_id": 'web_google_forum_390012_0',
            "raw_id": 'web_raw_google_forum_390012',
            "model_a": 'gemini-4-hydrogen',
            "model_b": 'gemini-4-neon',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'reasoning_architecture',
            "influencer_reason": None,
            "quote": 'Published benchmarks put Neon well above Hydrogen (e.g. HLE-Diamond 71.3% vs 58.8%), so Neon failing 3/3 where Hydrogen succeeds 2/2 on identical prompts points to a serving problem on my account rather than the model’s actual capability.',
            "notes": 'Google AI Pro user tested identical combinatorics proof prompts on the same account: Gemini 4 Hydrogen succeeded 2/2 times while Gemini 4 Neon High failed 3/3 (suspecting serving degradation).',
        },
        {
            "pair_id": 'web_google_forum_375851_0',
            "raw_id": 'web_raw_google_forum_375851',
            "model_a": 'gemini-4-hydrogen',
            "model_b": 'gemini-4-neon',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'coding',
            "influencer_reason": None,
            "quote": 'Neon feels overly distilled and lazy on complex UI generation and nuanced reasoning, even free 4 Hydrogen often produces more complete and thoughtful output than Neon.',
            "notes": 'Google AI Pro subscriber reports free Gemini 4 Hydrogen often produces more complete and thoughtful complex UI and reasoning outputs than Gemini 4 Neon.',
        },
        {
            "pair_id": 'web_google_forum_382289_0',
            "raw_id": 'web_raw_google_forum_382289',
            "model_a": 'gemini-4-neon',
            "model_b": 'gemini-4-hydrogen',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'overall',
            "influencer_reason": None,
            "quote": 'What for - Argon is crap - Hydrogen is already better and Neon is 10x times better',
            "notes": 'Forum practitioner directly ranks Gemini 4 Neon dramatically above Gemini 4 Hydrogen in the Gemini 4 family.',
        },
        {
            "pair_id": 'web_google_forum_378132_0',
            "raw_id": 'web_raw_google_forum_378132',
            "model_a": 'gemini-4-neon',
            "model_b": 'gemini-4-hydrogen',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'coding',
            "influencer_reason": None,
            "quote": 'for PR-sized prompts, just using Neon would cost between 10% less and 2% more assuming it produces the same output tokens as hydrogen and makes all the same mistakes. But that is a bad assumption at least in these conversations because Hydrogen made one or two obvious mistakes that Neon at least plausibly would not have made.',
            "notes": 'Developer analyzed conversation logs and preferred running Gemini 4 Neon directly over delegating execution to Gemini 4 Hydrogen because Hydrogen introduced avoidable mistakes.',
        },
        {
            "pair_id": 'web_google_forum_376993_0',
            "raw_id": 'web_raw_google_forum_376993',
            "model_a": 'claude-sonnet-5.5',
            "model_b": 'gemini-4-hydrogen',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'speed_value',
            "influencer_reason": None,
            "quote": "Even though Hydrogen's base token price is cheaper than Sonnet 5.5, **Gemini ended up \\~2.4× more expensive per warm turn ($0.083 vs. $0.034)** because of two API caching gaps:",
            "notes": 'Production 330-tool assistant benchmark (400+ calls/day) found Claude Sonnet 5.5 ~2.4x cheaper per warm turn ($0.034 vs $0.083) than Gemini 4 Hydrogen due to deterministic prefix caching.',
        },
        {
            "pair_id": 'web_google_forum_348084_0',
            "raw_id": 'web_raw_google_forum_348084',
            "model_a": 'claude-sonnet-5.5',
            "model_b": 'claude-opus-5.5',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'overall',
            "influencer_reason": None,
            "quote": 'I use Sonnet 5.5 at work (unlimited token) mostly because Opus 5.5 is unnecessary and Sonnet is org default.',
            "notes": 'Developer with unlimited tokens at work defaults to Claude Sonnet 5.5 because Claude Opus 5.5 is unnecessary for day-to-day engineering.',
        },
        {
            "pair_id": 'web_google_forum_382275_0',
            "raw_id": 'web_raw_google_forum_382275',
            "model_a": 'gemini-4-neon',
            "model_b": 'deepseek-v4.1-flash-1017',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'overall',
            "influencer_reason": None,
            "quote": "I've practically stopped using deepseek-v4.1-flash and moved almost exclusively to Neon and Hydrogen on Antigravity. Next month I'm going to drop my £30/month opencode go plus plan because I'm barely using it.",
            "notes": 'Developer stopped using DeepSeek V4.1 Flash (post-Oct-17 API checkpoint) and moved almost exclusively to Gemini 4 Neon on Antigravity.',
        },
        {
            "pair_id": 'web_google_forum_382275_1',
            "raw_id": 'web_raw_google_forum_382275',
            "model_a": 'gemini-4-hydrogen',
            "model_b": 'deepseek-v4.1-flash-1017',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'overall',
            "influencer_reason": None,
            "quote": "I've practically stopped using deepseek-v4.1-flash and moved almost exclusively to Neon and Hydrogen on Antigravity. Next month I'm going to drop my £30/month opencode go plus plan because I'm barely using it.",
            "notes": 'Same developer switched off DeepSeek V4.1 Flash in favor of Gemini 4 Hydrogen alongside Neon on Antigravity.',
        },
        {
            "pair_id": 'web_google_forum_389719_0',
            "raw_id": 'web_raw_google_forum_389719',
            "model_a": 'deepseek-v4.1-flash-1017',
            "model_b": 'gemini-4-neon',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'speed_value',
            "influencer_reason": None,
            "quote": "On competitors similar plans, I was able to do multi-agent swarm work for about 4 hours a day for an entire month (Using deepseek 4.1 Flash 1017). On Google's plan, I'm able to do ONE session for about 2 hours, 4 times a week, before the entire quota is shot, even across Claude + Gemini. To conserve tokens I've been using Neon + Hydrogen orchestrator instead of Neon outright",
            "notes": 'Developer got 4 hours/day of multi-agent swarm work for a full month on DeepSeek V4.1 Flash 1017 vs only four 2-hour sessions per week on Google AI Pro with Gemini 4 Neon.',
        },
        {
            "pair_id": 'web_google_forum_389719_1',
            "raw_id": 'web_raw_google_forum_389719',
            "model_a": 'deepseek-v4.1-flash-1017',
            "model_b": 'gemini-4-hydrogen',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'speed_value',
            "influencer_reason": None,
            "quote": "On competitors similar plans, I was able to do multi-agent swarm work for about 4 hours a day for an entire month (Using deepseek 4.1 Flash 1017). On Google's plan, I'm able to do ONE session for about 2 hours, 4 times a week, before the entire quota is shot, even across Claude + Gemini. To conserve tokens I've been using Neon + Hydrogen orchestrator instead of Neon outright, with reasoning set to only low, and Hydrogen for what I can",
            "notes": 'Same developer reports DeepSeek V4.1 Flash 1017 delivered far more sustained multi-agent quota than stepping down to Gemini 4 Hydrogen on Google AI Pro.',
        },
        {
            "pair_id": 'web_cursor_forum_531173_0',
            "raw_id": 'web_raw_cursor_forum_531173',
            "model_a": 'claude-sonnet-5.5',
            "model_b": 'claude-opus-5.5',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'speed_value',
            "influencer_reason": None,
            "quote": "On budget: Claude Sonnet 5.5 is half of Opus 5.5's per-token price ($2 / $10 vs $4 / $20 per M tokens), so it's the first one I'd A/B against Opus on a couple of your docs.",
            "notes": 'Cursor forum contributor recommends testing Claude Sonnet 5.5 first against Opus 5.5 on documentation budgets at half the per-token price.',
        },
        {
            "pair_id": 'web_cursor_forum_544919_0',
            "raw_id": 'web_raw_cursor_forum_544919',
            "model_a": 'gemini-4-hydrogen',
            "model_b": 'claude-opus-5.5',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'speed_value',
            "influencer_reason": None,
            "quote": 'I can understand cost limits for expensive Claude models such as Opus 5.5. But why not include a newer option like Hydrogen when it looks competitive on both quality and cost in your own benchmark?',
            "notes": 'Cursor subscriber asks to include Gemini 4 Hydrogen in the default subscription pool as a more cost-efficient alternative to expensive Claude Opus 5.5.',
        },
        {
            "pair_id": 'web_openai_forum_2005891_0',
            "raw_id": 'web_raw_openai_forum_2005891',
            "model_a": 'gpt-6.2-sol',
            "model_b": 'gpt-6-luna',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'reasoning_architecture',
            "influencer_reason": None,
            "quote": 'It understands everything I say in both Chat (High) and Work (Mix of 6.2Sol and LunaMax). I use LunaMax for some big, repetitive tasks or the bulk of researches then I audit using both ChatHigh and Sol in parallel.',
            "notes": 'Power user runs GPT-6 Luna (Max) for bulk repetitive research and relies on GPT-6.2 Sol as the stronger auditor to verify outputs.',
        },
        {
            "pair_id": 'web_github_maxxbench_3_0',
            "raw_id": 'web_raw_github_unlap-labs_maxxbench_3_issues',
            "model_a": 'claude-opus-5.5',
            "model_b": 'deepseek-v4.1-flash-1017',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'coding',
            "influencer_reason": None,
            "quote": '| Claude Opus 5.5 over DeepSeek V4.1 Flash | 20.8 | 35 / 44 | 0.0001 | 0.0015 |',
            "notes": 'Independent GitHub statistical audit of 89 MaxxBench coding tasks (Nov 8, 2026) confirms Claude Opus 5.5 beats DeepSeek V4.1 Flash by 20.8 points (35/44 differing tasks, Holm p=0.0015).',
        },
        {
            "pair_id": 'web_github_datacas_181_0',
            "raw_id": 'web_raw_github_datacas_code-cycle-toolkit_181_issues',
            "model_a": 'claude-sonnet-5.5',
            "model_b": 'gpt-6-luna',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'coding',
            "influencer_reason": None,
            "quote": 'Three resolve rounds on claude-sonnet-5-5 high took 12 min at the median, against 55 min on gpt-6-luna max.',
            "notes": 'Local automated code-cycle telemetry shows Claude Sonnet 5.5 High resolved issues in a 12-minute median compared to 55 minutes on GPT-6 Luna Max.',
        },
        {
            "pair_id": 'web_github_13Mai13_35_0',
            "raw_id": 'web_raw_github_13Mai13_ai-malware-analyst_35_issues',
            "model_a": 'deepseek-v4.1-flash-1017',
            "model_b": 'claude-sonnet-5.5',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'speed_value',
            "influencer_reason": None,
            "quote": 'Decide which model(s) run the matrix: paid API models within the $10 cap (DeepSeek V4.1 Flash first, then Claude Sonnet 5.5), or a larger local model.',
            "notes": 'Open-source developer selects DeepSeek V4.1 Flash ahead of Claude Sonnet 5.5 as first choice under a $10 API budget cap.',
        },
        {
            "pair_id": 'web_github_NASA_Hackaton_10_0',
            "raw_id": 'web_raw_github_Nickddb_NASA_Hackaton_10_issues',
            "model_a": 'claude-sonnet-5.5',
            "model_b": 'gemini-4-hydrogen',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'coding',
            "influencer_reason": None,
            "quote": '- **Modelo Primário:** `Claude Sonnet 5.5 (Medium)` (`claude-sonnet-5-5-medium`)\n- **Modelo Fallback:** `Gemini 4 Hydrogen (Medium)` (`gemini-4-hydrogen-medium`)',
            "notes": 'Team assigns Claude Sonnet 5.5 Medium as primary frontend UI coding model and demotes Gemini 4 Hydrogen Medium to fallback.',
        },
        {
            "pair_id": 'web_github_tannerpolley_88_0',
            "raw_id": 'web_raw_github_tannerpolley_agentic-pse_88_issue',
            "model_a": 'gemini-4-carbon',
            "model_b": 'gemini-4-neon',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'reasoning_architecture',
            "influencer_reason": None,
            "quote": '"coordinator": {\n "routine": {"provider": "antigravity", "model": "gemini-4-neon", "effort": "high"},\n "complex": {"provider": "antigravity", "model": "gemini-4-carbon", "effort": "high"}',
            "notes": 'Production multi-agent workflow template assigns Gemini 4 Neon to routine coordination and escalates complex coordination to Gemini 4 Carbon.',
        },
        {
            "pair_id": 'web_github_tannerpolley_88_1',
            "raw_id": 'web_raw_github_tannerpolley_agentic-pse_88_issue',
            "model_a": 'claude-fable-5.2',
            "model_b": 'gpt-6.2-sol',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'reasoning_architecture',
            "influencer_reason": None,
            "quote": '"design": {\n "routine": {"provider": "codex", "model": "gpt-6.2-sol", "effort": "high"},\n "complex": {"provider": "claude", "model": "claude-fable-5-2", "effort": "high"}',
            "notes": 'Same production role-routing schema uses GPT-6.2 Sol for routine design and escalates complex architectural design to Claude Fable 5.2.',
        },
        {
            "pair_id": 'web_indie_blog_shinpr_2',
            "raw_id": 'web_raw_indie_blog_devto_shinpr_neon_opus',
            "model_a": 'gemini-4-neon',
            "model_b": 'gemini-4-carbon',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'coding',
            "influencer_reason": None,
            "quote": 'Removing the design document hit each model differently. Compared with their own scores when given the design, Neon dropped only 1.5 points, Carbon dropped 6.5, Opus dropped 7.5, and Sonnet fell 28.5.',
            "notes": 'Independent issue-replay eval showed Gemini 4 Neon stayed stronger without a design doc (dropping only 1.5 pts vs Gemini 4 Carbon dropping 6.5 pts).',
        },
        {
            "pair_id": 'web_indie_blog_shinpr_3',
            "raw_id": 'web_raw_indie_blog_devto_shinpr_neon_opus',
            "model_a": 'gemini-4-carbon',
            "model_b": 'claude-opus-5.5',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'coding',
            "influencer_reason": None,
            "quote": "All four Gemini runs caught at least one of those leak paths, and neon-4-high and carbon-4-medium found all three. All four Claude runs missed the bug completely. They checked the code against the design's state transitions one by one, and Opus high and Sonnet high concluded there were no major problems.",
            "notes": "In shinpr's blind code-review phase, Gemini 4 Carbon caught all three state-leak paths that Claude Opus 5.5 missed completely.",
        },
        {
            "pair_id": 'web_indie_blog_shinpr_4',
            "raw_id": 'web_raw_indie_blog_devto_shinpr_neon_opus',
            "model_a": 'gemini-4-carbon',
            "model_b": 'claude-sonnet-5.5',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'coding',
            "influencer_reason": None,
            "quote": "All four Gemini runs caught at least one of those leak paths, and neon-4-high and carbon-4-medium found all three. All four Claude runs missed the bug completely. They checked the code against the design's state transitions one by one, and Opus high and Sonnet high concluded there were no major problems.",
            "notes": "In shinpr's blind code-review evaluation, Gemini 4 Carbon caught all three state-leak bugs while Claude Sonnet 5.5 missed them entirely.",
        },
        {
            "pair_id": 'web_indie_blog_shinpr_5',
            "raw_id": 'web_raw_indie_blog_devto_shinpr_neon_opus',
            "model_a": 'claude-opus-5.5',
            "model_b": 'claude-sonnet-5.5',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'coding',
            "influencer_reason": None,
            "quote": 'Removing the design document hit each model differently. Compared with their own scores when given the design, Neon dropped only 1.5 points, Carbon dropped 6.5, Opus dropped 7.5, and Sonnet fell 28.5.',
            "notes": "In shinpr's blind coding eval without a design doc, Claude Opus 5.5 held up far better than Claude Sonnet 5.5 (dropping 7.5 pts vs 28.5 pts).",
        },
        {
            "pair_id": 'web_indie_blog_shinpr_6',
            "raw_id": 'web_raw_indie_blog_devto_shinpr_neon_opus',
            "model_a": 'gemini-4-neon',
            "model_b": 'claude-sonnet-5.5',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'coding',
            "influencer_reason": None,
            "quote": 'Removing the design document hit each model differently. Compared with their own scores when given the design, Neon dropped only 1.5 points, Carbon dropped 6.5, Opus dropped 7.5, and Sonnet fell 28.5.',
            "notes": "In shinpr's controlled issue replay, Gemini 4 Neon strongly outperformed Claude Sonnet 5.5 when implementing directly from an issue (1.5-pt drop vs 28.5-pt drop).",
        },
        {
            "pair_id": 'web_indie_blog_shinpr_7',
            "raw_id": 'web_raw_indie_blog_devto_shinpr_neon_opus',
            "model_a": 'claude-sonnet-5.5',
            "model_b": 'claude-opus-5.5',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'speed_value',
            "influencer_reason": None,
            "quote": 'Sonnet 5.5 was the cheapest option by a wide margin: sonnet-5.5-high cost $6.82 across the four main phases, against $16.24 for opus-5.5-high and $22.08 for neon-4-high, and scored 90.5 once a design was in place.',
            "notes": 'Across all four phases, Claude Sonnet 5.5 High cost $6.82 vs $16.24 for Claude Opus 5.5 High while scoring 90.5 given a finished design.',
        },
        {
            "pair_id": 'web_indie_blog_shinpr_8',
            "raw_id": 'web_raw_indie_blog_devto_shinpr_neon_opus',
            "model_a": 'claude-sonnet-5.5',
            "model_b": 'gemini-4-neon',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'speed_value',
            "influencer_reason": None,
            "quote": 'Sonnet 5.5 was the cheapest option by a wide margin: sonnet-5.5-high cost $6.82 across the four main phases, against $16.24 for opus-5.5-high and $22.08 for neon-4-high, and scored 90.5 once a design was in place.',
            "notes": "Across shinpr's four-phase replay, Claude Sonnet 5.5 High was over 3x cheaper than Gemini 4 Neon High ($6.82 vs $22.08).",
        },
        {
            "pair_id": 'web_indie_blog_aleksei_4',
            "raw_id": 'web_raw_indie_blog_aleksei_neon_opus',
            "model_a": 'gemini-4-neon',
            "model_b": 'gemini-4-carbon',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'speed_value',
            "influencer_reason": None,
            "quote": 'That is why Neon’s efficiency advantage over Carbon (~32% lower real task cost) is even bigger than the 25% gap in list prices — Neon reaches its answer in fewer output tokens and delivers them at ~127 tok/s instead of ~46 tok/s.',
            "notes": "Cloud engineer Aleksei Aleinikov highlights Gemini 4 Neon's ~32% lower real task cost and 2.7x faster throughput (~127 vs ~46 tok/s) over Gemini 4 Carbon.",
        },
        {
            "pair_id": 'web_indie_blog_aleksei_5',
            "raw_id": 'web_raw_indie_blog_aleksei_neon_opus',
            "model_a": 'gemini-4-carbon',
            "model_b": 'gemini-4-neon',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'reasoning_architecture',
            "influencer_reason": None,
            "quote": 'Neon is a newer release on a sharper Pareto curve: it achieves 61 on the aggregate Artificial Analysis Intelligence Index at xhigh thinking while spending fewer thinking tokens per task (~32% lower cost per task than Carbon). Carbon still holds an edge on dedicated long-horizon research evaluations such as CritPt.',
            "notes": 'Aleksei Aleinikov notes Gemini 4 Carbon retains an edge over Gemini 4 Neon on dedicated deep long-horizon research tasks like CritPt.',
        },
        {
            "pair_id": 'web_indie_blog_aleksei_6',
            "raw_id": 'web_raw_indie_blog_aleksei_neon_opus',
            "model_a": 'gemini-4-neon',
            "model_b": 'gemini-4-hydrogen',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'overall',
            "influencer_reason": None,
            "quote": "Hydrogen ($1.50/$7.50, 54 index) is Google's high-speed workhorse for bulk tasks and parallel worker subagents. Neon ($3/$15, 61 index) is the new daily flagship sweet spot for complex coding and multi-turn agents. Carbon ($4/$20, ~60 index, ~46 tok/s) remains specialized for slow, deep long-horizon research and security audits.",
            "notes": "Aleksei Aleinikov positions Gemini 4 Neon (61 index) clearly above Gemini 4 Hydrogen (54 index) as Google's daily flagship coding model.",
        },
        {
            "pair_id": 'web_indie_blog_aleksei_7',
            "raw_id": 'web_raw_indie_blog_aleksei_neon_opus',
            "model_a": 'gemini-4-hydrogen',
            "model_b": 'gemini-4-neon',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'speed_value',
            "influencer_reason": None,
            "quote": '10-turn cached coding-agent session cost breakdown comparing Gemini 4 Hydrogen ($0.57), Gemini 4 Neon Standard ($1.14) and Claude Opus 5.5 / Gemini 4 Carbon ($1.52).',
            "notes": "In Aleksei Aleinikov's 10-turn cached agent cost math, Gemini 4 Hydrogen ($0.57) cuts session cost in half relative to Gemini 4 Neon ($1.14).",
        },
        {
            "pair_id": 'web_indie_blog_aleksei_8',
            "raw_id": 'web_raw_indie_blog_aleksei_sonnet_opus',
            "model_a": 'claude-sonnet-5.5',
            "model_b": 'claude-opus-5.5',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'coding',
            "influencer_reason": None,
            "quote": 'Sonnet 5.5 beats Opus 5.5 on Terminal-Bench 4.0 (70.6% vs 66.4%) and lands within about two points on CursorBench, GDPval-AA, OSWorld and several other evaluations',
            "notes": 'Aleksei Aleinikov highlights Claude Sonnet 5.5 outscoring Claude Opus 5.5 on Terminal-Bench 4.0 (70.6% vs 66.4%) while staying close across other agentic suites.',
        },
        {
            "pair_id": 'web_indie_blog_flavio_2',
            "raw_id": 'web_raw_indie_blog_flaviocopes_neon',
            "model_a": 'gemini-4-neon',
            "model_b": 'gemini-4-carbon',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'overall',
            "influencer_reason": None,
            "quote": 'Google holds four of the top five spots (Neon, Carbon, Argon, Hydrogen), and the “medium” model beat Carbon (94.4% vs 92.6%).',
            "notes": 'Flavio Copes highlights Gemini 4 Neon outscoring Gemini 4 Carbon on SimpleBench (94.4% vs 92.6%).',
        },
        {
            "pair_id": 'web_indie_blog_flavio_3',
            "raw_id": 'web_raw_indie_blog_flaviocopes_neon',
            "model_a": 'claude-fable-5.2',
            "model_b": 'gemini-4-carbon',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'overall',
            "influencer_reason": None,
            "quote": "│ 0 │ 'Claude Fable 5.2' │ '1st' │ '94.9%' │ '$40' │ 537 │ '$5.15' │\n│ 1 │ 'Gemini 4 Neon' │ '2nd' │ '94.4%' │ '$15' │ 2385 │ '$7.99' │\n│ 2 │ 'Gemini 4 Carbon' │ '3rd' │ '92.6%' │ '$10' │ 7456 │ '$16.21' │",
            "notes": "In Flavio Copes's SimpleBench breakdown, Claude Fable 5.2 (1st, 94.9%) outperforms Gemini 4 Carbon (3rd, 92.6%).",
        },
        {
            "pair_id": 'web_indie_blog_flavio_4',
            "raw_id": 'web_raw_indie_blog_flaviocopes_neon',
            "model_a": 'gemini-4-carbon',
            "model_b": 'claude-opus-5.5',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'overall',
            "influencer_reason": None,
            "quote": "│ 2 │ 'Gemini 4 Carbon' │ '3rd' │ '92.6%' │ '$10' │ 7456 │ '$16.21' │\n│ 3 │ 'Gemini 4 Argon' │ '4th' │ '91.7%' │ '$10' │ 520 │ '$1.23' │\n│ 4 │ 'Gemini 4 Hydrogen' │ '5th' │ '91.7%' │ '$7.5' │ 2861 │ '$4.71' │\n│ 5 │ 'Claude Opus 5.5' │ '6th' │ '88.4%' │ '$20' │ 575 │ '$2.74' │",
            "notes": "In Flavio Copes's SimpleBench results, Gemini 4 Carbon (92.6%, 3rd) outscores Claude Opus 5.5 (88.4%, 6th).",
        },
        {
            "pair_id": 'web_indie_blog_flavio_5',
            "raw_id": 'web_raw_indie_blog_flaviocopes_neon',
            "model_a": 'gemini-4-hydrogen',
            "model_b": 'claude-opus-5.5',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'overall',
            "influencer_reason": None,
            "quote": "│ 4 │ 'Gemini 4 Hydrogen' │ '5th' │ '91.7%' │ '$7.5' │ 2861 │ '$4.71' │\n│ 5 │ 'Claude Opus 5.5' │ '6th' │ '88.4%' │ '$20' │ 575 │ '$2.74' │",
            "notes": "In Flavio Copes's SimpleBench results, Gemini 4 Hydrogen (91.7%, 5th) places ahead of Claude Opus 5.5 (88.4%, 6th).",
        },
        {
            "pair_id": 'web_indie_blog_flavio_6',
            "raw_id": 'web_raw_indie_blog_flaviocopes_neon',
            "model_a": 'gemini-4-hydrogen',
            "model_b": 'gpt-6.2-astra',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'overall',
            "influencer_reason": None,
            "quote": "│ 4 │ 'Gemini 4 Hydrogen' │ '5th' │ '91.7%' │ '$7.5' │ 2861 │ '$4.71' │\n│ 5 │ 'Claude Opus 5.5' │ '6th' │ '88.4%' │ '$20' │ 575 │ '$2.74' │\n│ 6 │ 'GPT-6.2 Astra' │ '17th' │ '77.3%' │ '$40' │ 69 │ '$0.96' │",
            "notes": "In Flavio Copes's SimpleBench results, Gemini 4 Hydrogen (91.7%, 5th) strongly beats GPT-6.2 Astra (77.3%, 17th).",
        },
        {
            "pair_id": 'web_indie_blog_flavio_7',
            "raw_id": 'web_raw_indie_blog_flaviocopes_neon',
            "model_a": 'claude-opus-5.5',
            "model_b": 'gemini-4-carbon',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'speed_value',
            "influencer_reason": None,
            "quote": 'Neon was cheaper per token than Opus 5.5, spent almost 8x as many reasoning tokens, and ended up costing 3x more for that prompt. Carbon is even more extreme on SimpleBench at 7,456 output tokens and $16.21 per run, even with its $2 / $10 promotional token price.',
            "notes": "Flavio Copes shows Gemini 4 Carbon's extreme 7,456-token thinking habit makes it $16.21 per SimpleBench run vs $2.74 for Claude Opus 5.5.",
        },
        {
            "pair_id": 'web_indie_blog_flavio_8',
            "raw_id": 'web_raw_indie_blog_flavio_names',
            "model_a": 'gemini-4-neon',
            "model_b": 'gemini-4-carbon',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'speed_value',
            "influencer_reason": None,
            "quote": 'Carbon got every answer right but thought for much longer and cost more per task than Neon, even back when it had a lower introductory token price.',
            "notes": "In Flavio Copes's hands-on comparison, Gemini 4 Neon finished faster and cost less per task than Gemini 4 Carbon even during Carbon's promo window.",
        },
        {
            "pair_id": 'web_indie_blog_moruku36_0',
            "raw_id": 'web_raw_indie_blog_devto_moruku36_carbon_hyd',
            "model_a": 'gemini-4-carbon',
            "model_b": 'gemini-4-hydrogen',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'reasoning_architecture',
            "influencer_reason": None,
            "quote": 'Orchestrator divides roles within a single session. First, Carbon examines the dependencies in read-only mode and decides in advance when the plan should be revisited. Hydrogen then does the actual editing and testing. If it gets stuck, the work goes back to Carbon, which revises the plan, and Hydrogen resumes.',
            "notes": 'Independent Antigravity practitioner assigns Gemini 4 Carbon to deep dependency analysis and architectural replanning while delegating edits to Gemini 4 Hydrogen.',
        },
        {
            "pair_id": 'web_indie_blog_moruku36_1',
            "raw_id": 'web_raw_indie_blog_devto_moruku36_carbon_hyd',
            "model_a": 'gemini-4-hydrogen',
            "model_b": 'gemini-4-carbon',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'speed_value',
            "influencer_reason": None,
            "quote": 'a Carbon + Hydrogen Orchestrator running in a single conversation reportedly achieved a success rate close to Carbon alone, while consuming 24% less quota on average and finishing 19% faster.',
            "notes": 'Same practitioner highlights offloading execution to Gemini 4 Hydrogen cuts quota consumption by 24% and completion time by 19% compared to running Gemini 4 Carbon alone.',
        },
        {
            "pair_id": 'web_indie_blog_sudodevesh_0',
            "raw_id": 'web_raw_indie_blog_devto_sudodevesh_claude55',
            "model_a": 'claude-sonnet-5.5',
            "model_b": 'claude-opus-5.5',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'speed_value',
            "influencer_reason": None,
            "quote": 'Opus wins on ~10% of tasks: multi-step reasoning, complex refactoring, novel problems.\nFor everything else? Sonnet crushes it. Cheaper, faster, good enough.',
            "notes": 'Hands-on production code test by Devesh Korde concludes Claude Sonnet 5.5 crushes Claude Opus 5.5 on ~90% of tasks as a faster, cheaper workhorse ($0.011 vs $0.042/req).',
        },
        {
            "pair_id": 'web_indie_blog_sudodevesh_1',
            "raw_id": 'web_raw_indie_blog_devto_sudodevesh_claude55',
            "model_a": 'claude-opus-5.5',
            "model_b": 'claude-sonnet-5.5',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'reasoning_architecture',
            "influencer_reason": None,
            "quote": 'Opus wins on ~10% of tasks: multi-step reasoning, complex refactoring, novel problems.',
            "notes": 'In the same hands-on evaluation, Devesh Korde finds Claude Opus 5.5 beats Sonnet 5.5 (95% vs 90% accuracy) on complex refactoring and multi-step reasoning.',
        },
        {
            "pair_id": 'web_indie_blog_albe_0',
            "raw_id": 'web_raw_indie_blog_devto_albe_sonnet55',
            "model_a": 'claude-sonnet-5.5',
            "model_b": 'claude-opus-5.5',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'speed_value',
            "influencer_reason": None,
            "quote": "Sonnet 5.5 is the second model in Anthropic's 5.5 family, positioned as a faster, more economical alternative to the top-tier Claude Opus 5.5. Where Opus is designed for complex tasks requiring careful judgment, Sonnet is aimed at well-defined, everyday work.",
            "notes": 'Alberto Montagnese highlights Claude Sonnet 5.5 as the faster, more economical choice over Opus 5.5 for routine engineering tasks.',
        },
        {
            "pair_id": 'web_indie_blog_albe_1',
            "raw_id": 'web_raw_indie_blog_devto_albe_sonnet55',
            "model_a": 'claude-opus-5.5',
            "model_b": 'claude-sonnet-5.5',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'reasoning_architecture',
            "influencer_reason": None,
            "quote": "This is not a frontier model, and Anthropic is clear about that. The company stated that Sonnet 5.5 does not advance the frontier of its models' capabilities. For high-stakes, complex reasoning, Opus 5.5 remains the recommended choice.",
            "notes": 'Alberto Montagnese emphasizes Claude Opus 5.5 remains the clear choice over Sonnet 5.5 for high-stakes, complex reasoning.',
        },
        {
            "pair_id": 'web_indie_blog_shaktitiwari_0',
            "raw_id": 'web_raw_indie_blog_devto_shaktitiwari_opus55',
            "model_a": 'claude-opus-5.5',
            "model_b": 'claude-fable-5.2',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'speed_value',
            "influencer_reason": None,
            "quote": 'Q: Is Opus 5.5 better than Fable 5.2?\nOn cost-efficiency and most daily work, yes. On the absolute hardest technical tasks, Fable 5.2 is stronger.',
            "notes": 'Shakti Tiwari recommends Claude Opus 5.5 over Claude Fable 5.2 as the default daily driver for cost-efficiency and routine engineering.',
        },
        {
            "pair_id": 'web_indie_blog_shaktitiwari_1',
            "raw_id": 'web_raw_indie_blog_devto_shaktitiwari_opus55',
            "model_a": 'claude-fable-5.2',
            "model_b": 'claude-opus-5.5',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'reasoning_architecture',
            "influencer_reason": None,
            "quote": 'Fable 5.2 is stronger on the hardest technical work. If you are doing novel research or extremely complex migrations',
            "notes": 'Shakti Tiwari confirms Claude Fable 5.2 outperforms Claude Opus 5.5 on novel research and extremely complex migrations.',
        },
        {
            "pair_id": 'web_indie_blog_shaktitiwari_2',
            "raw_id": 'web_raw_indie_blog_devto_shaktitiwari_opus55',
            "model_a": 'claude-opus-5.5',
            "model_b": 'gpt-6.2-sol',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'coding',
            "influencer_reason": None,
            "quote": 'Opus leads on agentic coding and knowledge-work Elo; Sol is cheaper and competitive on code review. Test both in your harness.',
            "notes": 'Shakti Tiwari ranks Claude Opus 5.5 ahead of GPT-6.2 Sol on agentic coding and knowledge work.',
        },
        {
            "pair_id": 'web_indie_blog_shaktitiwari_3',
            "raw_id": 'web_raw_indie_blog_devto_shaktitiwari_opus55',
            "model_a": 'claude-opus-5.5',
            "model_b": 'claude-sonnet-5.5',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'coding',
            "influencer_reason": None,
            "quote": 'Sonnet 5.5 → routine coding, PR review\nOpus 5.5 → implementation, refactors, analysis\nFable 5.2 → hardest migrations, research, advisor',
            "notes": 'Shakti Tiwari tiers Claude Opus 5.5 above Claude Sonnet 5.5 for full implementations, refactors, and deeper engineering analysis.',
        },
        {
            "pair_id": 'web_indie_blog_shaktitiwari_4',
            "raw_id": 'web_raw_indie_blog_devto_shaktitiwari_opus55',
            "model_a": 'claude-fable-5.2',
            "model_b": 'claude-sonnet-5.5',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'reasoning_architecture',
            "influencer_reason": None,
            "quote": 'Sonnet 5.5 → routine coding, PR review\nOpus 5.5 → implementation, refactors, analysis\nFable 5.2 → hardest migrations, research, advisor',
            "notes": 'In the same Anthropic tier breakdown, Claude Fable 5.2 sits clearly above Claude Sonnet 5.5 for hardest migrations and architectural advisory.',
        },
        {
            "pair_id": 'web_indie_blog_ahmet_0',
            "raw_id": 'web_raw_indie_blog_ahmet_4way',
            "model_a": 'gemini-4-neon',
            "model_b": 'gemini-4-carbon',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'speed_value',
            "influencer_reason": None,
            "quote": 'both score 60 on AA v5.0.1, but Neon finishes in less than half the time (14.8 min vs. 36.1 min) and costs less per task ($3.74 vs. $4.90). Neon also leads on science and security patching, while Carbon stays slightly ahead on GraphWalks and hallucination restraint (11.4% vs. 13.9%).',
            "notes": 'Independent engineer Ahmet Balaman notes Gemini 4 Neon matches Carbon on AA v5.0.1 in under half the time (14.8 vs 36.1 min) and lower per-task cost ($3.74 vs $4.90).',
        },
        {
            "pair_id": 'web_indie_blog_ahmet_1',
            "raw_id": 'web_raw_indie_blog_ahmet_4way',
            "model_a": 'gemini-4-carbon',
            "model_b": 'gemini-4-neon',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'reasoning_architecture',
            "influencer_reason": None,
            "quote": "Agents' Last Exam v1.1 (77.4% vs. 75.8%), GraphWalks (96.2% vs. 95.2%), ExploitGym (though using twice Neon's tokens), and a lower AA-Omniscience hallucination rate (11.4% vs. 13.9%).",
            "notes": "Ahmet Balaman documents Gemini 4 Carbon leading Gemini 4 Neon on Agents' Last Exam (77.4% vs 75.8%), GraphWalks, and lower hallucination rate (11.4% vs 13.9%).",
        },
        {
            "pair_id": 'web_indie_blog_ahmet_2',
            "raw_id": 'web_raw_indie_blog_ahmet_4way',
            "model_a": 'gemini-4-hydrogen',
            "model_b": 'gemini-4-neon',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'reasoning_architecture',
            "influencer_reason": None,
            "quote": "On AA-Omniscience v1.1, Neon's hallucination rate (13.9%–14.4%) beats competitor models (50.3%–55.4%) by a wide margin, but trails Argon (4.3%), Hydrogen (8.5%), and Carbon (11.4%).",
            "notes": "Ahmet Balaman highlights Gemini 4 Hydrogen's lower hallucination rate (8.5%) compared to Gemini 4 Neon (13.9-14.4%) on AA-Omniscience v1.1.",
        },
        {
            "pair_id": 'web_indie_blog_ahmet_3',
            "raw_id": 'web_raw_indie_blog_ahmet_4way',
            "model_a": 'gemini-4-carbon',
            "model_b": 'gpt-6.2-sol',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'reasoning_architecture',
            "influencer_reason": None,
            "quote": "Yes slightly: on AA-Omniscience v1.1, Neon's 13.9%–14.4% hallucination rate is higher than Argon (4.3%), Hydrogen (8.5%), and Carbon (11.4%), though much lower than Opus 5.5 (50.3%) and GPT-6.2 Sol (55.4%).",
            "notes": "Ahmet Balaman highlights Gemini 4 Carbon's far stronger factual restraint (11.4% hallucination) compared to GPT-6.2 Sol (55.4%).",
        },
        {
            "pair_id": 'web_indie_blog_ahmet_4',
            "raw_id": 'web_raw_indie_blog_ahmet_hyd_sonnet',
            "model_a": 'gemini-4-hydrogen',
            "model_b": 'claude-sonnet-5.5',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'speed_value',
            "influencer_reason": None,
            "quote": 'Hydrogen high (51) and Sonnet 5.5 xhigh (50) are almost level. Hydrogen does it at less than half the cost and in about half the time.',
            "notes": 'Ahmet Balaman finds Gemini 4 Hydrogen High matches Claude Sonnet 5.5 xhigh (51 vs 50) at under half the cost and half the latency.',
        },
        {
            "pair_id": 'web_indie_blog_ahmet_5',
            "raw_id": 'web_raw_indie_blog_ahmet_hyd_sonnet',
            "model_a": 'claude-sonnet-5.5',
            "model_b": 'gemini-4-hydrogen',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'coding',
            "influencer_reason": None,
            "quote": 'On Terminal-Bench 4.1, Claude Sonnet 5.5 scores 63.9% and Hydrogen 57.0%.',
            "notes": 'On terminal-based coding (Terminal-Bench 4.1), Ahmet Balaman notes Claude Sonnet 5.5 leads Gemini 4 Hydrogen (63.9% vs 57.0%).',
        },
        {
            "pair_id": 'web_indie_blog_fundaai_0',
            "raw_id": 'web_raw_indie_blog_fundaai_ds1017',
            "model_a": 'claude-opus-5.5',
            "model_b": 'deepseek-v4.1-flash-1017',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'coding',
            "influencer_reason": None,
            "quote": 'Opus 5.5 retains a clear lead, and 1017 has not narrowed the gap.',
            "notes": 'Independent Substack analysis of DeepSeek V4.1-Flash-1017 concludes Claude Opus 5.5 retains a clear capability lead (60-66.4 vs 42.3 on Terminal-Bench 4.0).',
        },
        {
            "pair_id": 'web_indie_blog_diwakar_0',
            "raw_id": 'web_raw_indie_blog_devto_diwakar_rush',
            "model_a": 'claude-sonnet-5.5',
            "model_b": 'gpt-6-luna',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'overall',
            "influencer_reason": None,
            "quote": 'Use free Claude with Sonnet 5.5 for writing, studying, and coding questions.\nUse ChatGPT Free with GPT-6 Luna when you want a calculator, comparison, or diagram inside the answer.',
            "notes": 'Independent builder recommends Claude Sonnet 5.5 over GPT-6 Luna for substantive writing, studying, and coding questions.',
        },
        {
            "pair_id": 'web_indie_blog_diwakar_1',
            "raw_id": 'web_raw_indie_blog_devto_diwakar_rush',
            "model_a": 'gpt-6-luna',
            "model_b": 'claude-sonnet-5.5',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'speed_value',
            "influencer_reason": None,
            "quote": 'For an app, test Haiku 5.5 or GPT-6 Luna first. Move up to Terra or Sonnet only when the small model clearly fails your task.',
            "notes": 'For cost-sensitive high-volume side-project API apps ($0.10/$0.50), the same builder advises starting on GPT-6 Luna before escalating to pricier Claude Sonnet 5.5.',
        },
        {
            "pair_id": 'web_indie_blog_tokenmargin_0',
            "raw_id": 'web_raw_indie_blog_devto_tokenmargindev_econ',
            "model_a": 'deepseek-v4.1-flash-1017',
            "model_b": 'claude-sonnet-5.5',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'speed_value',
            "influencer_reason": None,
            "quote": 'Route per-session/per-task by default: classify complexity at Turn 1 so 80% of full sessions stay pinned to Flash and 20% stay pinned to Sonnet (each keeps its own warm KV cache).',
            "notes": 'Practitioner analyzing Nov 2026 frontier token economics routes 80% of sessions to DeepSeek V4.1 Flash to save cost while keeping KV caches warm.',
        },
        {
            "pair_id": 'web_indie_blog_tokenmargin_1',
            "raw_id": 'web_raw_indie_blog_devto_tokenmargindev_econ',
            "model_a": 'claude-sonnet-5.5',
            "model_b": 'deepseek-v4.1-flash-1017',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'reasoning_architecture',
            "influencer_reason": None,
            "quote": "One-way ratchet on escalations: if Turn 11 genuinely needs Sonnet, stay pinned on Sonnet for the rest of that task (or until a natural checkpoint) instead of bouncing back to Flash and letting Sonnet's 5m TTL expire.",
            "notes": 'Same practitioner escalates the hardest 20% of multi-turn tasks from DeepSeek V4.1 Flash to Claude Sonnet 5.5 when complex reasoning is required.',
        },
        {
            "pair_id": 'web_indie_blog_genaiassembling_0',
            "raw_id": 'web_raw_indie_blog_genaiassembling_ds_rebuild',
            "model_a": 'gpt-6.2-astra',
            "model_b": 'deepseek-v4.1-flash-1017',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'coding',
            "influencer_reason": None,
            "quote": 'Overall, GPT-6.2 Astra delivered the strongest and most consistent product report and replica. Its report carefully noted that shared links should be tested in another browser. Its replica even matched the position and size of the mobile input box, while reproducing the core features reasonably completely.',
            "notes": 'In a hands-on 6-model web-app rebuild benchmark, GPT-6.2 Astra outperformed DeepSeek V4.1 Flash on faithful UI replication, PDF parsing, and share-link engineering.',
        },
        {
            "pair_id": 'web_indie_blog_genaiassembling_1',
            "raw_id": 'web_raw_indie_blog_genaiassembling_ds_rebuild',
            "model_a": 'deepseek-v4.1-flash-1017',
            "model_b": 'gpt-6.2-astra',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'reasoning_architecture',
            "influencer_reason": None,
            "quote": 'DeepSeek V4.1 Flash produced the best and most detailed diagram, dividing the web app into eight feature categories. For a single web-assisted answer, it mapped everything from the notice showing how many websites had been searched to inline citation markers, stacked source icons, and the site, date, and summary in the right-hand panel.',
            "notes": 'On product architecture diagramming in the same 6-model test, DeepSeek V4.1 Flash beat GPT-6.2 Astra with far deeper feature decomposition.',
        },
        {
            "pair_id": 'web_indie_blog_genaiassembling_2',
            "raw_id": 'web_raw_indie_blog_genaiassembling_ds_rebuild',
            "model_a": 'gpt-6.2-sol',
            "model_b": 'deepseek-v4.1-flash-1017',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'coding',
            "influencer_reason": None,
            "quote": 'Only Astra and Sol also read the PDF correctly. DeepSeek V4.1 Flash and Hy4 displayed the filenames but could not answer questions about either file’s contents.',
            "notes": 'In the same hands-on rebuild test, GPT-6.2 Sol parsed uploaded text and PDF files properly while DeepSeek V4.1 Flash failed to read file contents.',
        },
        {
            "pair_id": 'web_x_influencer_atomic_chat_0',
            "raw_id": 'web_raw_x_influencer_atomic_chat_2111474429410566422',
            "model_a": 'deepseek-v4.1-flash-1017',
            "model_b": 'gpt-6-luna',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'speed_value',
            "influencer_reason": 'Commercial AI app account on X (@atomic_chat_hq)',
            "quote": "DeepSeek V4.1 Flash 1017 re-created the Tesla Roadster event in 3D voxels for $0.89 while GPT-6 Luna's version cost $1.07",
            "notes": 'Commercial AI app account on X ran a side-by-side 3D voxel build showing DeepSeek V4.1 Flash 1017 finished cheaper than GPT-6 Luna ($0.89 vs $1.07).',
        },
        {
            "pair_id": 'web_youtube_influencer_SvXR3bNktMA_0',
            "raw_id": 'web_raw_youtube_influencer_SvXR3bNktMA',
            "model_a": 'claude-fable-5.2',
            "model_b": 'gemini-4-carbon',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'coding',
            "influencer_reason": 'YouTube AI channel (AICodeKing, 135k subscribers)',
            "quote": '📊 On KingBench 4, Carbon scores 32 out of 60 (53.3%), which is eighth out of 13 models, while Fable 5.2 is first at 70%.',
            "notes": "YouTuber AICodeKing's 6-app KingBench 4 coding evaluation ranks Claude Fable 5.2 #1 (70%) decisively ahead of Gemini 4 Carbon (53.3%).",
        },
        {
            "pair_id": 'web_youtube_influencer_SvXR3bNktMA_1',
            "raw_id": 'web_raw_youtube_influencer_SvXR3bNktMA',
            "model_a": 'gemini-4-carbon',
            "model_b": 'claude-fable-5.2',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'speed_value',
            "influencer_reason": 'YouTube AI channel (AICodeKing, 135k subscribers)',
            "quote": '⚡ All six Carbon builds cost about $23 and used 76 million tokens, while Fable used 212 million tokens and cost about $222.',
            "notes": "In AICodeKing's 6-build test, Gemini 4 Carbon cost roughly 10x less than Claude Fable 5.2 ($23 vs $222) and is recommended for cheap fast first drafts.",
        },
        {
            "pair_id": 'web_youtube_influencer_5gH3SCNCyX4_0',
            "raw_id": 'web_raw_youtube_influencer_5gH3SCNCyX4',
            "model_a": 'gemini-4-carbon',
            "model_b": 'claude-fable-5.2',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'overall',
            "influencer_reason": 'YouTube AI channel (Evan Burger, 10k subscribers, Skool community promo)',
            "quote": "The final score? Gemini 4 Carbon wins 3-2.\n\nBut the score doesn't tell the whole story.\n\nClaude Fable 5.2 consistently produced smaller, more polished builds, while Gemini 4 Carbon took a completely different approach, sometimes writing 20x more code.",
            "notes": 'YouTuber Evan Burger ran 5 real-world creative and coding challenges and scored Gemini 4 Carbon 3-2 ahead of Claude Fable 5.2.',
        },
        {
            "pair_id": 'web_youtube_influencer_DEtFjIWXtsw_0',
            "raw_id": 'web_raw_youtube_influencer_DEtFjIWXtsw',
            "model_a": 'gpt-6.2-sol',
            "model_b": 'gemini-4-carbon',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'speed_value',
            "influencer_reason": 'YouTube AI channel (Lifey Guy, 29.8k subscribers, affiliate links)',
            "quote": "They cost exactly the same per token today, but Sol finished the Intelligence Index tests for less than a fifth of Carbon's cost per task and answers much sooner, while Carbon scores higher on the brain-heavy and office-work tests.",
            "notes": "YouTuber Lifey Guy's 10-round comparison finds GPT-6.2 Sol beats Gemini 4 Carbon dramatically on per-task cost (<1/5th) and latency.",
        },
        {
            "pair_id": 'web_youtube_influencer_DEtFjIWXtsw_1',
            "raw_id": 'web_raw_youtube_influencer_DEtFjIWXtsw',
            "model_a": 'gemini-4-carbon',
            "model_b": 'gpt-6.2-sol',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'reasoning_architecture',
            "influencer_reason": 'YouTube AI channel (Lifey Guy, 29.8k subscribers, affiliate links)',
            "quote": 'while Carbon scores higher on the brain-heavy and office-work tests.',
            "notes": 'In the same 10-round review, Gemini 4 Carbon outperforms GPT-6.2 Sol on reasoning-heavy and knowledge-work evaluations.',
        },
        {
            "pair_id": 'web_youtube_influencer_pyoFtrZ1ePU_0',
            "raw_id": 'web_raw_youtube_influencer_pyoFtrZ1ePU',
            "model_a": 'gemini-4-hydrogen',
            "model_b": 'deepseek-v4.1-flash-1017',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'coding',
            "influencer_reason": 'YouTube AI channel (抡锤者, 15.4k subscribers)',
            "quote": '最近 DeepSeek 的模型体验有所下降，使用中会遇到卡顿和降速。我猜这可能和网络、算力压力等因素有关，也建议大家在新版本发布前，根据工作流调整用量。对比较重的开发任务，我会考虑使用 GPT-6.2 Sol；需要处理长链任务和云端操作时，Gemini 4 Hydrogen 配合 Antigravity 的体验不错。',
            "notes": 'Chinese YouTube developer channel switches off sluggish DeepSeek V4.1 Flash to Gemini 4 Hydrogen in Antigravity for long-chain agentic workflows.',
        },
        {
            "pair_id": 'web_youtube_influencer_pyoFtrZ1ePU_1',
            "raw_id": 'web_raw_youtube_influencer_pyoFtrZ1ePU',
            "model_a": 'gpt-6.2-sol',
            "model_b": 'deepseek-v4.1-flash-1017',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'coding',
            "influencer_reason": 'YouTube AI channel (抡锤者, 15.4k subscribers)',
            "quote": '最近 DeepSeek 的模型体验有所下降，使用中会遇到卡顿和降速。我猜这可能和网络、算力压力等因素有关，也建议大家在新版本发布前，根据工作流调整用量。对比较重的开发任务，我会考虑使用 GPT-6.2 Sol；需要处理长链任务和云端操作时，Gemini 4 Hydrogen 配合 Antigravity 的体验不错。',
            "notes": 'Same YouTube developer replaces degraded DeepSeek V4.1 Flash with GPT-6.2 Sol in Codex for heavier software development tasks.',
        },
        {
            "pair_id": 'web_youtube_influencer_f75NLcBDTA4_0',
            "raw_id": 'web_raw_youtube_influencer_f75NLcBDTA4',
            "model_a": 'claude-opus-5.5',
            "model_b": 'claude-sonnet-5.5',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'coding',
            "influencer_reason": 'YouTube AI channel (The Stack, 15.3k subscribers)',
            "quote": "On 13 difficult known-bug cases, Sonnet 5.5 caught 6 actionable issues, while Opus 5.5 caught 8 in CodeRabbit's Standard review pipeline and 10 in its Max pipeline, a small sample.",
            "notes": 'YouTube channel The Stack highlights Claude Opus 5.5 catching 8-10 hard bugs vs 6 for Claude Sonnet 5.5 and recommends Opus for intricate multi-file debugging.',
        },
        {
            "pair_id": 'web_youtube_influencer_f75NLcBDTA4_1',
            "raw_id": 'web_raw_youtube_influencer_f75NLcBDTA4',
            "model_a": 'claude-sonnet-5.5',
            "model_b": 'claude-opus-5.5',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'speed_value',
            "influencer_reason": 'YouTube AI channel (The Stack, 15.3k subscribers)',
            "quote": 'The verdict: make Sonnet 5.5 your default for bounded, everyday tasks you can verify, and keep Opus 5.5 for intricate multi-file debugging or subtle logic where Sonnet keeps missing requirements.',
            "notes": 'The Stack recommends Claude Sonnet 5.5 as the faster everyday default (29m vs 44m on Brick Studio) while reserving Opus 5.5 for subtle multi-file bugs.',
        },
        {
            "pair_id": 'web_youtube_influencer_7UI18wUJ7KY_0',
            "raw_id": 'web_raw_youtube_influencer_7UI18wUJ7KY',
            "model_a": 'gemini-4-carbon',
            "model_b": 'claude-opus-5.5',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'coding',
            "influencer_reason": 'YouTube tech channel with Amazon affiliate links (hometechfun, 1.79k subscribers)',
            "quote": 'Google DeepMind just dropped Gemini 4 Carbon—topping global reasoning benchmarks and crushing Claude Opus 5.5 in complex 3D engineering—yet millions of developers rushing to try it found total silence. In this deep dive, we examine real-world user test cases from early-access creators (including a city-scale Three.js model of Oxford and a 222-part exploding mechanical eye generated in 29 minutes)',
            "notes": 'YouTube tech reviewer highlights Gemini 4 Carbon outperforming Claude Opus 5.5 on complex 3D engineering demos and reasoning benchmarks.',
        },
        {
            "pair_id": 'web_youtube_influencer_nLwSQq3xYE_3',
            "raw_id": 'web_raw_youtube_influencer_n-LwSQq3xYE',
            "model_a": 'gemini-4-neon',
            "model_b": 'gemini-4-carbon',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'coding',
            "influencer_reason": 'High-subscriber YouTube AI influencer (David Ondrej, 429k subscribers, Higgsfield sponsor)',
            "quote": "we got Gemini for Neon, which is way cheaper to run than Gemini for Carbon. It's also way faster and it's better. Like it's literally cheaper, faster, and better.",
            "notes": 'David Ondrej replaced Gemini 4 Carbon with Gemini 4 Neon in his code-review workflow, calling Neon cheaper, faster, and better.',
        },
        {
            "pair_id": 'web_youtube_influencer_o1vrA4uo0_3',
            "raw_id": 'web_raw_youtube_influencer_o1vr-A4_uo0',
            "model_a": 'gemini-4-neon',
            "model_b": 'gemini-4-carbon',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'overall',
            "influencer_reason": 'High-subscriber YouTube AI channel (Mark Santos, 207k subscribers)',
            "quote": 'And you may not even need Carbon because Neon scored a whole point above Carbon on the Artificial Analysis Index.',
            "notes": 'YouTuber Mark Santos advises viewers they may not need Ultra-gated Gemini 4 Carbon since Gemini 4 Neon outscored it on Artificial Analysis.',
        },
        {
            "pair_id": 'web_media_blog_bito_2',
            "raw_id": 'web_raw_media_blog_bito_carbon_opus_fable',
            "model_a": 'claude-opus-5.5',
            "model_b": 'gemini-4-carbon',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'coding',
            "influencer_reason": 'Commercial AI coding tool vendor blog (bito.ai)',
            "quote": '79.5% overall, behind Claude Opus 5.5 (85.0%) and Claude Fable 5.2 (83.1%). It scored 76.3% on long agentic sessions and 89.1% on one-shot questions.',
            "notes": "Bito's coding benchmark puts Claude Opus 5.5 (85.0%) clearly ahead of Gemini 4 Carbon (79.5%).",
        },
        {
            "pair_id": 'web_media_blog_bito_3',
            "raw_id": 'web_raw_media_blog_bito_carbon_opus_fable',
            "model_a": 'claude-fable-5.2',
            "model_b": 'gemini-4-carbon',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'coding',
            "influencer_reason": 'Commercial AI coding tool vendor blog (bito.ai)',
            "quote": '79.5% overall, behind Claude Opus 5.5 (85.0%) and Claude Fable 5.2 (83.1%). It scored 76.3% on long agentic sessions and 89.1% on one-shot questions.',
            "notes": "In Bito's agentic coding benchmark, Claude Fable 5.2 (83.1%) outscores Gemini 4 Carbon (79.5%).",
        },
        {
            "pair_id": 'web_media_blog_bito_4',
            "raw_id": 'web_raw_media_blog_bito_carbon_opus_fable',
            "model_a": 'gemini-4-carbon',
            "model_b": 'claude-sonnet-5.5',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'coding',
            "influencer_reason": 'Commercial AI coding tool vendor blog (bito.ai)',
            "quote": 'Carbon is 12 points ahead of Haiku 5.5 and nearly 14 ahead of Sonnet 5.5.',
            "notes": "In Bito's multi-turn coding evaluation, Gemini 4 Carbon beats Claude Sonnet 5.5 by nearly 14 percentage points.",
        },
        {
            "pair_id": 'web_media_blog_bito_5',
            "raw_id": 'web_raw_media_blog_bito_neon_opus_sonnet',
            "model_a": 'gemini-4-neon',
            "model_b": 'claude-sonnet-5.5',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'coding',
            "influencer_reason": 'Commercial AI coding tool vendor blog (bito.ai)',
            "quote": 'Gemini 4 Neon scored 79.8% overall, 7 points behind Claude Opus 5.5 (86.9%) and well ahead of Claude Sonnet 5.5 (72.3%) and Haiku 5.5 (70.9%).',
            "notes": "Bito's coding benchmark shows Gemini 4 Neon (79.8%) clearly outscores Claude Sonnet 5.5 (72.3%) by 7.5 points.",
        },
        {
            "pair_id": 'web_media_blog_bito_6',
            "raw_id": 'web_raw_media_blog_bito_neon_opus_sonnet',
            "model_a": 'claude-opus-5.5',
            "model_b": 'claude-sonnet-5.5',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'coding',
            "influencer_reason": 'Commercial AI coding tool vendor blog (bito.ai)',
            "quote": 'Gemini 4 Neon scored 79.8% overall, 7 points behind Claude Opus 5.5 (86.9%) and well ahead of Claude Sonnet 5.5 (72.3%) and Haiku 5.5 (70.9%).',
            "notes": "Bito's coding agent suite places Claude Opus 5.5 (86.9%) 14.6 points ahead of Claude Sonnet 5.5 (72.3%).",
        },
        {
            "pair_id": 'web_media_blog_bito_7',
            "raw_id": 'web_raw_media_blog_bito_hyd_sonnet',
            "model_a": 'gemini-4-hydrogen',
            "model_b": 'claude-sonnet-5.5',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'coding',
            "influencer_reason": 'Commercial AI coding tool vendor blog (bito.ai)',
            "quote": 'Hydrogen scored 77.6% overall, ahead of Claude Sonnet 5.5 (72.3%) and Haiku 5.5 (70.9%), level with GPT-6.1 Sol (77.5%) and 3 points behind Gemini 4 Carbon.',
            "notes": "Bito's coding evaluation scores Gemini 4 Hydrogen (77.6%) ahead of Claude Sonnet 5.5 (72.3%) overall.",
        },
        {
            "pair_id": 'web_media_blog_bito_8',
            "raw_id": 'web_raw_media_blog_bito_hyd_sonnet',
            "model_a": 'claude-opus-5.5',
            "model_b": 'gemini-4-hydrogen',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'coding',
            "influencer_reason": 'Commercial AI coding tool vendor blog (bito.ai)',
            "quote": 'Not overall. Opus scored 86.9% to Hydrogen’s 77.6%.',
            "notes": "In Bito's coding benchmark, Claude Opus 5.5 (86.9%) beats Gemini 4 Hydrogen (77.6%) by 9.3 points overall.",
        },
        {
            "pair_id": 'web_media_blog_bito_9',
            "raw_id": 'web_raw_media_blog_bito_hyd_sonnet',
            "model_a": 'gemini-4-carbon',
            "model_b": 'gemini-4-hydrogen',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'coding',
            "influencer_reason": 'Commercial AI coding tool vendor blog (bito.ai)',
            "quote": 'Carbon is 3 points more accurate overall (80.7% to 77.6%)',
            "notes": 'Bito measures Gemini 4 Carbon 3.1 points more accurate than Gemini 4 Hydrogen overall on agentic coding (80.7% vs 77.6%).',
        },
        {
            "pair_id": 'web_media_blog_bito_10',
            "raw_id": 'web_raw_media_blog_bito_hy4_ds',
            "model_a": 'claude-opus-5.5',
            "model_b": 'deepseek-v4.1-flash-1017',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'coding',
            "influencer_reason": 'Commercial AI coding tool vendor blog (bito.ai)',
            "quote": 'Well. Hy4 Flash scored 81.1% on single questions about a codebase, a little above DeepSeek V4.1 Flash 1017’s 80.7% and well above Claude Haiku 5.5 (69.9%) and Sonnet 5.5 (57.7%). Only Claude Opus 5.5 did better, at 87.5%.',
            "notes": "Bito's codebase benchmark shows Claude Opus 5.5 (87.5% one-shot, 84.1% medium) clearly ahead of DeepSeek V4.1 Flash 1017 (80.7% one-shot, 73.2% overall).",
        },
        {
            "pair_id": 'web_media_blog_bito_11',
            "raw_id": 'web_raw_media_blog_bito_hy4_ds',
            "model_a": 'deepseek-v4.1-flash-1017',
            "model_b": 'claude-sonnet-5.5',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'coding',
            "influencer_reason": 'Commercial AI coding tool vendor blog (bito.ai)',
            "quote": 'Well. Hy4 Flash scored 81.1% on single questions about a codebase, a little above DeepSeek V4.1 Flash 1017’s 80.7% and well above Claude Haiku 5.5 (69.9%) and Sonnet 5.5 (57.7%).',
            "notes": "In Bito's single-question codebase eval, DeepSeek V4.1 Flash 1017 (80.7%) strongly outperformed Claude Sonnet 5.5 (57.7%).",
        },
        {
            "pair_id": 'web_media_blog_bito_12',
            "raw_id": 'web_raw_media_blog_bito_sol_astra_opus',
            "model_a": 'gpt-6.2-sol',
            "model_b": 'claude-sonnet-5.5',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'coding',
            "influencer_reason": 'Commercial AI coding tool vendor blog (bito.ai)',
            "quote": 'If you want an OpenAI model, use GPT-6.2 Sol at high effort: it beats GPT-6.1 Sol, Sonnet 5.5 and Haiku 5.5, makes very few misleading claims and costs about 40% as much as Opus per session, though sessions run long.',
            "notes": "Bito's multi-turn coding evaluation shows GPT-6.2 Sol at high effort (76.5%) clearly beats Claude Sonnet 5.5.",
        },
        {
            "pair_id": 'web_media_blog_bito_13',
            "raw_id": 'web_raw_media_blog_bito_sol_astra_opus',
            "model_a": 'gpt-6.2-astra',
            "model_b": 'claude-sonnet-5.5',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'coding',
            "influencer_reason": 'Commercial AI coding tool vendor blog (bito.ai)',
            "quote": 'Both finished well ahead of Claude Sonnet 5.5 and Haiku 5.5, on hard sessions (about 76% against 68% and 67%) and on one-shot questions',
            "notes": "In Bito's hard coding sessions, GPT-6.2 Astra (~77%) finishes clearly ahead of Claude Sonnet 5.5 (68%).",
        },
        {
            "pair_id": 'web_media_blog_bito_14',
            "raw_id": 'web_raw_media_blog_bito_sol_astra_opus',
            "model_a": 'gemini-4-carbon',
            "model_b": 'gpt-6.2-astra',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'speed_value',
            "influencer_reason": 'Commercial AI coding tool vendor blog (bito.ai)',
            "quote": 'We wouldn’t pay for Astra for coding. Fable 5.2 beats it for the same money, and Gemini 4 Carbon matches it on hard sessions (76.3%) for $2.75 a session.',
            "notes": 'Bito recommends skipping GPT-6.2 Astra ($8.19/session) because Gemini 4 Carbon matches its hard-session coding score (76.3%) at $2.75/session.',
        },
        {
            "pair_id": 'web_media_blog_plotly_0',
            "raw_id": 'web_raw_media_blog_plotly_gemini4_3way',
            "model_a": 'gemini-4-hydrogen',
            "model_b": 'gemini-4-neon',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'speed_value',
            "influencer_reason": 'Commercial data-viz vendor engineering blog (plotly.com)',
            "quote": "It scored a perfect 43 of 43, like Neon, for $6.36 a run against Neon's $17.03 (about 37% of the cost), and its median question took 32 seconds against Neon's 46.",
            "notes": "Plotly Engineering's 43-question benchmark found Gemini 4 Hydrogen tied Neon at 43/43 for 37% of the cost ($6.36 vs $17.03) and faster latency (32s vs 46s).",
        },
        {
            "pair_id": 'web_media_blog_plotly_1',
            "raw_id": 'web_raw_media_blog_plotly_gemini4_3way',
            "model_a": 'gemini-4-hydrogen',
            "model_b": 'gemini-4-carbon',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'speed_value',
            "influencer_reason": 'Commercial data-viz vendor engineering blog (plotly.com)',
            "quote": "Hydrogen and Neon read and wrote about the same number of tokens, 18.0 million against 20.1 million. Neon costs more because its list price is twice Hydrogen's. Carbon used the most tokens, 29.5 million, but its introductory price kept its run at $11.55.",
            "notes": "In Plotly Engineering's 3-way Gemini 4 test, Gemini 4 Hydrogen achieved 43/43 at $6.36 using 18M tokens vs Gemini 4 Carbon using 29.5M tokens ($11.55 intro / $23.10 standard).",
        },
        {
            "pair_id": 'web_media_blog_mindstudio_1',
            "raw_id": 'web_raw_media_blog_mindstudio_carbon_fable',
            "model_a": 'claude-fable-5.2',
            "model_b": 'gemini-4-carbon',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'coding',
            "influencer_reason": 'Commercial AI SaaS blog (mindstudio.ai)',
            "quote": 'On a six-app coding benchmark (King Bench 4), Claude Fable 5.2 beat Gemini 4 Carbon on five builds and tied the sixth, scoring 70% overall against Carbon’s 53.3%. Carbon costs roughly a quarter of Fable’s price through November and finishes most tasks in about half the time, but its final answers routinely overstate what actually works. Fable costs more and runs slower, but its output is more reliable when checked line by line.',
            "notes": "MindStudio's 6-app coding roundup concludes Claude Fable 5.2 beat Gemini 4 Carbon on 5 of 6 builds (70% vs 53.3%) with more reliable line-by-line output.",
        },
        {
            "pair_id": 'web_media_blog_mindstudio_2',
            "raw_id": 'web_raw_media_blog_mindstudio_hyd_review',
            "model_a": 'gemini-4-hydrogen',
            "model_b": 'claude-sonnet-5.5',
            "outcome": 0.5,
            "strength": 'split_tie',
            "task_domain": 'coding',
            "influencer_reason": 'Commercial AI SaaS blog (mindstudio.ai)',
            "quote": 'Hydrogen reportedly led in bug-fixing across a codebase, everyday knowledge work and automation, reading charts and complex documents, and general hard-reasoning questions. Sonnet 5.5 stayed ahead in three specific areas: terminal-based coding, controlling a computer, and science-focused terminal tasks.',
            "notes": "MindStudio's review splits the verdict: Gemini 4 Hydrogen leads codebase bug-fixing and everyday agentic work while Claude Sonnet 5.5 leads terminal coding and computer use.",
        },
        {
            "pair_id": 'web_media_blog_mindstudio_3',
            "raw_id": 'web_raw_media_blog_mindstudio_neon_opus_62',
            "model_a": 'gemini-4-neon',
            "model_b": 'gemini-4-carbon',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'coding',
            "influencer_reason": 'Commercial AI SaaS media blog (mindstudio.ai)',
            "quote": 'Gemini 4 Neon, Google’s quietly released middle-tier model slotted between Gemini 4 Hydrogen and Gemini 4 Carbon, placed second out of 18 models on the KingBench 4 coding benchmark, scoring 37.9 out of 60 (63.2%). It beat Claude Opus 5.5 (34.7), GPT-6.2 Astra (33.9 and 33.6 across two runs), GPT-6.1 Soul (33.0), and both Argon and Carbon from its own Gemini 4 family.',
            "notes": "MindStudio's KingBench 4 coding roundup places Gemini 4 Neon (37.9/60, 2nd overall) clearly ahead of Gemini 4 Carbon.",
        },
        {
            "pair_id": 'web_media_blog_orcarouter_0',
            "raw_id": 'web_raw_media_blog_orcarouter_carbon_astra',
            "model_a": 'gpt-6.2-astra',
            "model_b": 'gemini-4-carbon',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'speed_value',
            "influencer_reason": 'Commercial LLM router vendor blog (orcarouter.ai)',
            "quote": '• Cost per completed task — Carbon $7.76; Astra $2.07 at high, $4.00 at max.',
            "notes": "OrcaRouter's cost breakdown shows GPT-6.2 Astra beats Gemini 4 Carbon decisively on cost per completed task ($2.07-$4.00 vs $7.76) despite higher per-token list rates.",
        },
        {
            "pair_id": 'web_media_blog_orcarouter_1',
            "raw_id": 'web_raw_media_blog_orcarouter_carbon_astra',
            "model_a": 'gemini-4-carbon',
            "model_b": 'gpt-6.2-astra',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'writing_general',
            "influencer_reason": 'Commercial LLM router vendor blog (orcarouter.ai)',
            "quote": 'Carbon leads finance (63 to 59), legal (62 to 56), healthcare (57 to 54) and economics (60 to 58); Astra leads strategy (62 to 61); engineering is a near tie, 65 for Carbon and 64 for Astra. Carbon is the better reader of regulated, knowledge-dense material. Astra is the better operator of tools.',
            "notes": "OrcaRouter's sector breakdown shows Gemini 4 Carbon leads GPT-6.2 Astra across regulated, knowledge-dense reading domains (finance, legal, healthcare, economics).",
        },
        {
            "pair_id": 'web_media_blog_orcarouter_2',
            "raw_id": 'web_raw_media_blog_orcarouter_carbon_sol',
            "model_a": 'gemini-4-carbon',
            "model_b": 'gpt-6.2-sol',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'overall',
            "influencer_reason": 'Commercial LLM router comparison site (orcarouter.ai)',
            "quote": 'Gemini 4 Carbon scores 25% higher than GPT-6.2 Sol on the composite quality index.',
            "notes": "OrcaRouter's comparison page ranks Gemini 4 Carbon 25% ahead of GPT-6.2 Sol on composite quality.",
        },
        {
            "pair_id": 'web_media_blog_orcarouter_3',
            "raw_id": 'web_raw_media_blog_orcarouter_carbon_sol',
            "model_a": 'gpt-6.2-sol',
            "model_b": 'gemini-4-carbon',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'speed_value',
            "influencer_reason": 'Commercial LLM router comparison site (orcarouter.ai)',
            "quote": 'On price, GPT-6.2 Sol is the cheaper option — about 50% below Gemini 4 Carbon on input tokens.',
            "notes": 'OrcaRouter highlights GPT-6.2 Sol as 50% cheaper than Gemini 4 Carbon on both input and output tokens.',
        },
        {
            "pair_id": 'web_media_blog_emergent_0',
            "raw_id": 'web_raw_media_blog_emergent_hyd_sonnet',
            "model_a": 'claude-sonnet-5.5',
            "model_b": 'gemini-4-hydrogen',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'coding',
            "influencer_reason": 'Commercial AI platform blog (emergent.sh)',
            "quote": "Sonnet 5.5 for terminal-heavy coding and computer use. It leads Hydrogen 63.9% to 57.0% on Terminal-Bench 4.1 in Google's own table.",
            "notes": 'Emergent picks Claude Sonnet 5.5 over Gemini 4 Hydrogen for terminal-heavy coding and computer use (63.9% vs 57.0%).',
        },
        {
            "pair_id": 'web_media_blog_emergent_1',
            "raw_id": 'web_raw_media_blog_emergent_hyd_sonnet',
            "model_a": 'gemini-4-hydrogen',
            "model_b": 'claude-sonnet-5.5',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'speed_value',
            "influencer_reason": 'Commercial AI platform blog (emergent.sh)',
            "quote": 'On the Artificial Analysis Intelligence Index, Hydrogen at xhigh effort scores 54 against 55 for Sonnet 5.5 at max, and Hydrogen costs about a third as much per task ($3.16 vs $10.02).',
            "notes": 'Emergent highlights Gemini 4 Hydrogen nearly tying Sonnet 5.5 (54 vs 55) at a third of the per-task cost ($3.16 vs $10.02) and faster throughput (200 vs 144 tok/s).',
        },
        {
            "pair_id": 'web_media_blog_emergent_2',
            "raw_id": 'web_raw_media_blog_emergent_astra_carbon',
            "model_a": 'gpt-6.2-astra',
            "model_b": 'gemini-4-carbon',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'overall',
            "influencer_reason": 'Commercial AI platform blog (emergent.sh)',
            "quote": 'GPT-6.2 Astra (max) scores 62 on the Artificial Analysis Intelligence Index against 60 for Gemini 4 Carbon (high), so Astra leads on raw intelligence.',
            "notes": 'Emergent ranks GPT-6.2 Astra ahead of Gemini 4 Carbon on raw overall intelligence ceiling (62 vs 60 on Artificial Analysis).',
        },
        {
            "pair_id": 'web_media_blog_stackcone_0',
            "raw_id": 'web_raw_media_blog_stackcone_3way',
            "model_a": 'gpt-6.2-sol',
            "model_b": 'claude-sonnet-5.5',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'overall',
            "influencer_reason": 'Commercial AI review blog (stackcone.com)',
            "quote": 'On the Artificial Analysis Intelligence Index, slightly: 57 vs 55, at the same $2/$10 price. GPT-6.1 Sol was also far cheaper per task ($1.27 vs $10.02) at the same score. Sonnet 5.5 is stronger on coding and terminal tasks, with 63.9% on Terminal-Bench in Google’s comparison.',
            "notes": 'StackCone rates GPT-6.2 Sol slightly ahead of Claude Sonnet 5.5 on overall index (57 vs 55) while noting Sonnet leads terminal coding.',
        },
        {
            "pair_id": 'web_media_blog_stackcone_1',
            "raw_id": 'web_raw_media_blog_stackcone_3way',
            "model_a": 'gpt-6.2-sol',
            "model_b": 'gemini-4-hydrogen',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'overall',
            "influencer_reason": 'Commercial AI review blog (stackcone.com)',
            "quote": 'Sol scores higher on the AA Index (57 vs 51 at high, 54 at xhigh). Hydrogen is cheaper at $1.50/$7.50, has a free API tier and is 2.5x faster than Gemini 3.8 Flash. Choose Hydrogen for latency and price, Sol for capability per dollar.',
            "notes": 'StackCone ranks GPT-6.2 Sol ahead of Gemini 4 Hydrogen on overall intelligence (57 vs 51-54), recommending Sol for capability per dollar.',
        },
        {
            "pair_id": 'web_media_blog_stackcone_2',
            "raw_id": 'web_raw_media_blog_stackcone_3way',
            "model_a": 'gemini-4-hydrogen',
            "model_b": 'gpt-6.2-sol',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'speed_value',
            "influencer_reason": 'Commercial AI review blog (stackcone.com)',
            "quote": 'Hydrogen is cheaper at $1.50/$7.50, has a free API tier and is 2.5x faster than Gemini 3.8 Flash. Choose Hydrogen for latency and price, Sol for capability per dollar.',
            "notes": 'StackCone recommends Gemini 4 Hydrogen over GPT-6.2 Sol when low latency, lower token price ($1.50/$7.50), or a free API tier is the priority.',
        },
        {
            "pair_id": 'web_media_blog_eesel_0',
            "raw_id": 'web_raw_media_blog_eesel_hyd',
            "model_a": 'gemini-4-hydrogen',
            "model_b": 'gemini-4-carbon',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'speed_value',
            "influencer_reason": 'Commercial AI SaaS blog (eesel.ai)',
            "quote": "Hydrogen gives you 85% of the score for about a quarter of the cost per task, and finishes in a third of the time (8.3 minutes against Carbon's 25.6).",
            "notes": "eesel AI highlights Gemini 4 Hydrogen delivering 85% of Gemini 4 Carbon's score at one-quarter the cost and one-third the runtime.",
        },
        {
            "pair_id": 'web_media_blog_eesel_1',
            "raw_id": 'web_raw_media_blog_eesel_gpt62_sol',
            "model_a": 'gemini-4-carbon',
            "model_b": 'gpt-6.2-sol',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'reasoning_architecture',
            "influencer_reason": 'Commercial AI SaaS blog (eesel.ai)',
            "quote": "On AA-Omniscience, Sol's hallucination rate is 55% at max effort. That is the share of questions it answers wrongly rather than admitting it does not know. Gemini 4 Carbon sits at 11% on the same test.",
            "notes": "eesel AI flags GPT-6.2 Sol's 55% hallucination rate on AA-Omniscience compared to Gemini 4 Carbon's much stronger 11% factual restraint.",
        },
        {
            "pair_id": 'web_media_blog_coderabbit_0',
            "raw_id": 'web_raw_media_blog_coderabbit_sonnet',
            "model_a": 'claude-opus-5.5',
            "model_b": 'claude-sonnet-5.5',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'coding',
            "influencer_reason": 'Commercial AI code-review vendor blog (coderabbit.ai)',
            "quote": 'Second, on the same 13 Signal cases, Opus 5.5 caught 8 to 10 issues where Sonnet 5.5 caught 6, at higher precision. On the hardest cases the flagship is clearly the stronger reviewer, and Sonnet 5.5 does not close that gap.',
            "notes": "CodeRabbit's PR code-review benchmark shows Claude Opus 5.5 clearly beats Claude Sonnet 5.5 on hard bug detection (8-10/13 vs 6/13 at higher precision).",
        },
        {
            "pair_id": 'web_media_blog_coderabbit_1',
            "raw_id": 'web_raw_media_blog_coderabbit_sonnet',
            "model_a": 'claude-sonnet-5.5',
            "model_b": 'claude-opus-5.5',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'speed_value',
            "influencer_reason": 'Commercial AI code-review vendor blog (coderabbit.ai)',
            "quote": 'Those are different roles. If missing a bug on a high-risk change is the expensive failure, Opus 5.5 is worth its extra tokens. If you are choosing the model for the review pass that runs on every pull request, fast and with comments developers will actually read, Sonnet 5.5 is the first Sonnet we would put on that list.',
            "notes": 'CodeRabbit picks Claude Sonnet 5.5 for fast, cost-efficient review passes on every PR while reserving Opus 5.5 for high-risk changes.',
        },
        {
            "pair_id": 'web_media_blog_beam_1',
            "raw_id": 'web_raw_media_blog_beam_fable_opus',
            "model_a": 'gemini-4-carbon',
            "model_b": 'claude-fable-5.2',
            "outcome": 1.0,
            "strength": 'slight_win',
            "task_domain": 'overall',
            "influencer_reason": 'Commercial AI agent platform blog (beam.ai)',
            "quote": "On AutomationBench, the business-workflow test in Anthropic's own table, Gemini 4 Carbon scores 53.9%, ahead of Fable 5.2 at 51.4%.",
            "notes": "Beam AI flags that Gemini 4 Carbon (53.9%) edges out Claude Fable 5.2 (51.4%) on business-workflow AutomationBench even in Anthropic's own table.",
        },
        {
            "pair_id": 'web_media_blog_gradually_0',
            "raw_id": 'web_raw_media_blog_gradually_sol_luna',
            "model_a": 'gpt-6.2-sol',
            "model_b": 'gpt-6-luna',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'overall',
            "influencer_reason": 'Commercial AI comparison site (gradually.ai)',
            "quote": '95% range: GPT-6.2 Sol 117.2 to 128.3, GPT-6 Luna 93.2',
            "notes": "Gradually AI's composite evaluation index ranks GPT-6.2 Sol (120.0, rank 11) decisively ahead of GPT-6 Luna (95.8, rank 48) across coding, reasoning, and general domains.",
        },
        {
            "pair_id": 'web_media_blog_gradually_1',
            "raw_id": 'web_raw_media_blog_gradually_sonnet_luna',
            "model_a": 'claude-sonnet-5.5',
            "model_b": 'gpt-6-luna',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'overall',
            "influencer_reason": 'Commercial AI comparison site (gradually.ai)',
            "quote": '95% range: Sonnet 5.5 118.9 to 129.0, GPT-6 Luna 93.2',
            "notes": "Gradually AI's aggregate benchmark places Claude Sonnet 5.5 (122.1, rank 8) well ahead of GPT-6 Luna (95.8, rank 48) across coding, reasoning, and general domains.",
        },
        {
            "pair_id": 'web_media_blog_gradually_2',
            "raw_id": 'web_raw_media_blog_gradually_luna_ds1017',
            "model_a": 'deepseek-v4.1-flash-1017',
            "model_b": 'gpt-6-luna',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'overall',
            "influencer_reason": 'Commercial AI comparison site (gradually.ai)',
            "quote": '95% range: GPT-6 Luna 93.2 to 101.7, DeepSeek V4.1 Flash 1017 106.2 to 112.4.\nArea\nGPT-6 Luna\nDeepSeek V4.1 Flash 1017\nCoding\n97.5\n109.3\nReasoning\n90.0\n106.8\nAgents\n100.4\n108.1\nGeneral\n93.2\n109.7',
            "notes": "Gradually AI's evaluation index puts DeepSeek V4.1 Flash 1017 (107.8, rank 23) clearly ahead of GPT-6 Luna (95.8, rank 48) across coding, reasoning, and general domains.",
        },
        {
            "pair_id": 'web_media_blog_gradually_3',
            "raw_id": 'web_raw_media_blog_gradually_sonnet_ds1017',
            "model_a": 'claude-sonnet-5.5',
            "model_b": 'deepseek-v4.1-flash-1017',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'overall',
            "influencer_reason": 'Commercial AI comparison site (gradually.ai)',
            "quote": '95% range: Sonnet 5.5 118.9 to 129.0, DeepSeek V4.1 Flash 1017 106.2 to 112.4.\nArea\nSonnet 5.5\nDeepSeek V4.1 Flash 1017\nCoding\n123.9\n109.3\nReasoning\n117.9\n106.8\nAgents\n122.1\n108.1\nGeneral\n125.2\n109.7',
            "notes": "Gradually AI's aggregate benchmark ranks Claude Sonnet 5.5 (122.1, rank 8) clearly above DeepSeek V4.1 Flash 1017 (107.8, rank 23).",
        },
        {
            "pair_id": 'web_media_blog_gradually_4',
            "raw_id": 'web_raw_media_blog_gradually_neon_ds1017',
            "model_a": 'gemini-4-neon',
            "model_b": 'deepseek-v4.1-flash-1017',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'overall',
            "influencer_reason": 'Commercial AI comparison site (gradually.ai)',
            "quote": '95% range: Gemini 4 Neon 120.4 to 130.9, DeepSeek V4.1 Flash 1017 106.2 to 112.4.\nArea\nGemini 4 Neon\nDeepSeek V4.1 Flash 1017\nCoding\n125.6\n109.3\nReasoning\n122.5\n106.8\nAgents\n130.1\n108.1\nGeneral\n125.6\n109.7',
            "notes": "Gradually AI's composite index ranks Gemini 4 Neon (126.9, rank 3) decisively ahead of DeepSeek V4.1 Flash 1017 (107.8, rank 23).",
        },
        {
            "pair_id": 'web_media_blog_gradually_5',
            "raw_id": 'web_raw_media_blog_gradually_opus_luna',
            "model_a": 'claude-opus-5.5',
            "model_b": 'gpt-6-luna',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'overall',
            "influencer_reason": 'Commercial AI comparison site (gradually.ai)',
            "quote": 'Of 27 posts comparing both directly, 19 preferred Claude Opus 5.5 and 8 GPT-6.',
            "notes": "Gradually AI's index (125.7 vs 95.8) and sentiment tally (19 vs 8 direct comparisons) decisively favor Claude Opus 5.5 over GPT-6 Luna.",
        },
        {
            "pair_id": 'web_media_blog_gradually_6',
            "raw_id": 'web_raw_media_blog_gradually_sol_ds1017',
            "model_a": 'gpt-6.2-sol',
            "model_b": 'deepseek-v4.1-flash-1017',
            "outcome": 1.0,
            "strength": 'strong_win',
            "task_domain": 'overall',
            "influencer_reason": 'Commercial AI comparison site (gradually.ai)',
            "quote": '95% range: GPT-6.2 Sol 117.2 to 128.3, DeepSeek V4.1 Flash 1017 106.2 to 112.4.\nArea\nGPT-6.2 Sol\nDeepSeek V4.1 Flash 1017\nCoding\n122.8\n109.3\nReasoning\n119.1\n106.8\nAgents\n120.1\n108.1\nGeneral\n119.1\n109.7',
            "notes": "Gradually AI's composite index ranks GPT-6.2 Sol (120.0, rank 11) ahead of DeepSeek V4.1 Flash 1017 (107.8, rank 23).",
        },
    ]

    out_rows = []
    for item in curated:
        rr = raw_by_id.get(item["raw_id"])
        if not rr:
            raise KeyError(f"Missing raw_id {item['raw_id']}")
        q = item["quote"]
        if q not in rr["text"]:
            raise ValueError(f"{item['pair_id']}: quote NOT exact substring of {item['raw_id']}!\nQUOTE: {q!r}")
        if len(q) > 450:
            raise ValueError(f"{item['pair_id']}: quote len {len(q)} > 450!")
        tier = rr["source_tier"]
        exp_inf, exp_w, _ = TIER_RULES[tier]
        out_rows.append(
            {
                "pair_id": item["pair_id"],
                "platform": rr["platform"],
                "source_tier": tier,
                "is_influencer": exp_inf,
                "influencer_reason": item["influencer_reason"],
                "weight_default": exp_w,
                "url": rr["url"],
                "author": rr["author"],
                "author_meta": rr["author_meta"],
                "created_at": iso_utc(rr["created_at"]),
                "model_a": item["model_a"],
                "model_b": item["model_b"],
                "outcome": item["outcome"],
                "strength": item["strength"],
                "task_domain": item["task_domain"],
                "quote": q,
                "notes": item["notes"],
            }
        )

    PAIRS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with PAIRS_PATH.open("w", encoding="utf-8") as f:
        for row in out_rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"Wrote {len(out_rows)} verified pairs to {PAIRS_PATH}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["fetch_all", "enrich", "enrich_wave3", "build_pairs", "inspect", "validate"])
    ap.add_argument("--platform", default=None)
    args = ap.parse_args()
    if args.cmd == "fetch_all":
        cmd_fetch_all()
    elif args.cmd == "enrich":
        cmd_enrich()
    elif args.cmd == "enrich_wave3":
        cmd_enrich_wave3()
    elif args.cmd == "build_pairs":
        cmd_build_pairs()
    elif args.cmd == "inspect":
        cmd_inspect(args.platform)
    elif args.cmd == "validate":
        cmd_validate()
