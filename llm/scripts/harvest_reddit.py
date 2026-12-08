#!/usr/bin/env python3
"""
Reddit harvester for the LLM Anecdata Arena project.

Fetches organic developer & AI community discussions from Reddit via the
Arctic Shift API (https://arctic-shift.photon-reddit.com/api/...), covering:
  1. Full post metadata + comment trees for comparison threads discovered via
     web search across AI/coding subreddits.
  2. Broad subreddit comment sweeps across 18 developer & AI subreddits with
     automatic time-window splitting on HTTP 422 timeouts.

Outputs deduplicated, temporally-gated (>= 2026-11-01T00:00:00Z) raw candidates
to evidence/reddit_raw.jsonl.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

LLM_ROOT = Path(__file__).resolve().parents[1]
ROOT_DIR = LLM_ROOT
RAW_PATH = LLM_ROOT / "evidence" / "reddit_raw.jsonl"
PAIRS_PATH = LLM_ROOT / "data" / "pairs_reddit.jsonl"

BASE_API = "https://arctic-shift.photon-reddit.com/api"
USER_AGENT = "llm-anecdata-arena-research/1.0 (organic forum analysis)"

# Strict temporal gates per model release date (Wave 3: 10 canonical models)
MIN_UTC = int(datetime.datetime(2026, 9, 22, 0, 0, 0, tzinfo=datetime.timezone.utc).timestamp())
OPUS_55_RELEASE_UTC = int(datetime.datetime(2026, 9, 22, 0, 0, 0, tzinfo=datetime.timezone.utc).timestamp())
LUNA_6_RELEASE_UTC = int(datetime.datetime(2026, 9, 22, 0, 0, 0, tzinfo=datetime.timezone.utc).timestamp())
SONNET_55_RELEASE_UTC = int(datetime.datetime(2026, 9, 28, 0, 0, 0, tzinfo=datetime.timezone.utc).timestamp())
DEEPSEEK_1017_RELEASE_UTC = int(datetime.datetime(2026, 10, 17, 0, 0, 0, tzinfo=datetime.timezone.utc).timestamp())
CARBON_RELEASE_UTC = int(datetime.datetime(2026, 10, 28, 0, 0, 0, tzinfo=datetime.timezone.utc).timestamp())
FABLE_52_RELEASE_UTC = int(datetime.datetime(2026, 11, 9, 0, 0, 0, tzinfo=datetime.timezone.utc).timestamp())
HYDROGEN_RELEASE_UTC = int(datetime.datetime(2026, 11, 12, 0, 0, 0, tzinfo=datetime.timezone.utc).timestamp())
GPT_62_RELEASE_UTC = int(datetime.datetime(2026, 11, 17, 17, 45, 0, tzinfo=datetime.timezone.utc).timestamp())
NEON_RELEASE_UTC = int(datetime.datetime(2026, 11, 18, 0, 0, 0, tzinfo=datetime.timezone.utc).timestamp())

MODEL_LAUNCH_UTC = {
    "claude-opus-5.5": OPUS_55_RELEASE_UTC,
    "gpt-6-luna": LUNA_6_RELEASE_UTC,
    "claude-sonnet-5.5": SONNET_55_RELEASE_UTC,
    "deepseek-v4.1-flash-1017": DEEPSEEK_1017_RELEASE_UTC,
    "gemini-4-carbon": CARBON_RELEASE_UTC,
    "claude-fable-5.2": FABLE_52_RELEASE_UTC,
    "gemini-4-hydrogen": HYDROGEN_RELEASE_UTC,
    "gpt-6.2-astra": GPT_62_RELEASE_UTC,
    "gpt-6.2-sol": GPT_62_RELEASE_UTC,
    "gemini-4-neon": NEON_RELEASE_UTC,
}

CANONICAL_MODELS = [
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
]

# High-signal comparison threads discovered via site:reddit.com searches
SEED_THREAD_IDS = [
    # Multi-model & 4-way/5-way comparisons
    "1ya4sq7",  # r/ChatGPTCoding: using_opus_55_gpt_sol62_astra_and_gemini_neon
    "1y23hh9",  # r/GeminiAI: the_battle_of_the_medium_efforts_in_pure
    "1y23g8g",  # r/codex: the_battle_of_the_medium_efforts_in_pure
    "1y11aju",  # r/hermesagent: astra_62_vs_fable_52_vs_carbon_vs_neon_which
    "1yc4jzn",  # r/ClaudeCode: my_opinion_2_weeks_of_neon_claude_fableopus_from
    "1xyzqnt",  # r/OpenAI: gpt_62_vs_claude_fable_52_astra_sol_first
    # Gemini 4 Neon vs Claude Opus 5.5 / Fable 5.2
    "1y63opq",  # r/ClaudeAI: claude_opus_55_vs_gemini_4_neon_for_coding
    "1y2g0y3",  # r/GeminiAI: gemini_4_neon_ranked_1st_even_better_than_fable
    "1ydkiri",  # r/GeminiAI: switched_from_claude_to_gemini_4_neon_two_days
    "1ycqz51",  # r/GeminiAI: i_thought_gemini_4_neon_was_just_propaganda_and
    "1ye65ph",  # r/ClaudeCode: if_opus_55_is_getting_unbearable_for_you_too_neon
    "1y58ag6",  # r/GeminiAI: gemini_4_neon_vs_claude_opus_55_how_do_they
    "1y66l5p",  # r/GoogleGeminiAI: neon_4_compared_to_opus_55
    "1y21cdc",  # r/ClaudeCode: is_gemini_neon_actually_better_than_fable_52_or
    "1y3rnxl",  # r/aigamedev: gemini_neon_claude_fable_orchestration_has_been
    "1y6p4vl",  # r/ClaudeCode: too_many_different_opinions_between_gemini_neon
    "1y1w6ld",  # r/ClaudeCode: thoughts_gemini_neon_vs_opus_55
    "1yfawvs",  # r/GeminiAI: neon_is_the_only_model_google_talks_about_not
    # Opus 5.5 vs Fable 5.2
    "1xsyx2x",  # r/ClaudeAI: claude_fable_52_vs_opus_55_the_big_difference_ive
    "1xs2wdl",  # r/ClaudeAI: fable_52_review_here_is_whats_actually_different
    "1xskbif",  # r/claude: hows_everyone_finding_claude_fable_52_so_far
    "1xusayn",  # r/ClaudeCode: fable_52_uses_so_much_usage_its_basically
    "1xwvxf6",  # r/ClaudeCode: fable_52_vs_opus_55
    "1xw4dbe",  # r/ClaudeAI: is_opus_55_still_better_than_fable_52
    "1xsmvwm",  # r/ClaudeAI: opus_55_vs_fable_52_3d_modelling_test_feat_blender
    "1xsmqdd",  # r/ClaudeAI: fable_52_vs_opus_55_finding_the_sweet_spot
    "1y7uatl",  # r/ClaudeCode: opus_55_is_far_better_than_fable_52_change_my_mind
    "1xyddv3",  # r/ClaudeAI: is_fable_actually_worth_using_over_opus
    "1xsgmye",  # r/Claudeopus: fable_52_vs_opus_55
    "1ydu1p4",  # r/ClaudeCode: for_those_with_issues_on_opus_55_have_fable_plan
    "1xxlcaz",  # r/ClaudeCode: fable_52_or_opus_55_ex_high
    "1yaz43m",  # r/claude: my_experience_with_opus55_recently
    # GPT-6.2 Astra & Sol vs each other and vs Claude/Gemini
    "1ycvonm",  # r/Anthropic: opus_55_vs_astra_62
    "1xytt5v",  # r/OpenAI: gpt62_astra_built_the_same_3d_scene_for_162
    "1y5q509",  # r/ChatGPT: you_will_reach_your_limits_40_faster_on_gpt62
    "1yfad4m",  # r/opencode: gpt62_astra_has_become_completely_useless_you
    "1y651q2",  # r/ArtificialInteligence: astra_is_apparently_topping_benchmarks_but_is
    "1y9q9ze",  # r/codex: here_we_go_again_gpt_62_sol_and_62_astra_just
    "1xysw2v",  # r/ClaudeCode: sol_62_and_astra_62_just_released
    "1xyr1qj",  # r/codex: introducing_gpt62_astra_and_sol
    "1y6fb7o",  # r/ClaudeAI: claude_fable_52_led_at_329_ahead_of_gpt62_astra
    "1yfi9o3",  # r/GeminiAI: is_62_astra_actually_cheaper_than_gemini_neon
    "1y6yll9",  # r/codex: i_just_burned_32_of_my_5h_window_w_astra_62_high
    "1yarkcf",  # r/codex: why_do_people_hate_62_sol_so_much
    "1xys0fr",  # r/codex: gpt_62_astra_is_equivalent_to_6_in_coding_62_sol
    "1yf76ei",  # r/codex: is_astra_even_worth_it_on_chatgpt_plus
    "1yaijvg",  # r/ChatGPTPro: astra_62_feels_unusable
    "1x7djrf",  # r/codex: how_are_you_guys_using_astrasol_without_hitting
    "1yd43c8",  # r/codex: astra_medium_or_sol_xhigh
    "1ydvyv1",  # r/codex: which_model_should_i_choose_between_astra_vs_sol
    "1y9xl3v",  # r/codex: how_to_use_62_astra_wisely
    "1y7u31o",  # r/google_antigravity: astra_62_vs_neon
    "1yfgirk",  # r/ClaudeAI: suggestion_for_using_gemini_in_claude_code_app
    "1yfb3bk",  # r/ClaudeAI: which_ai_is_better_for_youtube_content_creation
    # Additional cross-subreddit threads (cursor, LocalLLaMA, vibecoding, antigravity, ClaudeCoding, codex)
    "1yczged",  # r/vibecoding: opus_55_vs_neon_4
    "1yeonvg",  # r/ClaudeCoding: tldr_if_opus_55_is_getting_unbearable_for_you_too
    "1xs3ppo",  # r/claude: fable_52_retrospective
    "1ye7028",  # r/cursor: anyone_using_both_cursor_and_claude_code
    "1y0frwu",  # r/codex: loving_sol_and_astra_62_so_far
    "1xzx6cs",  # r/google_antigravity: gemini_4_neon_is_actually_fucking_good
    "1xsjfwo",  # r/LocalLLaMA: fable_52_not_only_has_guardrails
    "1xs0nx2",  # r/LocalLLaMA: open_fable_52_when
    "1ya9n2u",  # r/ClaudeCode: be_honest_how_many_of_you_are_actually_using
    "1y0ath3",  # r/ClaudeCode: does_it_make_sense_to_review_opus_55_code_with
    "1ya3fvx",  # r/ClaudeCode: anyone_switch_to_gemini_4_neon
]

# Wave 2: Gemini 4 Carbon seed comparison & launch threads
CARBON_SEED_THREAD_IDS = [
    "1ycsvhm",  # r/GeminiAI: why_use_carbon_at_all_given_neon_scores_higher_on
    "1y40ybk",  # r/google_antigravity: carbon_vs_neon
    "1y86v51",  # r/ClaudeCode: neoncarbon_auditing_claude_and_finding_a_lot_of
    "1ybc98l",  # r/ClaudeCode: is_gemini_neon_actually_good_or_is_google_taking
    "1ya1pw4",  # r/ClaudeAI: claude_vs_google
    "1y204qm",  # r/ClaudeCode: ive_been_getting_insanely_good_results_using
    "1y6zffb",  # r/GeminiAI: nobody_seems_to_be_talking_about_this_gemini_4
    "1xu9zd2",  # r/GeminiAI: is_new_carbon_model_good
    "1xsymla",  # r/aigamedev: has_anyone_got_around_to_try_carbon_how_does_it
    "1xv1ubp",  # r/GeminiAI: anyone_using_carbon_for_game_development_how_does
    "1xssll3",  # r/GeminiAI: how_good_is_carbon_for_coding
    "1xv1ey6",  # r/codex: carbon_vs_astra
    "1xyzznk",  # r/GeminiAI: astra_62_is_horrible_carbon_is_beyond_better
    "1xwbgff",  # r/SillyTavernAI: gemini_4_carbon_is_absolutely_amazing_at_long_and
    "1xhtwjm",  # r/singularity: gemini_4_carbon
    "1xi85u4",  # r/GeminiAI: introducing_gemini_4_carbon_their_next_frontier
    "1xs0sce",  # r/GeminiAI: claude_released_fable_52_destroys_gemini_4_carbon
    "1y84i1d",  # r/GoogleGemini: im_a_noob_eli5_why_neon_is_better_than_claude
    "1y1r51o",  # r/ChatGPT: gpt62_sol_and_astra_seem_to_assume_every_user_is
    "1xxdwbz",  # r/codex: my_recent_experience_with_astra_and_sol
    "1xtdfma",  # r/ClaudeAI: is_fable_52_actually_worse_than_opus_55_in_most
]

CARBON_SWEEP_SUBREDDITS = [
    "GeminiAI",
    "GoogleGeminiAI",
    "ClaudeCode",
    "ClaudeAI",
    "codex",
    "OpenAI",
    "LocalLLaMA",
    "cursor",
    "singularity",
    "ChatGPTCoding",
    "Anthropic",
    "google_antigravity",
]

# Wave 3: 41 seed comparison threads across Hydrogen, Sonnet 5.5, GPT-6 Luna, and DeepSeek-V4.1-Flash-1017
WAVE3_SEED_THREAD_IDS = [
    # Gemini 4 Hydrogen (12 threads)
    "1yclgeu",  # r/ClaudeAI: claude_sonnet_55_vs_gemini_4_hydrogen
    "1xwbrj9",  # r/GeminiAI: gemini_4_hydrogen_better_than_claude_sonnet_and
    "1y9cqc3",  # r/LLMDevs: gemini_4_hydrogen_vs_sonnet_55_verdicts_mostly
    "1xuzyfo",  # r/AINewsMinute: gemini_4_hydrogen_beats_claude_sonnet_55_and
    "1y803wn",  # r/GeminiAI: dont_bother_using_gemini_4_hydrogen_to_save_quota
    "1xv5zco",  # r/GeminiAI: whats_up_with_the_mixed_reviews_on_hydrogen
    "1xumxa3",  # r/google_antigravity: gemini_4_hydrogen_horse
    "1y2gnnk",  # r/SillyTavernAI: gemini_4_hydrogen_lets_talk
    "1xycy7o",  # r/GeminiAI: 4_hydrogen
    "1ybf85v",  # r/GeminiAI: is_gemini_4_that_much_better_or_just_hype
    "1y78e54",  # r/ChatGPTCoding: i_measured_how_much_api_usage_you_actually_get
    "1xxtz3r",  # r/GeminiAI: someone_just_solved_googles_gemini_model
    # Claude Sonnet 5.5 (9 threads)
    "1wsmhaz",  # r/ClaudeCode: sonnet_55_beats_opus_55_at_coding_and_its_half
    "1x2ciix",  # r/ClaudeCode: difference_between_sonnet_55_and_opus_55_for
    "1wsrb1z",  # r/ClaudeAI: sonnet_55_vs_opus_55_on_the_same_frontend_spec
    "1wt3baa",  # r/ClaudeAI: sonnet_55_vs_opus_55_the_terminalbench_win_is_max
    "1y6v5gw",  # r/ClaudeAI: is_there_even_a_point_in_using_sonnet_55
    "1yduv6y",  # r/ClaudeCode: confession_i_dont_notice_any_difference_between
    "1yeyh1q",  # r/claude: opus_55_our_family_consulting_firms_workhorse_got
    "1yehofy",  # r/claude: anyone_else_finding_that_opus_55_is_dangerously
    "1wspt5z",  # r/singularity: gpt6_sol_vs_sonnet_55_at_the_same_cost_per_task
    # GPT-6 Luna (9 threads)
    "1y458qa",  # r/codex: how_are_you_mixing_gpt6_luna_and_gpt6162_sol_in
    "1wyfrun",  # r/codex: gpt6_luna
    "1xm65qv",  # r/OpenAI: why_gtp_6_luna
    "1xmuvk9",  # r/codex: do_you_use_gpt_6_luna_within_codex_what_do_you
    "1wnjwm5",  # r/ChatGPT: gpt6_luna_released_performance_is_worse_than_v56
    "1wnmhnq",  # r/codex: gpt56_luna_fans_how_does_gpt6_luna_feel_so_far
    "1x5zleg",  # r/codex: gpt_56_luna_vs_gpt_6_luna_vs_haiku_55_benchmark
    "1xiniwp",  # r/codex: no_hate_but_why_is_there_so_many_models_and
    "1xw4buo",  # r/codex: gemini_argonhydrogen_vs_gpt_61_solluna_for
    # DeepSeek-V4.1-Flash-1017 (11 threads)
    "1x84po4",  # r/LocalLLaMA: deepseekaideepseekv41flash1017_hugging_face
    "1x97vwv",  # r/DeepSeek: your_experience_with_deepseek_v41flash_1710_so_far
    "1xdkvmi",  # r/LocalLLaMA: how_i_tried_to_like_deepseekv41flash1017_only_to
    "1xurgj0",  # r/LocalLLaMA: 12_hour_unattended_evaluation_of_deepseek_41
    "1yf0dox",  # r/DeepSeek: deepseek_v41_flash_scored_the_only_10_on_a_real
    "1xkphiv",  # r/DeepSeek: deepseek_v41_flash_as_the_coding_worker_under
    "1y62308",  # r/opencode: deepseek_v41_flash_1017_high_vs_max
    "1y9t83g",  # r/LocalLLM: why_did_deepseek_lose_its_crown_as_the_chinese
    "1xx667d",  # r/LocalLLaMA: another_reminder_of_the_low_intelligence_of_local
    "1y0hx1p",  # r/DeepSeek: deepseek_v41_flash_uncensored
    "1xh9pc0",  # r/LocalLLaMA: deepseek-v4.1-flash-1017 thread
    # Extra Wave 3 cross-tier bridge threads
    "1yddckf",  # r/GeminiAI: gemini4_argon_vs_neon_vs_carbon_vs_hydrogen_for
    "1ycxe87",  # r/GeminiAI: carbon_4_vs_neon_4_coding
    "1xhkc25",  # r/GithubCopilot: which_model_is_better_sonnet_55_or_glt6luna
    "1xdnuni",  # r/ClaudeCode: opus_vs_deepseek
    "1xw1du6",  # r/opencode: how_are_you_using_claude_opussonnet_deepseek_v41
    "1y9sajt",  # r/ClaudeCode: deepseek_flash_41_is_an_absolute_beast_stop
    "1xurd39",  # r/ClaudeCode: how_would_you_compare_opus_55_to_deepseek_flash_41
    "1y5i85d",  # r/DeepSeek: oneshot_test_deepseek_v41_flash_vs_opus_55_on_a
    "1y9jm4w",  # r/DeepSeek: dv41_flash_vs_sol_6261
    "1xzcdv3",  # r/DeepSeek: deepseek_v41_flash_vs_claude_haiku_55
    "1wsly42",  # r/ClaudeCode: introducing_claude_sonnet_55_the_second_model_in
    "1wsov1s",  # r/ClaudeCode: so_what_do_we_think_about_sonnet_55_so_far_guys
    "1xsqtb3",  # r/singularity: fable_52_is_cheaper_than_sonnet_at_fixing_hard
    "1wngyux",  # r/OpenAI: introducing_gpt6_sol_and_luna
    "1xyrek5",  # r/codex: openai_is_back_gpt62_astra_and_gpt62_sol_have
]

WAVE3_SWEEP_SPECS: list[tuple[str, str, list[tuple[str, str | None]], list[str]]] = [
    ("gemini-4-hydrogen", "Hydrogen", [("2026-11-12", None)],
     ["GeminiAI", "GoogleGeminiAI", "ClaudeCode", "ClaudeAI", "LocalLLaMA", "google_antigravity", "codex"]),
    ("claude-sonnet-5.5", "Sonnet", [("2026-11-12", None), ("2026-09-28", "2026-11-12")],
     ["ClaudeCode", "ClaudeAI", "GeminiAI", "LocalLLaMA", "codex", "ChatGPTCoding"]),
    ("gpt-6-luna", "Luna", [("2026-11-17", None), ("2026-09-22", "2026-11-17")],
     ["codex", "OpenAI", "ChatGPTCoding", "ClaudeCode", "LocalLLaMA", "GeminiAI"]),
    ("deepseek-v4.1-flash-1017", "DeepSeek", [("2026-10-17", None)],
     ["LocalLLaMA", "DeepSeek", "LocalLLM", "opencode", "ClaudeCode", "GeminiAI"]),
    ("deepseek-v4.1-flash-1017", "1017", [("2026-10-17", None)],
     ["LocalLLaMA", "DeepSeek", "LocalLLM", "opencode"]),
]

# Subreddits for broad organic sweep via /api/comments/search (neutral & general dev/AI subs)
SWEEP_SUBREDDITS = [
    "LocalLLaMA",
    "cursor",
    "singularity",
    "ChatGPTCoding",
    "OpenAI",
    "Anthropic",
    "Bard",
    "ExperiencedDevs",
    "artificial",
]

# Single-word body search terms (fast on Arctic Shift GIN index)
SWEEP_TERMS = ["Neon", "Fable", "Astra", "Sol"]

BOT_AUTHORS = {
    "automoderator",
    "[deleted]",
    "[removed]",
    "remindmebot",
    "sneakpeekbot",
    "haikusbot",
    "totesmessenger",
    "assistantbot",
    "claudeaimod",
    "modbot",
    "dextersummary",
    "cctldrping",
}

LLM_CONTEXT_RE = re.compile(
    r"\b(llm|model|models|gemini|claude|opus|fable|sonnet|gpt|openai|anthropic|google|"
    r"codex|chatgpt|cursor|claude\s*code|6\.2|5\.5|5\.2|4\.1|token|tokens|prompt|coding|"
    r"agent|agentic|benchmark|reasoning|context\s*window|rate\s*limit|subscription|"
    r"api|inference|thinking|xhigh|effort|carbon|hydrogen|luna|deepseek|flash|1017|"
    r"antigravity|opencode|openrouter|sillytavern|haiku)\b",
    re.I,
)

ASTRA_FALSE_POS_RE = re.compile(
    r"\b(astra\s*linux|vauxhall|opel\s+astra|astrazeneca|datastax\s+astra|"
    r"astra\s+db|astra\s+rocket|astra\s+space|wordpress\s+astra|astra\s+theme|"
    r"ad\s+astra)\b",
    re.I,
)

SOL_FALSE_POS_RE = re.compile(
    r"\b(solana|\$sol\b|sol/usd|sol\s+usdt|crypto|blockchain|memecoin|defi|"
    r"shit\s+out\s+of\s+luck|s\.o\.l\.|costa\s+del\s+sol|el\s+sol|del\s+sol|"
    r"solstice|solar\s+system|statute\s+of\s+limitations)\b",
    re.I,
)

NEON_FALSE_POS_RE = re.compile(
    r"\b(neon\s*db|neon\.tech|neon\s+postgres|neon\s+sign|neon\s+lights?|"
    r"neon\s+colors?|neon\s+green|neon\s+pink|neon\s+blue|neon\s+glow|"
    r"arm\s+neon|neon\s+simd|neon\s+intrinsics)\b",
    re.I,
)

FABLE_GAME_RE = re.compile(
    r"\b(fable\s+(?:1|2|3|ii|iii|iv|anniversary|remake|reboot|xbox|playground\s+games|"
    r"albion|bowerstone|lionhead))\b",
    re.I,
)

CARBON_FALSE_POS_RE = re.compile(
    r"\b(carbon\s+(?:footprint|emissions?|fiber|fibre|black|design\s+system|dioxide|"
    r"neutral|offset|capture|tax|steel|monoxide|copy|dating|lang|language|programming\s+language|"
    r"c\+\+\s+successor)|ibm\s+carbon|vmware\s+carbon|macos\s+carbon|carbon\s+api\s+mac|"
    r"\bco2\b)\b",
    re.I,
)

HYDROGEN_FALSE_POS_RE = re.compile(
    r"\b(hydrogen\s+(?:fuel|cell|car|cars|vehicle|truck|engine|economy|energy|power|bombs?|"
    r"peroxide|atom|atoms|bond|bonds|gas|molecule|sulfide|production|storage|pipeline|station)|"
    r"(?:green|blue|liquid)\s+hydrogen|shopify\s+hydrogen|hydrogen\s*os|oneplus\s+hydrogen|"
    r"hydrogen\s+drum|\bh2\s+fuel|\bh2o\b)\b",
    re.I,
)

SONNET_POETRY_FALSE_POS_RE = re.compile(
    r"\b(shakespearean?\s+sonnet|petrarchan\s+sonnet|write\s+a\s+sonnet|sonnet\s+poem|"
    r"iambic\s+pentameter)\b",
    re.I,
)

LUNA_FALSE_POS_RE = re.compile(
    r"\b(terra\s+luna|\$luna\b|luna\s+classic|\blunc\b|do\s+kwon|amazon\s+luna|"
    r"luna\s+moth|luna\s+lovegood|luna\s+park|luna\s+snow|sailor\s+moon|"
    r"lunar\s+eclipse)\b",
    re.I,
)


def is_bot_or_deleted(author: str | None, body: str | None) -> bool:
    if not author or not body:
        return True
    a = author.strip().lower()
    if a in BOT_AUTHORS or a.endswith("bot") or a.endswith("_bot") or a.endswith("-bot"):
        return True
    b = body.strip()
    if b in ("[deleted]", "[removed]") or len(b) < 25:
        return True
    if "i am a bot, and this action was performed automatically" in b.lower():
        return True
    if "the modbot's decision:" in b.lower():
        return True
    return False


def detect_models(text: str, title: str = "", created_utc: int = 0) -> tuple[list[str], list[str]]:
    """
    Return (strict_models, context_models) detected in `text` (with `title` as context).
    - strict_models: unambiguously named in `text` itself.
    - context_models: includes short aliases resolved using `title` + LLM context.
    """
    combined = f"{title}\n{text}"
    has_llm_ctx = bool(LLM_CONTEXT_RE.search(combined))

    strict: set[str] = set()
    ctx: set[str] = set()

    # 1. gemini-4-neon (released Nov 18, 2026)
    if created_utc == 0 or created_utc >= NEON_RELEASE_UTC:
        if re.search(r"\b(?:gemini[\s-]*4[\s-]*neon|gemini[\s-]*neon|4[\s-]*neon|neon[\s-]*4|g4\s*neon)\b", text, re.I):
            strict.add("gemini-4-neon")
            ctx.add("gemini-4-neon")
        elif re.search(r"\bneon\b", text, re.I) and has_llm_ctx and not NEON_FALSE_POS_RE.search(text):
            if re.search(r"\b(gemini|google|claude|opus|fable|astra|sol|gpt|llm|model|coding|codex|cursor|xhigh|medium|high|thinking|benchmark)\b", combined, re.I):
                strict.add("gemini-4-neon")
                ctx.add("gemini-4-neon")

    # 1b. gemini-4-carbon (announced Oct 28, 2026 [Fairwind preview], GA Nov 10, 2026)
    if created_utc == 0 or created_utc >= CARBON_RELEASE_UTC:
        if re.search(r"\b(?:gemini[\s-]*4[\s-]*carbon|gemini[\s-]*carbon|4[\s-]*carbon|carbon[\s-]*4|g4\s*carbon)\b", text, re.I):
            strict.add("gemini-4-carbon")
            ctx.add("gemini-4-carbon")
        elif re.search(r"\bcarbon\b", text, re.I) and has_llm_ctx and not CARBON_FALSE_POS_RE.search(combined):
            if re.search(r"\b(gemini|google|neon|argon|hydrogen|claude|opus|fable|astra|sol|gpt|llm|model|coding|codex|cursor|antigravity|xhigh|benchmark)\b", combined, re.I):
                strict.add("gemini-4-carbon")
                ctx.add("gemini-4-carbon")

    # 1c. gemini-4-hydrogen (released Nov 12, 2026)
    if created_utc == 0 or created_utc >= HYDROGEN_RELEASE_UTC:
        if re.search(r"\b(?:gemini[\s-]*4[\s-]*hydrogen|gemini[\s-]*hydrogen|4[\s-]*hydrogen|hydrogen[\s-]*4|g4\s*hydrogen)\b", text, re.I):
            strict.add("gemini-4-hydrogen")
            ctx.add("gemini-4-hydrogen")
        elif re.search(r"\bhydrogen\b", text, re.I) and has_llm_ctx and not HYDROGEN_FALSE_POS_RE.search(combined):
            if re.search(r"\b(gemini|google|neon|carbon|argon|claude|opus|sonnet|fable|astra|sol|luna|deepseek|gpt|llm|model|coding|codex|cursor|antigravity|quota|benchmark)\b", combined, re.I):
                strict.add("gemini-4-hydrogen")
                ctx.add("gemini-4-hydrogen")

    # 2. claude-opus-5.5
    if re.search(r"\b(?:claude[\s-]*)?(?:opus[\s-]*5[\.\-]?5|5\.5[\s-]*opus)\b", text, re.I):
        strict.add("claude-opus-5.5")
        ctx.add("claude-opus-5.5")
    elif re.search(r"\bopus\b", text, re.I):
        # Exclude explicit mentions of older Opus versions unless 5.5 also mentioned
        if not re.search(r"\bopus[\s-]*(?:3|4|4\.5|4\.6|5\.0|5\.1|5\.2|5\.3|5\.4)\b", text, re.I):
            # If title explicitly specifies Opus 5.5 (or Opus 55), bare "Opus" in comment refers to 5.5
            if re.search(r"\bopus[\s-]*5[\.\-]?5\b", title, re.I):
                ctx.add("claude-opus-5.5")
            # Or if text compares "Opus" directly against late-2026 peers
            elif re.search(r"\b(neon|carbon|hydrogen|fable|sonnet\s*5[\.\-]?5|astra|6\.2|sol|luna|deepseek[\s-]*v?4\.1)\b", text, re.I):
                ctx.add("claude-opus-5.5")

    # 2b. claude-sonnet-5.5 (released Sept 28, 2026)
    if created_utc == 0 or created_utc >= SONNET_55_RELEASE_UTC:
        if re.search(r"\b(?:claude[\s-]*)?(?:sonnet[\s-]*5[\.\-]?5|5\.5[\s-]*sonnet)\b", text, re.I):
            strict.add("claude-sonnet-5.5")
            ctx.add("claude-sonnet-5.5")
        elif re.search(r"\bsonnet\b", text, re.I) and has_llm_ctx and not SONNET_POETRY_FALSE_POS_RE.search(combined):
            if not re.search(r"\bsonnet[\s-]*(?:3|3\.5|3\.7|4|4\.0|4\.5|4\.6|5\.0|5\.1|5\.2|5\.3|5\.4)\b|\b(?:3\.5|3\.7|4\.5|5\.0)[\s-]*sonnet\b", text, re.I):
                if re.search(r"\bsonnet[\s-]*5[\.\-]?5\b", title, re.I):
                    ctx.add("claude-sonnet-5.5")
                elif re.search(r"\b(opus[\s-]*5[\.\-]?5|fable|neon|carbon|hydrogen|gpt[\s-]*6|6\.2|astra|sol|luna|deepseek[\s-]*v?4\.1)\b", combined, re.I):
                    ctx.add("claude-sonnet-5.5")

    # 3. claude-fable-5.2
    if re.search(r"\b(?:claude[\s-]*)?fable[\s-]*5[\.\-]?2\b", text, re.I):
        strict.add("claude-fable-5.2")
        ctx.add("claude-fable-5.2")
    elif re.search(r"\bclaude[\s-]*fable\b", text, re.I) and not re.search(r"\bfable[\s-]*5\.1\b", text, re.I):
        if created_utc == 0 or created_utc >= FABLE_52_RELEASE_UTC:
            strict.add("claude-fable-5.2")
            ctx.add("claude-fable-5.2")
    elif re.search(r"\bfable\b", text, re.I) and has_llm_ctx and not FABLE_GAME_RE.search(text):
        if not re.search(r"\bfable[\s-]*(?:5\.0|5\.1|4)\b", text, re.I):
            if created_utc == 0 or created_utc >= FABLE_52_RELEASE_UTC:
                if re.search(r"\b(claude|anthropic|opus|sonnet|neon|carbon|hydrogen|astra|sol|luna|deepseek|gpt|6\.2|5\.2|codex|cursor|model|coding)\b", combined, re.I):
                    ctx.add("claude-fable-5.2")
                    if re.search(r"\bfable[\s-]*5[\.\-]?2\b", title, re.I):
                        strict.add("claude-fable-5.2")

    # 4. gpt-6.2-astra (released Nov 17, 2026; exclude older 6.0/6.1 Astra)
    if created_utc == 0 or created_utc >= GPT_62_RELEASE_UTC:
        if re.search(r"\b(?:gpt[\s-]*6\.2[\s-]*astra|6\.2[\s-]*astra|astra[\s-]*6[\.\-]?2)\b", text, re.I):
            strict.add("gpt-6.2-astra")
            ctx.add("gpt-6.2-astra")
        elif re.search(r"\bastra\b", text, re.I) and has_llm_ctx and not ASTRA_FALSE_POS_RE.search(combined):
            if not re.search(r"\bastra[\s-]*(?:6\.0|6\.1|5)\b|\b6\.[01][\s-]*astra\b", text, re.I):
                if re.search(r"\b(gpt|openai|codex|chatgpt|6\.2|sol|luna|claude|opus|sonnet|fable|gemini|neon|carbon|hydrogen|deepseek)\b", combined, re.I):
                    strict.add("gpt-6.2-astra")
                    ctx.add("gpt-6.2-astra")

    # 5. gpt-6.2-sol (released Nov 17, 2026; exclude older 6.0/6.1 Sol)
    if created_utc == 0 or created_utc >= GPT_62_RELEASE_UTC:
        if re.search(r"\b(?:gpt[\s-]*6\.2[\s-]*sol|6\.2[\s-]*sol|sol[\s-]*6[\.\-]?2)\b", text, re.I):
            strict.add("gpt-6.2-sol")
            ctx.add("gpt-6.2-sol")
        elif re.search(r"\bsol\b", text, re.I) and has_llm_ctx and not SOL_FALSE_POS_RE.search(combined):
            if not re.search(r"\bsol[\s-]*(?:6\.0|6\.1|5)\b|\b6\.[01][\s-]*sol\b", text, re.I):
                if re.search(r"\b(gpt|openai|codex|chatgpt|6\.2|astra|luna|claude|opus|sonnet|fable|gemini|neon|carbon|hydrogen|deepseek)\b", combined, re.I):
                    if not re.search(r"\b(?:i'm|i\s+am|you're|you\s+are|we're|we\s+are|they're|be|pretty\s+much)\s+sol\b", text, re.I):
                        strict.add("gpt-6.2-sol")
                        ctx.add("gpt-6.2-sol")

    # 6. gpt-6-luna (released Sept 22, 2026; exclude GPT-5.6 Luna; allow colloquial post-Nov-17 "6.2 Luna")
    if created_utc == 0 or created_utc >= LUNA_6_RELEASE_UTC:
        if re.search(r"\b(?:gpt[\s-]*6(?:\.[012])?[\s-]*luna|6(?:\.[012])?[\s-]*luna|luna[\s-]*6(?:\.[012])?|gpt[\s-]*luna)\b", text, re.I):
            if not LUNA_FALSE_POS_RE.search(combined):
                strict.add("gpt-6-luna")
                ctx.add("gpt-6-luna")
        elif re.search(r"\bluna\b", text, re.I) and has_llm_ctx and not LUNA_FALSE_POS_RE.search(combined):
            if not re.search(r"\b(?:5\.6|5\.5|5\.0|v5\.6)[\s-]*luna\b|\bluna[\s-]*(?:5\.6|5\.5)\b", text, re.I):
                if re.search(r"\b(gpt|openai|codex|chatgpt|sol|astra|claude|opus|sonnet|fable|gemini|neon|carbon|hydrogen|deepseek|haiku)\b", combined, re.I):
                    ctx.add("gpt-6-luna")
                    if re.search(r"\bgpt[\s-]*6(?:\.[012])?[\s-]*luna\b", title, re.I):
                        strict.add("gpt-6-luna")

    # 7. deepseek-v4.1-flash-1017 (released Oct 17, 2026; exclude pre-Oct-17 and non-Flash V4.1 base/Pro)
    if created_utc == 0 or created_utc >= DEEPSEEK_1017_RELEASE_UTC:
        if re.search(
            r"\b(?:(?:deepseek|ds)[\s-]*(?:v?4[\.\-]?1[\s-]*flash(?:[\s-]*(?:1017|1710))?|flash[\s-]*(?:1017|1710)?)|"
            r"v?4[\.\-]?1[\s-]*flash(?:[\s-]*(?:1017|1710))?|"
            r"deepseekv41flash1017|dsv4\.?1[\s-]*flash)\b",
            text,
            re.I,
        ):
            strict.add("deepseek-v4.1-flash-1017")
            ctx.add("deepseek-v4.1-flash-1017")
        elif re.search(r"\b(?:1017|1710)\b", text, re.I) and re.search(r"\b(?:deepseek|ds|flash|4\.1)\b", combined, re.I):
            ctx.add("deepseek-v4.1-flash-1017")
        elif re.search(r"\bdeepseek\b", text, re.I) and re.search(r"\b(?:v?4[\.\-]?1[\s-]*flash|1017|1710)\b", title, re.I):
            if not re.search(r"\bdeepseek[\s-]*(?:v3|v3\.1|v3\.2|r1|v4\.1[\s-]*(?:pro|base|reasoning))\b", text, re.I):
                ctx.add("deepseek-v4.1-flash-1017")

    return sorted(strict), sorted(ctx)


class ArcticShiftClient:
    def __init__(self, min_delay: float = 0.75):
        self.min_delay = min_delay
        self._last_ts = 0.0
        self.req_count = 0
        self.err_count = 0

    def get_json(self, path: str, params: dict[str, Any], retries: int = 3) -> dict[str, Any] | None:
        qs = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
        url = f"{BASE_API}{path}?{qs}"
        for attempt in range(retries):
            elapsed = time.time() - self._last_ts
            if elapsed < self.min_delay:
                time.sleep(self.min_delay - elapsed)
            self._last_ts = time.time()
            self.req_count += 1
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            try:
                with urllib.request.urlopen(req, timeout=15) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                body = ""
                try:
                    body = e.read().decode("utf-8", errors="replace")[:200]
                except Exception:
                    pass
                self.err_count += 1
                if e.code == 422 and "Timeout" in body:
                    # Immediately signal caller to split time window rather than repeating slow scan
                    return {"_timeout": True, "_status": 422}
                if e.code in (429, 500, 502, 503, 504):
                    wait = (2 ** attempt) * 1.5
                    time.sleep(wait)
                    continue
                print(f"  [HTTP {e.code}] {path}?{qs[:80]} -> {body}", file=sys.stderr)
                return None
            except Exception as e:
                self.err_count += 1
                time.sleep(1.5 * (attempt + 1))
                if attempt == retries - 1:
                    print(f"  [EXC] {path}?{qs[:80]} -> {e}", file=sys.stderr)
                    return None
        return None


def flatten_tree(nodes: list[Any], out: list[dict[str, Any]]) -> None:
    for node in nodes:
        if not isinstance(node, dict):
            continue
        if node.get("kind") == "t1" and isinstance(node.get("data"), dict):
            c = node["data"]
            out.append(c)
            replies = c.get("replies")
            if isinstance(replies, dict):
                children = replies.get("data", {}).get("children", [])
                if isinstance(children, list):
                    flatten_tree(children, out)
        elif "body" in node and "id" in node:
            out.append(node)


def utc_to_iso(ts: int | float) -> str:
    return datetime.datetime.fromtimestamp(int(ts), tz=datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def make_record(item: dict[str, Any], kind: str, link_title: str, source_method: str) -> dict[str, Any] | None:
    created_utc = int(item.get("created_utc") or 0)
    if created_utc < MIN_UTC:
        return None
    author = item.get("author") or ""
    if kind == "post":
        title = item.get("title") or ""
        selftext = item.get("selftext") or ""
        body = f"{title}\n\n{selftext}".strip() if selftext else title
        link_title = title
        link_id = f"t3_{item.get('id', '')}"
        permalink = item.get("permalink") or ""
    else:
        body = item.get("body") or ""
        link_title = link_title or item.get("link_title") or ""
        link_id = item.get("link_id") or ""
        permalink = item.get("permalink") or ""

    if is_bot_or_deleted(author, body):
        return None

    strict_models, ctx_models = detect_models(body, title=link_title, created_utc=created_utc)
    title_strict, title_ctx = detect_models(link_title, title=link_title, created_utc=created_utc)

    # Keep item if:
    # - body itself mentions >= 2 models (ctx_models), OR
    # - body mentions >= 1 model AND parent thread title mentions another model (explicit thread context!)
    all_thread_models = sorted(set(ctx_models) | set(title_ctx))
    if len(ctx_models) < 2 and not (len(ctx_models) >= 1 and len(all_thread_models) >= 2):
        return None

    if not permalink and kind == "comment" and link_id.startswith("t3_"):
        sub = item.get("subreddit", "")
        pid = link_id[3:]
        cid = item.get("id", "")
        permalink = f"/r/{sub}/comments/{pid}/_/{cid}/"

    url = f"https://www.reddit.com{permalink}" if permalink.startswith("/") else permalink

    return {
        "id": f"{'t3' if kind == 'post' else 't1'}_{item.get('id')}",
        "raw_id": str(item.get("id")),
        "kind": kind,
        "subreddit": item.get("subreddit") or "",
        "author": author,
        "score": int(item.get("score") or 0),
        "created_utc": created_utc,
        "created_at": utc_to_iso(created_utc),
        "permalink": permalink,
        "url": url,
        "link_id": link_id,
        "link_title": link_title,
        "body": body,
        "models_strict": strict_models,
        "models_context": ctx_models,
        "models_with_title": all_thread_models,
        "source_method": source_method,
    }


def search_comments_windowed(
    client: ArcticShiftClient,
    subreddit: str,
    term: str,
    windows: list[tuple[str, str | None]],
    depth: int = 0,
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for after_s, before_s in windows:
        params: dict[str, Any] = {
            "subreddit": subreddit,
            "body": term,
            "after": after_s,
            "limit": 100,
            "sort": "desc",
        }
        if before_s:
            params["before"] = before_s
        resp = client.get_json("/comments/search", params, retries=2)
        if resp and resp.get("_timeout"):
            if depth >= 1:
                print(f"    Skipping timeout r/{subreddit} '{term}' {after_s}..{before_s}", flush=True)
                continue
            d0 = datetime.datetime.strptime(after_s, "%Y-%m-%d").replace(tzinfo=datetime.timezone.utc)
            d1 = (
                datetime.datetime.strptime(before_s, "%Y-%m-%d").replace(tzinfo=datetime.timezone.utc)
                if before_s
                else datetime.datetime(2026, 12, 9, tzinfo=datetime.timezone.utc)
            )
            days = (d1 - d0).days
            if days > 6:
                mid = (d0 + datetime.timedelta(days=days // 2)).strftime("%Y-%m-%d")
                print(f"    Splitting timeout window r/{subreddit} '{term}': {after_s}..{mid} & {mid}..{before_s}", flush=True)
                results.extend(search_comments_windowed(client, subreddit, term, [(after_s, mid), (mid, before_s)], depth=depth + 1))
            else:
                print(f"    Skipping stubborn timeout r/{subreddit} '{term}' {after_s}..{before_s}", flush=True)
            continue
        if resp and isinstance(resp.get("data"), list):
            results.extend(resp["data"])
    return results


def fetch_all(extra_threads: list[str] | None = None, skip_sweep: bool = False) -> None:
    client = ArcticShiftClient(min_delay=0.75)
    records: dict[str, dict[str, Any]] = {}
    post_titles: dict[str, str] = {}

    # Load existing raw file if present to support incremental updates
    if RAW_PATH.exists():
        with RAW_PATH.open("r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    rec = json.loads(line)
                    records[rec["id"]] = rec
                    if rec.get("link_id") and rec.get("link_title"):
                        post_titles[rec["link_id"]] = rec["link_title"]
        print(f"Loaded {len(records)} existing records from {RAW_PATH}")

    thread_ids = list(dict.fromkeys(SEED_THREAD_IDS + (extra_threads or [])))
    print(f"\n=== Phase 1: Fetching {len(thread_ids)} seed posts via /api/posts/ids ===")
    valid_threads: list[str] = []
    for i in range(0, len(thread_ids), 20):
        batch = thread_ids[i : i + 20]
        ids_param = ",".join(f"t3_{tid}" for tid in batch)
        resp = client.get_json("/posts/ids", {"ids": ids_param})
        if not resp or not isinstance(resp.get("data"), list):
            continue
        for post in resp["data"]:
            pid = post.get("id")
            if not pid:
                continue
            created_utc = int(post.get("created_utc") or 0)
            if created_utc < MIN_UTC:
                print(f"  [SKIP pre-Nov-1] t3_{pid} ({utc_to_iso(created_utc)}) {post.get('title','')[:60]}")
                continue
            full_id = f"t3_{pid}"
            post_titles[full_id] = post.get("title") or ""
            valid_threads.append(pid)
            rec = make_record(post, "post", post.get("title") or "", "seed_post")
            if rec:
                records[rec["id"]] = rec

    print(f"Valid post-Nov-1 seed threads: {len(valid_threads)} (posts retained: {sum(1 for r in records.values() if r['kind']=='post')})")

    print(f"\n=== Phase 2: Fetching comment trees for {len(valid_threads)} seed threads ===")
    # Skip already-fetched seed threads unless --force-refetch
    existing_links = {r["link_id"] for r in records.values() if r.get("source_method") == "seed_tree"}
    for idx, pid in enumerate(valid_threads, 1):
        full_id = f"t3_{pid}"
        if full_id in existing_links:
            continue
        title = post_titles.get(full_id, "")
        resp = client.get_json("/comments/tree", {"link_id": full_id, "limit": 999})
        if not resp or not isinstance(resp.get("data"), list):
            print(f"  [{idx}/{len(valid_threads)}] t3_{pid}: no tree")
            continue
        flat: list[dict[str, Any]] = []
        flatten_tree(resp["data"], flat)
        added = 0
        for c in flat:
            rec = make_record(c, "comment", title, "seed_tree")
            if rec:
                if rec["id"] not in records:
                    added += 1
                records[rec["id"]] = rec
        print(f"  [{idx}/{len(valid_threads)}] t3_{pid} ({len(flat)} raw comments -> +{added} candidates) | {title[:55]}", flush=True)

    if not skip_sweep:
        print(f"\n=== Phase 3: Broad subreddit comment sweep ({len(SWEEP_SUBREDDITS)} subs x {len(SWEEP_TERMS)} terms) ===")
        sweep_comments: list[dict[str, Any]] = []
        term_windows = {
            "Neon": [("2026-11-18", None)],
            "Astra": [("2026-11-17", None)],
            "Sol": [("2026-11-17", None)],
            "Fable": [("2026-11-10", None)],
        }
        for sub in SWEEP_SUBREDDITS:
            for term in SWEEP_TERMS:
                rows = search_comments_windowed(client, sub, term, term_windows[term])
                kept = 0
                for c in rows:
                    created_utc = int(c.get("created_utc") or 0)
                    if created_utc < MIN_UTC:
                        continue
                    body = c.get("body") or ""
                    if is_bot_or_deleted(c.get("author"), body):
                        continue
                    _, ctx_models = detect_models(body, title="", created_utc=created_utc)
                    if len(ctx_models) >= 2:
                        sweep_comments.append(c)
                        kept += 1
                if rows or kept:
                    print(f"  r/{sub:18s} term={term:6s} -> fetched={len(rows):3d}, multi_model={kept:2d}", flush=True)

        # Fetch missing parent post titles for multi-model sweep comments
        missing_links = sorted(
            {c.get("link_id") for c in sweep_comments if c.get("link_id") and c.get("link_id") not in post_titles}
        )
        print(f"Fetching {len(missing_links)} parent post titles for sweep comments...")
        for i in range(0, len(missing_links), 25):
            batch = missing_links[i : i + 25]
            resp = client.get_json("/posts/ids", {"ids": ",".join(batch)})
            if resp and isinstance(resp.get("data"), list):
                for p in resp["data"]:
                    pid = p.get("id")
                    if pid:
                        lid = f"t3_{pid}"
                        post_titles[lid] = p.get("title") or ""
                        rec = make_record(p, "post", p.get("title") or "", "sweep_parent_post")
                        if rec and rec["id"] not in records:
                            records[rec["id"]] = rec

        added_sweep = 0
        for c in sweep_comments:
            lid = c.get("link_id") or ""
            title = post_titles.get(lid, "")
            rec = make_record(c, "comment", title, "subreddit_sweep")
            if rec:
                if rec["id"] not in records:
                    added_sweep += 1
                    records[rec["id"]] = rec
        print(f"Added {added_sweep} new multi-model comments from subreddit sweep.")

    # Save sorted by created_utc descending
    RAW_PATH.parent.mkdir(parents=True, exist_ok=True)
    sorted_recs = sorted(records.values(), key=lambda r: (-r["created_utc"], r["id"]))
    with RAW_PATH.open("w", encoding="utf-8") as f:
        for rec in sorted_recs:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(f"\n=== Harvest Summary ===")
    print(f"API requests: {client.req_count} (errors/timeouts: {client.err_count})")
    print(f"Saved {len(sorted_recs)} unique post-Nov-1 raw candidates to {RAW_PATH}")
    sub_counts = Counter(r["subreddit"] for r in sorted_recs)
    print("Top subreddits:", sub_counts.most_common(15))
    pair_counts: Counter[tuple[str, str]] = Counter()
    body_pair_counts: Counter[tuple[str, str]] = Counter()
    for r in sorted_recs:
        ms = sorted(r["models_context"])
        for i in range(len(ms)):
            for j in range(i + 1, len(ms)):
                body_pair_counts[(ms[i], ms[j])] += 1
        mt = sorted(r["models_with_title"])
        for i in range(len(mt)):
            for j in range(i + 1, len(mt)):
                pair_counts[(mt[i], mt[j])] += 1
    print("\nCandidates mentioning BOTH models directly in body:")
    for pair, cnt in sorted(body_pair_counts.items()):
        print(f"  {pair[0]:18s} vs {pair[1]:18s}: {cnt}")
    print("\nCandidates mentioning >=2 models (body + thread title):")
    for pair, cnt in sorted(pair_counts.items()):
        print(f"  {pair[0]:18s} vs {pair[1]:18s}: {cnt}")


def validate_pairs() -> int:
    """Self-audit llm/data/pairs_reddit.jsonl against llm/evidence/reddit_raw.jsonl."""
    if not RAW_PATH.exists():
        print(f"ERROR: {RAW_PATH} does not exist")
        return 1
    if not PAIRS_PATH.exists():
        print(f"ERROR: {PAIRS_PATH} does not exist")
        return 1

    raw_by_url: dict[str, dict[str, Any]] = {}
    raw_by_id: dict[str, dict[str, Any]] = {}
    with RAW_PATH.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                raw_by_url[r["url"]] = r
                raw_by_id[r["raw_id"]] = r
                raw_by_id[r["id"]] = r

    allowed_models = set(CANONICAL_MODELS)
    allowed_strength = {"strong_win", "slight_win", "split_tie"}
    allowed_domains = {"overall", "coding", "reasoning_architecture", "speed_value", "writing_general"}
    required_keys = {
        "pair_id", "platform", "source_tier", "is_influencer", "influencer_reason",
        "weight_default", "url", "author", "author_meta", "created_at",
        "model_a", "model_b", "outcome", "strength", "task_domain", "quote", "notes",
    }

    errors: list[str] = []
    seen_pair_ids: set[str] = set()
    pair_counts: Counter[tuple[str, str]] = Counter()
    model_counts: Counter[str] = Counter()
    authors: set[str] = set()
    subreddits: Counter[str] = Counter()
    domains: Counter[str] = Counter()
    rows = 0

    with PAIRS_PATH.open("r", encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            if not line.strip():
                continue
            rows += 1
            try:
                rec = json.loads(line)
            except json.JSONDecodeError as e:
                errors.append(f"Line {lineno}: invalid JSON: {e}")
                continue

            missing = required_keys - set(rec.keys())
            if missing:
                errors.append(f"Line {lineno}: missing keys {missing}")
                continue

            pid = rec["pair_id"]
            if pid in seen_pair_ids:
                errors.append(f"Line {lineno}: duplicate pair_id {pid}")
            seen_pair_ids.add(pid)

            if rec["platform"] != "reddit":
                errors.append(f"{pid}: platform={rec['platform']} != reddit")
            if rec["source_tier"] != "organic_forum":
                errors.append(f"{pid}: source_tier={rec['source_tier']} != organic_forum")
            if rec["is_influencer"] is not False or rec["influencer_reason"] is not None:
                errors.append(f"{pid}: bad influencer flags")
            if rec["weight_default"] != 1.0:
                errors.append(f"{pid}: weight_default={rec['weight_default']} != 1.0")

            ma, mb = rec["model_a"], rec["model_b"]
            if ma not in allowed_models or mb not in allowed_models or ma == mb:
                errors.append(f"{pid}: invalid models {ma} vs {mb}")

            if rec["outcome"] not in (0.0, 0.5, 1.0):
                errors.append(f"{pid}: invalid outcome {rec['outcome']}")
            if rec["strength"] not in allowed_strength:
                errors.append(f"{pid}: invalid strength {rec['strength']}")
            if rec["outcome"] == 0.5 and rec["strength"] != "split_tie":
                errors.append(f"{pid}: outcome=0.5 must have strength=split_tie")
            if rec["outcome"] in (0.0, 1.0) and rec["strength"] == "split_tie":
                errors.append(f"{pid}: outcome={rec['outcome']} cannot have strength=split_tie")
            if rec["task_domain"] not in allowed_domains:
                errors.append(f"{pid}: invalid task_domain {rec['task_domain']}")

            if rec["created_at"] < "2026-09-22T00:00:00Z":
                errors.append(f"{pid}: created_at {rec['created_at']} < 2026-09-22")

            quote = rec["quote"]
            if not quote or len(quote) > 450:
                errors.append(f"{pid}: quote length {len(quote)} out of bounds (1..450)")

            raw = raw_by_url.get(rec["url"])
            if not raw:
                errors.append(f"{pid}: url not found in evidence/reddit_raw.jsonl: {rec['url']}")
            else:
                if quote not in raw["body"]:
                    errors.append(f"{pid}: quote is NOT an exact verbatim substring of raw body!")
                if raw["author"] != rec["author"]:
                    errors.append(f"{pid}: author mismatch ({rec['author']} vs {raw['author']})")
                if raw["created_at"] != rec["created_at"]:
                    errors.append(f"{pid}: created_at mismatch ({rec['created_at']} vs {raw['created_at']})")
                pair_launch_utc = max(MODEL_LAUNCH_UTC[ma], MODEL_LAUNCH_UTC[mb])
                if raw["created_utc"] < pair_launch_utc:
                    errors.append(f"{pid}: {ma} vs {mb} before launch gate {utc_to_iso(pair_launch_utc)} ({rec['created_at']})")
                subreddits[raw["subreddit"]] += 1

            # Check false-positive triggers on quote for all 10 models
            if "gpt-6.2-astra" in (ma, mb) and ASTRA_FALSE_POS_RE.search(quote):
                errors.append(f"{pid}: Astra false-positive trigger in quote")
            if "gpt-6.2-sol" in (ma, mb) and SOL_FALSE_POS_RE.search(quote):
                errors.append(f"{pid}: Sol false-positive trigger in quote")
            if "gemini-4-carbon" in (ma, mb) and CARBON_FALSE_POS_RE.search(quote):
                errors.append(f"{pid}: Carbon false-positive trigger in quote")
            if "gemini-4-hydrogen" in (ma, mb) and HYDROGEN_FALSE_POS_RE.search(quote):
                errors.append(f"{pid}: Hydrogen false-positive trigger in quote")
            if "claude-sonnet-5.5" in (ma, mb) and SONNET_POETRY_FALSE_POS_RE.search(quote):
                errors.append(f"{pid}: Sonnet poetry false-positive trigger in quote")
            if "gpt-6-luna" in (ma, mb) and LUNA_FALSE_POS_RE.search(quote):
                errors.append(f"{pid}: Luna false-positive trigger in quote")

            pair_key = tuple(sorted([ma, mb]))
            pair_counts[pair_key] += 1
            model_counts[ma] += 1
            model_counts[mb] += 1
            authors.add(rec["author"].lower())
            domains[rec["task_domain"]] += 1

    print(f"=== Validation Report for {PAIRS_PATH} ===")
    print(f"Total pairs: {rows}")
    print(f"Unique authors: {len(authors)}")
    print(f"Errors: {len(errors)}")
    for err in errors[:30]:
        print("  ERR:", err)
    print("\nModel appearances:")
    for m in CANONICAL_MODELS:
        print(f"  {m:26s}: {model_counts[m]}")
    n_possible = len(CANONICAL_MODELS) * (len(CANONICAL_MODELS) - 1) // 2
    covered_pairs = sum(1 for v in pair_counts.values() if v > 0)
    print(f"\nPair breakdown ({covered_pairs}/{n_possible} nonzero pairs):")
    for i in range(len(CANONICAL_MODELS)):
        for j in range(i + 1, len(CANONICAL_MODELS)):
            k = tuple(sorted([CANONICAL_MODELS[i], CANONICAL_MODELS[j]]))
            if pair_counts[k] > 0:
                print(f"  {k[0]:26s} vs {k[1]:26s}: {pair_counts[k]}")
    print("\nSubreddit breakdown:", subreddits.most_common())
    print("Domain breakdown:", domains.most_common())
    return 0 if not errors else 1


# Hand-verified pairwise judgments extracted by carefully reading actual Reddit comments/posts.
# Format: (raw_id, model_a, model_b, outcome, strength, task_domain, quote_start, quote_end, notes)
# Using (quote_start, quote_end) extracts the EXACT verbatim contiguous substring from raw["body"],
# ensuring zero typos or character drift, while asserting len(quote) <= 450.
CURATED_JUDGMENTS: list[tuple[str, str, str, float, str, str, str, str, str]] = [
    # ==================== 1. MULTI-MODEL & SOL / NEON / FABLE / ASTRA ====================
    # u/onehedgeman (r/GeminiAI)
    ("19tsahqun3mo3", "gemini-4-neon", "gpt-6.2-sol", 1.0, "strong_win", "coding",
     "Similar case, was going back and forth", "in months.",
     "Author hooked in Gemini 4 Neon after using Opus/Fable and Sol/Astra, saying Neon exposed Sol's mistakes and drove far more progress."),
    ("19tsahqun3mo3", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "Similar case, was going back and forth", "in months.",
     "Author says Gemini 4 Neon caught Opus actively derailing their workflow and now uses Neon as warden over the other models."),

    # u/Relative-Ingenuity15 (r/GeminiAI & r/LocalLLaMA)
    ("19ts5pudlok1v", "gemini-4-neon", "claude-fable-5.2", 1.0, "strong_win", "coding",
     "Carbon was good, argon was meh", "engineering tasks.",
     "Author calls Gemini 4 Neon the best AI model right now and says it outperforms Fable on software engineering tasks."),
    ("19ts5pudlok1v", "gemini-4-neon", "gpt-6.2-astra", 1.0, "strong_win", "coding",
     "Carbon was good, argon was meh", "engineering tasks.",
     "Author calls Gemini 4 Neon the best AI model right now and states it outperforms Astra on software engineering tasks."),
    ("19tc4bn3pwt34", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "This same thing happened to me when I tried fable 5.2 and opus 5.5", "refused to do.",
     "On r/LocalLLaMA, author reports Neon on extra high made local inference optimizations that Opus 5.5 and Fable 5.2 failed or refused to do."),

    # u/Mapex (r/GeminiAI)
    ("19to9v680nv5w", "gemini-4-neon", "claude-fable-5.2", 1.0, "strong_win", "reasoning_architecture",
     "I agree with OP - Neon", "implementation.",
     "Author states Gemini 4 Neon's reasoning blows past even Claude Fable's, making it ideal as an orchestrator."),
    ("19to9v680nv5w", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "reasoning_architecture",
     "I agree with OP - Neon", "implementation.",
     "Author agrees Neon is smarter than Opus 5.5 and better suited to orchestrate Opus subagents."),

    # u/theSurgeonOfDeath_ (r/Anthropic)
    ("19tmpk4u1mk01", "claude-opus-5.5", "gpt-6.2-astra", 1.0, "strong_win", "coding",
     "In terms of designs CAD/enginnering.", "90% of the work.",
     "Author says Astra/Sol produce visually pleasing CAD designs that don't work while Opus makes functional designs and handles 90% of their work."),
    ("19tmpk4u1mk01", "claude-opus-5.5", "gpt-6.2-sol", 1.0, "strong_win", "coding",
     "In terms of designs CAD/enginnering.", "90% of the work.",
     "Author states Astra/Sol CAD outputs don't work while Opus produces working outputs used for 90% of their workflow."),
    ("19tmpk4u1mk01", "claude-fable-5.2", "gpt-6.2-astra", 1.0, "strong_win", "coding",
     "In terms of designs CAD/enginnering.", "90% of the work.",
     "Author dismisses OpenAI Astra/Sol as unusable for engineering work and relies on Opus/Fable for 90% of tasks."),
    ("19tmpk4u1mk01", "claude-fable-5.2", "gpt-6.2-sol", 1.0, "strong_win", "coding",
     "In terms of designs CAD/enginnering.", "90% of the work.",
     "Author rejects Sol for CAD/engineering work in favor of Opus/Fable for 90% of their workflow."),
    ("19tmpk4u1mk01", "gemini-4-neon", "gpt-6.2-astra", 1.0, "strong_win", "overall",
     "But I would pick Neon over Astra any day.", "attemp that.",
     "Author explicitly states they would pick Gemini 4 Neon over GPT-6.2 Astra any day because Astra/Sol stall out in frustration."),
    ("19tmpk4u1mk01", "gemini-4-neon", "gpt-6.2-sol", 1.0, "strong_win", "overall",
     "But I would pick Neon over Astra any day.", "attemp that.",
     "Author prefers working around Gemini Neon issues over Astra/Sol, which they find too frustrating to even attempt."),

    # u/deepestseek (r/GeminiAI)
    ("1ycqz51", "claude-opus-5.5", "gemini-4-neon", 1.0, "slight_win", "coding",
     "I don't see myself replacing Opus or Fable", "to audit/explain**",
     "Despite praising Gemini 4 Neon for code reviews and explanations, author keeps Opus and Fable as their primary builders for writing and iterating code."),
    ("1ycqz51", "claude-fable-5.2", "gemini-4-neon", 1.0, "slight_win", "coding",
     "I don't see myself replacing Opus or Fable", "to audit/explain**",
     "Author keeps Claude Fable alongside Opus as primary code builder while using Gemini Neon for auditing and explanations."),

    # u/imsahoamtiskaw (r/ClaudeCode)
    ("19tl0p9boachu", "claude-fable-5.2", "gemini-4-neon", 1.0, "strong_win", "reasoning_architecture",
     "What I agree on is that fable is still way better at the deep dive.", "baked into them to ignore.",
     "Author states Fable 5.2 is still far better than Neon at deep dives, noting Neon misses many things even though it provides useful second opinions."),

    # u/Superb-Substance-679 (r/claude)
    ("19tj8qw1x3k00", "claude-opus-5.5", "gemini-4-neon", 1.0, "strong_win", "overall",
     "I use all of opus, neon and sol/astra.", "dont care what people say.",
     "Using Opus, Neon, and Sol/Astra across varied tasks, author says Opus is still clearly the best and Neon isn't there yet."),
    ("19tj8qw1x3k00", "claude-opus-5.5", "gpt-6.2-astra", 1.0, "strong_win", "overall",
     "I use all of opus, neon and sol/astra.", "annihilates tokens.",
     "Author rates Opus clearly best overall, calling Astra hit-or-miss on easy tasks while annihilating tokens."),
    ("19tj8qw1x3k00", "claude-opus-5.5", "gpt-6.2-sol", 1.0, "strong_win", "overall",
     "I use all of opus, neon and sol/astra.", "annihilates tokens.",
     "Author finds Opus clearly the best across their workflows including Sol/Astra."),
    ("19tj8qw1x3k00", "gemini-4-neon", "gpt-6.2-sol", 1.0, "strong_win", "writing_general",
     "Neon isn't there yet i dont care what people say.", "using Codex now",
     "Author praises Gemini 4 Neon on long text translation (slightly ahead of Opus) while calling Sol totally terrible at translation."),

    # u/VivekS98 (r/GoogleGeminiAI) - real Rust/GPUI subscription build test
    ("19tbpseabbclc", "claude-opus-5.5", "gemini-4-neon", 1.0, "slight_win", "coding",
     "Claude's engineering judgment, combined with DeepSeek's practicality", "is definitely fun.",
     "In a real Rust/GPUI port test across $20 plans, author favors Claude Opus 5.5's engineering judgment over Gemini 4 Neon, which introduced hidden behavioral bugs."),
    ("19tbpseabbclc", "claude-opus-5.5", "gpt-6.2-sol", 1.0, "strong_win", "overall",
     "While Gemini impressed me with its productivity", "everyday AI needs.",
     "After testing GPT-6.2 Sol (capped at 43.9m), Opus 5.5 (77.5m), and Neon (113.2m), author drops ChatGPT/Sol and keeps Claude Pro and Google AI Pro."),
    ("19tbpseabbclc", "gemini-4-neon", "gpt-6.2-sol", 1.0, "slight_win", "speed_value",
     "While Gemini impressed me with its productivity", "everyday AI needs.",
     "Author chooses Google AI Pro (Gemini 4 Neon, 113.2m runway) over ChatGPT Plus (GPT-6.2 Sol, shortest 43.9m runway) going forward."),

    # u/psuguy3456 (r/codex)
    ("19t1t4flymv7k", "gemini-4-neon", "claude-opus-5.5", 0.5, "split_tie", "reasoning_architecture",
     "Neon might tie opus. Sol is clearly third", "Sol is clearly third",
     "Author explicitly puts Gemini 4 Neon and Claude Opus 5.5 in a tie ahead of Sol."),
    ("19t1t4flymv7k", "gemini-4-neon", "gpt-6.2-sol", 1.0, "strong_win", "reasoning_architecture",
     "Neon might tie opus. Sol is clearly third", "Sol is clearly third",
     "Author ranks GPT-6.2 Sol clearly third behind Gemini 4 Neon and Opus 5.5."),
    ("19t1t4flymv7k", "claude-opus-5.5", "gpt-6.2-sol", 1.0, "strong_win", "reasoning_architecture",
     "Neon might tie opus. Sol is clearly third", "Sol is clearly third",
     "Author ranks GPT-6.2 Sol clearly third behind Opus 5.5 and Neon."),

    # u/PureIsometric (r/codex)
    ("19szp36wzr9tv", "gemini-4-neon", "gpt-6.2-sol", 1.0, "strong_win", "reasoning_architecture",
     "Sol should not even be in this list!", "Neon now and wow",
     "Author dismisses Sol 6.2 as below the Neon vs Opus tier while praising Gemini 4 Neon in active use."),
    ("19szp36wzr9tv", "claude-opus-5.5", "gpt-6.2-sol", 1.0, "strong_win", "reasoning_architecture",
     "Sol should not even be in this list!", "Neon now and wow",
     "Author says Sol does not belong in the same comparison tier as Opus 5.5 and Neon."),

    # u/tuhdo (r/codex) - AtCoder Grand Contest 078 medium-effort reasoning test
    ("1y23g8g", "gpt-6.2-sol", "claude-opus-5.5", 1.0, "strong_win", "reasoning_architecture",
     "Across these three problems, **GPT-6.2 Sol delivered the strongest overall results**", "huge blow.",
     "In a hands-on 3-problem AtCoder Grand Contest reasoning test, GPT-6.2 Sol solved 3/3 fastest overall while Opus 5.5 got Wrong Answer on Problem C."),
    ("1y23g8g", "gpt-6.2-sol", "gemini-4-neon", 1.0, "strong_win", "reasoning_architecture",
     "**Observation:** Sol dominated this problem, solving it approximately 6.7", "nearly 37 minutes.",
     "GPT-6.2 Sol dominated the AtCoder AGC078 reasoning problems, solving Problem C 6.7x faster than Gemini 4 Neon and winning 2/3 overall."),
    ("1y23g8g", "gemini-4-neon", "claude-opus-5.5", 1.0, "slight_win", "reasoning_architecture",
     "Opus 5.5 showed its strengths in concise code generation", "reach a solution.",
     "Although slower, Gemini 4 Neon solved all 3 AGC078 problems accurately whereas Opus 5.5 failed Problem C with Wrong Answer."),

    # u/throwaway09234023322 (r/ClaudeCode)
    ("19sz5e2k5wzfo", "claude-opus-5.5", "gemini-4-neon", 1.0, "strong_win", "coding",
     "I did quite of bit of work using neon, sol, and opus separately", "closer to opus than neon.",
     "Testing Neon, Sol, and Opus separately on real work, author found Opus made fewer mistakes and worked faster than Neon."),
    ("19sz5e2k5wzfo", "gpt-6.2-sol", "gemini-4-neon", 1.0, "strong_win", "coding",
     "I did quite of bit of work using neon, sol, and opus separately", "closer to opus than neon.",
     "Author reports GPT-6.2 Sol made fewer mistakes and worked faster than Gemini 4 Neon, sitting much closer to Opus."),
    ("19sz5e2k5wzfo", "claude-opus-5.5", "gpt-6.2-sol", 1.0, "slight_win", "coding",
     "I did quite of bit of work using neon, sol, and opus separately", "closer to opus than neon.",
     "Author implies Opus sits at the top with Sol close behind it and ahead of Neon."),
    ("19szrz796vj9f", "claude-fable-5.2", "gemini-4-neon", 0.5, "split_tie", "overall",
     "I've used both and no imo, but fable also wastes so many tokens", "neon is useful",
     "Explicit capability-vs-utility split: author says Neon isn't strictly better than Fable 5.2, yet finds Fable useless due to token waste while finding Neon useful."),

    # u/qdouble (r/ClaudeCode)
    ("19sz0lh83doiq", "claude-opus-5.5", "gemini-4-neon", 1.0, "strong_win", "coding",
     "For my project, gemini neon seems to be maybe around sonnet high level", "previous gemini models.",
     "Author says Gemini 4 Neon is definitely not as good as Opus 5.5 on their existing codebase due to bad agent behaviors."),
    ("19sz0lh83doiq", "gemini-4-neon", "gpt-6.2-sol", 0.5, "split_tie", "coding",
     "For my project, gemini neon seems to be maybe around sonnet high level", "previous gemini models.",
     "Author equates Gemini 4 Neon's coding level on their project to roughly GPT-6.2 Sol medium-ish."),

    # u/Exciting_Emotion8383 (r/hermesagent)
    ("19sz0asbnn0v7", "gpt-6.2-sol", "gemini-4-neon", 1.0, "strong_win", "speed_value",
     "According to Artificial Analysis, the amount of tokens used by GPT 6.2 Sol Xhigh", "inexpensive.",
     "Asked to pick the best among Astra 6.2, Fable 5.2, Carbon, and Neon, author picks GPT-6.2 Sol Xhigh as the sweet spot of intelligence, speed, and cost over Neon."),
    ("19sz0asbnn0v7", "gpt-6.2-sol", "gpt-6.2-astra", 1.0, "slight_win", "speed_value",
     "GPT 6.2 Sol Xhigh all the way.", "animations,",
     "Author picks GPT-6.2 Sol Xhigh overall for speed/cost sweet spot while noting Astra is best specifically for research and logic."),
    ("19sz0asbnn0v7", "gpt-6.2-sol", "claude-fable-5.2", 1.0, "slight_win", "speed_value",
     "GPT 6.2 Sol Xhigh all the way.", "animations,",
     "Author chooses GPT-6.2 Sol Xhigh overall over Fable 5.2 for its speed and token-efficiency sweet spot."),

    # u/gopietz (r/ClaudeCode)
    ("19syzzbua0605", "gemini-4-neon", "gpt-6.2-sol", 1.0, "slight_win", "coding",
     "I just ran a 3D rendering example of a landscape", "most things though)",
     "In a hands-on 3D landscape rendering test, author ranked Neon #1 narrowly ahead of Sol #2."),
    ("19syzzbua0605", "gemini-4-neon", "gpt-6.2-astra", 1.0, "strong_win", "coding",
     "I just ran a 3D rendering example of a landscape", "most things though)",
     "In a 3D landscape rendering test, author ranked Neon #1 clearly ahead of Astra #3."),
    ("19syzzbua0605", "gpt-6.2-sol", "gpt-6.2-astra", 1.0, "slight_win", "coding",
     "I just ran a 3D rendering example of a landscape", "most things though)",
     "In a 3D landscape rendering test, author ranked Sol #2 ahead of Astra #3."),
    ("19syzzbua0605", "claude-opus-5.5", "gemini-4-neon", 1.0, "slight_win", "overall",
     "I just ran a 3D rendering example of a landscape", "most things though)",
     "Although Neon won their 3D rendering test, author explicitly states they still prefer Opus 5.5 for most things overall."),

    # u/Mountain_Stress_8046 (r/ChatGPTCoding)
    ("1ya4sq7", "claude-opus-5.5", "gemini-4-neon", 1.0, "slight_win", "reasoning_architecture",
     "Using Opus 5.5, GPT Sol/6.2 Astra, and Gemini Neon every day", "planning and delegating work.",
     "Using all models daily, author says Opus 5.5 handles the hard stuff others can't while noting Gemini Neon's ceiling is a bit lower on really hard problems."),
    ("1ya4sq7", "gpt-6.2-sol", "gemini-4-neon", 1.0, "slight_win", "reasoning_architecture",
     "GPT 6.2 Sol and  Astra feel like that quiet", "really hard problems,",
     "Author finds GPT-6.2 Sol/Astra catch weird issues and have a slightly higher ceiling on really hard problems than Gemini Neon."),
    ("1ya4sq7", "gpt-6.2-astra", "gemini-4-neon", 1.0, "slight_win", "reasoning_architecture",
     "GPT 6.2 Sol and  Astra feel like that quiet", "really hard problems,",
     "Author rates GPT-6.2 Astra/Sol as having a slightly higher ceiling on hard problems than Gemini Neon."),

    # u/Keryfia (r/google_antigravity)
    ("19swbipyqfsg3", "gemini-4-neon", "gpt-6.2-sol", 1.0, "strong_win", "coding",
     "Today I came back and wanted to try Neon", "almost perfect).",
     "Author calls Gemini 4 Neon extremely fast, accurate, and reliable, contrasting it directly against GPT-6.2 Sol which they call a disaster."),

    # u/nyxpuppet (r/codex)
    ("19ti6zb7ofu2r", "gemini-4-neon", "gpt-6.2-sol", 1.0, "strong_win", "speed_value",
     "I don't hate Sol, but it felt like it was using more usage", "ever going back",
     "Author says Sol 6.2 burned through usage limits too fast, so they switched to Gemini 4 Neon and cannot imagine going back."),

    # u/congngo (r/codex)
    ("19tiekz3lw9ok", "gemini-4-neon", "gpt-6.2-sol", 1.0, "slight_win", "overall",
     "Getting 6.2 Sol to execute a skill, good.", "Opus 5.5 or Neon",
     "Author uses 6.2 Sol only for narrow skill execution and relies on Opus 5.5 or Gemini 4 Neon for everything else."),
    ("19tiekz3lw9ok", "claude-opus-5.5", "gpt-6.2-sol", 1.0, "slight_win", "overall",
     "Getting 6.2 Sol to execute a skill, good.", "Opus 5.5 or Neon",
     "Author limits 6.2 Sol to executing specific skills while using Opus 5.5 or Neon for everything else."),

    # u/opolanin26 (r/ChatGPT)
    ("19t78f7t6om04", "gpt-6.2-sol", "gemini-4-neon", 1.0, "strong_win", "speed_value",
     "Neon medium and sol 6.2 high are similar", "multiple questions",
     "Testing multiple prompts firsthand, author finds Neon medium and Sol 6.2 high similar in quality while Neon consumes 4-5x more quota."),

    # u/jebuizy (r/ClaudeCode)
    ("19ti2qs3mijgk", "gemini-4-neon", "gpt-6.2-sol", 1.0, "strong_win", "reasoning_architecture",
     "It is not like Sol/Astra, which finds plenty of issues in code review", "design feedback.",
     "Author prefers Neon's macro-level design feedback over Sol/Astra code reviews, which they call nitpicky and overly defensive."),
    ("19ti2qs3mijgk", "gemini-4-neon", "gpt-6.2-astra", 1.0, "strong_win", "reasoning_architecture",
     "It is not like Sol/Astra, which finds plenty of issues in code review", "design feedback.",
     "Author prefers Gemini 4 Neon's design review feedback over Astra's overly defensive nitpicking."),

    # u/tribes33 (r/codex, r/GeminiAI, r/OpenAI)
    ("19ti6c74m3g1w", "gemini-4-neon", "gpt-6.2-sol", 1.0, "strong_win", "coding",
     "when you try for example Neon or Opus their output has flavor", "constant reiterating",
     "In game feature implementation, author finds Neon and Opus deliver strong flavor while Sol and Astra do bare-minimum attempts needing constant reiteration."),
    ("19ti6c74m3g1w", "claude-opus-5.5", "gpt-6.2-sol", 1.0, "strong_win", "coding",
     "when you try for example Neon or Opus their output has flavor", "constant reiterating",
     "Author contrasts Opus's thoughtful game-feature coding against Sol's bare-minimum attempts."),
    ("1y6yll9", "gemini-4-neon", "gpt-6.2-astra", 1.0, "strong_win", "speed_value",
     "I just burned 32% of my 5h window w/ Astra 6.2 High in 4 minutes", "costing the same amount",
     "On matching $20 plans, author got 34 minutes of real 3D coding from Gemini 4 Neon xHigh vs burning 32% of their 5h quota in 4 minutes on Astra 6.2 High."),
    ("19t6tktg86wsg", "claude-opus-5.5", "gpt-6.2-astra", 1.0, "strong_win", "speed_value",
     "with Astra 6.2 I can get around 25-30 minutes of work", "65 minutes on xHigh",
     "Author reports Opus 5.5 yields 50-65 minutes of work vs 25-30 minutes on Astra 6.2 for equal or worse output quality."),
    ("19t6tktg86wsg", "claude-opus-5.5", "gemini-4-neon", 1.0, "slight_win", "coding",
     "Opus is definitely much better for animation", "harder than create an animal",
     "Author finds Opus 5.5 definitely much better than Neon for 3D animation while roughly tied on static 3D modeling."),
    ("19tpnagea4wwz", "claude-fable-5.2", "gpt-6.2-astra", 1.0, "strong_win", "overall",
     "LMAO Astra does NOT come anywhere close to Fable or even Opus", "close to Opus either",
     "Author declares Astra 6.2 does not come anywhere close to Fable 5.2 or Opus 5.5."),
    ("19tpnagea4wwz", "claude-fable-5.2", "gpt-6.2-sol", 1.0, "strong_win", "overall",
     "LMAO Astra does NOT come anywhere close to Fable or even Opus", "close to Opus either",
     "Author places Fable 5.2 and Opus 5.5 well above both Astra 6.2 and Sol 6.2."),

    # u/StaticHumStudio (r/vibecoding)
    ("19toegc1vwwjn", "gemini-4-neon", "gpt-6.2-sol", 1.0, "slight_win", "overall",
     "The most notable part is that Google now has a model that is on par with Opus/Sol.", "strange stuff lately.",
     "Author says Gemini 4 Neon is on par with Opus and has jumped ahead of GPT-6.2 Sol."),

    # u/Cute_Parfait_2182 (r/OpenAI)
    ("19tq4y0szx490", "gemini-4-neon", "gpt-6.2-astra", 1.0, "strong_win", "coding",
     "SOL and Astra 6:2 are substandard .", "has been completed.",
     "Downgrading from OpenAI Pro 100, author says Astra 6.2 over-engineers and gets lost, forcing them to redo work with Claude or Gemini Neon."),
    ("19tq4y0szx490", "gemini-4-neon", "gpt-6.2-sol", 1.0, "strong_win", "coding",
     "SOL and Astra 6:2 are substandard .", "has been completed.",
     "Author calls Sol 6.2 substandard and had to redo its work using Gemini Neon or Claude."),

    # u/j48u (r/OpenAI)
    ("19tnc8ku7zk5e", "gemini-4-neon", "gpt-6.2-astra", 1.0, "slight_win", "coding",
     "If you're using Neon or Opus for coding", "quality right now.",
     "On r/OpenAI, author concedes Gemini 4 Neon is probably better than all OpenAI models including Astra for coding quality right now."),
    ("19tnc8ku7zk5e", "gemini-4-neon", "gpt-6.2-sol", 1.0, "slight_win", "coding",
     "If you're using Neon or Opus for coding", "quality right now.",
     "Author says Gemini 4 Neon is better than OpenAI's models including Sol 6.2 on coding quality."),
    ("19tnc8ku7zk5e", "claude-opus-5.5", "gpt-6.2-astra", 1.0, "slight_win", "coding",
     "If you're using Neon or Opus for coding", "quality right now.",
     "Author states Opus 5.5 beats OpenAI's current lineup (Astra/Sol) on coding quality."),
    ("19tnc8ku7zk5e", "claude-opus-5.5", "gpt-6.2-sol", 1.0, "slight_win", "coding",
     "If you're using Neon or Opus for coding", "quality right now.",
     "Author states Opus 5.5 currently delivers better coding quality than GPT-6.2 Sol."),

    # u/MartinDan98 (r/codex)
    ("19tigibm8jkma", "claude-opus-5.5", "gpt-6.2-astra", 1.0, "strong_win", "coding",
     "Performance optimization issues that Astra and Sol couldn", "Just switch to Claude",
     "Former Codex €100 subscriber switched to Claude after Opus resolved performance bugs that Astra and Sol failed to solve for days."),
    ("19tigibm8jkma", "claude-opus-5.5", "gpt-6.2-sol", 1.0, "strong_win", "coding",
     "Performance optimization issues that Astra and Sol couldn", "resolved by Opus.",
     "Author switched from Codex to Claude because Opus solved performance optimization problems that Sol 6.2 could not solve."),
    ("19tigibm8jkma", "claude-fable-5.2", "gpt-6.2-astra", 1.0, "strong_win", "coding",
     "And surprise, surprise", "resolved by Opus.",
     "Author notes Claude models including Fable maintain quality whereas Astra 6.2 degraded and failed on complex optimization tasks."),
    ("19tigibm8jkma", "claude-fable-5.2", "gpt-6.2-sol", 1.0, "strong_win", "coding",
     "And surprise, surprise", "resolved by Opus.",
     "Author switched to Claude (Opus/Fable) after Sol 6.2 failed on performance optimization issues."),

    # u/Economy_Bar_7272 (r/ClaudeCode)
    ("19stn7bn0eg81", "gpt-6.2-sol", "claude-fable-5.2", 1.0, "strong_win", "coding",
     "I used got 6.2 sol to design some animation", "opus and fable 5.2",
     "Author tested GPT-6.2 Sol on animation design and found it clearly better than Fable 5.2."),
    ("19stn7bn0eg81", "gpt-6.2-sol", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "I used got 6.2 sol to design some animation", "opus and fable 5.2",
     "Author found GPT-6.2 Sol outperformed Opus 5.5 on designing animations."),

    # u/basqia (r/codex & r/OpenAI)
    ("19ssuwkiozyn8", "gpt-6.2-astra", "claude-fable-5.2", 1.0, "strong_win", "speed_value",
     "6.2 Astra built a whole browser game on ~16K tokens", "on the same brief.",
     "In a side-by-side browser game test, GPT-6.2 Astra used ~16K tokens vs 392K-826K for Fable and Opus."),
    ("19st2e83tvcir", "gpt-6.2-sol", "claude-opus-5.5", 1.0, "slight_win", "speed_value",
     "6.2 Sol built a browser game in 6m 46s where Opus 5.5 took 21 min", "7m 33s.",
     "On one-shot builds, GPT-6.2 Sol finished a browser game and landing page 2x-3x faster than Opus 5.5."),
    ("19ssnwyywv9vl", "claude-fable-5.2", "gpt-6.2-sol", 1.0, "slight_win", "writing_general",
     "6.2 Sol and Astra got every number and chart right", "runway on their own.",
     "On an investor deck test, Opus and Fable added deeper financial synthesis like gross profit and runway whereas Sol/Astra merely restated figures."),

    # u/vpanyushenko (r/ClaudeCode)
    ("19thkqyfop43m", "claude-fable-5.2", "gpt-6.2-sol", 1.0, "slight_win", "reasoning_architecture",
     "I think sol is the king of code review. I think it's a poor implementer (6.2)", "call to ship it.",
     "While calling Sol 6.2 a strong reviewer (and poor implementer), author credits Fable 5.2 for superior judgment deciding what is minor vs ready to ship."),
    ("19thkqyfop43m", "claude-opus-5.5", "gpt-6.2-sol", 1.0, "slight_win", "coding",
     "I think sol is the king of code review. I think it's a poor implementer (6.2)", "improved the results significantly",
     "Author calls GPT-6.2 Sol a poor implementer and uses Opus/Neon to write code while reserving Sol for code review."),
    ("19thkqyfop43m", "gemini-4-neon", "gpt-6.2-sol", 1.0, "slight_win", "coding",
     "I think sol is the king of code review. I think it's a poor implementer (6.2)", "improved the results significantly",
     "Author calls Sol 6.2 a poor implementer compared to Neon/Opus and also praises Neon's superior writing copy."),

    # u/8Lives00 (r/ClaudeCode)
    ("19thkkokmh25d", "gemini-4-neon", "claude-fable-5.2", 1.0, "strong_win", "coding",
     "1. Code Review Neon vs. Fable 5.2: End-to-end review of over 400k loc.", "easy to understand and action.",
     "In an end-to-end review of a 400k+ LoC codebase, author reports Gemini 4 Neon outperformed Fable 5.2 with clearer, actionable findings."),
    ("19thkkokmh25d", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "writing_general",
     "2. Writing: Hands down a Neon win.", "sentence construction.",
     "Author declares Gemini 4 Neon a hands-down writing win over Claude Opus 5.5 due to Claude's stilted phrasing."),

    # u/PerfectReflection155 (r/OpenAI)
    ("19tn600s41137", "gpt-6.2-sol", "claude-fable-5.2", 1.0, "slight_win", "speed_value",
     "You may as well just use Sol High 6.2 and get more for your money.", "frontier model.",
     "Author uses unlimited Sol 6.2 High for agentic coding over Fable 5.2 and Astra 6.2, noting both frontier models burn limits insanely fast."),
    ("19tn600s41137", "gpt-6.2-sol", "gpt-6.2-astra", 1.0, "slight_win", "speed_value",
     "You may as well just use Sol High 6.2 and get more for your money.", "Like insanely fast.",
     "Author runs Sol 6.2 High for everyday agentic coding value because Astra 6.2 medium burns usage insanely fast."),

    # u/Khantherockz (r/OpenAI)
    ("19t0el60fl1nk", "gpt-6.2-sol", "claude-fable-5.2", 1.0, "slight_win", "speed_value",
     "The thing is I can use models like Astra and Sol for 20 bucks a month", "justify 100 extra.",
     "Author feels Fable 5.2 is not far enough ahead of GPT-6.2 Sol/Astra to justify paying an extra $100/month."),
    ("19t0el60fl1nk", "gpt-6.2-astra", "claude-fable-5.2", 1.0, "slight_win", "speed_value",
     "The thing is I can use models like Astra and Sol for 20 bucks a month", "justify 100 extra.",
     "Author argues Fable 5.2's edge over Astra does not justify paying $120 vs $20/month."),

    # u/Unable-Albatross-663 (r/codex)
    ("19stq8qg5oisl", "claude-fable-5.2", "gpt-6.2-sol", 1.0, "strong_win", "overall",
     "Are Opus 5.5 and Sol 6.1/6.2 even comparable?", "own S tier.",
     "Author places Fable 5.2 in its own S tier well above Sol 6.2 and Astra."),
    ("19stq8qg5oisl", "claude-fable-5.2", "gpt-6.2-astra", 1.0, "strong_win", "overall",
     "Are Opus 5.5 and Sol 6.1/6.2 even comparable?", "own S tier.",
     "Author rates Fable 5.2 in its own S tier above Astra and Opus 5.5."),
    ("19stq8qg5oisl", "claude-opus-5.5", "gpt-6.2-sol", 1.0, "strong_win", "overall",
     "Are Opus 5.5 and Sol 6.1/6.2 even comparable?", "own S tier.",
     "Author says Opus 5.5 sits at Astra's tier rather than down at Sol 6.2's level."),

    # u/PartyLiterature3607 (r/OpenAI)
    ("19tqo61a5salh", "claude-opus-5.5", "gpt-6.2-sol", 1.0, "slight_win", "speed_value",
     "If you want compare against opus, then sol 6.2 is what you should use", "I use both",
     "Using both subscriptions, author reports Opus 5.5 lasts longer than GPT-6.2 Sol at the same effort level."),

    # u/prasithg (r/ClaudeCode)
    ("19tim3qwowrhf", "claude-fable-5.2", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "Opus has started to gaslight and take shortcuts again.", "switch to neon.",
     "Author says Fable 5.2 is much better than Opus 5.5, which has been taking shortcuts and gaslighting."),

    # u/-WhateverDude (r/OpenAI)
    ("19tkmkeruiipx", "claude-opus-5.5", "gpt-6.2-sol", 1.0, "strong_win", "overall",
     "i kinda dont find 6.2 sol to be equal to opus 5.5", "own class",
     "After extensive use of both, author says 6.2 Sol is below Opus 5.5."),
    ("19tkmkeruiipx", "claude-opus-5.5", "gpt-6.2-astra", 0.5, "split_tie", "overall",
     "i kinda dont find 6.2 sol to be equal to opus 5.5", "own class",
     "Author explicitly describes GPT-6.2 Astra as equal to Opus 5.5."),
    ("19tkmkeruiipx", "claude-fable-5.2", "gpt-6.2-astra", 1.0, "strong_win", "overall",
     "i kinda dont find 6.2 sol to be equal to opus 5.5", "own class",
     "Author puts Fable 5.2 in a class of its own above Astra 6.2."),
    ("19tkmkeruiipx", "claude-fable-5.2", "claude-opus-5.5", 1.0, "strong_win", "overall",
     "i kinda dont find 6.2 sol to be equal to opus 5.5", "own class",
     "Author puts Fable 5.2 in a class of its own above Opus 5.5."),
    ("19tkmkeruiipx", "claude-fable-5.2", "gpt-6.2-sol", 1.0, "strong_win", "overall",
     "i kinda dont find 6.2 sol to be equal to opus 5.5", "own class",
     "Author ranks Fable in its own class well above 6.2 Sol."),
    ("19tkmkeruiipx", "gpt-6.2-astra", "gpt-6.2-sol", 1.0, "strong_win", "overall",
     "i kinda dont find 6.2 sol to be equal to opus 5.5", "own class",
     "Author rates Astra on par with Opus 5.5 while placing 6.2 Sol below Opus 5.5."),

    # u/simmeh024 (r/OpenAI)
    ("19thb4g5jjn2d", "claude-fable-5.2", "gpt-6.2-astra", 1.0, "strong_win", "overall",
     "they are not tied at all anymore, fable 5,2 is clearly better than astra 6.2", "6.2 Sol,",
     "On r/OpenAI, author declares Fable 5.2 clearly better than Astra 6.2."),
    ("19thb4g5jjn2d", "claude-opus-5.5", "gpt-6.2-sol", 1.0, "strong_win", "overall",
     "they are not tied at all anymore, fable 5,2 is clearly better than astra 6.2", "6.2 Sol,",
     "Author declares Opus 5.5 clearly better than GPT-6.2 Sol."),

    # u/dan_the_first (r/OpenAI)
    ("19t1542iygzqc", "gpt-6.2-sol", "claude-fable-5.2", 1.0, "slight_win", "speed_value",
     "Not nearly as fast as with Fable 5.2 (in my experience)", "way cheaper.",
     "Author says Sol 6.2 burns quota much more slowly than Fable 5.2 and is very good and far cheaper for most tasks."),
    ("19tdjxgb6uv2d", "gpt-6.2-sol", "claude-opus-5.5", 1.0, "slight_win", "coding",
     "Opus 5.5 is good, but not as autonomous in coding projects as Sol 6.2.", "Astra 6.2.",
     "Author finds GPT-6.2 Sol more autonomous in coding projects than Opus 5.5."),
    ("19tdjxgb6uv2d", "gpt-6.2-astra", "claude-fable-5.2", 1.0, "slight_win", "speed_value",
     "Opus 5.5 is good, but not as autonomous in coding projects as Sol 6.2.", "Astra 6.2.",
     "Author reports Fable 5.2 consumes subscription usage way faster than Astra 6.2."),

    # u/185EDRIVER (r/OpenAI)
    ("19to7msem5sxt", "claude-opus-5.5", "gpt-6.2-sol", 1.0, "strong_win", "overall",
     "I do but sol is not even close bro.", "Sol u can't.",
     "Author says GPT-6.2 Sol isn't close to Opus 5.5 and cannot be trusted the way Opus can."),
    ("19to7msem5sxt", "claude-fable-5.2", "gpt-6.2-sol", 1.0, "strong_win", "overall",
     "I do but sol is not even close bro.", "Sol u can't.",
     "Author trusts Fable 5.2 and Opus equally while stating Sol 6.2 cannot be trusted."),
    ("19to7m0skbh6o", "claude-opus-5.5", "gpt-6.2-astra", 1.0, "strong_win", "overall",
     "It makes perfect sense when opus 5.5 is better than Astra.", "use Fable",
     "Author asserts Opus 5.5 is better than Astra 6.2."),

    # u/Healthy-Nebula-3603 (r/OpenAI)
    ("19stftto9b5pf", "gpt-6.2-astra", "claude-fable-5.2", 1.0, "strong_win", "overall",
     "I think you did didn't test an Astra 6.2 which is much better than a Fable 5.2.", "far cheaper",
     "Author claims GPT-6.2 Astra is much better than Fable 5.2."),
    ("19stftto9b5pf", "gpt-6.2-sol", "claude-fable-5.2", 1.0, "slight_win", "speed_value",
     "I think you did didn't test an Astra 6.2 which is much better than a Fable 5.2.", "far cheaper",
     "Author says Sol 6.2 performs on par with Fable 5.2 while being far cheaper."),
    ("19stgbuzy3w4h", "gpt-6.2-sol", "claude-opus-5.5", 1.0, "strong_win", "overall",
     "Sol 6.2 is definitely better than Opus 5.5", "after all )",
     "From their tests, author says GPT-6.2 Sol is definitely better than Opus 5.5."),

    # u/PopUpTubedev (r/OpenAI)
    ("19t4jpjx3onur", "claude-opus-5.5", "gpt-6.2-sol", 1.0, "strong_win", "overall",
     "Opus 5.5 has dominated Sol, Fable dominates Astra.", "is faster?",
     "Author says Opus 5.5 dominates Sol on output quality and speed despite Sol being cheaper."),
    ("19t4jpjx3onur", "claude-fable-5.2", "gpt-6.2-astra", 1.0, "strong_win", "overall",
     "Opus 5.5 has dominated Sol, Fable dominates Astra.", "Opus and Fable.",
     "Author states Fable 5.2 dominates Astra 6.2 on bleeding-edge quality."),

    # u/reddit_is_kayfabe (r/Anthropic)
    ("19tmt007z3qgx", "claude-fable-5.2", "gpt-6.2-astra", 1.0, "strong_win", "reasoning_architecture",
     "instruct the Astra or Fable planning agent to manage Sol or Opus subagents", "OpenAI models.",
     "Comparing Anthropic (Fable/Opus) and OpenAI (Astra/Sol) planner+subagent workflows, author finds Anthropic executes this strategy far better."),
    ("19tmt007z3qgx", "claude-opus-5.5", "gpt-6.2-sol", 1.0, "strong_win", "coding",
     "instruct the Astra or Fable planning agent to manage Sol or Opus subagents", "OpenAI models.",
     "Author finds Anthropic's Opus/Fable pairing executes agentic coding far better than OpenAI's Sol/Astra."),

    # u/No-Willingness2120 (r/OpenAI)
    ("19tpolgvfnh5x", "gpt-6.2-sol", "claude-opus-5.5", 0.5, "split_tie", "overall",
     "Sol medium is just as good as opus 5.5", "just as fast",
     "On r/OpenAI, author contends GPT-6.2 Sol medium is just as good as Opus 5.5 with comparable $20-plan burn."),
    ("19thj4che42m8", "gpt-6.2-sol", "claude-fable-5.2", 1.0, "slight_win", "overall",
     "Crazy, I come from using Claude ultra and using fable a lot to using Oai now", "gets the job done",
     "Former Claude Ultra/Fable user switched to OpenAI and is happier running purely Sol models to get work done."),

    # u/totallytim (r/OpenAI)
    ("19tpxzrubgeqo", "claude-opus-5.5", "gpt-6.2-sol", 1.0, "strong_win", "coding",
     "Because compared to Opus, Sol is inconsistent and needs to be babysat.", "reliable enough.",
     "Author reports Opus high reliably finishes 95% of medium-complexity tasks while Sol is inconsistent and needs constant babysitting."),
    ("19tpxzrubgeqo", "claude-opus-5.5", "gpt-6.2-astra", 1.0, "strong_win", "speed_value",
     "I can use Opus high as the default", "token incineration,",
     "Author calls Astra a no-go due to token incineration compared to Opus high running reliably within the 5h window."),

    # u/Opulon_Nelva (r/OpenAI)
    ("19t5g8cvujnsy", "claude-opus-5.5", "gpt-6.2-sol", 1.0, "slight_win", "speed_value",
     "Those of us who pay 200 dollars for both Codex and Claude", "compared to Sol 6.2",
     "Paying $200/mo for both Codex and Claude, author estimates Claude gives 25-33% more generous Opus 5.5 usage than Sol 6.2 at equal task completion."),

    # u/Late_Meal_6034 (r/OpenAI & r/codex)
    ("1ybwrs9", "gpt-6.2-sol", "claude-opus-5.5", 1.0, "strong_win", "speed_value",
     "At $100/mo, GPT-6.2 Sol gives you up to 4x more usage than Opus 5.5", "the better option.",
     "Author argues that on a $100/mo budget GPT-6.2 Sol provides up to 4x more usage at similar capability and is the better everyday choice than Opus 5.5."),
    ("1yf76ei", "gpt-6.2-sol", "gpt-6.2-astra", 1.0, "strong_win", "speed_value",
     "Basically: skip Astra on Plus.", "already gave up.",
     "Author advises skipping Astra on Plus because Astra Low/Medium cost far more quota than Sol xHigh for worse or equal results."),

    # ==================== 2. NEON vs ASTRA ====================
    # u/Ok_Exercise_2741 (r/GeminiAI)
    ("19tscwmq83dus", "gpt-6.2-astra", "gemini-4-neon", 1.0, "strong_win", "speed_value",
     "IF the Pro plan is truly representative of 1/5th", "hit the same 5%.",
     "Comparing GPT Pro 100/200 and Google AI Pro, author finds Astra 6.2 xHigh handles 2-3x more heavy coding prompts per quota percentage than Gemini Neon Extra."),

    # u/PrudentJelly116 (r/GeminiAI)
    ("19tscl0t8ewo1", "gemini-4-neon", "gpt-6.2-astra", 0.5, "split_tie", "overall",
     "but in my experiences even if people keep saying neon is better", "3 different gemini pro.",
     "Author felt Astra performed better on real tasks, but switched from GPT Business to Gemini Pro because Neon's subscription usage is far better—an explicit quality-vs-value split."),

    # u/Then_Bake_6524 (r/GeminiAI)
    ("19tsc2g98ii8z", "gemini-4-neon", "gpt-6.2-astra", 1.0, "strong_win", "overall",
     "Neon is better and cheaper and more usable", "than Astra",
     "Author declares Gemini 4 Neon better, cheaper, and more usable than Astra 6.2."),

    # u/BlakeGrowsPlants (r/GeminiAI)
    ("19ts05d4rzvcz", "gemini-4-neon", "gpt-6.2-astra", 1.0, "strong_win", "coding",
     "Astra and Opus spent over a week spinning their wheels", "what it missed.",
     "After Astra, Opus, and Fable failed for a week on a hard bug, Gemini 4 Neon solved it in under 45 minutes."),
    ("19ts05d4rzvcz", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "Astra and Opus spent over a week spinning their wheels", "what it missed.",
     "Gemini 4 Neon resolved a week-long roadblock in 45 minutes that Opus 5.5 couldn't solve."),
    ("19ts05d4rzvcz", "gemini-4-neon", "claude-fable-5.2", 1.0, "strong_win", "coding",
     "Astra and Opus spent over a week spinning their wheels", "what it missed.",
     "Even after bringing in Fable 5.2 failed to fix the issue, Gemini 4 Neon solved it in under 45 minutes."),

    # u/ForwardLoop (r/ClaudeCode)
    ("19tpjew2xm1gi", "claude-fable-5.2", "gemini-4-neon", 1.0, "slight_win", "overall",
     "I decided to spend the night running my own benchmarks", "a DNF).",
     "In private isolated-repo non-coding benchmarks, author reports Fable 5.2 won narrowly with Neon a very close second."),
    ("19tpjew2xm1gi", "claude-fable-5.2", "gpt-6.2-astra", 1.0, "strong_win", "overall",
     "I decided to spend the night running my own benchmarks", "a DNF).",
     "In private benchmarks, Fable 5.2 won first place while Astra 6.2 scored a DNF."),
    ("19tpjew2xm1gi", "gemini-4-neon", "gpt-6.2-astra", 1.0, "strong_win", "overall",
     "I decided to spend the night running my own benchmarks", "a DNF).",
     "In private isolated-repo benchmarks, Gemini 4 Neon placed close second while Astra 6.2 did horribly (DNF)."),

    # u/valhalla257 (r/Anthropic)
    ("19tmswezchakg", "gemini-4-neon", "gpt-6.2-astra", 1.0, "strong_win", "overall",
     "Opus and Neon are better than Astra for me.", "for me.",
     "Author explicitly prefers Gemini 4 Neon over GPT-6.2 Astra."),
    ("19tmswezchakg", "claude-opus-5.5", "gpt-6.2-astra", 1.0, "strong_win", "overall",
     "Opus and Neon are better than Astra for me.", "for me.",
     "Author explicitly prefers Claude Opus 5.5 over GPT-6.2 Astra."),

    # u/Open_Seeker (r/ChatGPTPro)
    ("19tiwqr6i6z0h", "gemini-4-neon", "gpt-6.2-astra", 1.0, "strong_win", "overall",
     "astra 6.2 does kinda stink for some reason.", "quite good.",
     "Author cancelled ChatGPT after 3 years because Astra 6.2 felt bad and switched to Google ($100) praising Neon."),

    # u/Bombardier143 (r/ClaudeCode)
    ("19tery4h7a6qr", "gemini-4-neon", "gpt-6.2-astra", 1.0, "slight_win", "speed_value",
     "I'd say both Neon and Carbon are comfortably in Fable/Astra territory", "my use cases.",
     "Author places Neon in Astra/Fable capability territory but with better prices and lower usage."),
    ("19tery4h7a6qr", "gemini-4-neon", "claude-fable-5.2", 1.0, "slight_win", "speed_value",
     "I'd say both Neon and Carbon are comfortably in Fable/Astra territory", "my use cases.",
     "Author puts Neon in Fable territory while offering better pricing and lower usage burn."),
    ("19tery4h7a6qr", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "I'd say both Neon and Carbon are comfortably in Fable/Astra territory", "my use cases.",
     "Author states Gemini 4 Neon finishes faster and is much better than Opus 5.5 for their coding use cases."),

    # u/Brief-Tap-6616 (r/google_antigravity)
    ("19tdkoqd38p35", "gemini-4-neon", "gpt-6.2-astra", 1.0, "slight_win", "overall",
     "Neon is better than Astra on most but not all tasks in my experience.", "in my experience.",
     "Author finds Gemini 4 Neon better than GPT-6.2 Astra on most tasks in firsthand experience."),

    # u/donicatrumpinsky (r/codex)
    ("19ta5o26s6obn", "gemini-4-neon", "gpt-6.2-astra", 1.0, "strong_win", "overall",
     "have been using Neon extensively yesterday. I am FUCKING BLOWN AWAY!!!", "accomplishing anything.",
     "Author is blown away by Gemini 4 Neon while calling Astra 6.2 pure trash that hits limits before finishing tasks."),

    # u/ImplementOnly3260 (r/codex)
    ("19ta2zv66e2zm", "gemini-4-neon", "gpt-6.2-astra", 1.0, "strong_win", "overall",
     "Neon is better than Astra", "than Astra",
     "Direct head-to-head statement on r/codex preferring Gemini 4 Neon over Astra 6.2."),

    # u/TheBigQuestion354 (r/ArtificialInteligence)
    ("19t85dt67idvm", "claude-fable-5.2", "gemini-4-neon", 1.0, "slight_win", "overall",
     "Fable is still the best in my experience", "no improvement...",
     "Author ranks Fable 5.2 #1 and Gemini 4 Neon #2, criticizing Astra 6.2 as showing no improvement over 6.0."),
    ("19t85dt67idvm", "gemini-4-neon", "gpt-6.2-astra", 1.0, "strong_win", "overall",
     "Fable is still the best in my experience", "no improvement...",
     "Author ranks Gemini 4 Neon clearly #2 ahead of Astra 6.2."),
    ("19t85dt67idvm", "claude-fable-5.2", "gpt-6.2-astra", 1.0, "strong_win", "overall",
     "Fable is still the best in my experience", "no improvement...",
     "Author ranks Fable 5.2 #1 overall ahead of stagnant Astra 6.2."),
    ("19t87wtuhhsxv", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "Neon also may not be as good as Fable at making anything in 3D", "a whole day.",
     "Author notes Neon builds a rough 3D map draft in 30 minutes that would take Opus 5.5 a whole day."),

    # u/BraveBrush8890 (r/OpenAI)
    ("19to6lsa2kjnl", "gemini-4-neon", "gpt-6.2-astra", 1.0, "strong_win", "coding",
     "I canceled my Pro sub and moved to Gemini Ultra.", "much better than Astra",
     "Author cancelled OpenAI Pro for Gemini Ultra, reporting Neon caught tons of bugs Astra created and is much better than Astra."),

    # u/Riseing (r/OpenAI)
    ("19tn8xydbsvy8", "gemini-4-neon", "gpt-6.2-astra", 1.0, "strong_win", "overall",
     "astra is the worse of the big models at this point.", "openai 500 plans",
     "On r/OpenAI, author calls Astra the worst of the major models and says Neon wipes the floor with it."),

    # u/Presentation_Past (r/OpenAI)
    ("1y20bno", "gemini-4-neon", "gpt-6.2-astra", 1.0, "strong_win", "coding",
     "Even Astra is behind Neon (personal usage experience; not some random benchmark).", "usage than Astra.",
     "Running Claude, Antigravity, and Codex across coding projects, author finds Astra behind Neon on both experience and quota."),
    ("1y20bno", "claude-opus-5.5", "gpt-6.2-astra", 1.0, "strong_win", "speed_value",
     "I have all 3: Claude, AGY, Codex.", "usage than Astra.",
     "Author reports Opus 5.5 consistently provides far more coding usage than Astra 6.2."),

    # u/bkpilot (r/OpenAI)
    ("19tmfav3e5m9v", "gemini-4-neon", "claude-opus-5.5", 1.0, "slight_win", "speed_value",
     "Opus may edge out Neon, but at a huge additional cost.", "not needed.",
     "Despite Opus 5.5 edging Neon slightly on coding quality, author's revealed preference was switching to Neon to cut monthly spend from $17k to $7.5k."),
    ("19tmfav3e5m9v", "gemini-4-neon", "gpt-6.2-astra", 1.0, "strong_win", "coding",
     "I switched to Neon, reducing monthly token bill", "not needed.",
     "Author prefers Neon over Astra because Astra goes down rabbit holes building overly complex unnecessary code."),

    # u/looktheresomewhere (r/Bard)
    ("19tl2hs5gv0qs", "gpt-6.2-astra", "gemini-4-neon", 1.0, "strong_win", "overall",
     "Glazing neon while its just shit", "all gemini models",
     "On r/Bard, author asserts Astra 6.2, Fable 5.2, and Opus 5.5 are all much better than Gemini Neon."),
    ("19tl2hs5gv0qs", "claude-fable-5.2", "gemini-4-neon", 1.0, "strong_win", "overall",
     "Glazing neon while its just shit", "all gemini models",
     "Author asserts Fable 5.2 is much better than Gemini 4 Neon."),
    ("19tl2hs5gv0qs", "claude-opus-5.5", "gemini-4-neon", 1.0, "strong_win", "overall",
     "Glazing neon while its just shit", "all gemini models",
     "Author asserts Opus 5.5 is much better than Gemini 4 Neon."),

    # u/epicfailphx (r/ClaudeCode)
    ("19thst48s9wyr", "gpt-6.2-astra", "gemini-4-neon", 1.0, "strong_win", "coding",
     "I tried it and Neon gets maybe a C+ in coding tasks.", "solid B or B+.",
     "In coding tests on C++/C#/frontend, author grades Astra A- vs Neon C+."),
    ("19thst48s9wyr", "claude-fable-5.2", "gemini-4-neon", 1.0, "strong_win", "coding",
     "I tried it and Neon gets maybe a C+ in coding tasks.", "solid B or B+.",
     "Author grades Fable A- vs Neon C+ on coding tasks."),
    ("19thst48s9wyr", "claude-opus-5.5", "gemini-4-neon", 1.0, "strong_win", "coding",
     "I tried it and Neon gets maybe a C+ in coding tasks.", "solid B or B+.",
     "Author grades Opus 5.5 B/B+ vs Neon C+ on coding tasks."),
    ("19thst48s9wyr", "gpt-6.2-astra", "claude-opus-5.5", 1.0, "slight_win", "coding",
     "I tried it and Neon gets maybe a C+ in coding tasks.", "solid B or B+.",
     "Author grades Astra A- ahead of Opus B/B+ on coding tasks."),
    ("19thst48s9wyr", "claude-fable-5.2", "claude-opus-5.5", 1.0, "slight_win", "coding",
     "I tried it and Neon gets maybe a C+ in coding tasks.", "solid B or B+.",
     "Author grades Fable A- ahead of Opus B/B+ on coding tasks."),
    ("19thst48s9wyr", "claude-fable-5.2", "gpt-6.2-astra", 0.5, "split_tie", "coding",
     "I tried it and Neon gets maybe a C+ in coding tasks.", "solid B or B+.",
     "Author grades both Astra and Fable A-, noting they are strong in different coding areas."),

    # u/kingtututut (r/ClaudeCode)
    ("19th1wc51qa77", "gemini-4-neon", "gpt-6.2-astra", 1.0, "strong_win", "reasoning_architecture",
     "Fable and Astra were both overly conservative", "by 50%+,",
     "Author says Gemini 4 Neon solved a 3-month architectural problem that overly conservative Astra and Fable only made more sprawling."),
    ("19th1wc51qa77", "gemini-4-neon", "claude-fable-5.2", 1.0, "strong_win", "reasoning_architecture",
     "Fable and Astra were both overly conservative", "by 50%+,",
     "Author says Gemini 4 Neon identified root issues to cut code by 50%+ after Fable failed to revisit foundational assumptions."),

    # u/yuukiro (r/google_antigravity)
    ("19swr7czdk535", "gemini-4-neon", "gpt-6.2-astra", 1.0, "strong_win", "reasoning_architecture",
     "Neon is very good model from my limited testing:", "severely lacks.",
     "Author praises Neon's intent recognition and concept expansion as something Astra 6.2 severely lacks."),
    ("19swr7czdk535", "gemini-4-neon", "claude-opus-5.5", 1.0, "slight_win", "reasoning_architecture",
     "Neon is very good model from my limited testing:", "severely lacks.",
     "Longtime Opus 5.5 user finds Gemini 4 Neon's intent recognition better than Opus 5.5 and close to Fable 5.2."),

    # u/WillingnessOwn6446 (r/google_antigravity)
    ("19t06eocyu0g0", "gpt-6.2-astra", "gemini-4-neon", 1.0, "strong_win", "coding",
     "I've been building VSTs with it, and I'll say this", "crush that style side.",
     "For themed VST UI/design work, author says Neon sucks visually while Opus and Astra crush style."),
    ("19t06eocyu0g0", "claude-opus-5.5", "gemini-4-neon", 1.0, "slight_win", "coding",
     "I've been building VSTs with it, and I'll say this", "crush that style side.",
     "Author finds Neon similar to Opus on audio DSP but clearly behind Opus on visual/themed VST UI."),

    # u/sittingmongoose (r/vibecoding & r/codex)
    ("19tn0q8iugqf6", "claude-opus-5.5", "gemini-4-neon", 1.0, "slight_win", "coding",
     "Neon is amazing.  It doesn", "a coder either.",
     "Author praises Neon for copywriting and performance wins, but explicitly says it doesn't replace Opus—being less smart, less creative, and slightly worse at coding."),
    ("19tn0q8iugqf6", "gemini-4-neon", "claude-fable-5.2", 1.0, "strong_win", "coding",
     "The big thing though is it is incredible at finding performance wins", "couldn’t.",
     "Author reports Neon repeatedly found order-of-magnitude speedups when Fable and Astra could not."),
    ("19tn0q8iugqf6", "gemini-4-neon", "gpt-6.2-astra", 1.0, "strong_win", "coding",
     "The big thing though is it is incredible at finding performance wins", "couldn’t.",
     "Author reports Neon found order-of-magnitude program optimizations that Astra could not find."),
    ("19tj4dlhmtjkw", "gpt-6.2-sol", "gpt-6.2-astra", 1.0, "strong_win", "coding",
     "Astra is only good for research and reviews.", "easier to control.",
     "On r/codex, author says Astra writes hard-to-read code and Sol is a much better, more controllable coding option."),

    # u/PivotRedAce (r/GeminiAI)
    ("19t0ohit07cox", "claude-fable-5.2", "gemini-4-neon", 1.0, "slight_win", "overall",
     "I’m not gonna sit here and say that Neon is holistically better", "great workhorse.",
     "Author praises Neon as punching above its weight class while noting it isn't holistically better than Fable or Astra."),

    # ==================== 3. FABLE 5.2 vs NEON ====================
    # u/tobias_681 (r/GeminiAI)
    ("19tsczgc5501s", "gemini-4-neon", "claude-fable-5.2", 1.0, "strong_win", "coding",
     "However Neon is better at coding in general", "Fable choke at.",
     "Author states Neon is better at general coding and solves tasks that Opus and Fable choke on."),
    ("19tsczgc5501s", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "That is because Opus is better at front end design.", "Fable choke at.",
     "While crediting Opus on frontend design, author says Neon is better at coding in general and solves tasks Opus chokes on."),

    # u/Minute-Animator-376 (r/GeminiAI)
    ("19ts82alnflaa", "claude-fable-5.2", "gemini-4-neon", 1.0, "strong_win", "coding",
     "3D modeling/animation and putting assets in the world", "destroys neon/carbon.",
     "Author states Fable 5.2 destroys Neon on 3D modeling/layout understanding, though noting Neon may edge coding."),

    # u/writethings (r/GeminiAI)
    ("19ts3dovn8iv8", "claude-fable-5.2", "gemini-4-neon", 1.0, "slight_win", "overall",
     "Neon xhigh is almost as good as fable.", "Way better orchestrator.",
     "Author rates Neon xHigh almost (slightly below) Fable 5.2 while praising Neon as a way better orchestrator than Opus."),
    ("19ts3dovn8iv8", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "reasoning_architecture",
     "Neon xhigh is almost as good as fable.", "Way better orchestrator.",
     "Author says Gemini 4 Neon is a way better orchestrator than Opus 5.5."),

    # u/Ammoun442 (r/GeminiAI)
    ("19trz0jfqguit", "gemini-4-neon", "claude-fable-5.2", 1.0, "strong_win", "overall",
     "I really think neon is better than both of them any day of the week", "same thing",
     "Author prefers Gemini 4 Neon over both Fable 5.2 and Opus 5.5 for almost all tasks."),
    ("19trz0jfqguit", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "overall",
     "I really think neon is better than both of them any day of the week", "same thing",
     "Author states Neon is better than Opus 5.5 any day of the week."),

    # u/LittleRoof820 (r/ClaudeCode)
    ("19tpm71of9a02", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "Its MUCH more concise than Opus & Fable", "works really well.",
     "Author switched from Opus to Neon because Neon is much more concise and gets work done without losing focus mid-session."),

    # u/I-Love-IT-MSP (r/ClaudeCode)
    ("1yc4jzn", "claude-fable-5.2", "gemini-4-neon", 1.0, "strong_win", "coding",
     "What the fanboys don't want to hear is Neon is not at the same level of Opus/Fable.", "critical scenarios.",
     "MSP owner running production custom software says Neon is not at Fable/Opus's level, makes confident mistakes, and fails on 100k+ LoC codebases."),
    ("1yc4jzn", "claude-opus-5.5", "gemini-4-neon", 1.0, "strong_win", "coding",
     "What the fanboys don't want to hear is Neon is not at the same level of Opus/Fable.", "critical scenarios.",
     "Author argues Neon cannot match Opus/Fable on real production software engineering."),

    # u/Round_Eye3013 (r/ClaudeCode & r/LocalLLaMA)
    ("19tgzewvahrfl", "gemini-4-neon", "claude-fable-5.2", 1.0, "strong_win", "overall",
     "I run the same prompts on fable 5.2 high or extra high and neon high as a test.", "cheaper than fable.",
     "Running identical prompts head-to-head, author says Neon high beat Fable 5.2 high/xHigh on every prompt while costing far less."),
    ("19trtx9eonbz8", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "I know they say Neon is about fable level but it feels so much better for me.", "opus and fable.",
     "On r/LocalLLaMA, author says Neon feels much better and hallucinates far less than Opus and Fable."),

    # u/Disastrous-Client938 (r/GeminiAI)
    ("19t6967lx88sh", "gemini-4-neon", "claude-fable-5.2", 1.0, "strong_win", "coding",
     "Been using Opus 5.5 and fable 5.2 to build automated trading strategies.", "not even close.",
     "Cancelled Anthropic Ultra plan after building trading strategies; says Neon is better than Opus 5.5 and Fable 5.2 in every way."),
    ("19t6967lx88sh", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "Been using Opus 5.5 and fable 5.2 to build automated trading strategies.", "not even close.",
     "Author cancelled Anthropic Ultra for Neon, calling Neon faster, more creative, and more thorough than Opus 5.5."),

    # u/eXploit90 (r/ClaudeCode)
    ("19t4073n1rx34", "claude-fable-5.2", "gemini-4-neon", 1.0, "strong_win", "reasoning_architecture",
     "Pstack architect runners with neon at high produced consistently worse designs", "between 3-10",
     "In architecture runner tests, Neon high produced worse feature designs with 20+ confirmed mistakes vs 3-10 for Fable high and Opus medium."),
    ("19t4073n1rx34", "claude-opus-5.5", "gemini-4-neon", 1.0, "strong_win", "reasoning_architecture",
     "Pstack architect runners with neon at high produced consistently worse designs", "between 3-10",
     "Opus medium consistently produced cleaner feature architecture designs with far fewer mistakes than Neon high."),

    # u/Ok-Negotiation3241 (r/ClaudeCode)
    ("19t0s2mb0eekk", "gemini-4-neon", "claude-fable-5.2", 1.0, "slight_win", "writing_general",
     "I'm feeling that this model has something different that not even Fable is able to offer.", "hard to understand",
     "Author finds Gemini 4 Neon more creative and much clearer at explaining and summarizing work than Fable/Opus."),

    # u/Kost97A (r/ClaudeCode)
    ("19szb0rnsqw5c", "gemini-4-neon", "claude-opus-5.5", 1.0, "slight_win", "coding",
     "Neon gets scores on benchmarks that match or surpass Fable 5.2", "still impressive.",
     "Author finds Neon better than Opus 5.5 for coding and 3D work."),
    ("19szb0rnsqw5c", "claude-fable-5.2", "gemini-4-neon", 1.0, "slight_win", "overall",
     "Neon gets scores on benchmarks that match or surpass Fable 5.2", "still impressive.",
     "Author says outside coding/3D Neon matches Opus 5.5 rather than Fable 5.2."),

    # u/StoneCypher (r/ClaudeCode, sc=65)
    ("19sz9bjbi183l", "gemini-4-neon", "claude-fable-5.2", 0.5, "split_tie", "overall",
     "that said, neon to me feels like it's around toe to toe with fable 5.2", "competition to me",
     "High-upvoted comment explicitly calling Neon toe-to-toe with Fable 5.2 overall—better at some things and worse at others."),

    # u/Disposable110 (r/OpenAI)
    ("19thovzvoilq8", "gemini-4-neon", "claude-fable-5.2", 1.0, "strong_win", "overall",
     "My company does and spends tens of millions annually", "switched from Fable to Neon recently.",
     "Enterprise user reports their organization recently switched from Claude Fable to Gemini 4 Neon."),

    # u/Other-Sink7245 (r/LocalLLaMA)
    ("19tgpi1vq93hc", "gemini-4-neon", "claude-fable-5.2", 1.0, "slight_win", "coding",
     "But still in my own experience, Neon is absolutely crushing Opus/Fable at AI/ML", "in \\~10 mins.",
     "On r/LocalLLaMA, author reports Neon crushed Opus/Fable on their AI/ML browser demo task in ~10 minutes."),
    ("19tgpi1vq93hc", "gemini-4-neon", "claude-opus-5.5", 1.0, "slight_win", "coding",
     "But still in my own experience, Neon is absolutely crushing Opus/Fable at AI/ML", "in \\~10 mins.",
     "Author reports Neon got an ML demo running in ~10 minutes after Opus dismissed it as unworkable."),

    # u/Duck_nine (r/google_antigravity)
    ("19svjy6q512h1", "gemini-4-neon", "claude-fable-5.2", 1.0, "strong_win", "coding",
     "I've run the same prompt on opus 5.5 xhigh and fable 5.2 xhigh", "and fable 5.2 for my pro",
     "On a Go codebase audit, Neon found 21 verified bugs vs 5-6 for Opus 5.5 xHigh and Fable 5.2 xHigh."),
    ("19svjy6q512h1", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "I've run the same prompt on opus 5.5 xhigh and fable 5.2 xhigh", "and fable 5.2 for my pro",
     "Neon caught 21 verified Go bugs on the same prompt where Opus 5.5 xHigh found only 5-6."),

    # u/ddddall (r/ClaudeCode)
    ("19th7qleurlet", "gemini-4-neon", "claude-fable-5.2", 1.0, "strong_win", "coding",
     "Had neon and fable/opus write two PRs for the same tickets.", "in the first place",
     "Having Neon and Fable/Opus write competing PRs for the same tickets, Neon's was 1000 LoC cleaner and better designed even per Fable's own review."),
    ("19th7qleurlet", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "Had neon and fable/opus write two PRs for the same tickets.", "in the first place",
     "Neon produced 1000 LoC tighter, better-architected PRs than Claude Opus/Fable on identical tickets."),

    # u/Briskfall (r/ClaudeCode)
    ("19th0ebb801ep", "claude-fable-5.2", "gemini-4-neon", 1.0, "strong_win", "reasoning_architecture",
     "Ran some tests (for high level architectural designs and analysis)", "as a consult model.",
     "In blinded architecture design tests, Fable and Opus agreed on sound choices while Neon consistently picked non-production outlier choices."),
    ("19th0ebb801ep", "claude-opus-5.5", "gemini-4-neon", 1.0, "strong_win", "reasoning_architecture",
     "Ran some tests (for high level architectural designs and analysis)", "as a consult model.",
     "In architecture tests, Opus aligned with Fable/Carbon whereas Neon repeatedly made outlier architectural picks."),

    # u/EastPlant1079 (r/ClaudeCode, sc=113)
    ("19tgvqtkljm01", "gemini-4-neon", "claude-fable-5.2", 1.0, "strong_win", "speed_value",
     "Neon is great and much cheaper than Fable.", "far less is accomplished.",
     "Highly upvoted r/ClaudeCode user says Neon solves tasks quickly and cheaply where Fable 5.2 wastes hours and burns quota."),

    # u/who_am_i_to_say_so (r/ClaudeCode)
    ("19tgzopiby3vp", "gemini-4-neon", "claude-fable-5.2", 1.0, "strong_win", "coding",
     "Right now, Neon is smarter than Fable - at least for PHP projects.", "PHP projects.",
     "Author reports Gemini 4 Neon is smarter than Fable 5.2 on their PHP projects and caught major architectural flaws."),

    # u/Cold_Bound (r/ClaudeCode)
    ("19tgyzsgnnzmq", "gemini-4-neon", "claude-fable-5.2", 1.0, "strong_win", "coding",
     "switched a few days ago and neon is such a breath of fresh air.", "death spiral",
     "Former exclusive Claude Code user switched to Neon after it effortlessly fixed systemic issues that put Opus and Fable in a death spiral."),
    ("19tgyzsgnnzmq", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "switched a few days ago and neon is such a breath of fresh air.", "death spiral",
     "Author switched from Opus/Fable to Neon after Neon broke out of a bug-fixing death spiral."),

    # u/jedruch (r/ClaudeCode)
    ("19tgyuic3e6g4", "gemini-4-neon", "claude-fable-5.2", 1.0, "strong_win", "coding",
     "I've been building a rather simple machine learning pipeline", "do nothing of value",
     "After 3 weeks of underwhelming ML pipeline results from Fable and Opus, 2 runs of Neon found coding errors and clear methodology improvements."),
    ("19tgyuic3e6g4", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "I've been building a rather simple machine learning pipeline", "do nothing of value",
     "Neon caught ML pipeline bugs and methodology improvements that Opus 5.5 missed and dismissed."),

    # u/lfourtime (r/ClaudeCode)
    ("19tgylypnka3m", "gemini-4-neon", "claude-fable-5.2", 1.0, "strong_win", "reasoning_architecture",
     "I use Neon as orchestrator instead of Fable 5.2", "much more often",
     "Author replaced Fable 5.2 with Neon as their orchestrator, saying Neon sees the whole picture better and avoids Claude's fix loops."),

    # u/Prize-Fig-9384 (r/ClaudeCode)
    ("19tgy50u2amn4", "gemini-4-neon", "claude-fable-5.2", 1.0, "strong_win", "coding",
     "Fable at first proposed nice architectures, but kept having errors", "model and pipeline.",
     "In 1B reasoning-model research, author switched from Fable to Neon after Neon fixed codebase errors Fable kept making."),

    # u/slackmaster2k (r/ClaudeCode)
    ("19tgwq5bxq8mb", "claude-fable-5.2", "gemini-4-neon", 1.0, "strong_win", "overall",
     "Neon is not competitive with Fable, it", "Sonnet and Opus.",
     "Author argues Neon is not competitive with Fable 5.2 and sits in the Opus/Sonnet tier."),

    # u/macaronianddeeez (r/ClaudeCode)
    ("19th7p6ehnrph", "gemini-4-neon", "claude-fable-5.2", 1.0, "strong_win", "overall",
     "At this point Neon and Carbon do literally everything better for me", "Claude max plan.",
     "Heavy Claude Max user says Neon/Carbon now do everything better with equal or better usage on Google Ultra."),

    # ==================== 4. FABLE 5.2 vs ASTRA 6.2 ====================
    # u/redcremesoda (r/Anthropic)
    ("19tn5ist0aair", "gpt-6.2-astra", "claude-fable-5.2", 1.0, "strong_win", "overall",
     "Astra, on the other hand, just gets stuff done cleanly and efficiently.", "for execution.",
     "For corporate investigative research, author prefers Astra 6.2 over Fable 5.2 and Opus because Claude skips steps and pushes back."),
    ("19tn5ist0aair", "gpt-6.2-astra", "claude-opus-5.5", 1.0, "strong_win", "overall",
     "Astra, on the other hand, just gets stuff done cleanly and efficiently.", "for execution.",
     "Author prefers GPT-6.2 Astra over Claude Opus 5.5 for reliable execution without pushback or skipped steps."),

    # u/Creative-Ganache1086 (r/codex)
    ("19thc1p43702p", "gpt-6.2-astra", "claude-fable-5.2", 1.0, "slight_win", "reasoning_architecture",
     "You might be surprised, but Astra 6.2 still identified certain aspects", "long-horizon awareness.",
     "Running both in parallel on a multi-currency tax declaration, author reports Astra 6.2 xHigh made fewer long-horizon errors than Fable 5.2 xHigh."),
    ("19thd18srj2n7", "claude-fable-5.2", "claude-opus-5.5", 1.0, "slight_win", "overall",
     "I would not mention Opus because, at the moment, Fable 5.2 performed even better for me", "against Astra 6.2.",
     "Author notes Fable 5.2 performed better than Opus 5.5 for their complex tasks."),

    # u/kl__ (r/ChatGPTPro)
    ("19thqycxugxqd", "claude-fable-5.2", "gpt-6.2-astra", 1.0, "strong_win", "overall",
     "I used to prefer Astra to Fable for the same uses cases.", "in comparison.",
     "Classic reversal: author used to prefer Astra over Fable, but now finds Astra 6.2 barely usable compared to Fable 5.2."),

    # u/I_pee_in_shower (r/codex)
    ("19st1l6ygt0ud", "gpt-6.2-astra", "claude-fable-5.2", 1.0, "strong_win", "reasoning_architecture",
     "Astra 6.2 beats everything at a lower cost.", "good and faster.",
     "On scientific research workflows, author fired Fable 5.2 as orchestrator and switched to Astra 6.2 for better, faster, cheaper results."),

    # u/bb0110 (r/ClaudeCode)
    ("19ssyc5n8znhd", "gpt-6.2-astra", "claude-fable-5.2", 0.5, "split_tie", "overall",
     "Astra feels significantly better than opus", "3 points lower then.",
     "Author feels Astra 6.2 is comparable to Fable 5.2 while significantly better than Opus 5.5."),
    ("19ssyc5n8znhd", "gpt-6.2-astra", "claude-opus-5.5", 1.0, "strong_win", "overall",
     "Astra feels significantly better than opus", "3 points lower then.",
     "Author explicitly reports Astra 6.2 feels significantly better than Opus 5.5."),

    # u/Real_Ebb_7417 (r/OpenAI)
    ("19staljmx59yd", "gpt-6.2-astra", "claude-fable-5.2", 1.0, "strong_win", "coding",
     "I tried Astra 6.2 only for one bigger tas for now", "usecase tbh.",
     "On redesigning a game MVP, author says Astra 6.2 did a real redesign and performed much better than Fable 5.2 and Opus 5.5."),
    ("19staljmx59yd", "gpt-6.2-astra", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "I tried Astra 6.2 only for one bigger tas for now", "usecase tbh.",
     "Author reports Astra 6.2 performed much better than Opus 5.5 on a game MVP redesign."),

    # u/Hopefullyanonymous2 (r/OpenAI)
    ("19sty2y6tdc2q", "claude-fable-5.2", "gpt-6.2-astra", 1.0, "strong_win", "overall",
     "As someone who has both, Astra is being compared to opus 5.5", "positioned against fable.",
     "Subscribing to both, author says Fable 5.2 is dramatically better than Astra 6.2, which feels closer to Opus 5.5."),
    ("19sty2y6tdc2q", "claude-opus-5.5", "gpt-6.2-astra", 0.5, "split_tie", "overall",
     "As someone who has both, Astra is being compared to opus 5.5", "positioned against fable.",
     "Author considers Astra 6.2 roughly comparable to Opus 5.5 rather than Fable 5.2."),

    # u/VELOCIRAPTOR_ANUS (r/OpenAI)
    ("19tmdg98b4zy9", "claude-fable-5.2", "gpt-6.2-astra", 1.0, "strong_win", "overall",
     "Anthropic has been beating the pants off them.", "Astra 6.2 knows",
     "Author says anyone who has tried Fable 5.2 high vs Astra 6.2 knows Anthropic is beating OpenAI handily."),

    # u/2positive (r/OpenAI)
    ("19tiwxwdzaylc", "gpt-6.2-astra", "claude-fable-5.2", 1.0, "strong_win", "reasoning_architecture",
     "For research Astra beats Fable for way less tokens.", "makes outputs better",
     "On hardcore financial research prompts, author says Astra 6.2 beats Fable 5.2 using far fewer tokens and with fewer refusals."),

    # u/PurpleManner5207 (r/OpenAI)
    ("19t7ko7zs2kbo", "claude-fable-5.2", "gpt-6.2-astra", 1.0, "strong_win", "coding",
     "While I like having Astra for some controlling, 3D;", "better than Astra.",
     "Author states Fable 5.2 is still much better than Astra 6.2."),
    ("19t7ko7zs2kbo", "claude-opus-5.5", "gpt-6.2-astra", 1.0, "strong_win", "coding",
     "Astra 6.2 is kind of weird and I don't trust it to finish my work.", "crazy sub useage.",
     "Author calls Opus 5.5 more reliable, fun to work with, and better on subscription usage than Astra 6.2."),

    # u/Emergency-Reply-5437 (r/OpenAI & r/codex)
    ("19t1a3drhrdlt", "claude-fable-5.2", "claude-opus-5.5", 1.0, "slight_win", "coding",
     "I used Astra 6.2 and compared with Fable 5.2 and Opus 5.5", "Fable 5.1",
     "Testing across game programming, 3D art, and coding, author explicitly ranks Fable 5.2 > Opus 5.5 > Astra 6.2."),
    ("19t1a3drhrdlt", "claude-fable-5.2", "gpt-6.2-astra", 1.0, "strong_win", "coding",
     "I used Astra 6.2 and compared with Fable 5.2 and Opus 5.5", "Fable 5.1",
     "Author explicitly ranks Fable 5.2 > Opus 5.5 > Astra 6.2 on game dev and coding."),
    ("19t1a3drhrdlt", "claude-opus-5.5", "gpt-6.2-astra", 1.0, "strong_win", "coding",
     "I used Astra 6.2 and compared with Fable 5.2 and Opus 5.5", "Fable 5.1",
     "Author explicitly ranks Opus 5.5 ahead of Astra 6.2 across coding and game dev tasks."),

    # u/DigimonWorldReTrace (r/OpenAI)
    ("19stq03342hdu", "claude-fable-5.2", "gpt-6.2-astra", 1.0, "strong_win", "overall",
     "Astra 6.2 is very underbaked even compared to Opus 5.5, let alone Fable 5.2.", "Fable 5.2.",
     "Author calls Astra 6.2 very underbaked compared to both Opus 5.5 and Fable 5.2."),
    ("19stq03342hdu", "claude-opus-5.5", "gpt-6.2-astra", 1.0, "strong_win", "overall",
     "Astra 6.2 is very underbaked even compared to Opus 5.5, let alone Fable 5.2.", "Fable 5.2.",
     "Author states Astra 6.2 is underbaked even relative to Opus 5.5."),

    # u/IllIlIIlIIllI (r/OpenAI)
    ("19st5sb3jks6c", "gpt-6.2-astra", "claude-fable-5.2", 1.0, "strong_win", "reasoning_architecture",
     "Astra 6.2 is a definite step up in math research", "mentioned above",
     "In math research, author finds Astra 6.2 better, faster, and more efficient than Fable 5.2 and Opus 5.5."),
    ("19st5sb3jks6c", "gpt-6.2-astra", "claude-opus-5.5", 1.0, "strong_win", "reasoning_architecture",
     "Astra 6.2 is a definite step up in math research", "mentioned above",
     "In math research, author rates Astra 6.2 ahead of Opus 5.5."),

    # u/Zestyclose-Ice-3434 (r/OpenAI)
    ("19sto073pip36", "gpt-6.2-astra", "claude-fable-5.2", 1.0, "strong_win", "coding",
     "GPT 6.2 Astra is the BEST model for system programming in C", "superior to Fable 5.2",
     "Author rates GPT-6.2 Astra superior to Fable 5.2 for C systems programming and complex bug reasoning."),

    # u/Puzzleheaded_Fold466 (r/OpenAI)
    ("19str0o5bg9k5", "gpt-6.2-astra", "claude-fable-5.2", 1.0, "strong_win", "speed_value",
     "If there’s one thing where Astra beats Fable, it’s in usage.", "Demonstrably.",
     "Author emphasizes Astra 6.2 demonstrably beats Fable 5.2 on token/cost usage."),

    # ==================== 5. OPUS 5.5 vs ASTRA 6.2 ====================
    # u/boyo1996 (r/Anthropic)
    ("1ycvonm", "claude-opus-5.5", "gpt-6.2-astra", 1.0, "strong_win", "overall",
     "Does anyone feel like Opus is WAY better than Astra on almost every task? As well as faster.", "As well as faster.",
     "User of both Codex and Claude feels Opus 5.5 is way better and faster than Astra 6.2 on almost every task."),

    # u/Beneficial_Prize_310 (r/Anthropic)
    ("19tmmt61vbsg0", "claude-opus-5.5", "gpt-6.2-astra", 1.0, "strong_win", "coding",
     "Opus handles deviations in the plan very well.", "without saying anything.",
     "Author says Opus 5.5 holds itself accountable and handles plan changes cleanly, while Astra gets distracted and drops requirements."),

    # u/Reasonable_Owl_3146 (r/Anthropic)
    ("19tmohzudty9s", "claude-opus-5.5", "gpt-6.2-astra", 1.0, "strong_win", "overall",
     "I let my chatGPT $200 sub expire yesterday.", "fable missed.",
     "Author let their $200 ChatGPT sub expire because Opus 5.5 is better and cheaper than Astra."),

    # u/Impressive_Award_679 (r/codex)
    ("19thcvbskzj1e", "claude-opus-5.5", "gpt-6.2-astra", 1.0, "strong_win", "coding",
     "Astra might have a few use cases where its good.", "so expensive.",
     "On r/codex, author says Astra 6.2 feels way worse than Opus 5.5 for coding and creative tasks while costing far more."),

    # u/Pljeskavac (r/ChatGPT)
    ("19t8488zb8qjo", "claude-opus-5.5", "gpt-6.2-astra", 1.0, "strong_win", "speed_value",
     "As we speak Opus 5.5 is 55 minutes in on a 3rd task", "session quota.",
     "Author reports Opus 5.5 completes far more sustained session work per quota than Astra 6.2."),

    # u/UnpracticalEngineer (r/opencode)
    ("19tsbo8d5lpnl", "claude-opus-5.5", "gpt-6.2-astra", 1.0, "strong_win", "coding",
     "Astra was my main model, then something in the past two weeks happened", "look back.",
     "Enterprise developer switched from Astra 6.2 to Opus 5.5 and didn't look back after Astra's quality tanked."),

    # u/Easik (r/Anthropic)
    ("19tmoqfhsh5tv", "claude-opus-5.5", "gpt-6.2-astra", 1.0, "strong_win", "coding",
     "Yes, Opus 5.5 is better for technical tasks by a huge margin.", "dogshit useless.",
     "Paying for Max plans on both platforms, author calls Opus 5.5 better for technical tasks by a huge margin over Astra 6.2."),

    # u/normundsr (r/hermesagent)
    ("19sx59wdn05k5", "claude-opus-5.5", "gpt-6.2-astra", 1.0, "strong_win", "coding",
     "Fable and Astra are good for huge project planning and overnight. Opus is the much better coder.", "better coder.",
     "Author rates Opus 5.5 the much better coder while reserving Astra and Fable for large overnight planning."),
    ("19sx59wdn05k5", "claude-opus-5.5", "claude-fable-5.2", 1.0, "strong_win", "coding",
     "Fable and Astra are good for huge project planning and overnight. Opus is the much better coder.", "better coder.",
     "Author states Opus 5.5 is the much better coder compared to Fable 5.2."),

    # u/easily-excited (r/OpenAI, sc=180)
    ("1ye7zfx", "claude-opus-5.5", "gpt-6.2-astra", 1.0, "strong_win", "speed_value",
     "1 prompt, working for 8 minutes on 6.2 Astra High.", "prompts and code base.",
     "Highly upvoted r/OpenAI post: 6.2 Astra High burned the entire 5h Plus cap in 8 minutes while Opus 5.5 High ran for hours on the exact same prompts."),

    # u/telephantomoss (r/OpenAI)
    ("19tob7ce4615u", "claude-opus-5.5", "gpt-6.2-astra", 1.0, "slight_win", "reasoning_architecture",
     "Astra is like the higher IQ person with ADHD", "outperform Astra on average.",
     "Comparing them on math research, author says Opus 5.5 generally outperforms Astra on average despite Astra's edge on deeply directed tasks."),

    # u/Active_Variation_194 (r/OpenAI)
    ("19tnkajp6qa4h", "claude-opus-5.5", "gpt-6.2-astra", 1.0, "strong_win", "speed_value",
     "I only use astra high now for code reviews for work done by opus.", "down 9%.",
     "On Pro 200, author burned 60% of Astra quota in a day doing reviews while Opus xHigh did all the actual coding for just 9% quota."),

    # u/PreciseDataCruncher (r/cursor)
    ("19tiy5tzlk7kx", "claude-opus-5.5", "gpt-6.2-astra", 1.0, "strong_win", "coding",
     "I've found that I rarely need to use Fable for my work", "OpenAI Astra.",
     "On r/cursor, author says Opus 5.5 simply understands their projects better than OpenAI Astra."),

    # u/Time_Cat_5212 (r/ClaudeCode)
    ("19thepbfbjax0", "claude-opus-5.5", "gpt-6.2-astra", 1.0, "slight_win", "coding",
     "I've been coding with Astra and it's just fine.", "reliable as Opus.",
     "Author appreciates Astra's conciseness when coding but finds it not quite as reliable as Opus 5.5."),

    # u/IHaveNthToDo (r/codex)
    ("19svxfucg3u04", "claude-opus-5.5", "gpt-6.2-astra", 1.0, "slight_win", "overall",
     "Opus is usable out of box with its handle.", "its communication).",
     "Author says Opus 5.5 is intuitive out of the box whereas Astra requires much more effort to communicate with for equivalent output."),

    # ==================== 6. OPUS 5.5 vs SOL 6.2 ====================
    # u/KronisLV (r/ClaudeCode)
    ("19tkzwqpuumys", "claude-opus-5.5", "gpt-6.2-sol", 1.0, "strong_win", "coding",
     "Sol 6.2 found about 20 blockers in code review, whereas Opus 5.5 found about 5.", "won't happen)",
     "In parallel code reviews, author found most of Sol 6.2's 20 blockers were false-positive non-issues compared to Opus 5.5's high-signal 5 findings."),

    # u/Polyphonic_Pirate (r/codex)
    ("19sze31860ha9", "claude-opus-5.5", "gpt-6.2-sol", 1.0, "slight_win", "writing_general",
     "I still think opus has a significant edge on creative workstreams though.", "types of tasks.",
     "While praising Sol for debugging/review, author says Opus 5.5 has a significant edge and higher efficiency on creative workstreams."),

    # u/Maze_of_Ith7 (r/codex)
    ("19ti5trb5ihhd", "claude-opus-5.5", "gpt-6.2-sol", 1.0, "strong_win", "coding",
     "unless you tell Sol 6.2 exactly what it needs to do", "over Opus 5.5.",
     "Author finds Sol 6.2 lazier at understanding intent and says they almost never reach for it over Opus 5.5."),

    # u/Far_Idea9616 (r/codex)
    ("19t0zgo9ogfb5", "claude-opus-5.5", "gpt-6.2-sol", 1.0, "strong_win", "coding",
     "Since the post I let Opus high and Sol xhigh review", "frontend related code.",
     "After evaluating code written by Sol high, author went back to Opus high as primary code writer because Sol struggles with frontend code."),

    # u/akopjan (r/codex)
    ("19stuyqf4kwht", "gpt-6.2-sol", "claude-opus-5.5", 1.0, "strong_win", "speed_value",
     "Opus max is sligtly smarter than sol 6.2 max, but it costs 10 times more.", "6 times more.",
     "Author argues Sol 6.2 max matches Opus xHigh at a 6x lower cost, making Opus not worth the 500%+ price premium."),

    # u/grundlegawd (r/codex)
    ("19tkyjj3xvuo3", "claude-opus-5.5", "gpt-6.2-sol", 1.0, "strong_win", "coding",
     "Sol burns usage absurdly fast and makes more mistakes than Opus", "using both daily.",
     "Daily user of both reports Sol burns usage absurdly fast and makes more mistakes than Opus 5.5."),

    # ==================== 7. ASTRA 6.2 vs SOL 6.2 ====================
    # u/Novel_Law4469 (r/codex)
    ("19tg7p8flugbm", "gpt-6.2-sol", "gpt-6.2-astra", 1.0, "slight_win", "overall",
     "so obvious they've nerfed them this week. Esp. Astra.", "than Sol now. LOL.",
     "Author complains Astra 6.2 was nerfed so badly it now behaves worse than Sol 6.2."),

    # u/hellomistershifty (r/ChatGPTPro)
    ("19tibd7o66ait", "gpt-6.2-sol", "gpt-6.2-astra", 1.0, "strong_win", "coding",
     "Tasks that I would think were 1-2 hour Sol tasks", "Astra XHigh",
     "Author says Astra XHigh spins for 10 hours without finishing tasks that Sol would finish in 1-2 hours."),

    # u/p1-o2 (r/codex)
    ("19tn27j0i8m3m", "gpt-6.2-astra", "gpt-6.2-sol", 1.0, "strong_win", "reasoning_architecture",
     "Astra medium all day every day baby.", "handle everything else.",
     "Asked to pick Astra medium vs Sol xHigh, author picks Astra medium/high as main orchestrator delegating only execution to Sol-6.2."),

    # u/ExtraGreasy (r/codex)
    ("19tghuvuw0rc0", "gpt-6.2-sol", "gpt-6.2-astra", 1.0, "strong_win", "speed_value",
     "The best thing to do is to use Sol for most stuff", "near identical capabilities.",
     "Author recommends Sol 6.2 over Astra 6.2 for almost everything because you get more total work done at a fraction of the cost for near-identical capability."),

    # u/who_am_i_to_say_so (r/ClaudeCode)
    ("19tpz3oloohcy", "gpt-6.2-sol", "gpt-6.2-astra", 1.0, "strong_win", "coding",
     "And I have found that Sol is still far better than Astra at coding.", "production code changes.",
     "Author says Sol is far better than Astra at coding and wouldn't trust Astra with production code changes."),

    # u/E72M (r/codex)
    ("19tn5upms9azk", "gpt-6.2-astra", "gpt-6.2-sol", 1.0, "strong_win", "reasoning_architecture",
     "Sol isn't terrible by any means", "better than Sol",
     "Author says Sol needs more guidance and Astra 6.2 is generally better for substantial UI work and deeper complex understanding."),

    # u/skilliard7 (r/codex)
    ("19trze7cp3z0k", "gpt-6.2-astra", "gpt-6.2-sol", 1.0, "slight_win", "coding",
     "I use Astra for 3D modeling with MCP because its generally better than Sol.", "look as good.",
     "Author uses Astra over Sol for 3D modeling with MCP because Astra's results look noticeably better."),

    # u/Maximophanes (r/codex)
    ("19trze63apern", "gpt-6.2-sol", "gpt-6.2-astra", 1.0, "slight_win", "speed_value",
     "I switch Codex between 6.2 Sol High & XHigh", "quota to burn.",
     "Author uses 6.2 Sol High/XHigh as their primary Codex driver and only resorts to Astra High when spare quota remains."),

    # u/Nearby_Eggplant5533 (r/codex)
    ("19toxa5gcf7vm", "gpt-6.2-sol", "gpt-6.2-astra", 1.0, "slight_win", "coding",
     "For me, if its automated or in orcastration, go sol.", "no choice but sol.",
     "Author says for automated orchestration there's no choice but Sol, though Astra needs slightly fewer manual line-by-line corrections."),

    # u/bir_iki_uc (r/codex)
    ("19th5iwlm6d7l", "gpt-6.2-astra", "gpt-6.2-sol", 1.0, "slight_win", "reasoning_architecture",
     "Astra 6.2 High is exceptionally good; however for the bang for the buck", "similar cost multiplier.",
     "In a blinded classical CS algorithms benchmark, author found Astra 6.2 High produced noticeably stronger detailed answers than 6.2 Sol despite costing 5-6x more."),

    # u/Anxious_Sea_1873 (r/codex)
    ("19tghchn2lc84", "gpt-6.2-sol", "gpt-6.2-astra", 1.0, "slight_win", "coding",
     "latency fix for sol was slightly worse. Astra even had a merge issue", "ran it day 2",
     "On repeated codebase regression tests, Astra degraded much worse than Sol due to merge issues re-running tests."),

    # u/AlexXx52 (r/codex)
    ("19stflpnpw41t", "gpt-6.2-astra", "gpt-6.2-sol", 1.0, "strong_win", "coding",
     "* **Astra 6.2 High:** 7 min, 10% of 5h, 9.8/10", "much slower.",
     "On a real Unity project investigation, Astra 6.2 High beat Sol 6.2 High on both quality (9.8 vs 9.5) and speed (7 min vs 20 min)."),

    # u/Bulletproof_Haas (r/codex)
    ("19svx653bg336", "gpt-6.2-astra", "gpt-6.2-sol", 1.0, "strong_win", "overall",
     "I’m seeing a slight decrease in performance with SOL 6.2", "faster speed.",
     "Re-running prior employer-data evaluation outputs on 6.2, author saw a quality drop for Sol 6.2 while Astra 6.2 maintained quality 10-15% faster."),

    # u/Grouchy_Sun5747 (r/codex)
    ("19t06bgu4dig1", "gpt-6.2-sol", "gpt-6.2-astra", 1.0, "slight_win", "speed_value",
     "this is the first time i didnt use my weekly reset", "very much.",
     "Author loves 6.2 Sol for stretching their weekly quota while seeing no major upgrade in Astra."),

    # u/BenBraun322 (r/cursor)
    ("19trn22sufd5t", "gpt-6.2-sol", "gpt-6.2-astra", 1.0, "strong_win", "speed_value",
     "if you don't use Astra it's basically unlimited usage.", "have not been",
     "On Codex Team plans, author avoids Astra and runs 6.2 Sol XHigh non-stop for effectively unlimited usage."),

    # u/dvduval (r/codex)
    ("19tn5cxynl6n7", "gpt-6.2-sol", "gpt-6.2-astra", 1.0, "slight_win", "speed_value",
     "6.2 is a better reviewer but not a very good coder.", "same amount of money.",
     "Author says Astra is too expensive for what you get, yielding less completed work per dollar than Sol."),

    # u/ConsequenceOk651 (r/codex)
    ("19sv9etnbqx6o", "gpt-6.2-astra", "gpt-6.2-sol", 1.0, "slight_win", "overall",
     "6.2 astra > 6.2 sol > 6 astra > 6.1 sol", "than 6.1 sol",
     "Author explicitly ranks 6.2 Astra ahead of 6.2 Sol."),

    # ==================== 8. OPUS 5.5 vs NEON ====================
    # u/rollfaster (r/ClaudeAI, sc=82)
    ("1y63opq", "claude-opus-5.5", "gemini-4-neon", 1.0, "slight_win", "coding",
     "Opus runs almost 10x more grep/search calls per coding turn", "check-ordering bugs.",
     "Analyzing 760 real coding turns across 14 days, author finds Opus 5.5 far more thorough at catching downstream bugs and finishing edits, while Neon wins speed/cost."),

    # u/zhouyanliang (r/ClaudeCode, sc=248)
    ("1ye65ph", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "Since Neon came out, I've moved most of my daily workflow over to it.", "pre-nerf Opus 5.5.",
     "12-month Claude power user moved most daily work to Gemini 4 Neon after recent Opus 5.5 instruction-following regressions."),

    # u/DukeFurkann (r/GeminiAI, sc=127)
    ("19trye0ys8s5f", "claude-opus-5.5", "gemini-4-neon", 1.0, "slight_win", "overall",
     "On the otherside, neon is cheaper, efficient and nearly as good as opus 5.5.", "opus 5.5.",
     "Author characterizes Gemini 4 Neon as cheaper and efficient while still 'nearly as good' (just slightly behind) Opus 5.5."),

    # u/msr00709 (r/GoogleGeminiAI, sc=67)
    ("1y66l5p", "claude-opus-5.5", "gemini-4-neon", 1.0, "slight_win", "coding",
     "Has anyone else noticed that you need to handhold 4 Neon a lot more compared to Opus 5.5?", "pretty lazy.",
     "Author says Gemini 4 Neon feels lazier and requires more handholding than Opus 5.5 for autonomous agentic coding."),

    # u/Alert_Custard_2589 (r/GeminiAI, sc=124)
    ("1ydkiri", "gemini-4-neon", "claude-opus-5.5", 1.0, "slight_win", "reasoning_architecture",
     "Credit where credit is due: Gemini 4 Neon really does feel noticeably smarter than Opus 5.5.", "like a step up.",
     "Longtime Claude die-hard switched to Neon and finds Neon's reasoning noticeably smarter than Opus 5.5, despite faster quota drain."),

    # u/dark0mania (r/GoogleGeminiAI)
    ("19t8aoobvedmq", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "overall",
     "Neon gives me lots of suggestions to choose from.", "prefer Neon for my work.",
     "Author prefers Gemini 4 Neon over Opus 5.5, saying Opus acts unprompted and hallucinates wrong statements much more often."),

    # u/PaintingThat7623 (r/aigamedev)
    ("19t36cpf8nmkh", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "overall",
     "I've just started using Neon today, and boys, I know it's hard to believe, but Opus has been dethroned.", "It's faster.",
     "After 8 hours of use, author declares Gemini 4 Neon has dethroned Opus 5.5 on intelligence, speed, and cost."),

    # u/Divisas (r/ClaudeAI)
    ("19t8mewb9bbk1", "claude-opus-5.5", "gemini-4-neon", 1.0, "slight_win", "coding",
     "Almost same quality of the outputs from neon", "tweaks by neon.",
     "Author uses Opus 5.5 as primary coder to build architecture foundations (reading 7x more files) and Neon as faster backup for tweaks."),

    # u/CoherentPanda (r/claude)
    ("19tj7fjdofjlu", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "overall",
     "Once you use Neon, it's hard to give it up.", "in my workflows.",
     "Author says Gemini 4 Neon has been running circles around Opus 5.5 in their workflows."),

    # u/MaximumMeaning9728 (r/ClaudeAI)
    ("19t8z2y1w6ukl", "gemini-4-neon", "claude-opus-5.5", 1.0, "slight_win", "reasoning_architecture",
     "Neon is more creative. Opus is a better verifier.", "always check out.",
     "Forced to pick one, author chooses Gemini 4 Neon over Opus 5.5 for its creative ideas despite Opus verifying better."),

    # u/thehoundtrainer (r/ClaudeCode, sc=23)
    ("19tq0i6dokyxx", "claude-opus-5.5", "gemini-4-neon", 1.0, "strong_win", "speed_value",
     "The usage allowance is an absolute fucking joke compared to Claude.", "(its not, btw)",
     "Author prefers Claude Opus over Neon on both subscription allowance and capability, rejecting the claim that Neon is night-and-day better."),

    # u/Smooth_Effect_862 (r/GoogleGeminiAI)
    ("19tjoud3l877o", "claude-opus-5.5", "gemini-4-neon", 1.0, "strong_win", "coding",
     "Feeling the same that Opus 5.5 is better at coding than neon 4.", "by itself",
     "Author agrees Opus 5.5 is better at autonomous coding than Neon 4, which requires more detailed instructions."),

    # u/Lost-Willow386 (r/GeminiAI, sc=29)
    ("19trza79kgnsw", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "writing_general",
     "Neon is far smarter than Opus on anything outside of coding in my experience.", "in my experience.",
     "Author reports Gemini 4 Neon is far smarter than Opus 5.5 on all non-coding tasks."),

    # u/Ly-sAn (r/GeminiAI, sc=11)
    ("19t69qa4nnon9", "gemini-4-neon", "claude-opus-5.5", 0.5, "split_tie", "overall",
     "I don’t think there is a clear winner.", "Both feel quite similar.",
     "DevOps engineer using both on medium effort sees no clear winner—Claude Code CLI is nicer while Neon has better writing style."),

    # u/Jinoc (r/GeminiAI)
    ("19t68wmwvndky", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "writing_general",
     "I switched to Neon the moment I asked it to explain some experimental results", "getting to the point.",
     "ML researcher switched to Neon because it explained experimental results with far more clarity and directness than Opus 5.5."),

    # u/gajop (r/GeminiAI)
    ("19t6akkeznkox", "claude-opus-5.5", "gemini-4-neon", 1.0, "slight_win", "coding",
     "Neon is great to work with and prototype new ideas", "catch a lot.",
     "Author enjoys prototyping with Neon but trusts Opus more because Neon hallucinates and makes lots of mistakes that Opus catches."),

    # u/Educational-Sort152 (r/GeminiAI)
    ("19t6pejzqj1c1", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "overall",
     "I think Gemini neon is hands down better than opus 5.5", "much faster .",
     "Author calls Gemini 4 Neon hands-down better, cheaper, and much faster than Opus 5.5."),

    # u/AlDente (r/ClaudeCode)
    ("19t7mtmgowfvp", "claude-opus-5.5", "gemini-4-neon", 1.0, "slight_win", "coding",
     "I prefer Neon’s writing style over Opus.", "Opus on High wins.",
     "Despite preferring Neon's writing style and frontend speed, author concludes Opus on High wins overall after Neon flagged false positives on PR review."),

    # u/SimpleWeird7894 (r/ClaudeCoding)
    ("19tr1au1h7tz5", "claude-opus-5.5", "gemini-4-neon", 1.0, "strong_win", "coding",
     "I've tried Neon. It's good for reviewing Claude's code", "it's pretty bad.",
     "Author finds Neon comparable on raw code writing but much worse than Claude Opus as an autonomous end-to-end coding agent."),

    # u/maximo101 (r/LocalLLaMA)
    ("19tr03e2ger42", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "overall",
     "Anything complex and ill just use googles Neon as thats even better than claude opus 5.5.", "claude sub",
     "On r/LocalLLaMA, author cancelled Claude subscription after finding Google's Neon even better than Opus 5.5 for complex work."),

    # u/only1nameleft (r/cursor)
    ("19tpp9ctmyuzk", "gemini-4-neon", "claude-opus-5.5", 1.0, "slight_win", "coding",
     "I think neon is better than opus ATM.", "opus ATM.",
     "On r/cursor, running both $20 Claude and Google AI Pro plans, author says Gemini 4 Neon is better than Opus 5.5 at the moment."),

    # u/AsideApprehensive462 (r/cursor)
    ("19t8bsvi74izn", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "How is opus 5.5 effective?", "as compared to neon.",
     "On r/cursor, author strongly prefers Neon over Opus 5.5."),

    # u/BeanStalknJack (r/google_antigravity)
    ("19t4urwz1szi8", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "handed it over to the $20 Gemini neon on High.", "using Opus 5.5",
     "Handing an 11,000-file game project to Gemini 4 Neon High, author got a better runnable build in one sitting than 6 days of Opus 5.5."),

    # u/BluePeanut348 (r/google_antigravity)
    ("19swx7io3r3y8", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "reasoning_architecture",
     "I have Opus 5.5 Medium/High as daily driver", "same tasks.",
     "Daily Opus 5.5 user testing Neon High on analysis/investigation finds Neon significantly more thorough with fewer gaps in 70-80% of the time."),

    # u/walihimon (r/google_antigravity)
    ("19sw9twxb2zlu", "gemini-4-neon", "claude-opus-5.5", 0.5, "split_tie", "overall",
     "For design Opus has way better taste. in coding it's very close. I actually prefer Neon's writing.", "Neon's writing.",
     "Author calls coding very close, giving design taste to Opus 5.5 and writing to Neon—an explicit split."),

    # u/ryanthestupid (r/google_antigravity)
    ("19svq2ldqme9u", "gemini-4-neon", "claude-opus-5.5", 1.0, "slight_win", "coding",
     "Verdict: Close call, with a slight overall edge to Agent 1 (Neon)", "experimental design.",
     "In a head-to-head binary reverse-engineering review, author gives a slight ~52/48 overall edge to Neon High over Opus High."),

    # u/PabloDarude (r/vibecoding)
    ("19tmzdjqo7740", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "Then, I tried a few larger projects and it quickly converted me.", "noticeable jump again.",
     "Originally skeptical Opus 5.5 fan tried Neon on larger projects and says it feels like a noticeable jump above Opus 5.5."),

    # u/filans (r/vibecoding)
    ("19tmy98thy4e8", "claude-opus-5.5", "gemini-4-neon", 1.0, "slight_win", "overall",
     "Overall opus is better at more things but neon spends less tokens", "less tokens",
     "Switching between both on the same project, author finds Opus 5.5 better overall across more tasks while Neon uses fewer tokens."),

    # u/Fantastic-Rain-5640 (r/vibecoding)
    ("19tmv53lsf6px", "claude-opus-5.5", "gemini-4-neon", 1.0, "slight_win", "overall",
     "neon is more friendly overall. I trust opus more", "second opinion.",
     "Author trusts Opus 5.5 more than Neon and uses Neon mainly as a second opinion."),

    # u/Western_Leather8604 (r/vibecoding)
    ("19tmse34s3g01", "gemini-4-neon", "claude-opus-5.5", 0.5, "split_tie", "coding",
     "neon 4 handles long financial scripts better", "terse debug tasks.",
     "Explicit domain split: Neon 4 wins on long financial scripts with less token bloat while Opus 5.5 wins on terse debugging."),

    # u/rus_in_serbia (r/vibecoding)
    ("19tnrjtsakedh", "gemini-4-neon", "claude-opus-5.5", 1.0, "slight_win", "overall",
     "In my experience, Neon 4 High is at least as good as Opus 5.5 High", "bit better",
     "Author finds Neon 4 High at least equal to and slightly better than Opus 5.5 High in initial tests."),

    # u/Dazzling_Island_530 (r/vibecoding)
    ("19tmyzl0pddqb", "claude-opus-5.5", "gemini-4-neon", 1.0, "slight_win", "overall",
     "In my humble opinion, Opus remains the best option on the market for now", "following along!",
     "Author finds Neon good but concludes Opus 5.5 remains the best option on the market right now."),

    # u/Tasty-Ad-3753 (r/vibecoding)
    ("19tmxcb6h8jwj", "claude-opus-5.5", "gemini-4-neon", 1.0, "slight_win", "overall",
     "I've personally not seen any mind blowing results", "hard to beat.",
     "Testing Neon, author stays with Opus 5.5 as harder to beat."),

    # u/No-Background3147 (r/ClaudeCode)
    ("19th4c33zpixs", "claude-opus-5.5", "gemini-4-neon", 1.0, "strong_win", "coding",
     "In the last days, i worked on really hard complex code projects.", "not replace..",
     "Testing on complex code projects with both subscriptions, author calls Neon high mid and unable to replace Opus 5.5."),

    # u/Eolipila (r/ClaudeCode)
    ("19tgyfgz3cyzk", "gemini-4-neon", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "I had Opus 5.5 go through 80% of my weekly Max quota", "Opus-based projects.",
     "After Opus 5.5 burned 80% of weekly Max quota stuck in a loop, Neon finished the job and fixed bugs Claude missed."),

    # u/ElectricDreams9876 (r/ClaudeCode)
    ("19tl08nk6sibp", "gemini-4-neon", "claude-opus-5.5", 0.5, "split_tie", "coding",
     "Neon does as well as Opus in my experience.", "for Fable.",
     "Author states Neon builds and implements as well as Opus 5.5 in their experience."),

    # u/flatpetey (r/ClaudeCode)
    ("19szxb19ern8k", "claude-opus-5.5", "gemini-4-neon", 1.0, "slight_win", "overall",
     "I still prefer Opus but I almost always do a fresh look", "hallucinates more",
     "Running both, author still prefers Opus 5.5 and notes Google models still hallucinate more."),

    # u/povlhp (r/ClaudeCode)
    ("19sz0hjxxdo4i", "gemini-4-neon", "claude-opus-5.5", 0.5, "split_tie", "reasoning_architecture",
     "Neon orchestrator at my hobby subscription is pretty good. Will consider it Opus level.", "Opus level.",
     "Author explicitly rates Neon orchestrator at Opus 5.5 level."),

    # ==================== 9. FABLE 5.2 vs OPUS 5.5 ====================
    # u/MasterMind-Apps (r/ClaudeAI, sc=184)
    ("19sfqno23dpz9", "claude-fable-5.2", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "while the quality is much better than Opus 5.5 High", "hybrid opus-fable",
     "In a controlled Blender 3D Python test, Fable 5.2 High outperformed Opus 5.5 High and beat Opus 5.5 Max on both cost and time."),

    # u/EuropeMaxxing (r/ClaudeCode, sc=203)
    ("19ssaja19qdup", "claude-opus-5.5", "claude-fable-5.2", 1.0, "strong_win", "overall",
     "Opus 5.5 is better than Fable 5.2 and GPT, fight me", "fight me",
     "Highly upvoted r/ClaudeCode developer asserts Opus 5.5 is better than Fable 5.2."),

    # u/nojukuramu (r/Claudeopus)
    ("19sf8ikj75jhe", "claude-opus-5.5", "claude-fable-5.2", 1.0, "strong_win", "speed_value",
     "Fable is a usage drainer. I can do more work with OPUS 5.5", "complex application.",
     "Author prefers Opus 5.5 over Fable 5.2 for real complex applications because Fable drains usage limits too quickly."),

    # u/IHaveNthToDo (r/codex)
    ("19ss94l9eki03", "claude-opus-5.5", "claude-fable-5.2", 1.0, "slight_win", "overall",
     "And plus, Fable 5.2 has some comprehension issues compared to Opus", "understanding intent.",
     "Author finds Fable 5.2 lazy with worse intent comprehension than Opus 5.5."),

    # u/--Spaci-- (r/Claudeopus)
    ("19seyblqv1hb5", "claude-fable-5.2", "claude-opus-5.5", 1.0, "slight_win", "overall",
     "Fable is better but you will seldom come across a task opus 5.5 cant solve.", "cant solve.",
     "Author confirms Fable 5.2 is better than Opus 5.5, though Opus solves almost everything."),

    # u/GurKindly7624 (r/ClaudeAI, sc=96)
    ("1xw4dbe", "claude-opus-5.5", "claude-fable-5.2", 1.0, "strong_win", "overall",
     "I feel like Opus 5.5 is still the goat.", "aiming to do, sort of.",
     "Author says Opus 5.5 still beats Fable 5.2 because Fable conversations easily derail while Opus locks onto intent immediately."),

    # u/Sexyvette07 (r/ClaudeCode, sc=16)
    ("19sptzbkdaz7k", "claude-fable-5.2", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "Fable 5.2 medium outperforms opus 5.5 xhigh", "borderline retarded.",
     "Author strongly prefers Fable 5.2 Low/Medium over Opus 5.5 xHigh on both performance and cost per solved task."),

    # u/Proxy-Pie (r/ClaudeCode, sc=10)
    ("19socx9y4d6n6", "claude-opus-5.5", "claude-fable-5.2", 1.0, "strong_win", "speed_value",
     "Is it just me or is Fable a nothingburger now?", "lower costs?",
     "Author gets equal or better results from Opus 5.5 xHigh at lower cost than Fable 5.2."),

    # u/Chinoui67 (r/ClaudeAI, sc=10)
    ("19sfelldm4uyt", "claude-opus-5.5", "claude-fable-5.2", 1.0, "slight_win", "speed_value",
     "For the same cost  i'd rather have 2 opus than 1 fable for now", "for now ..",
     "Author prefers running two Opus 5.5 passes over one Fable 5.2 pass for the same budget."),

    # u/AironParsMan (r/ClaudeCode)
    ("19spua4hef5xc", "claude-opus-5.5", "claude-fable-5.2", 1.0, "strong_win", "speed_value",
     "But as a web developer I can say that I don't have a single reason", "Opus 5.5 Extra High.",
     "Web developer sees zero reason to pay 2x quota for Fable 5.2 and sticks exclusively with Opus 5.5 Extra High."),

    # u/Savings-Ice-8343 (r/ClaudeAI)
    ("19sn0x92krhxe", "claude-fable-5.2", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "Fable 5.2 found issues in audit which opus 5.5 could not", "in my case.",
     "Author reports Fable 5.2 was much better in their code audit, finding issues Opus 5.5 missed."),

    # u/Orange427 (r/ClaudeAI)
    ("19smvr8azx4ea", "claude-fable-5.2", "claude-opus-5.5", 1.0, "strong_win", "reasoning_architecture",
     "Opus is not as \"thoughtful\" as Fable, which is why I only talk to Fable.", "you want it.",
     "Author exclusively interacts with Fable 5.2 as lead because Opus isn't as thoughtful, only delegating coding sub-tasks to Opus."),

    # u/Castlenock (r/ClaudeCode)
    ("19sjqpxy9wwld", "claude-fable-5.2", "claude-opus-5.5", 1.0, "strong_win", "overall",
     "From my testing on Ultra, yeah it uses at least x3 credits", "across the board though.",
     "Despite using 3x the credits of Opus xHigh, author reports Fable 5.2 yields better results across the board."),

    # u/rsanheim (r/ClaudeAI)
    ("19srfph4ngwld", "claude-fable-5.2", "claude-opus-5.5", 1.0, "strong_win", "reasoning_architecture",
     "It is far better as a director or coordinator.", "not as good as fable.",
     "Author praises Fable 5.2's staff-engineer taste and multi-PR direction over Opus 5.5, which gets sidetracked."),

    # u/woodnoob76 (r/ClaudeAI)
    ("19srfgx4ig1z4", "claude-fable-5.2", "claude-opus-5.5", 1.0, "strong_win", "reasoning_architecture",
     "They don’t play on the same level, from my observation.", "twice less rounds.",
     "Author says Fable 5.2 is on a higher tier than Opus, solving very complex or subtle tasks in half the rounds."),

    # u/LiminalWanderings (r/ClaudeAI)
    ("19sli6qg73sg3", "claude-fable-5.2", "claude-opus-5.5", 1.0, "strong_win", "reasoning_architecture",
     "because opus was regularly wrong/insufficient for the task.", "cross-disciplinary synthesis",
     "Author switched to Fable 5.2 for cross-disciplinary modeling because Opus 5.5 was regularly insufficient and missed conceptual edge cases."),

    # u/cacatan (r/ClaudeCode)
    ("19sjwxlqqucqp", "claude-opus-5.5", "claude-fable-5.2", 1.0, "strong_win", "speed_value",
     "Yea shit is useless. Blew the usage, used the reset, then went back to opus.", "Much cheaper.",
     "Author abandoned Fable 5.2 for planning after it blew through quota and went back to Opus 5.5."),

    # u/hunterfoote (r/ClaudeCode)
    ("1y7uatl", "claude-opus-5.5", "claude-fable-5.2", 1.0, "strong_win", "overall",
     "Opus 5.5 is FAR better than Fable 5.2", "token efficient than Fable 5.2.",
     "Author says Opus 5.5 thinks better and is far more token-efficient than Fable 5.2, which jumps to conclusions."),

    # u/tjrobertson-seo (r/ClaudeAI, sc=33)
    ("1xsyx2x", "claude-opus-5.5", "claude-fable-5.2", 1.0, "slight_win", "speed_value",
     "TL;DR: I'd keep Opus 5.5 as the default and switch to Fable 5.2", "twice as much per token.",
     "Agency lead keeps Opus 5.5 as default (nearly as good at implementation for half the token price) and reserves Fable 5.2 for ambiguous decisions."),

    # u/Arcade_akali (r/Claudeopus)
    ("19slc3ubl7kkk", "claude-fable-5.2", "claude-opus-5.5", 1.0, "strong_win", "reasoning_architecture",
     "Fable 5.2 however is definitely smarter then Opus 5.5", "working splendidly.",
     "Contrasting against Fable 5.1 (which trailed Opus 5.5), author states Fable 5.2 is definitely smarter than Opus 5.5 and uses it as reviewer."),

    # u/kim-el (r/ClaudeCode)
    ("19sz670ojwajm", "claude-opus-5.5", "claude-fable-5.2", 1.0, "strong_win", "coding",
     "fable 5.2 suck because the name gives the impression", "opus 5.5 are way better.",
     "Author states Fable 5.2 underperforms expectations and Opus 5.5 is way better."),

    # u/Own_Satisfaction2736 (r/OpenAI)
    ("19sssqz6u6l1d", "claude-fable-5.2", "claude-opus-5.5", 1.0, "strong_win", "overall",
     "fable 5.2 is better than opus in every conceivable way except price.", "except price.",
     "On r/OpenAI, author declares Fable 5.2 better than Opus 5.5 in every way except price."),

    # u/codecodeyt (r/OpenAI)
    ("19t1pklpupa1x", "claude-fable-5.2", "claude-opus-5.5", 1.0, "strong_win", "writing_general",
     "I use Fable to write my resume, because it is better than Opus.", "already fantastic.",
     "Author uses Fable 5.2 over Opus 5.5 for resume writing, calling Fable's writing noticeably better."),

    # u/Liringlass (r/LocalLLaMA)
    ("19sgpv6qi5yat", "claude-opus-5.5", "claude-fable-5.2", 1.0, "slight_win", "speed_value",
     "I feel like fable isn’t better than opus due to restrictions.", "due to restrictions.",
     "On r/LocalLLaMA, author feels Fable isn't better than Opus given its tighter usage restrictions."),

    # u/AXYZE8 (r/codex)
    ("19ss9bqz0ou1v", "claude-fable-5.2", "claude-opus-5.5", 1.0, "strong_win", "reasoning_architecture",
     "For typical code both Opus and Sol are crazy good", "Fable all the way.",
     "In GPU inference engine L2-cache optimization, author says Fable 5.2 has unmatched hardware depth over Opus for open-ended ideas."),

    # u/bloudraak (r/ClaudeAI)
    ("19ss7ee89v7cz", "claude-fable-5.2", "claude-opus-5.5", 1.0, "strong_win", "reasoning_architecture",
     "I often give fable objectives and open ended problems", "about 20 rounds in.",
     "Author reports Fable 5.2 handles open-ended multi-round objectives far better than Opus, which degrades after ~20 rounds."),

    # ====================================================================================
    # WAVE 3 EXPANSION: 5 NEW MODELS (Carbon, Hydrogen, Sonnet 5.5, GPT-6 Luna, DS-V4.1-Flash-1017)
    # All 333 Wave-1 rows above are preserved verbatim and byte-for-byte intact.
    # ====================================================================================

    # ==================== W3-A. GEMINI 4 CARBON vs NEON / OPUS / FABLE / ASTRA / SOL ====================
    # u/SomeoneNicer (r/GeminiAI, sc=18, 2026-12-07)
    ("19ts19bs1ylxe", "gemini-4-neon", "gemini-4-carbon", 1.0, "strong_win", "overall",
     "It's incredible Google leap frogged into the lead with Neon", "most use cases.",
     "Author says Gemini 4 Neon is better than Carbon for most use cases."),

    # u/CipherWeaver (r/GeminiAI, sc=10, 2026-12-07)
    ("19trrqtdb0tut", "gemini-4-neon", "gemini-4-carbon", 1.0, "strong_win", "overall",
     "Neon taking the crown is wild, but I agree, it's better than Carbon", "Idk about fable",
     "Author agrees Gemini 4 Neon is better than Gemini 4 Carbon."),

    # u/DukeFurkann (r/GeminiAI, sc=127, 2026-12-07)
    ("19trye0ys8s5f", "gemini-4-neon", "gemini-4-carbon", 1.0, "slight_win", "speed_value",
     "I think because argon and carbon are expensive.", "love neon",
     "Author notes Carbon is expensive whereas Neon is cheaper, efficient, and preferred by users."),

    # u/Immediate-Pressure97 (r/GeminiAI, sc=39, 2026-11-27)
    ("1y6zffb", "gemini-4-carbon", "gemini-4-neon", 1.0, "strong_win", "writing_general",
     "Nobody seems to be talking about this Gemini 4 Carbon needs to come to the Gemini App", "deep long form work.",
     "Writer argues Neon is built for speed rather than depth and lacks nuance for long-form writing compared to Carbon."),

    # u/Electronic_Wave5135 (r/GeminiAI, sc=9, 2026-12-05)
    ("1yddckf", "gemini-4-neon", "gemini-4-carbon", 1.0, "strong_win", "writing_general",
     "In my experience, neon behaves very close to argon.", "try hydrogen.",
     "For creative writing, author says Neon works well like Argon while Carbon was awful."),

    # u/zoran123456 (r/GeminiAI, sc=9, 2026-11-27)
    ("19ta2ahqtl0th", "gemini-4-neon", "gemini-4-carbon", 1.0, "slight_win", "overall",
     "In my tests, Carbon is really not that more powerful than Neon.", "99% of my work.",
     "Ultra subscriber tested both and uses Neon Very High for 99% of work because Carbon isn't noticeably stronger."),

    # u/TarangoHasan (r/google_antigravity, sc=1, 2026-11-24)
    ("19t4syoqmnbmr", "gemini-4-neon", "gemini-4-carbon", 1.0, "strong_win", "overall",
     "Neon > Carbon > Hydrogen", "than Carbon as others in this thread.",
     "Author ranks Neon ahead of Carbon from every aspect, citing better performance, speed, and cost."),

    # u/AutomateEverything0 (r/google_antigravity, sc=1, 2026-11-24)
    ("19t44g8p6ksrm", "gemini-4-neon", "gemini-4-carbon", 1.0, "slight_win", "overall",
     "It feels like the difference between Q8 and Q6 on the same model.", "almost everything now.",
     "Author stopped using Carbon and switched to Neon High for almost everything."),

    # u/SpecificVanilla3668 (r/google_antigravity, sc=1, 2026-11-24)
    ("19t3wm9k3sk9s", "gemini-4-carbon", "gemini-4-neon", 1.0, "slight_win", "reasoning_architecture",
     "Carbon being a bigger model have a small edge over neon", "matters)",
     "Author observes Carbon has a slight edge over Neon in cybersecurity where broader knowledge matters."),

    # u/dvduval (r/google_antigravity, sc=1, 2026-11-24)
    ("19t3j9xqn0xi8", "gemini-4-carbon", "gemini-4-neon", 0.5, "split_tie", "overall",
     "I feel like carbon burns usage, even faster than neon", "would use neon.",
     "Author calls them about the same overall, using Carbon for code review and Neon for most coding tasks."),

    # u/Bronadd (r/GeminiAI, sc=2, 2026-11-27)
    ("19ta2sloujhb7", "gemini-4-neon", "gemini-4-carbon", 1.0, "slight_win", "speed_value",
     "I think neon is good enough.", "get much done.",
     "Author prefers Neon because Carbon would burn through usage limits before getting much done."),

    # u/1969Stingray (r/GeminiAI, sc=1, 2026-11-27)
    ("19ta6ffmhmelc", "gemini-4-neon", "gemini-4-carbon", 1.0, "slight_win", "coding",
     "I have Claude Ultra and Gemini Ultra.", "just as smart.",
     "Gemini Ultra subscriber uses Neon Extra High for coding and calls Neon the standout model, just as smart as Carbon."),

    # u/GintoE2K (r/GeminiAI, sc=1, 2026-11-27)
    ("19ta2y6j5mstg", "gemini-4-carbon", "gemini-4-neon", 1.0, "strong_win", "overall",
     "It's not about programming.", "except coding.",
     "Author argues Gemini 4 Carbon is superior to Neon in almost every domain outside coding."),

    # u/Briskfall (r/ClaudeCode, sc=6, 2026-12-01)
    ("19th0ebb801ep", "gemini-4-carbon", "gemini-4-neon", 1.0, "strong_win", "reasoning_architecture",
     "Ran some tests (for high level architectural designs and analysis)", "as a consult model.",
     "In blind architectural design tests, Carbon agreed with Fable and Opus whereas Neon produced outlier choices."),

    # u/who_am_i_to_say_so (r/ClaudeCode, sc=6, 2026-12-01)
    ("19tgzopiby3vp", "gemini-4-neon", "gemini-4-carbon", 1.0, "strong_win", "coding",
     "Don’t even waste your time on Carbon.", "for PHP projects.",
     "Author declares Neon much smarter than Carbon on PHP projects and advises not wasting time on Carbon."),

    # u/confused-photon (r/GoogleGeminiAI, sc=2, 2026-12-05)
    ("19toi5o8qo45c", "gemini-4-neon", "gemini-4-carbon", 1.0, "strong_win", "overall",
     "Neon hallucinates less than half as often as carbon", "in real world work",
     "Author reports Neon hallucinates less than half as often as Carbon in real-world work."),

    # u/TheVoyant (r/codex, sc=3, 2026-11-21)
    ("19sycvn8cq17n", "gemini-4-carbon", "gemini-4-neon", 1.0, "strong_win", "coding",
     "It drifts more then Carbon or Hydrogen", "useless imo)",
     "Author prefers Carbon for coding stability and dismisses Neon as useless."),
    ("19sycvn8cq17n", "gemini-4-carbon", "gpt-6.2-astra", 0.5, "split_tie", "coding",
     "So if you're making models Astra cooks", "more usage then Claude.",
     "Author splits Astra 6.2 and Carbon by task: Astra cooks on 3D modeling while Google/Carbon wins on delivery apps and UI."),

    # u/shuozhe (r/GeminiAI, sc=1, 2026-12-05 & r/GeminiAI, sc=18, 2026-11-13)
    ("19tnssv644hsx", "gemini-4-carbon", "gemini-4-neon", 1.0, "slight_win", "overall",
     "carbon is the direct successor of argon", "vs opus 5.5",
     "Author judges Carbon better than Neon, analogizing the gap to Fable vs Opus."),
    ("19skilitvx8ht", "gemini-4-carbon", "claude-opus-5.5", 1.0, "slight_win", "coding",
     "Better than Opus for technical tasks", "orchestration sounds interesting",
     "Author says Gemini 4 Carbon is better than Opus 5.5 for technical tasks despite longer reads and tighter usage."),

    # u/Relative-Ingenuity15 (r/GeminiAI, sc=1, 2026-12-07)
    ("19ts5pudlok1v", "gemini-4-neon", "gemini-4-carbon", 1.0, "strong_win", "overall",
     "Carbon was good, argon was meh", "best AI model right now",
     "Author calls Carbon good but says Gemini 4 Neon is the best AI model right now."),

    # u/Embarrassed_Adagio28 (r/GeminiAI, sc=1, 2026-12-04; r/ClaudeCode, sc=13, 2026-11-17; r/codex, sc=16, 2026-11-18)
    ("19tmsez5fqmv8", "gemini-4-neon", "gemini-4-carbon", 1.0, "strong_win", "coding",
     "Neon all day, there is no reason to use carbon", "removed soon.",
     "Author picks Neon all day for coding and sees no reason to use Carbon."),
    ("19ssl6c96elr4", "claude-opus-5.5", "gemini-4-carbon", 1.0, "strong_win", "overall",
     "Carbon is good but not usable by 95% of gemini subscribers", "issues it sees.",
     "Author prefers Opus 5.5 over Carbon for both cost/accessibility and decision-making quality."),
    ("19sssxsrotays", "gemini-4-carbon", "gpt-6.2-sol", 1.0, "strong_win", "coding",
     "Even testing 6.2 sol today was a huge disappointment.", "usage issues.",
     "Author says testing GPT-6.2 Sol was a huge disappointment and even Gemini 4 Carbon is better than Sol."),

    # u/MundaneCapital2578 (r/GeminiAI, sc=1, 2026-12-04)
    ("19tmqadoq7dc0", "gemini-4-neon", "gemini-4-carbon", 1.0, "strong_win", "coding",
     "neon xhigh is a whole different beast", "still in beta.",
     "Author says Neon xHigh handles nested loops far better, making Carbon 4 feel like beta."),

    # u/Derailed94 (r/GeminiAI, sc=1, 2026-12-05)
    ("19tnufu9chn37", "gemini-4-neon", "gemini-4-carbon", 1.0, "strong_win", "writing_general",
     "Out of the three that I have tried (Argon, Carbon, Neon)", "horrid dialogue.",
     "In creative writing comparisons, author enjoyed Neon while calling Carbon's dialogue horrid."),

    # u/rgrAi (r/GeminiAI, sc=1, 2026-12-05)
    ("19tnp3bpkrcbn", "gemini-4-carbon", "gemini-4-neon", 1.0, "strong_win", "writing_general",
     "Argon then Carbon right after.", "terse and boring",
     "For creative writing, author ranks Carbon ahead of Neon, calling Neon uncreative, terse, and boring."),

    # u/Repulsive_Second991 (r/GeminiAI, sc=2, 2026-12-05)
    ("19tnogp4o1sm9", "gemini-4-neon", "gemini-4-carbon", 1.0, "strong_win", "writing_general",
     "I personally use neon for all my creative stuff.", "didn't really make sense.",
     "Author uses Neon for all creative writing and found Carbon sounded like a thesaurus producing nonsensical paragraphs."),

    # u/Senor_Perun (r/SillyTavernAI, sc=110, 2026-11-14)
    ("1xwbgff", "gemini-4-carbon", "claude-opus-5.5", 1.0, "strong_win", "writing_general",
     "Then I tried out Gemini 4 Carbon when it came out", "livelier than before",
     "In a 1,200-message SillyTavern roleplay, author switched from Opus 5.5 to Carbon for livelier prose with equal memory and awareness."),

    # u/LoveMind_AI (r/SillyTavernAI, sc=43, 2026-11-14)
    ("19sn1ora7greo", "gemini-4-carbon", "claude-opus-5.5", 1.0, "strong_win", "writing_general",
     "One was on Opus-5.5 and the other on Carbon.", "mattered the most.",
     "In a live lab strategy session running agents side-by-side, Carbon beat Opus 5.5 with deeper synthesis and social awareness."),

    # u/Aight_Man (r/SillyTavernAI, sc=7, 2026-11-14)
    ("19sn1q4osf0sh", "claude-opus-5.5", "gemini-4-carbon", 1.0, "strong_win", "writing_general",
     "Carbon is the best rp model from Google", "so much better.",
     "Author prefers Opus 5.5 over Carbon for roleplay due to much faster TTFT and better character writing."),

    # u/futuregerald (r/GeminiAI, sc=7, 2026-11-16)
    ("19spnfu04xio4", "gemini-4-carbon", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "My pipeline has both carbon high and opus high review code", "plan failures than opus 5.5.",
     "In an automated code-review pipeline on the same commits, Carbon High caught more critical SQL and security bugs than Opus 5.5."),
    ("19spnfu04xio4", "claude-fable-5.2", "gemini-4-carbon", 1.0, "slight_win", "coding",
     "Carbon is closer to Opus than Fable 5.2 for general coding.", "50k lines of code with Fable since Friday and it's slow but solid.",
     "Author places Carbon closer to Opus than Fable 5.2 for general coding while calling Fable 5.2 solid over 50k LOC."),

    # u/Halpaviitta (r/GeminiAI, sc=7, 2026-11-13)
    ("19skmccnifvph", "claude-opus-5.5", "gemini-4-carbon", 1.0, "slight_win", "overall",
     "In terms of pure quality: Fable 5.2 > Opus 5.5 > Carbon", "far from each other",
     "Author ranks pure quality as Fable 5.2 > Opus 5.5 > Carbon, though close."),
    ("19skmccnifvph", "claude-fable-5.2", "gemini-4-carbon", 1.0, "slight_win", "overall",
     "In terms of pure quality: Fable 5.2 > Opus 5.5 > Carbon", "far from each other",
     "Author explicitly ranks Fable 5.2 ahead of Gemini 4 Carbon on pure quality."),

    # u/levilliard (r/GeminiAI, sc=5, 2026-11-14)
    ("19smxlogq12dc", "gemini-4-carbon", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "I use Gemini Carbon for 3D modeling.", "Opus and Sol.",
     "Author states Gemini 4 Carbon is by far better than Opus 5.5 for 3D modeling."),

    # u/AMusicstuff (r/GeminiAI, sc=1, 2026-11-15)
    ("19snibl0yt0zl", "gemini-4-carbon", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "I use it for software dev on a 200k codeline project", "anticipates future issues.",
     "Developer on 200k-500k LOC codebases calls Opus a toy compared to Gemini 4 Carbon."),
    ("19snibl0yt0zl", "gemini-4-carbon", "claude-fable-5.2", 1.0, "strong_win", "coding",
     "I use it for software dev on a 200k codeline project", "anticipates future issues.",
     "Developer on 200k-500k LOC codebases declares Fable a toy compared to Gemini 4 Carbon."),

    # u/pawdeannorLover (r/GeminiAI, sc=-14, 2026-11-13)
    ("19skid81a681t", "claude-opus-5.5", "gemini-4-carbon", 1.0, "strong_win", "coding",
     "still on opus 5.5 here, carbon felt a little half-baked", "project last month.",
     "Author stayed on Opus 5.5 because Carbon felt half-baked on a project."),

    # u/djdante (r/GeminiAI, sc=3, 2026-11-12)
    ("19sit1v4qy85e", "claude-opus-5.5", "gemini-4-carbon", 1.0, "slight_win", "overall",
     "But Carbon is decent as a daily driver from what I've seen", "prefer in general.",
     "Author finds Carbon decent as a daily driver but still prefers Opus 5.5 overall."),

    # u/Melodic-Junket-9105 (r/GeminiAI, sc=1, 2026-11-13)
    ("19skefq37t680", "gemini-4-carbon", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "Carbon all the way for me.", "feel just fine.",
     "Author prefers Carbon over Opus 5.5 for cleaner code and vastly clearer writing with less cognitive load."),

    # u/bambin0 (r/GeminiAI, sc=2, 2026-11-10)
    ("19sfz7puabtya", "gemini-4-carbon", "claude-opus-5.5", 0.5, "split_tie", "coding",
     "for me a lot of backend golang and some frontend ts", "slower/faster.",
     "On Go backend and TypeScript frontend, author rates Carbon equal to Opus 5.5: Opus thinks deeper while Carbon writes cleaner code."),

    # u/DecimaCS (r/codex, sc=5, 2026-11-17)
    ("19ss8e4ynn5es", "gemini-4-carbon", "claude-opus-5.5", 1.0, "strong_win", "writing_general",
     "Carbon is actually insane imo", "1-2 minutes shockingly.",
     "In legal work tests, author finds Carbon at least as good as Opus 5.5 and shockingly faster on complex tasks."),

    # u/tecedu (r/codex, sc=5, 2026-11-15)
    ("19sozmui8vhfn", "claude-opus-5.5", "gemini-4-carbon", 1.0, "strong_win", "speed_value",
     "> Even carbon is not great compared to opus", "0.1% worse",
     "Author argues nothing beats Opus 5.5 on value, including Carbon and Fable."),

    # u/Johnny_silvershloong (r/ClaudeCode, sc=255, 2026-11-29)
    ("1y86v51", "gemini-4-carbon", "claude-opus-5.5", 1.0, "slight_win", "coding",
     "I’m having Neon/Carbon extensively audit work done by opus 5.5", "finding this ?",
     "Author uses Carbon to audit Opus 5.5 High work across apps and UE5, repeatedly catching overstated claims and bugs."),

    # u/Equivalent_Stop_4735 (r/GoogleGemini, sc=4, 2026-11-29)
    ("19tcodp7ey2ci", "gemini-4-carbon", "claude-opus-5.5", 1.0, "slight_win", "writing_general",
     "I think Neon and Carbon are better writers compared to Opus", "compared to Opus",
     "Author judges Gemini 4 Carbon a better writer than Opus 5.5."),

    # u/_Oman (r/GeminiAI, sc=3, 2026-12-07)
    ("19tqr3c31whup", "gemini-4-carbon", "claude-opus-5.5", 1.0, "strong_win", "reasoning_architecture",
     "I have been fighting with Claude for weeks (Opus and Fable 5.2)", "work with it.",
     "Author finds Carbon far more exploratory and willing to update assumptions on research than Opus 5.5."),
    ("19tqr3c31whup", "gemini-4-carbon", "claude-fable-5.2", 1.0, "strong_win", "reasoning_architecture",
     "I have been fighting with Claude for weeks (Opus and Fable 5.2)", "work with it.",
     "Author says Carbon outperforms Fable 5.2 at open-ended research and brainstorming."),

    # u/Pitiful_Entrance5174 (r/codex, sc=2, 2026-11-18)
    ("19su2tcml46yt", "claude-opus-5.5", "gemini-4-carbon", 1.0, "strong_win", "coding",
     "I know what works and what does not.", "does not matter.",
     "Author reports every other model including Carbon ultimately escalates to Opus and Fable."),
    ("19su2tcml46yt", "claude-fable-5.2", "gemini-4-carbon", 1.0, "strong_win", "coding",
     "I know what works and what does not.", "does not matter.",
     "Author reports Carbon escalates to Fable 5.2 when real problem-solving is required."),

    # u/Minute-Animator-376 (r/GeminiAI, sc=2, 2026-12-07)
    ("19ts82alnflaa", "claude-opus-5.5", "gemini-4-carbon", 1.0, "strong_win", "coding",
     "3D modeling/animation and putting assets in the world", "destroys neon/carbon.",
     "For 3D layout and spatial scene modeling, author says Opus 5.5 is much better than Carbon."),
    ("19ts82alnflaa", "claude-fable-5.2", "gemini-4-carbon", 1.0, "strong_win", "coding",
     "3D modeling/animation and putting assets in the world", "destroys neon/carbon.",
     "For 3D modeling and scene layout, author states Fable 5.2 destroys Carbon."),

    # u/FaithLostInHumanity (r/codex, sc=8, 2026-11-16)
    ("19spe3y6r3q4l", "gemini-4-carbon", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "Then I did some smaller coding task where it provided the wrong design direction", "couple months back.",
     "Frustrated by Opus 5.5's sloppy code and obtuse explanations, author calls working with Carbon a breath of fresh air."),

    # u/Arrakis_Surfer (r/ClaudeCode, sc=24, 2026-12-03)
    ("19tkypaqrje85", "gemini-4-carbon", "claude-fable-5.2", 1.0, "strong_win", "coding",
     "Neon and carbon are beating fable in coding tasks for me.", "two weeks at least.",
     "Author reports Carbon has been beating Fable 5.2 in coding tasks over the past two weeks."),

    # u/yyc_engineer (r/GeminiAI, sc=2, 2026-12-07)
    ("19ts4210rlwua", "gemini-4-carbon", "claude-fable-5.2", 1.0, "strong_win", "reasoning_architecture",
     "It's does Carbon is a much deeper read", "better at that than fable",
     "Author says Carbon provides a much deeper read than Fable 5.2."),

    # u/Gabzorlee (r/ClaudeCode, sc=3, 2026-12-04)
    ("19tm5z5kmli9s", "claude-fable-5.2", "gemini-4-carbon", 1.0, "strong_win", "overall",
     "Carbon isn't as good as fable or Astra", "update soon",
     "Author states Gemini 4 Carbon isn't as good as Claude Fable 5.2."),
    ("19tm5z5kmli9s", "gpt-6.2-astra", "gemini-4-carbon", 1.0, "strong_win", "overall",
     "Carbon isn't as good as fable or Astra", "update soon",
     "Author states Gemini 4 Carbon isn't as good as GPT-6.2 Astra."),

    # u/___positive___ (r/codex, sc=11, 2026-11-17)
    ("19ss81yiuhuec", "gemini-4-carbon", "claude-fable-5.2", 0.5, "split_tie", "overall",
     "for noncoding tasks, yes carbon is a lot better.", "multimodal as well for carbon.",
     "Author splits Carbon vs Fable 5.2 evenly: Carbon wins noncoding, business, world knowledge, and multimodal; Fable wins coding and technical tasks."),

    # u/No_Twist_678 (r/GeminiAI, sc=9, 2026-11-10)
    ("19sforraj9279", "gemini-4-carbon", "claude-fable-5.2", 1.0, "strong_win", "coding",
     "Carbon is available for ultra users", "better then fable 5.2",
     "In a thread on Carbon for coding, author states Carbon is better than Fable 5.2."),

    # u/Cyan_Balloon (r/GeminiAI, sc=4, 2026-11-12)
    ("19si5avnmh6qq", "gemini-4-carbon", "claude-fable-5.2", 0.5, "split_tie", "coding",
     "Gemini carbon is MUCH better at creating innovative ideas", "actually write code.",
     "Author splits planning vs implementation: Carbon is much better at scalable architecture ideas while Fable 5.2 shines at writing code."),

    # u/Expression-Whale (r/GeminiAI, sc=1, 2026-11-12)
    ("19sj6wi0b0a5e", "claude-fable-5.2", "gemini-4-carbon", 1.0, "strong_win", "coding",
     "I ran some heavy loads yesterday, Carbon absolutely is not as good as Fable 5.2", "better on end result.",
     "In a parallel CLI data-engineering test on high effort, Fable 5.2 outperformed Carbon dramatically and lasted longer on quota."),

    # u/ChrizFader (r/GeminiAI, sc=1, 2026-11-12)
    ("19sin09c0i92b", "gemini-4-carbon", "claude-fable-5.2", 1.0, "slight_win", "coding",
     "When it comes to understanding a scope and the goal", "task even better.",
     "Author says only Fable 5.2 comes close to Carbon on understanding scope and goals, and Carbon still edges it out."),

    # u/Then_Bake_6524 (r/GeminiAI, sc=-4, 2026-11-10)
    ("19sfogbvrau77", "claude-fable-5.2", "gemini-4-carbon", 1.0, "strong_win", "coding",
     "Fable 5, 5.1, and 5.2 beat Carbon", "beat Carbon",
     "Author states Claude Fable 5.2 beats Gemini 4 Carbon for coding."),

    # u/eggyegged (r/ClaudeAI, sc=5, 2026-12-01)
    ("19tgrt69mi0at", "claude-fable-5.2", "gemini-4-carbon", 1.0, "strong_win", "overall",
     "Fable is better than Carbon", "better than Opus",
     "Author states Fable 5.2 is better than Carbon."),

    # u/TheVoyant (r/GeminiAI, sc=9, 2026-11-17)
    ("19srpjqwwliu8", "gemini-4-carbon", "claude-fable-5.2", 1.0, "slight_win", "speed_value",
     "Opus 5.5 used to have that lane, Gemini Hydrogen stole it", "when you need it.",
     "Author prefers Carbon's value over Fable 5.2, noting Carbon is absurdly cheaper while delivering comparable performance."),

    # u/Under_Over_Thinker (r/Bard, sc=2, 2026-11-17 13:26Z — pre-6.2 Astra so Fable 5.2 ONLY!)
    ("19srvmccvm50l", "claude-fable-5.2", "gemini-4-carbon", 1.0, "strong_win", "overall",
     "I tested Argon and Carbon.", "Astra or Fable.",
     "Author tested Carbon and concluded it is not as good as Fable 5.2."),

    # u/MaqeSweden (r/ClaudeCode, sc=1, 2026-11-29)
    ("19tcuqnqvz59f", "claude-fable-5.2", "gemini-4-carbon", 1.0, "slight_win", "reasoning_architecture",
     "I usually let Carbon, Astra and Fable review the plan once", "sensible in their judgements.",
     "In multi-model plan reviews, author finds Fable more sensible in its judgments than overly absolute Gemini/Carbon."),
    ("19tcuqnqvz59f", "gpt-6.2-astra", "gemini-4-carbon", 1.0, "slight_win", "reasoning_architecture",
     "I usually let Carbon, Astra and Fable review the plan once", "sensible in their judgements.",
     "In multi-model plan reviews, author finds Astra 6.2 more sensible in its judgments than Gemini/Carbon."),

    # u/PsychicorAI (r/GeminiAI, sc=39, 2026-11-17 23:40Z — 6h post-6.2 launch, explicitly "Astra 6.2")
    ("1xyzznk", "gemini-4-carbon", "gpt-6.2-astra", 1.0, "strong_win", "coding",
     "Astra 6.2 is horrible, Carbon is beyond better", "code and structuring",
     "After testing 6.2 Astra on code and structuring, author calls Astra 6.2 unusable and Carbon far better."),

    # u/jmbits (r/codex, sc=6, 2026-11-20)
    ("19sxbt31s2fuo", "gemini-4-carbon", "gpt-6.2-astra", 1.0, "strong_win", "overall",
     "NEON is at the very least similar to Sol", "Carbon mogs Astra",
     "Author declares Gemini 4 Carbon clearly outclasses GPT-6.2 Astra."),

    # u/dikrek (r/ClaudeCode, sc=1, 2026-11-18)
    ("19stgxat65y1w", "gpt-6.2-astra", "gemini-4-carbon", 1.0, "slight_win", "coding",
     "Even carbon found some unique stuff (but it takes absolute ages", "trying everything else.",
     "After extensive code review testing, author settled on Astra over Carbon because Carbon is by far the slowest."),

    # u/Thomas-Lore (r/codex, sc=1, 2026-12-01)
    ("19tgm9stgc03n", "gemini-4-carbon", "gpt-6.2-astra", 1.0, "slight_win", "speed_value",
     "I also tell Neon to use Carbon as advisor", "using Astra on Codex.",
     "Author finds using Carbon as advisor drains much less quota than using Astra 6.2 on Codex."),

    # u/theSurgeonOfDeath_ (r/Anthropic, sc=1, 2026-12-04)
    ("19tmpk4u1mk01", "gemini-4-carbon", "gpt-6.2-astra", 1.0, "strong_win", "coding",
     "**Astra/Sol make stuff visually pleasing but they don't work.**", "1% is Astra for some visual stuff.",
     "For CAD/engineering validation and bug finding, author uses Carbon 9x more than Astra and calls OpenAI models useless for functional designs."),
    ("19tmpk4u1mk01", "gemini-4-carbon", "gpt-6.2-sol", 1.0, "strong_win", "coding",
     "**Astra/Sol make stuff visually pleasing but they don't work.**", "finding bugs.",
     "Author relies on Gemini Carbon to validate physics and find bugs while calling Sol non-functional for engineering."),

    # u/BraveBrush8890 (r/OpenAI, sc=3, 2026-12-05)
    ("19to6lsa2kjnl", "gemini-4-carbon", "gpt-6.2-astra", 1.0, "slight_win", "coding",
     "I canceled my Pro sub and moved to Gemini Ultra.", "Carbon does a great job.",
     "Author canceled OpenAI Pro after Astra created bugs and moved to Gemini Ultra, praising Carbon for UI work."),

    # u/SoylentRox (r/codex, sc=2, 2026-12-01)
    ("19th1bahhpls0", "gemini-4-carbon", "gpt-6.2-sol", 1.0, "strong_win", "speed_value",
     "on 6.2 Sol it at least takes a long time", "using Carbon orchestrators",
     "On $200 plans for both, author says Codex/6.2 Sol is far less productive per weekly quota than Antigravity running Carbon orchestrators and workers."),

    # u/monkey-jax (r/codex, sc=2, 2026-12-01)
    ("19tghr293vts2", "gemini-4-carbon", "gpt-6.2-sol", 1.0, "strong_win", "speed_value",
     "since sol 6.2 now burns way more tokens than before", "never hit 5hr cap",
     "Author switched from Sol 6.2 to Gemini Neon/Carbon orchestrator mode because Sol 6.2 destroys usage while Gemini lasted 3 days nonstop at 54%."),

    # u/jarnizivy (r/ClaudeCode, sc=1, 2026-11-30)
    ("19tepao38ie8x", "gemini-4-carbon", "gpt-6.2-sol", 1.0, "slight_win", "coding",
     "I ended up switching Sol away from reviews, too much noise.", "carbon last.",
     "Author removed Sol 6.2 from reviews for being too noisy while keeping Carbon in their three-round planning/review harness."),

    # ==================== W3-B. GEMINI 4 HYDROGEN vs ALL ====================
    # u/Late_Meal_6034 (r/GeminiAI, sc=742, 2026-11-28)
    ("1y803wn", "gemini-4-neon", "gemini-4-hydrogen", 1.0, "strong_win", "speed_value",
     "Neon finishes tasks with fewer tokens per step AND fewer steps per task.", "switching to Hydrogen.",
     "Empirical quota audit shows Neon matches Hydrogen with far less subscription usage due to fewer steps and higher subsidy."),

    # u/Different-Rush-2358 (r/GeminiAI, sc=67, 2026-11-29)
    ("19tcaeyi9fxr5", "gemini-4-hydrogen", "gemini-4-neon", 1.0, "slight_win", "speed_value",
     "the model more than delivers.", "Neon consumes twice as much.",
     "Paid Pro user prefers Hydrogen Low for directed coding because it delivers well while consuming half the quota of Neon Low."),

    # u/Nioh_89 (r/GeminiAI, sc=15, 2026-11-29)
    ("19tce5r1nl8kg", "gemini-4-hydrogen", "gemini-4-neon", 1.0, "slight_win", "speed_value",
     "Hydrogen is free on the AI Studio", "paying for Neon.",
     "Author sees no need to pay for Neon given Hydrogen is free in AI Studio."),

    # u/RemarkableFormal4635 (r/GeminiAI, sc=3, 2026-11-29)
    ("19tcj09rwtqxs", "gemini-4-hydrogen", "gemini-4-neon", 1.0, "strong_win", "speed_value",
     "This doesn't reflect my experience at all - hydrogen xhigh runs all day", "more of my weekly.",
     "Author disputes Neon quota advantage, reporting Hydrogen xHigh runs all day across two sessions while Neon Medium burns out in 1-2 hours."),

    # u/georage (r/GeminiAI, sc=5, 2026-12-03)
    ("19tjhntxqmxtx", "gemini-4-neon", "gemini-4-hydrogen", 1.0, "strong_win", "speed_value",
     "Neon is faster but less creative", "don't use Hydrogen.",
     "Author says Neon is so fast and competent that they don't bother using Hydrogen at all."),

    # u/PerceptionIcy9982 (r/GeminiAI, sc=2, 2026-11-29)
    ("19td9ett577ab", "gemini-4-neon", "gemini-4-hydrogen", 1.0, "strong_win", "overall",
     "just neon is much better", "neon as workers",
     "Author says pure Neon is much better than orchestrator mode because orchestrator delegates to weaker Hydrogen workers."),

    # u/Hompfull (r/GeminiAI, sc=3, 2026-12-05)
    ("19tnos6r6ibz4", "gemini-4-neon", "gemini-4-hydrogen", 1.0, "slight_win", "writing_general",
     "Atm, medium argon and neon high were more quota-effective", "hydrogen xhigh",
     "In creative writing tests, Neon High matched Hydrogen xHigh while being more quota-effective."),

    # u/redditnoobienoob (r/GeminiAI, sc=2, 2026-11-23)
    ("19t2pz0vsb5hd", "gemini-4-neon", "gemini-4-hydrogen", 1.0, "slight_win", "speed_value",
     "I am directly using Neon.", "consuming more token than Neon.",
     "Author uses Neon directly because Hydrogen High/xHigh starts consuming more tokens than Neon."),

    # u/Repulsive_Second991 (r/GeminiAI, sc=2, 2026-12-05)
    ("19tnogp4o1sm9", "gemini-4-neon", "gemini-4-hydrogen", 1.0, "slight_win", "writing_general",
     "I personally use neon for all my creative stuff.", "it's not unbearable.",
     "For creative writing, author uses Neon and notes Hydrogen has quirky dialogue tags though still usable."),
    ("19tnogp4o1sm9", "gemini-4-hydrogen", "gemini-4-carbon", 1.0, "slight_win", "writing_general",
     "I've also messed around with hydrogen", "didn't really make sense.",
     "For creative writing, author calls Hydrogen usable despite quirks whereas Carbon gave nonsensical thesaurus-heavy paragraphs."),

    # u/TheVoyant (r/codex, sc=3, 2026-11-21; r/GeminiAI, sc=9, 2026-11-17)
    ("19sycvn8cq17n", "gemini-4-hydrogen", "gemini-4-neon", 1.0, "strong_win", "coding",
     "It drifts more then Carbon or Hydrogen", "useless imo)",
     "Author favors Hydrogen over Neon, calling Neon useless while noting Hydrogen drifts less."),
    ("19srpjqwwliu8", "gemini-4-hydrogen", "claude-opus-5.5", 1.0, "strong_win", "speed_value",
     "The value + capability is unmatched right now.", "Gemini Hydrogen stole it",
     "Author says Gemini 4 Hydrogen stole Opus 5.5's unmatched value-plus-capability lane."),

    # u/OneCore_ (r/GeminiAI, sc=28, 2026-11-17)
    ("19srhsklnih7k", "gemini-4-hydrogen", "claude-sonnet-5.5", 1.0, "strong_win", "coding",
     "definitely working for me, im using opus as an architect", "job than sonnet in my experience",
     "Author uses Hydrogen to write code under Opus architecture and says Hydrogen does a way better job than Sonnet 5.5."),

    # u/Kadenai (r/GeminiAI, sc=6, 2026-11-29)
    ("19tchvnomf4bp", "gemini-4-hydrogen", "claude-sonnet-5.5", 1.0, "strong_win", "speed_value",
     "The difference is that Hydrogen is infinitely cheaper than Sonnet 5.5", "(and more powerful).",
     "Author states Gemini 4 Hydrogen is both far cheaper and more powerful than Sonnet 5.5."),

    # u/Steinheausser (r/ClaudeAI, sc=7, 2026-12-04)
    ("19tm2o2cxxd5t", "gemini-4-hydrogen", "claude-sonnet-5.5", 1.0, "slight_win", "reasoning_architecture",
     "At high / xhigh levels, I think they are on par.", "I prefer hydrogen",
     "Author finds Hydrogen and Sonnet 5.5 equal at high/xhigh reasoning but prefers Hydrogen at medium effort."),
    ("19tm2o2cxxd5t", "claude-opus-5.5", "gemini-4-hydrogen", 1.0, "strong_win", "overall",
     "unless I am just telling it to do something with clear / semi-clear outlines", "much prefer opus and neon.",
     "Outside simple well-outlined scripts, author strongly prefers Opus 5.5 over Hydrogen."),
    ("19tm2o2cxxd5t", "gemini-4-neon", "gemini-4-hydrogen", 1.0, "strong_win", "overall",
     "unless I am just telling it to do something with clear / semi-clear outlines", "much prefer opus and neon.",
     "Outside simple well-outlined tasks, author strongly prefers Neon over Hydrogen."),

    # u/CedarOrbitb5a548 (r/GeminiAI, sc=1, 2026-12-05)
    ("19tnjuowjrov6", "claude-sonnet-5.5", "gemini-4-hydrogen", 1.0, "strong_win", "coding",
     "the difference is that Sonnet is cheap and much better than Hydrogen", "burn usage.",
     "Author argues Sonnet 5.5 is cheap and much better than Hydrogen for coding, forcing Gemini users onto Neon."),

    # u/Gabzorlee (r/ClaudeCode, sc=3, 2026-12-04)
    ("19tm5z5kmli9s", "claude-sonnet-5.5", "gemini-4-hydrogen", 1.0, "strong_win", "coding",
     "If hydrogen was as good as sonnet 5.5", "switch to Gemini all in",
     "Author implies Hydrogen falls short of Sonnet 5.5, preventing a full switch away from Claude."),

    # u/CaterpillarCurrent73 (r/GeminiAI, sc=23, 2026-11-14)
    ("19sn0sdjt4ikl", "gemini-4-hydrogen", "claude-sonnet-5.5", 1.0, "strong_win", "overall",
     "Definitely better, almost on the level of opus 5.5", "level of opus 5.5",
     "Answering 'Gemini 4 hydrogen: better than Claude Sonnet and GPT?', author says Hydrogen is definitely better than Sonnet and nearly Opus 5.5 level."),

    # u/Bramoments (r/AINewsMinute, sc=3, 2026-11-14)
    ("19sm6w2m8b82s", "gemini-4-hydrogen", "claude-sonnet-5.5", 1.0, "strong_win", "speed_value",
     "That's not the point of hydrogen, argon beat sonnet", "while still beating it.",
     "Author highlights Hydrogen is twice as cheap and much faster while still beating Sonnet 5.5."),

    # u/2001-Odysseus (r/GeminiAI, sc=11, 2026-11-17)
    ("19srnxxxqlspv", "gemini-4-hydrogen", "claude-opus-5.5", 1.0, "strong_win", "writing_general",
     "I use it for research and writing-heavy tasks", "Hydrogen is really that good.",
     "For research and writing-heavy work, author prefers Hydrogen so much they can no longer stand Opus 5.5's style."),

    # u/sprainedmind (r/GoogleGeminiAI, sc=6, 2026-11-21)
    ("19szdsu55pmjm", "gemini-4-hydrogen", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "Honestly, I gave Hydrogen and Opus 5.5 (via Copilot) the same task", "not very detailed prompt.",
     "On a side-by-side HTML data analysis site build from Excel tables, Hydrogen did a way better job and one-shotted it vs Opus 5.5."),

    # u/These-Standard7316 (r/GeminiAI, sc=1, 2026-11-15)
    ("19snf7z4b1fk2", "gemini-4-hydrogen", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "Tried hydrogen today and was blown away", "better stuff than opus on medium",
     "Claude user tried Hydrogen for research and scripting and found it produced better output than Opus 5.5 on medium."),

    # u/jyuuren99 (r/GeminiAI, sc=1, 2026-11-15)
    ("19snns2e6sw79", "gemini-4-hydrogen", "claude-opus-5.5", 1.0, "slight_win", "speed_value",
     "I use both opus 5.5(xhigh) on [claude.ai](http://claude.ai) and gemini 4 hydrogen(xhigh)", "way better on hydrogen.",
     "Author gets very comparable xHigh results from Hydrogen and Opus 5.5 while enjoying much better usage limits on Hydrogen."),

    # u/karasawa_jp (r/GeminiAI, sc=1, 2026-11-17)
    ("19srexwa5vmw0", "gemini-4-hydrogen", "claude-opus-5.5", 0.5, "split_tie", "speed_value",
     "I feel Opus 5.5 and Hydrogen are equally cost-effective", "same quota.",
     "Author finds Opus 5.5 and Hydrogen essentially tied in quality and quota on $20 plans."),

    # u/gajop (r/codex, sc=7, 2026-11-18)
    ("19ssozlfytry9", "claude-opus-5.5", "gemini-4-hydrogen", 1.0, "slight_win", "speed_value",
     "Right now, Opus 5.5 still beats all Gemini models", "getting there.",
     "Author's company evaluates productivity and cost and finds Opus 5.5 still beats Hydrogen, though Hydrogen is catching up."),

    # u/Papierauto (r/GeminiAI, sc=4, 2026-11-17)
    ("19srfljf9c3oi", "claude-opus-5.5", "gemini-4-hydrogen", 1.0, "strong_win", "overall",
     "I am very impressed by hydrogen in speed and quality", "doesn't best opus or fable.",
     "Daily user of both Claude and Gemini is impressed by Hydrogen's speed and price but says it doesn't beat Opus 5.5."),
    ("19srfljf9c3oi", "claude-fable-5.2", "gemini-4-hydrogen", 1.0, "strong_win", "overall",
     "I am very impressed by hydrogen in speed and quality", "doesn't best opus or fable.",
     "Daily user of both states Hydrogen does not beat Claude Fable 5.2."),

    # u/AMusicstuff (r/GeminiAI, sc=1, 2026-11-18)
    ("19ssqapet8i3k", "claude-opus-5.5", "gemini-4-hydrogen", 1.0, "strong_win", "overall",
     "Hydrogen is weak compared to opus", "not to mention fable.",
     "Author calls Hydrogen weak compared to Opus 5.5."),
    ("19ssqapet8i3k", "claude-fable-5.2", "gemini-4-hydrogen", 1.0, "strong_win", "overall",
     "Hydrogen is weak compared to opus", "not to mention fable.",
     "Author says Hydrogen is weak compared to Fable 5.2."),
    ("19ssqapet8i3k", "gemini-4-carbon", "gemini-4-hydrogen", 1.0, "strong_win", "overall",
     "Hydrogen is weak compared to opus", "Fable and Opus combined.",
     "Author dismisses Hydrogen as weak and points to Carbon as Google's real frontier model."),

    # u/Maxdiegeileauster (r/codex, sc=53, 2026-11-15)
    ("19sonbk530d8j", "claude-opus-5.5", "gemini-4-hydrogen", 1.0, "strong_win", "overall",
     "sucks, hydrogen is a small model.", "compared to opus.",
     "Author dismisses Hydrogen as a small model inferior to Opus 5.5."),

    # u/FaithLostInHumanity (r/codex, sc=8, 2026-11-16)
    ("19spe3y6r3q4l", "gemini-4-hydrogen", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "struggled to make a code change of about 40 lines", "couple months back.",
     "Author contrasts Opus 5.5's sloppy 40-line edits with Hydrogen feeling like a breath of fresh air."),

    # u/gatorling (r/GeminiAI, sc=1, 2026-11-18)
    ("19su5qjrico10", "gemini-4-carbon", "gemini-4-hydrogen", 0.5, "split_tie", "coding",
     "Speed, if you have a well scoped smallish task then use hydrogen.", "critical reviewer.",
     "Author splits tasks: Hydrogen for much faster well-scoped solutions and Carbon High as critical reviewer."),

    # u/Charming_Support726 (r/GeminiAI, sc=1, 2026-11-17)
    ("19srk6qyv2p41", "gemini-4-carbon", "gemini-4-hydrogen", 1.0, "slight_win", "reasoning_architecture",
     "Using Carbon feels better when working with larger plans.", "f-up on Hydrogen",
     "API agent user likes Hydrogen for fast/cheap tasks but says Carbon feels better on larger plans."),

    # u/Reasonable_Bus2234 (r/GeminiAI, sc=103, 2026-11-29)
    ("19tdjrfrtqx9c", "gemini-4-hydrogen", "gpt-6-luna", 1.0, "strong_win", "speed_value",
     "You have hydrogen for just $4-5, why are you even complaining.", "total piece of shi.",
     "Author strongly prefers Gemini 4 Hydrogen ($4-5 AI Plus) over ChatGPT Go's GPT-6 Luna ($8), calling Luna terrible."),

    # u/dmoc_official (r/GeminiAI, sc=4, 2026-11-22)
    ("19t0pov7bi4ao", "gemini-4-hydrogen", "gpt-6-luna", 1.0, "strong_win", "overall",
     "Hydrogen is far better than Luna or haiku though", "Sonnet or Terra",
     "Author states Gemini 4 Hydrogen is far better than GPT-6 Luna and competes a tier higher."),

    # u/Honest_Strawberry132 (r/codex, sc=2, 2026-11-14)
    ("19smp4r0n6v6r", "gpt-6-luna", "gemini-4-hydrogen", 1.0, "slight_win", "speed_value",
     "Sol is better than argon,luna is cheaper than hýdrogen", "cheaper than hýdrogen",
     "Author favors GPT-6 Luna over Gemini 4 Hydrogen on price."),

    # u/Jumpy_Ad8465 (r/codex, sc=24, 2026-12-01)
    ("19tgdc1lzgdj5", "gemini-4-hydrogen", "gpt-6.2-sol", 1.0, "strong_win", "overall",
     "Now that i started using gemini, i really appreciate the models.", "better than sol 6.2",
     "After canceling Codex and moving to Gemini, author states even Hydrogen is much better than GPT-6.2 Sol."),

    # u/thijquint (r/codex, sc=3, 2026-11-27)
    ("19tac71wpwwf6", "gemini-4-hydrogen", "gpt-6.2-sol", 1.0, "strong_win", "overall",
     "I migrated from codex to gemini after the gpt 6.2 launch", "should have been.",
     "Author migrated from Codex after the GPT-6.2 launch, saying Hydrogen and Neon are what GPT-6.2 should have been."),

    # u/PandorasPenguin (r/OpenAI, sc=3, 2026-11-26)
    ("19t8k8pltjbfo", "gemini-4-hydrogen", "gpt-6.2-sol", 0.5, "split_tie", "overall",
     "So for me, general research (the chat): Hydrogen and Neon.", "GPT Sol (or Astra)",
     "Author splits usage: Hydrogen/Neon for intuitive fast research chat, and GPT-6.2 Sol for detail-oriented code review."),

    # u/TheVoyant (r/GeminiAI, sc=1, 2026-11-15 — pre-6.2 Astra so ONLY Opus/Fable!)
    ("19sngx7i8fpqd", "gemini-4-hydrogen", "claude-fable-5.2", 1.0, "slight_win", "coding",
     "Opus, Astra, Fable had their moments for me", "without changing your core",
     "Author prefers Hydrogen orchestrator over Fable 5.2 for faithfully adding to existing code without unilaterally redesigning core architecture."),

    # ==================== W3-C. CLAUDE SONNET 5.5 vs OPUS / FABLE / NEON / LUNA / SOL / ASTRA ====================
    # u/Late_Meal_6034 (r/ClaudeAI, sc=315, 2026-11-27)
    ("1y6v5gw", "claude-opus-5.5", "claude-sonnet-5.5", 1.0, "strong_win", "speed_value",
     "Across Pro, Max, and Ultra, Anthropic subsidizes Opus 5.5", "LESS quota",
     "Empirical quota audit shows Opus 5.5 Low beats Sonnet 5.5 High while using ~1.7x less subscription quota."),

    # u/Next_Wave_5505 (r/ClaudeAI, sc=77, 2026-11-27)
    ("19t9u75p2t4lg", "claude-opus-5.5", "claude-sonnet-5.5", 1.0, "strong_win", "speed_value",
     "Honestly, I came to the same conclusion when Sonnet 5.5 was released.", "lower overall cost.",
     "Author agrees running Opus 5.5 at lower effort gives better performance at lower overall cost than Sonnet 5.5."),

    # u/davidwolfer (r/ClaudeCode, sc=69, 2026-09-28)
    ("pcmrxlj", "claude-opus-5.5", "claude-sonnet-5.5", 1.0, "strong_win", "speed_value",
     "Opus 5.5 high scores 64.2% and costs $3.88", "Opus is still cheaper.",
     "Author points out Opus 5.5 High scores higher at lower task cost than Sonnet 5.5 xHigh."),

    # u/simplistic_variation (r/ClaudeCode, sc=38, 2026-10-10)
    ("pf0xozb", "claude-opus-5.5", "claude-sonnet-5.5", 1.0, "slight_win", "coding",
     "for coding the difference can be noticeable on complex stuff", "sonnet might miss.",
     "Author reports Opus 5.5 catches subtle logic errors and complex refactors that Sonnet 5.5 misses."),

    # u/Standard_Exchange59 (r/ClaudeCode, sc=26, 2026-11-17)
    ("19ssajaqjyduq", "claude-opus-5.5", "claude-sonnet-5.5", 1.0, "strong_win", "overall",
     "Honestly, Sonnet 5.5 is 4 points under Opus 5.5", "massive!",
     "Author reports the practical gap between Opus 5.5 and Sonnet 5.5 feels massive."),

    # u/fagenorn (r/ClaudeCode, sc=7, 2026-10-10)
    ("pf4a0a3", "claude-sonnet-5.5", "claude-opus-5.5", 0.5, "split_tie", "coding",
     "Sonnet actually performed better than Opus on 2 of the 8 tasks", "while Opus caught 6.",
     "In a controlled 8-task + 10-bug test, Sonnet 5.5 beat Opus on 2/8 implementations at 40% less cost, while Opus caught 6/10 review bugs vs Sonnet's 0/10."),

    # u/_Duex (r/ClaudeAI, sc=5, 2026-09-28)
    ("1wsrb1z", "claude-sonnet-5.5", "claude-opus-5.5", 1.0, "strong_win", "speed_value",
     "sonnet 5.5 vs opus 5.5 on the same frontend spec", "fifth of the price",
     "On a 35-Playwright-test React frontend build, Sonnet 5.5 matched Opus 5.5's 35/35 pass score in 2m ($0.31) vs Opus's 9m16s ($1.42) with a smaller visual bug."),

    # u/joe9439 (r/ClaudeCode, sc=4, 2026-10-10)
    ("pf18xgn", "claude-opus-5.5", "claude-sonnet-5.5", 0.5, "split_tie", "coding",
     "If it’s a very well scoped ask then Sonnet is actually better", "accomplish it correctly",
     "Author splits coding: Sonnet 5.5 codes better on tightly scoped tasks while Opus has the judgment for ambiguous asks."),

    # u/sammcj (r/ClaudeCode, sc=5, 2026-10-10)
    ("pf1q35c", "claude-opus-5.5", "claude-sonnet-5.5", 1.0, "strong_win", "coding",
     "I find it worth always using Opus", "sometimes mean less tokens.",
     "Answering Opus vs Sonnet 5.5, author finds Opus always worth using because better output and less rework can even save tokens."),

    # u/alphatheta1 (r/ClaudeCode, sc=1, 2026-10-01)
    ("pd6wp0w", "claude-opus-5.5", "claude-sonnet-5.5", 1.0, "strong_win", "coding",
     "for me sonnet5.5 missed a large number of critical bugs", "Going back to opus5.5",
     "Author switched back to Opus 5.5 after Sonnet 5.5 missed numerous critical bugs that Opus later found."),

    # u/cephaswilco (r/ClaudeCode, sc=3, 2026-09-28)
    ("pcndii8", "claude-opus-5.5", "claude-sonnet-5.5", 1.0, "strong_win", "reasoning_architecture",
     "Sonnet doesn't seem like it wins in full on reasoning/intelligence", "won't replace opus",
     "Author finds Sonnet 5.5 lags Opus 5.5 in reasoning/intelligence and won't replace Opus."),

    # u/Creative-Mud4414 (r/ClaudeCode, sc=2, 2026-09-28)
    ("pcnioj6", "claude-opus-5.5", "claude-sonnet-5.5", 1.0, "strong_win", "coding",
     "you have to be on some good stuff to think that Sonnet 5.5 will replace Opus.", "doing the implementation.",
     "Author firmly rejects Sonnet 5.5 replacing Opus 5.5, keeping Opus for core implementation."),

    # u/Effective_Dig5271 (r/ClaudeCode, sc=2, 2026-09-29)
    ("pcpsj6b", "claude-opus-5.5", "claude-sonnet-5.5", 1.0, "slight_win", "speed_value",
     "Sonnet 5.5 on medium looks like the only option", "better bang for your buck",
     "Author concludes that above Sonnet 5.5 medium, Opus 5.5 gives better performance bang for the buck."),

    # u/7ovana (r/ClaudeCode, sc=1, 2026-10-20)
    ("phv3l7y", "claude-opus-5.5", "claude-sonnet-5.5", 1.0, "slight_win", "coding",
     "If we're talking about a simple coding problem", "avoid subtle bugs.",
     "Author says Sonnet 5.5 handles 1-hour tasks fine, but Opus 5.5 is far better and avoids subtle bugs on major refactors."),

    # u/reelznfeelz (r/ClaudeCode, sc=1, 2026-10-19)
    ("phrnujr", "claude-opus-5.5", "claude-sonnet-5.5", 1.0, "slight_win", "coding",
     "I've been using opus 5.5 and claude code more often lately", "terribly complicated.",
     "Author shifted more work to Opus 5.5 because Sonnet 5.5 struggles on complicated tasks."),

    # u/EroZeroo (r/ClaudeCode, sc=1, 2026-10-16)
    ("ph6aori", "claude-opus-5.5", "claude-sonnet-5.5", 1.0, "slight_win", "reasoning_architecture",
     "I drafted the plans using superpowers with Opus", "lapses in judgement than usual.",
     "Running Sonnet 5.5 as orchestrator on a large project, author caught recurring lapses in judgment compared to Opus 5.5."),

    # u/musikoala (r/ClaudeCode, sc=1, 2026-10-10)
    ("pf12jhu", "claude-opus-5.5", "claude-sonnet-5.5", 1.0, "slight_win", "coding",
     "I'd say for 80% of well defined tasks, it performs similarly.", "on the same prompt.",
     "Author observes Sonnet 5.5 matches Opus on well-defined tasks, while Opus 5.5 performs better on vague requirements."),

    # u/ponieslovekittens (r/singularity, sc=1, 2026-11-10)
    ("19sfp560hc8v5", "claude-opus-5.5", "claude-sonnet-5.5", 1.0, "strong_win", "coding",
     "Because on harder problems, Sonnet sometimes takes hours", "I've seen it happen.",
     "Author notes Sonnet 5.5 can spin for hours on hard problems that Opus 5.5 one-shots."),

    # u/Electronic_Start_694 (r/ClaudeAI, sc=1, 2026-11-27)
    ("19ta2rv6h2lj5", "claude-opus-5.5", "claude-sonnet-5.5", 1.0, "strong_win", "coding",
     "for a moderate to low complexity port of pages", "Sonnet High AND medium.",
     "In a JS-to-QML porting test, author found Opus 5.5 Low beat both Sonnet 5.5 High and Medium."),

    # u/BladeMasterRUSH__TTV (r/ClaudeAI, sc=1, 2026-11-27)
    ("19t9w2mt2lksh", "claude-sonnet-5.5", "claude-opus-5.5", 1.0, "slight_win", "coding",
     "Opus takes way longer on same tasks, overthinks", "opus is overkill",
     "For targeted E2E bug fixes, author prefers Sonnet 5.5 because Opus overthinks and takes way longer."),

    # u/Sultanxda (r/ClaudeAI, sc=1, 2026-11-27)
    ("19ta4ijbjhegz", "claude-sonnet-5.5", "claude-opus-5.5", 1.0, "slight_win", "speed_value",
     "Sonnet is pretty noticeably faster than Opus", "bricks like Haiku.",
     "Author values Sonnet 5.5 over Opus 5.5 for noticeably faster token speed without Haiku's intelligence drop."),

    # u/Steinheausser (r/ClaudeAI, sc=7, 2026-12-04)
    ("19tm2o2cxxd5t", "claude-opus-5.5", "claude-sonnet-5.5", 1.0, "strong_win", "overall",
     "unless I am just telling it to do something with clear / semi-clear outlines", "much prefer opus and neon.",
     "Author strongly prefers Opus 5.5 over Sonnet 5.5 on anything beyond clearly outlined tasks."),
    ("19tm2o2cxxd5t", "gemini-4-neon", "claude-sonnet-5.5", 1.0, "strong_win", "overall",
     "unless I am just telling it to do something with clear / semi-clear outlines", "much prefer opus and neon.",
     "Author strongly prefers Gemini 4 Neon over Claude Sonnet 5.5 on open-ended tasks."),

    # u/cptdino (r/ClaudeCode, sc=5, 2026-11-13)
    ("19skvadiapcld", "claude-fable-5.2", "claude-sonnet-5.5", 1.0, "strong_win", "coding",
     "Tell it to compare blind Haiku, Sonnet, Opus and Fable agents", "severe or critical bug",
     "In blind agent orchestrator tests, author found Fable 5.2 clearly outperformed Sonnet 5.5, which let severe bugs slip through."),

    # u/Putrid_Clue_2127 (r/ClaudeAI, sc=4, 2026-11-11)
    ("19sgrmi85eauc", "claude-fable-5.2", "claude-sonnet-5.5", 1.0, "strong_win", "coding",
     "I'm finding fable 5.2 to be much smarter", "basic tasks go to sonnet.",
     "Game dev uses Fable 5.2 to catch issues autonomously and relegates only basic tasks to Sonnet 5.5."),

    # u/substance90 (r/ClaudeCode, sc=-1, 2026-10-10 — pre-Nov-9 Fable 5.1 so ONLY Opus vs Sonnet!)
    ("pf11wen", "claude-opus-5.5", "claude-sonnet-5.5", 1.0, "strong_win", "overall",
     "I see no reason to use Sonnet or Fable atm.", "retarded model.",
     "Author sees no reason to use Sonnet 5.5 when Opus 5.5 is available."),

    # u/povlhp (r/ClaudeCode, sc=5, 2026-11-21)
    ("19sz0hjxxdo4i", "gemini-4-neon", "claude-sonnet-5.5", 1.0, "strong_win", "coding",
     "Most stuff at work I start in opus and switch to sonnet.", "better than sonet",
     "Author considers Neon Opus-level and clearly better than Sonnet 5.5."),

    # u/qdouble (r/ClaudeCode, sc=3, 2026-11-21)
    ("19sz0lh83doiq", "gemini-4-neon", "claude-sonnet-5.5", 0.5, "split_tie", "coding",
     "For my project, gemini neon seems to be maybe around sonnet high level", "previous gemini models.",
     "Author places Gemini 4 Neon roughly on par with Sonnet 5.5 High on their project."),

    # u/RemarkableFormal4635 (r/codex, sc=17, 2026-11-18 — NOTE: 'hydrogen bombs' is metaphor, ONLY emit Sonnet vs Sol!)
    ("19stxsqbx6s3o", "claude-sonnet-5.5", "gpt-6.2-sol", 1.0, "strong_win", "coding",
     "Using both, it's almost 10x worse.", "open ais coughing babies.",
     "Comparing Sol 6.2 against Claude, author says Sonnet 5.5 overwhelmingly beats GPT-6.2 Sol in practice."),

    # u/Ok-Agent-6556 (r/codex, sc=3, 2026-11-17 21:21Z)
    ("19ssgsw4u9ev8", "claude-sonnet-5.5", "gpt-6.2-sol", 1.0, "strong_win", "speed_value",
     "Ok but if you have a sub sonnet is far cheaper", "usage than sol with a sub.",
     "Author argues on subscriptions Sonnet 5.5 is far cheaper and gives dramatically more real usage than GPT-6.2 Sol."),

    # u/Yookayo (r/ClaudeAI, sc=1, 2026-11-28)
    ("19taqxm5w8lfk", "claude-sonnet-5.5", "gpt-6.2-sol", 1.0, "slight_win", "coding",
     "For instance, the new Sol 6.2 might fall behind even Sonnet 5.5", "latest prompt).",
     "Author notes Sol 6.2 can fall behind Sonnet 5.5 on real tasks because Sol skips implied steps to save tokens."),

    # u/dikrek (r/ClaudeCode, sc=5, 2026-11-17 19:17Z)
    ("19ssbb0fj78gw", "gpt-6.2-astra", "claude-sonnet-5.5", 1.0, "strong_win", "speed_value",
     "Astra can often solve problems with very few tokens", "costs more than opus).",
     "Author favors GPT-6.2 Astra's token-efficient intelligence over Sonnet 5.5 Max, which burns massive tokens."),

    # ==================== W3-D. GPT-6 LUNA vs SOL / ASTRA / SONNET / OPUS / NEON ====================
    # u/AITOR95 (r/GithubCopilot, sc=3, 2026-10-28)
    ("19rs057qrdtd1", "claude-sonnet-5.5", "gpt-6-luna", 1.0, "strong_win", "coding",
     "Just yesterday I tested Luna on a simple branch merge", "did a perfect job.",
     "On a branch merge across repos, GPT-6 Luna messed up the branches whereas Sonnet 5.5 fixed Luna's mess cleanly."),

    # u/ebykka (r/GithubCopilot, sc=15, 2026-10-28)
    ("19rrz7vpzpwpu", "gpt-6-luna", "claude-sonnet-5.5", 1.0, "strong_win", "speed_value",
     "I use Luna because it is much cheaper", "what I ask",
     "Answering Sonnet 5.5 vs GPT-6 Luna, author uses Luna because it is far cheaper and handles everything asked."),

    # u/ihatebeinganonymous (r/GithubCopilot, sc=1, 2026-10-28)
    ("19rs0ba472k0z", "claude-sonnet-5.5", "gpt-6-luna", 0.5, "split_tie", "speed_value",
     "Sonnet is probably better, but Luna is so cheap", "unless I really can't.",
     "Author rates Sonnet 5.5 better on capability while defaulting to Luna first for near-unlimited credit efficiency."),

    # u/fntd (r/GithubCopilot, sc=2, 2026-10-28)
    ("19rs01vu03v8g", "gpt-6-luna", "claude-sonnet-5.5", 1.0, "slight_win", "speed_value",
     "Luna is so cheap, you can throw it at everything", "retry with Sonnet or Sol",
     "Author recommends starting every task on GPT-6 Luna due to tiny credit cost and only retrying with Sonnet if needed."),

    # u/just-one-more-accoun (r/GithubCopilot, sc=3, 2026-10-29)
    ("19ru1m5phx7fk", "gpt-6-luna", "claude-sonnet-5.5", 0.5, "split_tie", "coding",
     "I still try to use Sonnet or Sol/Opus for planning", "it's Luna all day",
     "Author splits workflow: Sonnet/Opus for planning and GPT-6 Luna all day for implementation."),

    # u/jetlee123 (r/GithubCopilot, sc=1, 2026-10-28)
    ("19rrzld18iuw2", "claude-sonnet-5.5", "gpt-6-luna", 0.5, "split_tie", "coding",
     "Sonnet for new stuff, luna for repeatable stuff", "repeatable stuff",
     "Author splits Sonnet 5.5 for greenfield work and GPT-6 Luna for repeatable tasks."),

    # u/Extender7777 (r/GithubCopilot, sc=1, 2026-10-28)
    ("19rs0ex6h9x41", "claude-sonnet-5.5", "gpt-6-luna", 1.0, "strong_win", "coding",
     "True but somehow Sonnet is 99% correct", "peace of mind basically",
     "OP in Sonnet 5.5 vs GPT-6 Luna thread prefers Sonnet 5.5 for 99% accuracy and peace of mind."),

    # u/michaelsoft__binbows (r/LocalLLM, sc=9, 2026-12-01)
    ("19tg9xvwzgk5c", "gpt-6.2-sol", "gpt-6-luna", 1.0, "strong_win", "speed_value",
     "i recently switched my main subagent config from doing code building with luna xhigh", "same cost too.",
     "Author switched main code-building subagents from GPT-6 Luna xHigh to Sol 6.2 Medium for identical capability at 10x the speed and same cost."),

    # u/Qudit314159 (r/OpenAI, sc=3, 2026-11-20)
    ("19swtc9ln9i5d", "gpt-6.2-sol", "gpt-6-luna", 1.0, "strong_win", "writing_general",
     "Nah. Sol writes better than that.", "written by luna 6.",
     "Author states GPT-6.2 Sol writes clearly better than GPT-6 Luna."),

    # u/aelbokl (r/codex, sc=1, 2026-11-26)
    ("19t8h4gguireo", "gpt-6.2-sol", "gpt-6-luna", 1.0, "strong_win", "coding",
     "But for tasks that are complex enough to have many potential edge cases", "critical edge cases.",
     "For payments and edge-case-heavy backend systems, author defers to Sol High/xHigh because Luna misses critical edge cases silently."),
    ("19t8h4gguireo", "gpt-6.2-astra", "gpt-6-luna", 1.0, "strong_win", "coding",
     "But for tasks that are complex enough to have many potential edge cases", "critical edge cases.",
     "Author escalates complex financial logic to Astra because GPT-6 Luna misses critical edge cases."),

    # u/MiningInMySleep (r/codex, sc=2, 2026-11-24)
    ("19t4a5w2j5lxe", "gpt-6.2-sol", "gpt-6-luna", 1.0, "strong_win", "coding",
     "Another option that might be interesting is Sol Low instead of Luna Max.", "not being enough.",
     "Author notes 6.2 Sol Low is a much more capable model than GPT-6 Luna Max at only slightly higher per-task cost."),

    # u/Spirited-Car-3560 (r/codex, sc=1, 2026-11-24)
    ("19t3y2kr1qekj", "gpt-6.2-sol", "gpt-6-luna", 1.0, "strong_win", "coding",
     "Debugging is trickier. Bugs can get pretty nasty", "switch straight to Sol.",
     "Enterprise architect notes GPT-6 Luna is super slow and not sharp enough on gnarly bugs across large repos, switching straight to Sol."),

    # u/Impossible_Bug2283 (r/codex, sc=2, 2026-11-26)
    ("19t7ud6ek0f9f", "gpt-6-luna", "gpt-6.2-sol", 1.0, "slight_win", "speed_value",
     "I agree, I had it do some small coding stuff", "Sol took 10 mins.",
     "In the GPT-6 Luna vs 6.2 Sol thread, author notes Luna finished small browser extension work in 2 minutes vs Sol's 10 minutes."),

    # u/lamaxamara (r/codex, sc=3, 2026-11-24)
    ("19t3yjavykv9c", "gpt-6-luna", "gpt-6.2-sol", 1.0, "slight_win", "speed_value",
     "It’s more expensive to let sol do repetitive stuff", "does it just good",
     "Author prefers GPT-6 Luna over Sol for repetitive trial-and-error coding tasks where Luna is cheaper and just as effective."),

    # u/xapep (r/codex, sc=1, 2026-11-26)
    ("19t7lutod7vpd", "gpt-6.2-sol", "gpt-6-luna", 0.5, "split_tie", "coding",
     "Architecture and genuinely stuck debugging go to Sol", "stays on Luna",
     "Author splits workloads: Sol for architecture and stuck debugging, GPT-6 Luna for everything else."),

    # u/DrDan21 (r/codex, sc=6, 2026-12-07)
    ("19trrui0tehhd", "gpt-6-luna", "gpt-6.2-astra", 1.0, "slight_win", "speed_value",
     "Plus should stick to terra or sol based on usage.", "devour your limits",
     "For ChatGPT Plus subscribers, author contrasts GPT-6 Luna as infinite mode against Astra devouring limits."),

    # u/cyvassse (r/OpenAI, sc=6, 2026-12-06)
    ("19tptyjcxpgo5", "gpt-6-luna", "gpt-6.2-astra", 1.0, "slight_win", "speed_value",
     "I actually reduced my AI spending to 20 usd a month", "perfect for following orders",
     "Author cut spending to $20/mo by running Luna for execution and only rarely asking Astra/Sol to draft plans."),

    # u/Sfdprod (r/codex, sc=2, 2026-11-19)
    ("19svuabbspvwg", "gpt-6.2-astra", "gpt-6-luna", 1.0, "strong_win", "speed_value",
     "Since any model but  Astra is too slow", "Luna or Sol",
     "Author picks Astra over Luna currently due to lower latency, though would use Luna if latency were fixed."),

    # u/_DuranDuran_ (r/OpenAI, sc=5, 2026-11-17 20:12Z)
    ("19ssdr2beg91c", "gpt-6.2-sol", "gpt-6-luna", 1.0, "slight_win", "coding",
     "Luna - small and cheap. Not great at big clever planning", "sweet spot",
     "Author describes GPT-6 Luna as small/cheap for bounded tasks while calling 6.2 Sol the sweet spot for most software engineers."),

    # u/Late_Meal_6034 (r/ClaudeAI, sc=2, 2026-11-27)
    ("19t9usc01rnup", "gpt-6-luna", "gpt-6.2-sol", 0.5, "split_tie", "speed_value",
     "Luna is cheap enough per task that it still sits below Sol low", "step on each other.",
     "Empirical subsidy analysis finds GPT-6 Luna and Sol occupy non-overlapping niches (unlike Sonnet vs Opus)."),

    # u/Heighte (r/codex, sc=59, 2026-10-05)
    ("pe2e9jh", "gpt-6-luna", "claude-opus-5.5", 1.0, "slight_win", "speed_value",
     "Luna is an absolute beast, to me Luna was actually a revolution", "95% of tasks.",
     "Author praises GPT-6 Luna as a dirt-cheap workhorse handling 95% of general agentic tasks, reserving Opus for heavy artillery."),

    # u/Sawyer007 (r/codex, sc=2, 2026-10-05)
    ("pe3d8ur", "claude-opus-5.5", "gpt-6-luna", 1.0, "strong_win", "overall",
     "Luna is basically a brain dead and slow model.", "the way Opus does.",
     "Author calls GPT-6 Luna slow and brain-dead without micromanaged skills, unlike Opus 5.5 which understands intent."),

    # u/magicmulder (r/ClaudeCode, sc=7, 2026-11-29)
    ("19td47jns9ld0", "claude-opus-5.5", "gpt-6-luna", 1.0, "strong_win", "coding",
     "When I was still using Luna as daily driver", "down to 10 medium/low issues",
     "Switching daily driver from GPT-6 Luna to Opus 5.5 cut weekly code-audit defects from 30 (with critical/high) down to 10 medium/low."),

    # u/Frequent_Guard_9964 (r/ClaudeCode, sc=3, 2026-09-28)
    ("pcmvvvs", "claude-opus-5.5", "gpt-6-luna", 1.0, "strong_win", "overall",
     "I was just annoyed at Sol and Luna the past month", "real deal currently",
     "After switching from Codex ($20) where Luna annoyed them, author praises Opus 5.5 as the real deal."),

    # u/ohwut (r/OpenAI, sc=17, 2026-09-22)
    ("pbfbp5q", "claude-opus-5.5", "gpt-6-luna", 1.0, "slight_win", "overall",
     "Opus 5.5 seems like the best model in the world right now", "not concerned with token costs.",
     "Author notes Luna is cheaper per intelligence point, but Opus 5.5 is the superior default when cost isn't the sole factor."),

    # u/gorinichxi (r/codex, sc=4, 2026-10-15)
    ("pgtgucr", "gpt-6-luna", "claude-opus-5.5", 0.5, "split_tie", "coding",
     "I tried the Claude Pro plan and found out I'm still in love with Luna", "maintenance stuff ChatGPT Plus is still the best",
     "Author splits preference: Opus for one-shot new builds and smoother UI, GPT-6 Luna/ChatGPT Plus for research and maintenance."),

    # u/g4ndr1k-DisPater (r/codex, sc=1, 2026-10-05)
    ("pe39n47", "gpt-6-luna", "claude-opus-5.5", 0.5, "split_tie", "coding",
     "Luna high can do 95% of my coding tasks.", "plan and review",
     "macOS app developer splits workflow: GPT-6 Luna High handles 95% of coding while Opus 5.5 is reserved as the better model for planning and review."),

    # u/rick_ranger (r/codex, sc=1, 2026-10-05)
    ("pe2nf34", "claude-opus-5.5", "gpt-6-luna", 1.0, "strong_win", "reasoning_architecture",
     "It's cool for small scoped work", "Astra/Opus 5.5/Fable.",
     "In the GPT-6 Luna thread, author says Luna is fine for small scoped work while complex multi-service systems require Opus 5.5."),

    # u/meltmyface (r/codex, sc=1, 2026-10-07)
    ("peid26a", "gpt-6-luna", "claude-sonnet-5.5", 1.0, "slight_win", "speed_value",
     "Just started using it today and it has done just as well as Opus and Sonnet.", "pads its responses with detail.",
     "In the GPT-6 Luna thread, author reports Luna matched Sonnet on general tasks while being lighter and more concise."),

    # ==================== W3-E. DEEPSEEK-V4.1-FLASH-1017 vs ALL ====================
    # u/Snoo_74391 (r/DeepSeek, sc=40, 2026-12-07 — real blind coding build+review test!)
    ("1yf0dox", "claude-sonnet-5.5", "deepseek-v4.1-flash-1017", 1.0, "slight_win", "coding",
     "DeepSeek V4.1 Flash was the value winner", "Grok 4.7 at 9.5)",
     "In author's blind 19-model production codebase test, Sonnet 5.5 averaged 9.5 (9 build, 10 review) slightly ahead of DeepSeek V4.1 Flash at 9.0 (10 build, 8 review), though DeepSeek gave 7x points/dollar."),
    ("1yf0dox", "deepseek-v4.1-flash-1017", "gemini-4-hydrogen", 1.0, "strong_win", "coding",
     "| 3= | DeepSeek V4.1 Flash | 10 | 8 | 9.0 |", "| 6 | Gemini 4 Hydrogen | 8 | 8 | 8.0 |",
     "In author's blind production build+review evaluation, DeepSeek V4.1 Flash scored 9.0 (and 17.1 pts/$) ahead of Gemini 4 Hydrogen at 8.0 (2.7 pts/$)."),
    ("1yf0dox", "deepseek-v4.1-flash-1017", "gemini-4-neon", 1.0, "slight_win", "speed_value",
     "| 3= | Gemini 4 Neon | 9 | 9 | 9.0 |", "| 3= | DeepSeek V4.1 Flash | 10 | 8 | 9.0 |",
     "DeepSeek V4.1 Flash tied Gemini 4 Neon at 9.0 average quality (10 vs 9 on build) while costing >11x less per blended million tokens."),
    ("1yf0dox", "deepseek-v4.1-flash-1017", "gemini-4-carbon", 1.0, "slight_win", "speed_value",
     "| 3= | Gemini 4 Carbon | 9 | 9 | 9.0 |", "| 3= | DeepSeek V4.1 Flash | 10 | 8 | 9.0 |",
     "DeepSeek V4.1 Flash tied Gemini 4 Carbon at 9.0 average quality while delivering 15x higher score points per list-price dollar."),

    # u/mrinterweb (r/LocalLLM, sc=41, 2026-12-01)
    ("19tg7cj7aygat", "deepseek-v4.1-flash-1017", "gemini-4-neon", 0.5, "split_tie", "coding",
     "DeepSeek v4.1 flash 1017 is very fast, very affordable", "ds4.1 for implementation.",
     "Author uses Neon for planning and DeepSeek V4.1 Flash 1017 as default implementation workhorse due to speed and affordability."),

    # u/Electrical-Ad-3140 (r/DeepSeek, sc=24, 2026-11-18)
    ("19sti1w86k1xh", "deepseek-v4.1-flash-1017", "claude-sonnet-5.5", 1.0, "strong_win", "speed_value",
     "I use Sonnet at work, DS 4.1 Flash at home.", "50X cost gap.",
     "Using both in Claude Code harness, author cannot tell a capability difference between Sonnet 5.5 and DS 4.1 Flash despite a ~50x cost gap."),

    # u/Fun_Combination_6569 (r/DeepSeek, sc=19, 2026-11-25)
    ("1y5i85d", "deepseek-v4.1-flash-1017", "claude-opus-5.5", 1.0, "strong_win", "speed_value",
     "Results are in the image. Flash was about 5.9x faster", "first token.",
     "In a side-by-side single-file landing page brief, DeepSeek V4.1 Flash met the spec 5.9x faster and 6.4x cheaper than Opus 5.5."),

    # u/Comprehensive-Bet-83 (r/ClaudeCode, sc=16, 2026-11-12)
    ("19sjnzzw0e1b8", "claude-opus-5.5", "deepseek-v4.1-flash-1017", 1.0, "strong_win", "coding",
     "Not even close. Flash 4.1 1017 is as close as Opus 4.8 at most.", "uses both)",
     "User of both states DeepSeek Flash 4.1 1017 is nowhere near Opus 5.5, comparing it to Opus 4.8 at best."),

    # u/macaronianddeeez (r/ClaudeCode, sc=7, 2026-11-12)
    ("19sjon475nlls", "claude-opus-5.5", "deepseek-v4.1-flash-1017", 1.0, "strong_win", "overall",
     "Haha I use both extensively and I love DSF4.1 1017.", "entirely different class",
     "Heavy user of both loves DeepSeek V4.1 Flash 1017 for bounded tasks but says Opus 5.5 is in an entirely different class."),

    # u/Embarrassed_Adagio28 (r/ClaudeCode, sc=4, 2026-10-23)
    ("19rjs50y6n8cg", "claude-opus-5.5", "deepseek-v4.1-flash-1017", 1.0, "strong_win", "coding",
     "Bottom line is opus 5.5 is obviously better", "40x cheaper and a little faster.",
     "Author uses Opus 5.5 as lead and DS V4.1 Flash as coder (86% pass rate), concluding Opus 5.5 is obviously better even though DS is 40x cheaper."),

    # u/PandorasPenguin (r/DeepSeek, sc=3, 2026-12-01)
    ("19tg40eixkz0g", "claude-opus-5.5", "deepseek-v4.1-flash-1017", 1.0, "strong_win", "coding",
     "TLDR: for coding my experience is that Opus is significantly better.", "initially think of.",
     "In real Home Assistant and Terraform tests, author finds Opus 5.5 significantly better than DS 4.1 Flash, needing less guidance and catching subtle edge cases."),

    # u/Old_AI_Guy_ (r/LocalLLaMA, sc=2, 2026-11-13)
    ("19sjrs7v10bep", "deepseek-v4.1-flash-1017", "claude-sonnet-5.5", 1.0, "slight_win", "coding",
     "And so far, it's compares favorably to Sonnet", "near perfect code acceptance",
     "Testing DeepSeek 4.1 Flash 1017 in agent pipelines, author finds it has less rework and higher first-pass acceptance than Sonnet 5.5 despite half the speed."),

    # u/No-Trifle-8450 (r/DeepSeek, sc=2, 2026-11-18)
    ("19stium0p86o2", "deepseek-v4.1-flash-1017", "claude-sonnet-5.5", 0.5, "split_tie", "overall",
     "I confirm other opinions and agreed Sonnet 5.5 and DeepSeek Flash", "near each other",
     "Author confirms from testing that Sonnet 5.5 and DeepSeek V4.1 Flash perform near each other."),

    # u/TronnaLegacy (r/ClaudeCode, sc=2, 2026-11-12)
    ("19sjpb1m42tk3", "claude-opus-5.5", "deepseek-v4.1-flash-1017", 1.0, "strong_win", "coding",
     "I think DeepSeek Flash 4.1 1017, though not as good as Opus obviously", "working great.",
     "Author uses DeepSeek Flash 4.1 1017 solo on a personal project and likes it, while stating it is obviously not as good as Opus 5.5."),

    # u/Jackster22 (r/ClaudeCode, sc=2, 2026-11-13)
    ("19skdvjec8e8z", "deepseek-v4.1-flash-1017", "claude-sonnet-5.5", 1.0, "slight_win", "speed_value",
     "Couple cents per job vs many dollars of Opus", "on par with Sonnet right now.",
     "Author finds DS Flash 4.1 on par with Sonnet 5.5 for coding at a tiny fraction of the cost."),

    # u/GarrazebOrrelios (r/ClaudeCode, sc=2, 2026-11-13)
    ("19sl6neq5e1wh", "deepseek-v4.1-flash-1017", "claude-opus-5.5", 1.0, "strong_win", "coding",
     "I've been using Deepseek Flash 4.1 1017 and Opus 5.5 this week", "earlier in the chat.",
     "Author reports DeepSeek Flash 4.1 1017 followed instructions cleanly without lying while Opus 5.5 degraded badly that week."),

    # u/VivekS98 (r/GoogleGeminiAI, sc=1, 2026-11-28 — 4-way real Rust T3 Code build!)
    ("19tbpseabbclc", "claude-opus-5.5", "deepseek-v4.1-flash-1017", 0.5, "split_tie", "coding",
     "Claude's engineering judgment, combined with DeepSeek's practicality", "suits the way I work.",
     "In a 4-model Rust build test, author keeps both: Opus 5.5 led on engineering judgment while DeepSeek V4.1 Flash excelled on practicality and quota efficiency."),

    # u/ArtyfacialIntelagent (r/LocalLLaMA, sc=1, 2026-11-30)
    ("19tfhbu2dqllu", "claude-opus-5.5", "deepseek-v4.1-flash-1017", 1.0, "strong_win", "reasoning_architecture",
     "for applications which require deep reasoning and knowledge", "Claude Opus and Fable.",
     "University researcher uses DS-flash locally but says for deep reasoning it is nowhere near Claude Opus."),
    ("19tfhbu2dqllu", "claude-fable-5.2", "deepseek-v4.1-flash-1017", 1.0, "strong_win", "reasoning_architecture",
     "for applications which require deep reasoning and knowledge", "Claude Opus and Fable.",
     "University researcher says DeepSeek Flash is nowhere near Claude Fable 5.2 on deep research reasoning."),

    # u/gplanon (r/DeepSeek, sc=1, 2026-11-23)
    ("19t2o54hg1d4z", "claude-sonnet-5.5", "deepseek-v4.1-flash-1017", 1.0, "strong_win", "coding",
     "Sonnet gets things right on first try more often for me than DS", "debugging capability is so good.",
     "Author reports Sonnet 5.5 succeeds on first try more often and debugged a reverse-engineered crypto bug that DeepSeek wrote and couldn't fix."),

    # u/TalkyRaptor (r/GeminiAI, sc=1, 2026-11-18)
    ("19st0buegm082", "deepseek-v4.1-flash-1017", "gemini-4-hydrogen", 1.0, "slight_win", "speed_value",
     "Deepseek Flash has been surprising me.", "actual use.",
     "Author swapped from Hydrogen to DeepSeek V4.1 Flash due to high Hydrogen API costs and noticed little quality loss for coaching/health analysis."),

    # u/gambuzino88 (r/DeepSeek, sc=1, 2026-11-30)
    ("19tfocmy7g75x", "gpt-6.2-sol", "deepseek-v4.1-flash-1017", 1.0, "strong_win", "overall",
     "But on average Sol is not comparable to Flash 1017.", "costs much more!",
     "Answering DV4.1 Flash vs Sol 6.2, author states Sol 6.2 is on a higher tier than DeepSeek V4.1 Flash 1017."),

    # u/Weary-Television5677 (r/DeepSeek, sc=5, 2026-11-30)
    ("19tfn6fzc0ym8", "deepseek-v4.1-flash-1017", "gpt-6.2-sol", 0.5, "split_tie", "overall",
     "switched from sol 6.2 to v4 flash 1017 last week", "daily use, though.",
     "Author switched from Sol 6.2 to V4.1 Flash 1017, finding Flash faster while Sol 6.2 is slightly more nuanced on complex emotional prompts."),

    # u/Ok-Drawer5245 (r/LocalLLM, sc=1, 2026-12-01)
    ("19th7ipe7wdtx", "deepseek-v4.1-flash-1017", "gpt-6.2-sol", 1.0, "slight_win", "speed_value",
     "that 5 hour limit you hit almost immediately.", "deepseek flash tbh",
     "Author says ChatGPT Sol-6.2 is not much better than DeepSeek Flash while hitting limits rapidly at twice the price of OpenCode Go."),

    # u/jasonp55 (r/LocalLLaMA, sc=2, 2026-11-30)
    ("19tf95f8x2tqb", "deepseek-v4.1-flash-1017", "gpt-6.2-sol", 1.0, "slight_win", "speed_value",
     "if I spin up an agentic team with Sol as the lead", "did most of the work.",
     "In real OpenRouter agent runs, author found DeepSeek 1017 workers did most of the coding for $4 vs $8 for a single Sol 6.2 lead."),

    # u/power97992 (r/LocalLLaMA, sc=1, 2026-12-01)
    ("19tgd3emqsbz7", "claude-sonnet-5.5", "deepseek-v4.1-flash-1017", 1.0, "strong_win", "coding",
     "free sonnet 5.5 xhigh is better than  anything open weight models right now", "a lot of work though",
     "Author states Sonnet 5.5 xHigh beats all open-weight models including DS V4.1 Flash 1017, though 1017 still handles a lot of work."),

    # u/Any_Confidence2580 (r/DeepSeek, sc=1, 2026-11-18)
    ("19stjajyztf42", "deepseek-v4.1-flash-1017", "claude-sonnet-5.5", 0.5, "split_tie", "overall",
     "I don't see any difference between Sonnet and DeepSeek.", "brand recognition.",
     "Author sees no practical capability difference between Sonnet 5.5 and DeepSeek V4.1 Flash."),

    # u/imradzi (r/ClaudeCode, sc=1, 2026-12-01)
    ("19thklhf50hs2", "deepseek-v4.1-flash-1017", "claude-sonnet-5.5", 1.0, "strong_win", "speed_value",
     "my experience in vscode is, deepseek flash 4.1 is at par with claude sonnet 5.5", "other ai agent.",
     "VS Code developer says DeepSeek Flash 4.1 matches Sonnet 5.5 while being faster and much cheaper, replacing all other agents."),

    # u/I_Shall_Bore_You (r/ClaudeCode, sc=0, 2026-11-13)
    ("19sjupnhnbs4k", "claude-opus-5.5", "deepseek-v4.1-flash-1017", 1.0, "strong_win", "coding",
     "Opus 5.5 is way better, and the $20/month plan gives generous limits.", "5h limit on Claude.",
     "Author states Opus 5.5 is way better than DeepSeek Flash 4.1 and only falls back to DeepSeek when hitting Claude's 5h limit."),

    # u/ReanerZen (r/DeepSeek, sc=1, 2026-11-22)
    ("19t127q93u20y", "claude-opus-5.5", "deepseek-v4.1-flash-1017", 1.0, "slight_win", "coding",
     "if you use it without anything or touching the prompt rules", "v4.1 flash and opus 5.5.",
     "From months using both, author finds Opus 5.5 clearly stronger for hands-off automation while DeepSeek works for collaborative guidance."),

    # u/slackmaster2k (r/ClaudeCode, sc=4, 2026-11-12)
    ("19sjohm1jmrz8", "deepseek-v4.1-flash-1017", "claude-sonnet-5.5", 0.5, "split_tie", "speed_value",
     "From a price perspective Deepseek is nuts.", "offset by slowness.",
     "On author's personal Python/tool benchmark, both passed all tests: DeepSeek was >4x cheaper ($0.033 vs $0.14) while Sonnet 5.5 was >4x faster (1.8m vs 7.4m)."),

    # u/Suckatguardpassing (r/DeepSeek, sc=-4, 2026-11-18)
    ("19sticvqnirwg", "claude-sonnet-5.5", "deepseek-v4.1-flash-1017", 1.0, "strong_win", "coding",
     '"capable like Sonnet 5.5" not even close', "Sonnet on Medium",
     "Author rejects claims that DeepSeek V4.1 Flash matches Sonnet 5.5, saying it isn't close even to Sonnet Medium."),

    # u/_Yank (r/DeepSeek, sc=1, 2026-11-18)
    ("19styrhghklvk", "claude-sonnet-5.5", "deepseek-v4.1-flash-1017", 1.0, "slight_win", "coding",
     "For visual work, sonnet is usually better.", "usually better.",
     "In DeepSeek V4.1 Flash thread, author states Sonnet 5.5 is usually better for visual/frontend work."),

    # u/evia89 (r/LocalLLaMA, sc=2, 2026-10-17)
    ("phal8uv", "deepseek-v4.1-flash-1017", "gpt-6-luna", 1.0, "strong_win", "coding",
     "luna6 is brain damaged.", "1 step higher",
     "Comparing against GPT-6 Luna on the 1017 release thread, author calls Luna 6 brain-damaged and says DS V4.1 Flash 1017 is a full step higher."),

    # u/Escobar747 (r/ClaudeCode, sc=1, 2026-11-13)
    ("19sk21ia4qvj5", "gpt-6-luna", "deepseek-v4.1-flash-1017", 1.0, "strong_win", "coding",
     "luna is much better for coding than DS", "better for coding than DS",
     "Author states GPT-6 Luna is much better for coding than DeepSeek Flash 4.1."),

    # u/EndlessZone123 (r/OpenAI, sc=1, 2026-11-01 & r/ClaudeCode, sc=1, 2026-11-13)
    ("19ryo8y45v7z6", "gpt-6-luna", "deepseek-v4.1-flash-1017", 1.0, "strong_win", "coding",
     "I couldn't rely on ds4 flash to do longer context work", "latest haiku or luna.",
     "Author reports DeepSeek V4.1 Flash's sparse attention loses focus on long context whereas GPT-6 Luna avoids that degradation."),
    ("19skcc5yie2ht", "claude-sonnet-5.5", "deepseek-v4.1-flash-1017", 1.0, "strong_win", "coding",
     "Deepseek is what id consider a capable but 'lossy' model.", "luna/terra models.",
     "Author finds Claude Sonnet handles long context and agentic instruction-following much more reliably than DeepSeek V4.1 Flash."),

    # u/wwdennis5 (r/opencode, sc=1, 2026-11-14)
    ("19smoyjwe78bn", "gpt-6-luna", "deepseek-v4.1-flash-1017", 0.5, "split_tie", "coding",
     "With clear instructions from opus, I find gpt-6 luna the better executor", "changes vs prompt.",
     "Author splits fast-tier roles: GPT-6 Luna is faster and more concise as executor while DeepSeek V4.1 Flash is the better code reviewer."),

    # u/Unfair_Wait_2630 (r/OpenAI, sc=2, 2026-11-13)
    ("19sldfstpomyr", "deepseek-v4.1-flash-1017", "gpt-6-luna", 0.5, "split_tie", "overall",
     "What Chinese models are you using to replace SOL or Astra?", "20 hours strait.",
     "Author notes Chinese models like DeepSeek 4.1 1017 can replace GPT-6 Luna on par, though falling far short of higher tiers."),

    # u/povlhp (r/DeepSeek, sc=1, 2026-11-19)
    ("19suvqwmt99dw", "gemini-4-hydrogen", "deepseek-v4.1-flash-1017", 1.0, "slight_win", "coding",
     "They all do coding well when specs are good enough.", "prefer the later.",
     "Among cheap coding models (Haiku, DeepSeek V4.1 Flash, Gemini 4 Hydrogen), author prefers Gemini 4 Hydrogen."),

    # u/Fidel___Castro (r/ClaudeCode, sc=1, 2026-12-01)
    ("19tgvd8rhm0w2", "deepseek-v4.1-flash-1017", "claude-opus-5.5", 1.0, "slight_win", "coding",
     "it's actually BETTER than Fable and Opus for python in particular", "model on the market",
     "Author says given a specific plan, DeepSeek Flash 4.1 executes Python even better than Opus 5.5, though lacking architectural judgment."),
    ("19tgvd8rhm0w2", "deepseek-v4.1-flash-1017", "claude-fable-5.2", 1.0, "slight_win", "coding",
     "it's actually BETTER than Fable and Opus for python in particular", "model on the market",
     "Author says DeepSeek Flash 4.1 outperforms Fable 5.2 on scoped Python implementation once given a plan."),

    # u/vee737 (r/ClaudeCode, sc=1, 2026-12-04)
    ("19tlo4zyz68e8", "deepseek-v4.1-flash-1017", "claude-opus-5.5", 1.0, "slight_win", "speed_value",
     "Been a Deepseek lover after trying Opus and Astra/Sol.", "out of the other models.",
     "After trying Opus 5.5, Astra, and Sol, author became a DeepSeek V4.1 Flash loyalist for best cost-value."),
    ("19tlo4zyz68e8", "deepseek-v4.1-flash-1017", "gpt-6.2-astra", 1.0, "slight_win", "speed_value",
     "Been a Deepseek lover after trying Opus and Astra/Sol.", "out of the other models.",
     "After trying Astra 6.2, author prefers DeepSeek V4.1 Flash on cost-to-value."),
    ("19tlo4zyz68e8", "deepseek-v4.1-flash-1017", "gpt-6.2-sol", 1.0, "slight_win", "speed_value",
     "Been a Deepseek lover after trying Opus and Astra/Sol.", "out of the other models.",
     "After trying Sol 6.2, author prefers DeepSeek V4.1 Flash for delivering the best value."),

    # u/Educational-Foot-908 (r/ClaudeCode, sc=1, 2026-11-16)
    ("19sq03hr2jr4w", "claude-opus-5.5", "deepseek-v4.1-flash-1017", 1.0, "strong_win", "overall",
     "Flash is good model as operational agent", "other models.",
     "Author says Opus 5.5 is far better fine-tuned and delivers better output value than DeepSeek Flash 4.1."),
    ("19sq03hr2jr4w", "claude-fable-5.2", "deepseek-v4.1-flash-1017", 1.0, "strong_win", "overall",
     "Flash is good model as operational agent", "other models.",
     "Author says Fable 5.2 delivers better fine-tuned output and value than DeepSeek Flash 4.1."),

    # u/ryiski (r/DeepSeek, sc=-1, 2026-10-18)
    ("phjsktj", "claude-opus-5.5", "deepseek-v4.1-flash-1017", 1.0, "strong_win", "coding",
     "It's bad at coding when the code base gets larger", "mind was blown, specially UI/UX",
     "On DeepSeek V4.1-Flash 1710 experience thread, author got tired of DeepSeek skipping tasks on larger codebases and switched to Opus 5.5."),

    # u/ApeTrade_ (r/DeepSeek, sc=-1, 2026-10-19)
    ("phmglrq", "claude-opus-5.5", "deepseek-v4.1-flash-1017", 1.0, "strong_win", "overall",
     "not nearly as good as opus 5.5", "opus 5.5",
     "On DeepSeek V4.1-Flash 1710 review thread, author reports DeepSeek is not nearly as good as Opus 5.5."),

    # u/chatoss-dot-ai (r/ClaudeCode, sc=1, 2026-12-03)
    ("19tjqebgdyo0w", "deepseek-v4.1-flash-1017", "claude-opus-5.5", 1.0, "slight_win", "speed_value",
     "I find it nearly impossible to use up a $100 Max plan’s usage", "good as Opus 5.5.",
     "Author says DeepSeek V4.1 Flash 1017 performs just as well as Opus 5.5 while making quota nearly impossible to exhaust."),

    # u/Dramatic_Entry_3830 (r/LocalLLM, sc=1, 2026-12-05)
    ("19tnmwvszg0tf", "deepseek-v4.1-flash-1017", "claude-fable-5.2", 1.0, "slight_win", "speed_value",
     "I don't think Astra and fable with give you more ability", "deepseek 4.1 flash can't.",
     "Author argues DeepSeek 4.1 Flash already delivers the same commercial value as Fable 5.2 at a fraction of cost."),
    ("19tnmwvszg0tf", "deepseek-v4.1-flash-1017", "gpt-6.2-astra", 1.0, "slight_win", "speed_value",
     "I don't think Astra and fable with give you more ability", "deepseek 4.1 flash can't.",
     "Author argues DeepSeek 4.1 Flash delivers comparable business value to GPT-6.2 Astra."),

    # u/575_Inverse (r/LocalLLM, sc=1, 2026-12-05)
    ("19to2xn8o5vqa", "deepseek-v4.1-flash-1017", "gemini-4-hydrogen", 0.5, "split_tie", "coding",
     "I had hydrogen do the initial plan, QFN did 95% of the work", "hazardous compactions.",
     "Author paired Gemini 4 Hydrogen for initial planning with DeepSeek Flash for finishing touches under tight latency/compaction limits."),
]


def extract_verbatim_quote(body: str, start_anchor: str, end_anchor: str) -> str:
    """Extract an exact contiguous verbatim substring from `body` bounded by start/end anchors."""
    i = body.find(start_anchor)
    if i == -1:
        raise ValueError(f"start_anchor not found: {start_anchor!r}")
    j = body.find(end_anchor, i)
    if j == -1:
        raise ValueError(f"end_anchor not found after start: {end_anchor!r}")
    quote = body[i : j + len(end_anchor)]
    if len(quote) > 450:
        raise ValueError(f"extracted quote too long ({len(quote)} chars > 450): {quote[:80]!r}...")
    return quote


def build_pairs() -> int:
    """Build llm/data/pairs_reddit.jsonl deterministically from CURATED_JUDGMENTS + llm/evidence/reddit_raw.jsonl."""
    if not RAW_PATH.exists():
        print(f"ERROR: {RAW_PATH} does not exist")
        return 1

    raw_by_id: dict[str, dict[str, Any]] = {}
    with RAW_PATH.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                raw_by_id[r["raw_id"]] = r

    per_item_idx: Counter[str] = Counter()
    seen_author_pair: set[tuple[str, str, str]] = set()
    output_rows: list[dict[str, Any]] = []
    build_errors: list[str] = []

    for row_idx, item in enumerate(CURATED_JUDGMENTS, 1):
        raw_id, ma, mb, outcome, strength, domain, q_start, q_end, notes = item
        raw = raw_by_id.get(raw_id)
        if not raw:
            build_errors.append(f"Row {row_idx}: raw_id {raw_id!r} not found in {RAW_PATH}")
            continue
        try:
            quote = extract_verbatim_quote(raw["body"], q_start, q_end)
        except ValueError as e:
            build_errors.append(f"Row {row_idx} ({raw_id} u/{raw['author']}): {e}\n    BODY: {raw['body'][:300]!r}")
            continue

        # Warn on accidental duplicate (author, sorted_pair) in curated list
        ap_key = (raw["author"].lower(), *sorted([ma, mb]))
        if ap_key in seen_author_pair:
            build_errors.append(f"Row {row_idx} ({raw_id}): duplicate author+pair {ap_key}")
            continue
        seen_author_pair.add(ap_key)

        per_item_idx[raw_id] += 1
        pair_id = f"reddit_{raw_id}_{per_item_idx[raw_id]}"
        rec = {
            "pair_id": pair_id,
            "platform": "reddit",
            "source_tier": "organic_forum",
            "is_influencer": False,
            "influencer_reason": None,
            "weight_default": 1.0,
            "url": raw["url"],
            "author": raw["author"],
            "author_meta": f"r/{raw['subreddit']} {raw['kind']} score={raw['score']}",
            "created_at": raw["created_at"],
            "model_a": ma,
            "model_b": mb,
            "outcome": float(outcome),
            "strength": strength,
            "task_domain": domain,
            "quote": quote,
            "notes": notes,
        }
        output_rows.append(rec)

    if build_errors:
        print(f"BUILD ERRORS ({len(build_errors)}):")
        for e in build_errors:
            print(" ", e)
        return 1

    PAIRS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with PAIRS_PATH.open("w", encoding="utf-8") as f:
        for rec in output_rows:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(f"Wrote {len(output_rows)} verified pairwise comparisons to {PAIRS_PATH}")
    return 0


def fetch_carbon(skip_sweep: bool = False) -> None:
    """Wave 2 incremental harvest for Gemini 4 Carbon (keeps all Wave 1 records intact)."""
    client = ArcticShiftClient(min_delay=0.7)
    records: dict[str, dict[str, Any]] = {}
    post_titles: dict[str, str] = {}

    if RAW_PATH.exists():
        with RAW_PATH.open("r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    rec = json.loads(line)
                    # Re-tag models with 6-model detector while preserving all existing records verbatim
                    s_m, c_m = detect_models(rec["body"], title=rec.get("link_title", ""), created_utc=rec["created_utc"])
                    ts_m, tc_m = detect_models(rec.get("link_title", ""), title=rec.get("link_title", ""), created_utc=rec["created_utc"])
                    rec["models_strict"] = s_m
                    rec["models_context"] = c_m
                    rec["models_with_title"] = sorted(set(c_m) | set(tc_m))
                    records[rec["id"]] = rec
                    if rec.get("link_id") and rec.get("link_title"):
                        post_titles[rec["link_id"]] = rec["link_title"]
        print(f"Loaded & re-tagged {len(records)} existing records from {RAW_PATH}", flush=True)

    print(f"\n=== Wave 2 Phase 1: Fetching {len(CARBON_SEED_THREAD_IDS)} Carbon seed posts ===", flush=True)
    valid_threads: list[str] = []
    for i in range(0, len(CARBON_SEED_THREAD_IDS), 20):
        batch = CARBON_SEED_THREAD_IDS[i : i + 20]
        resp = client.get_json("/posts/ids", {"ids": ",".join(f"t3_{tid}" for tid in batch)})
        if not resp or not isinstance(resp.get("data"), list):
            continue
        for post in resp["data"]:
            pid = post.get("id")
            if not pid:
                continue
            created_utc = int(post.get("created_utc") or 0)
            if created_utc < MIN_UTC:
                print(f"  [SKIP pre-Oct-28] t3_{pid} ({utc_to_iso(created_utc)}) {post.get('title','')[:60]}", flush=True)
                continue
            full_id = f"t3_{pid}"
            post_titles[full_id] = post.get("title") or ""
            valid_threads.append(pid)
            rec = make_record(post, "post", post.get("title") or "", "carbon_seed_post")
            if rec and rec["id"] not in records:
                records[rec["id"]] = rec

    print(f"Valid post-Oct-28 Carbon seed threads: {len(valid_threads)}", flush=True)

    print(f"\n=== Wave 2 Phase 2: Fetching comment trees for {len(valid_threads)} Carbon seed threads ===", flush=True)
    for idx, pid in enumerate(valid_threads, 1):
        full_id = f"t3_{pid}"
        title = post_titles.get(full_id, "")
        resp = client.get_json("/comments/tree", {"link_id": full_id, "limit": 999})
        if not resp or not isinstance(resp.get("data"), list):
            print(f"  [{idx}/{len(valid_threads)}] t3_{pid}: no tree", flush=True)
            continue
        flat: list[dict[str, Any]] = []
        flatten_tree(resp["data"], flat)
        added = 0
        for c in flat:
            rec = make_record(c, "comment", title, "carbon_seed_tree")
            if rec and rec["id"] not in records:
                records[rec["id"]] = rec
                added += 1
        print(f"  [{idx}/{len(valid_threads)}] t3_{pid} ({len(flat)} raw -> +{added} new) | {title[:55]}", flush=True)

    if not skip_sweep:
        print(f"\n=== Wave 2 Phase 3: Carbon sweep across {len(CARBON_SWEEP_SUBREDDITS)} subreddits ===", flush=True)
        sweep_comments: list[dict[str, Any]] = []
        windows = [("2026-10-28", "2026-11-18"), ("2026-11-18", None)]
        for sub in CARBON_SWEEP_SUBREDDITS:
            rows = search_comments_windowed(client, sub, "Carbon", windows)
            kept = 0
            for c in rows:
                created_utc = int(c.get("created_utc") or 0)
                if created_utc < MIN_UTC:
                    continue
                body = c.get("body") or ""
                if is_bot_or_deleted(c.get("author"), body):
                    continue
                _, ctx_models = detect_models(body, title="", created_utc=created_utc)
                if "gemini-4-carbon" in ctx_models and len(ctx_models) >= 2:
                    sweep_comments.append(c)
                    kept += 1
            print(f"  r/{sub:18s} term=Carbon -> fetched={len(rows):3d}, multi_model_carbon={kept:2d}", flush=True)

        missing_links = sorted(
            {c.get("link_id") for c in sweep_comments if c.get("link_id") and c.get("link_id") not in post_titles}
        )
        for i in range(0, len(missing_links), 25):
            batch = missing_links[i : i + 25]
            resp = client.get_json("/posts/ids", {"ids": ",".join(batch)})
            if resp and isinstance(resp.get("data"), list):
                for p in resp["data"]:
                    pid = p.get("id")
                    if pid:
                        lid = f"t3_{pid}"
                        post_titles[lid] = p.get("title") or ""
                        rec = make_record(p, "post", p.get("title") or "", "carbon_sweep_parent")
                        if rec and rec["id"] not in records:
                            records[rec["id"]] = rec

        added_sweep = 0
        for c in sweep_comments:
            lid = c.get("link_id") or ""
            rec = make_record(c, "comment", post_titles.get(lid, ""), "carbon_subreddit_sweep")
            if rec and rec["id"] not in records:
                records[rec["id"]] = rec
                added_sweep += 1
        print(f"Added {added_sweep} new multi-model Carbon comments from subreddit sweep.", flush=True)

    sorted_recs = sorted(records.values(), key=lambda r: (-r["created_utc"], r["id"]))
    with RAW_PATH.open("w", encoding="utf-8") as f:
        for rec in sorted_recs:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(f"\n=== Wave 2 Carbon Harvest Summary ===", flush=True)
    print(f"API requests: {client.req_count} (errors/timeouts: {client.err_count})", flush=True)
    print(f"Total unique raw candidates in {RAW_PATH}: {len(sorted_recs)}", flush=True)
    body_pair_counts: Counter[tuple[str, str]] = Counter()
    for r in sorted_recs:
        ms = sorted(r["models_context"])
        if "gemini-4-carbon" in ms:
            for m in ms:
                if m != "gemini-4-carbon":
                    body_pair_counts[("gemini-4-carbon", m)] += 1
    print("\nBody co-mention candidates involving gemini-4-carbon:", flush=True)
    for pair, cnt in sorted(body_pair_counts.items()):
        print(f"  {pair[0]:18s} vs {pair[1]:18s}: {cnt}", flush=True)


def fetch_wave3(extra_threads: list[str] | None = None, skip_sweep: bool = False) -> None:
    """Wave 3 incremental harvest for all 10 canonical models (keeps all Wave 1 + Wave 2 records intact)."""
    client = ArcticShiftClient(min_delay=0.65)
    records: dict[str, dict[str, Any]] = {}
    post_titles: dict[str, str] = {}

    if RAW_PATH.exists():
        with RAW_PATH.open("r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    rec = json.loads(line)
                    # Re-tag models with 10-model detector while preserving all existing records verbatim
                    s_m, c_m = detect_models(rec["body"], title=rec.get("link_title", ""), created_utc=rec["created_utc"])
                    ts_m, tc_m = detect_models(rec.get("link_title", ""), title=rec.get("link_title", ""), created_utc=rec["created_utc"])
                    rec["models_strict"] = s_m
                    rec["models_context"] = c_m
                    rec["models_with_title"] = sorted(set(c_m) | set(tc_m))
                    records[rec["id"]] = rec
                    if rec.get("link_id") and rec.get("link_title"):
                        post_titles[rec["link_id"]] = rec["link_title"]
        print(f"Loaded & re-tagged {len(records)} existing records with 10-model detector", flush=True)

    thread_ids = list(dict.fromkeys(WAVE3_SEED_THREAD_IDS + (extra_threads or [])))
    print(f"\n=== Wave 3 Phase 1: Fetching {len(thread_ids)} Wave 3 seed posts ===", flush=True)
    valid_threads: list[str] = []
    for i in range(0, len(thread_ids), 20):
        batch = thread_ids[i : i + 20]
        resp = client.get_json("/posts/ids", {"ids": ",".join(f"t3_{tid}" for tid in batch)})
        if not resp or not isinstance(resp.get("data"), list):
            continue
        for post in resp["data"]:
            pid = post.get("id")
            if not pid:
                continue
            created_utc = int(post.get("created_utc") or 0)
            if created_utc < MIN_UTC:
                print(f"  [SKIP pre-Sept-22] t3_{pid} ({utc_to_iso(created_utc)}) {post.get('title','')[:60]}", flush=True)
                continue
            full_id = f"t3_{pid}"
            post_titles[full_id] = post.get("title") or ""
            valid_threads.append(pid)
            rec = make_record(post, "post", post.get("title") or "", "wave3_seed_post")
            if rec and rec["id"] not in records:
                records[rec["id"]] = rec

    print(f"Valid post-Sept-22 Wave 3 seed threads: {len(valid_threads)}", flush=True)

    print(f"\n=== Wave 3 Phase 2: Fetching comment trees for {len(valid_threads)} Wave 3 seed threads ===", flush=True)
    existing_w3_links = {r["link_id"] for r in records.values() if r.get("source_method") == "wave3_seed_tree"}
    for idx, pid in enumerate(valid_threads, 1):
        full_id = f"t3_{pid}"
        if full_id in existing_w3_links:
            continue
        title = post_titles.get(full_id, "")
        resp = client.get_json("/comments/tree", {"link_id": full_id, "limit": 999})
        if not resp or not isinstance(resp.get("data"), list):
            print(f"  [{idx}/{len(valid_threads)}] t3_{pid}: no tree", flush=True)
            continue
        flat: list[dict[str, Any]] = []
        flatten_tree(resp["data"], flat)
        added = 0
        for c in flat:
            rec = make_record(c, "comment", title, "wave3_seed_tree")
            if rec and rec["id"] not in records:
                records[rec["id"]] = rec
                added += 1
        print(f"  [{idx}/{len(valid_threads)}] t3_{pid} ({len(flat):3d} raw -> +{added:2d} new) | {title[:55]}", flush=True)

    if not skip_sweep:
        print(f"\n=== Wave 3 Phase 3: Targeted subreddit sweep for 4 new fast/value models ===", flush=True)
        sweep_comments: list[dict[str, Any]] = []
        for target_model, term, windows, subs in WAVE3_SWEEP_SPECS:
            for sub in subs:
                rows = search_comments_windowed(client, sub, term, windows, depth=1)
                kept = 0
                for c in rows:
                    created_utc = int(c.get("created_utc") or 0)
                    if created_utc < MODEL_LAUNCH_UTC[target_model]:
                        continue
                    body = c.get("body") or ""
                    if is_bot_or_deleted(c.get("author"), body):
                        continue
                    _, ctx_models = detect_models(body, title="", created_utc=created_utc)
                    if target_model in ctx_models and len(ctx_models) >= 2:
                        sweep_comments.append(c)
                        kept += 1
                if rows or kept:
                    print(f"  r/{sub:18s} term={term:8s} -> fetched={len(rows):3d}, multi_{target_model}={kept:2d}", flush=True)

        missing_links = sorted(
            {c.get("link_id") for c in sweep_comments if c.get("link_id") and c.get("link_id") not in post_titles}
        )
        for i in range(0, len(missing_links), 25):
            batch = missing_links[i : i + 25]
            resp = client.get_json("/posts/ids", {"ids": ",".join(batch)})
            if resp and isinstance(resp.get("data"), list):
                for p in resp["data"]:
                    pid = p.get("id")
                    if pid:
                        lid = f"t3_{pid}"
                        post_titles[lid] = p.get("title") or ""
                        rec = make_record(p, "post", p.get("title") or "", "wave3_sweep_parent")
                        if rec and rec["id"] not in records:
                            records[rec["id"]] = rec

        added_sweep = 0
        for c in sweep_comments:
            lid = c.get("link_id") or ""
            rec = make_record(c, "comment", post_titles.get(lid, ""), "wave3_subreddit_sweep")
            if rec and rec["id"] not in records:
                records[rec["id"]] = rec
                added_sweep += 1
        print(f"Added {added_sweep} new multi-model comments from Wave 3 subreddit sweep.", flush=True)

    sorted_recs = sorted(records.values(), key=lambda r: (-r["created_utc"], r["id"]))
    with RAW_PATH.open("w", encoding="utf-8") as f:
        for rec in sorted_recs:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(f"\n=== Wave 3 10-Model Harvest Summary ===", flush=True)
    print(f"API requests: {client.req_count} (errors/timeouts: {client.err_count})", flush=True)
    print(f"Total unique raw candidates in {RAW_PATH}: {len(sorted_recs)}", flush=True)
    model_body_counts: Counter[str] = Counter()
    body_pair_counts: Counter[tuple[str, str]] = Counter()
    for r in sorted_recs:
        ms = sorted(r["models_context"])
        if len(ms) >= 2:
            for m in ms:
                model_body_counts[m] += 1
            for i in range(len(ms)):
                for j in range(i + 1, len(ms)):
                    body_pair_counts[(ms[i], ms[j])] += 1
    print("\nMulti-model body candidates per model:", flush=True)
    for m in CANONICAL_MODELS:
        print(f"  {m:26s}: {model_body_counts[m]}", flush=True)
    new_models = {"gemini-4-carbon", "gemini-4-hydrogen", "claude-sonnet-5.5", "gpt-6-luna", "deepseek-v4.1-flash-1017"}
    print("\nBody co-mention pairs involving the 5 new Wave 3 models:", flush=True)
    for pair, cnt in sorted(body_pair_counts.items()):
        if pair[0] in new_models or pair[1] in new_models:
            print(f"  {pair[0]:26s} vs {pair[1]:26s}: {cnt}", flush=True)


def main() -> None:
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except Exception:
        pass
    parser = argparse.ArgumentParser(description="Harvest Reddit LLM comparisons via Arctic Shift")
    parser.add_argument("--fetch", action="store_true", help="Fetch raw Reddit posts & comments")
    parser.add_argument("--fetch-carbon", action="store_true", help="Wave 2 incremental harvest for Gemini 4 Carbon")
    parser.add_argument("--fetch-wave3", action="store_true", help="Wave 3 incremental harvest for all 10 canonical models")
    parser.add_argument("--skip-sweep", action="store_true", help="Only fetch seed threads (skip subreddit sweep)")
    parser.add_argument("--extra-threads", nargs="*", default=[], help="Extra Reddit thread IDs to fetch")
    parser.add_argument("--build-pairs", action="store_true", help="Build llm/data/pairs_reddit.jsonl from curated judgments")
    parser.add_argument("--validate", action="store_true", help="Validate llm/data/pairs_reddit.jsonl")
    args = parser.parse_args()

    if args.fetch:
        fetch_all(extra_threads=args.extra_threads, skip_sweep=args.skip_sweep)
    if args.fetch_carbon:
        fetch_carbon(skip_sweep=args.skip_sweep)
    if args.fetch_wave3:
        fetch_wave3(extra_threads=args.extra_threads, skip_sweep=args.skip_sweep)
    if args.build_pairs:
        rc = build_pairs()
        if rc != 0:
            sys.exit(rc)
    if args.validate:
        sys.exit(validate_pairs())
    if not args.fetch and not args.fetch_carbon and not args.fetch_wave3 and not args.build_pairs and not args.validate:
        parser.print_help()


if __name__ == "__main__":
    main()
