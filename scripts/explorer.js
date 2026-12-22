"use strict";

const el = id => document.getElementById(id);
const DATA = JSON.parse(el("arena-data").textContent);
const start = document.documentElement.dataset.start;
const pageSize = 8;
const names = {decision: "Model", llm: "Model", harness: "Harness", personal: "Agent", lang: "Language"};
const views = {
  decision: {
    all: ["All", "Decision models pick from fixed answers or score an input."],
    direct: ["Head-to-head", "Each row compares two decision models. Each column shows wins, losses and ties for the first model. A dash means nobody gave a verdict."],
    baseline: ["vs baselines", "Decision models against other methods on the same task. Each column shows wins, losses and ties for the decision model. A dash means nobody gave a verdict."],
    notes: ["Field notes", "What people tried, including early tests, limitations and trials without a clear result. These comments add no wins, losses or ties."],
  },
  llm: {
    all: ["All", "One verdict per comparison, including judgments about quality, speed, cost and personal preference."],
    quality: ["Quality", "Which model did better work, regardless of price or speed?"],
    preference: ["Choice", "Which model did the author prefer, use by default or recommend?"],
    speed: ["Speed", "Which model responded or finished the work faster?"],
    cost: ["Cost", "Which cost less or went further on the author’s plan?"],
  },
  harness: {
    adjusted: ["Adjusted", "All comparisons, adjusting for the model family bundled with each tool."],
    all: ["As used", "How authors rated each tool with the model they used."],
    same_model: ["Same model", "Only comparisons where both tools used the same model."],
    harness_ux: ["Interface", "Comparisons of the tools’ workflows and interfaces, across models."],
  },
  personal: {
    all: ["All", "For each pair of always-on or DIY assistants, All takes the first clear answer: choice, capability, setup, then trust."],
    capability: ["Capability", "Which agent could handle more of the work on its own?"],
    preference: ["Choice", "Which agent did the author prefer, stick with or recommend?"],
    polish: ["Setup", "Which agent was easier to set up or smoother to use?"],
    trust: ["Trust", "Which agent did the author trust more with data, accounts or unattended work?"],
  },
  lang: {
    all: ["All", "All comparisons, including general preferences and specific tradeoffs."],
    velocity: ["Ease of use", "Which language made it easier to get work done?"],
    performance: ["Performance", "Which gave better performance or more control over resources?"],
    safety: ["Safety", "Which helped prevent mistakes and keep code maintainable?"],
  },
};
const judgmentAxes = {
  llm: ["quality", "preference", "speed", "cost"],
  personal: ["capability", "preference", "polish", "trust"],
};
const usesJudgmentAxes = arena => Object.hasOwn(judgmentAxes, arena);
const entityNoun = arena => names[arena].toLowerCase();

function escapeHTML(value) {
  return String(value).replace(/[&<>"']/g, c => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[c]);
}

function count(n, unit) {
  return `${n.toLocaleString("en-US")} ${unit}${n === 1 ? "" : "s"}`;
}

function range(low, high) {
  return low === high ? String(low) : `${low}–${high}`;
}

function percentage(fraction) {
  if (fraction > 0 && fraction < .005) return "<1%";
  if (fraction > .995 && fraction < 1) return ">99%";
  return `${Math.round(100 * fraction)}%`;
}

function hnLink(id, label) {
  if (!/^\d+$/.test(id)) return escapeHTML(label);
  return `<a href="https://news.ycombinator.com/item?id=${id}" target="_blank" rel="noopener noreferrer">${escapeHTML(label)}</a>`;
}

// Use the selected question both for the ranking's evidence and the direct tally.
// A missing or mixed judgment never inherits the original comparison's result.
function projectPairs(arena, key) {
  const pairs = DATA[arena].pairs;
  if (key === "all" || key === "adjusted") return pairs;
  if (!usesJudgmentAxes(arena)) return pairs.filter(r => r.tag === key);
  const active = [];
  for (const r of pairs) {
    const answer = r.judgments?.[key];
    if (answer === "tie" || answer === r.a || answer === r.b) {
      active.push({...r, y: answer === "tie" ? .5 : Number(answer === r.a)});
    }
  }
  return active;
}

// All evidence stays in the index, whether or not either contender has an Elo.
// Build once per visited view rather than scanning the corpus for each matchup.
const evidenceIndex = new WeakMap();
function viewEvidence(arena, key) {
  const fit = DATA[arena].views[key];
  if (evidenceIndex.has(fit)) return evidenceIndex.get(fit);
  const rows = projectPairs(arena, key), models = new Map(), opponents = new Map();
  const add = (map, id, row) => {
    if (!map.has(id)) map.set(id, []);
    map.get(id).push(row);
  };
  for (const row of rows) {
    for (const [a, b] of [[row.a, row.b], [row.b, row.a]]) {
      if (!a) continue;
      add(models, a, row);
      if (!b) continue;
      if (!opponents.has(a)) opponents.set(a, new Map());
      add(opponents.get(a), b, row);
    }
  }
  const result = {rows, models, opponents};
  evidenceIndex.set(fit, result);
  return result;
}
function viewPairs(arena, key) {
  return viewEvidence(arena, key).rows;
}

for (const row of DATA.llm.pairs) row.gap = releaseDistance(row.a, row.b);
const llmReleases = [...DATA.llm.entities].sort((a, b) =>
  DATA.llm.meta[a].launch.localeCompare(DATA.llm.meta[b].launch) || a.localeCompare(b));
const hasTimeline = () => state.arena === "llm" && Boolean(current().gaps);
const validGap = (value, gaps) => Boolean(gaps) && (value === "long" || gaps.some(b => String(b.start) === value));
const gapBand = () => state.gap === "long" ? {start:90, end:null} :
  current().gaps.find(b => String(b.start) === state.gap);

const ratingsIndex = new WeakMap();
function ratings(fit) {
  if (!ratingsIndex.has(fit)) ratingsIndex.set(fit, new Map(fit.leaderboard.map(row => [row.id, row])));
  return ratingsIndex.get(fit);
}
const isRanked = row => Number.isInteger(row?.rank) && row.rank > 0 && Number.isFinite(row.elo);
const rankedRows = fit => fit.leaderboard.filter(isRanked);
function defaultBaseline(fit) {
  if (isRanked(ratings(fit).get("gpt-4o"))) return "gpt-4o";
  return rankedRows(fit).reduce((best, row) => !best || row.rank < best.rank ? row : best, null)?.id || "";
}
function validBaseline(fit, id) {
  return isRanked(ratings(fit).get(id)) ? id : defaultBaseline(fit);
}

// Old snapshots predate explicit family metadata. Recover their family
// keys from the IDs and use the casing found in model labels when possible.
const familyByModel = new Map(), families = new Map(), familyNamePriority = new Map();
for (const id of DATA.llm.entities) {
  const meta = DATA.llm.meta[id];
  const explicit = typeof meta.family === "string" ? meta.family.trim() : "";
  const named = typeof meta.family_label === "string" ? meta.family_label.trim() : "";
  const prefix = id.match(/^[a-z]+/)?.[0] || id.split(/[.-]/)[0];
  const family = explicit.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") ||
    (prefix === "gpt" ? "openai" : prefix);
  const labelPrefix = meta.label.match(/^[a-z]+/i)?.[0];
  const inferred = labelPrefix?.toLowerCase() === family ? labelPrefix : "";
  const priority = named ? 3 : explicit ? 2 : inferred ? 1 : 0;
  familyByModel.set(id, family);
  if (priority > (familyNamePriority.get(family) ?? -1)) {
    families.set(family, named || explicit || inferred || family[0].toUpperCase() + family.slice(1));
    familyNamePriority.set(family, priority);
  }
}
const modelFamily = id => familyByModel.get(id);
el("family").innerHTML = '<option value="">All model families</option>' +
  [...families].sort((a, b) => a[1].localeCompare(b[1], "en")).map(([key, name]) =>
    `<option value="${escapeHTML(key)}">${escapeHTML(name)}</option>`).join("");
const involvesFamily = row => modelFamily(row.a) === state.family || modelFamily(row.b) === state.family;

function readRoute() {
  const [route, option] = window.location.hash.slice(1).split("?");
  const [category, requested, a, b, gapId] = route.split("/");
  const arena = Object.hasOwn(DATA, category) ? category : start;
  const data = DATA[arena];
  // Earlier History links referred to the quality-only sample.
  const legacy = arena === "llm" && requested === "history";
  const key = legacy ? "quality" : Object.hasOwn(data.views, requested) ? requested : Object.keys(data.views)[0];
  const {entities} = data;
  const first = entities.includes(a) ? a : "";
  const second = first && a !== b && entities.includes(b) ? b : "";
  const fit = data.views[key];
  const analysis = arena === "llm" && Boolean(fit.gaps);
  const timeline = analysis && (a === "time" || a === "base" || (legacy && !a));
  const base = analysis ? validBaseline(fit, timeline ? b : second) : "";
  const candidate = a === "gap" ? b : gapId;
  const gap = analysis && validGap(candidate, fit.gaps) ? candidate : "";
  const family = arena === "llm" && a === "family" && families.has(b) ? b : "";
  const estimated = usesJudgmentAxes(arena) && option === "sort=estimated";
  return {arena, key, family, first, second, page: 0, search: "", gap, base, quarter: "", timeline, estimated};
}

let state = readRoute();
const group = () => DATA[state.arena];
const current = () => group().views[state.key];
const short = id => escapeHTML(group().meta[id].short);
const label = id => escapeHTML(group().meta[id].label);

const sortSuffix = () => state.estimated ? "?sort=estimated" : "";

function saveRoute(timeline = false) {
  state.timeline = timeline;
  const parts = [state.arena];
  if (timeline || state.first || state.gap || state.family || state.key !== Object.keys(group().views)[0]) parts.push(state.key);
  if (timeline) {
    parts.push("time");
    if (state.base && state.base !== defaultBaseline(current())) parts.push(state.base);
  } else if (state.first) {
    parts.push(state.first);
    if (state.second || state.gap) parts.push(state.second);
    if (state.gap) parts.push(state.gap);
  } else if (state.gap) parts.push("gap", state.gap);
  else if (state.family) parts.push("family", state.family);
  try {
    history.replaceState(null, "", "#" + parts.join("/") + sortSuffix());
  } catch {
    // Some local file viewers restrict history changes. Filtering still works.
  }
}

const hasRankInterval = (lo, hi) => validInterval(lo, hi) && lo >= 1;
function rankInterval(row, size) {
  if (!hasRankInterval(row.rank_low, row.rank_high)) return "—";
  const at = n => (n - 1) * 100 / Math.max(1, size - 1);
  const left = at(row.rank_low);
  return `<span class="interval">
    <span class="track" aria-hidden="true">
      <span class="band" style="left:${left}%;width:${at(row.rank_high) - left}%"></span>
      <span class="dot" style="left:${at(row.rank)}%"></span>
    </span>
    <span class="extent">${range(row.rank_low, row.rank_high)}</span>
  </span>`;
}

// Only the display order changes. The original ranks, intervals and thread
// omissions all describe estimated Elo, as do the timeline and matchups.
function displayOrder(fit) {
  const rows = rankedRows(fit);
  const available = usesJudgmentAxes(state.arena) && rows.length > 0 &&
    rows.every(r => Number.isFinite(r.elo_se_fisher) && r.elo_se_fisher >= 0);
  if (!available || state.estimated) return {rows, available, conservative: false};
  const adjusted = rows.map(r => {
    const penalty = 1.96 * r.elo_se_fisher;
    // Both inputs have two decimal places. Break exact ties by estimated rank.
    const score = Math.round((r.elo - penalty) * 1e4) / 1e4;
    return {...r, penalty, score};
  }).sort((a, b) => b.score - a.score || a.rank - b.rank);
  adjusted.forEach((row, i) => { row.rank = i + 1; });
  return {rows: adjusted, available, conservative: true};
}

function concentration(row, conservative) {
  const n = row.largest_thread_n;
  if (n <= row.raw_n / 2) return "";
  const link = hnLink(row.largest_thread_id, "one thread");
  if (row.threads_n === 1) {
    return `<span class="caution">${count(n, "comparison")} from ${link}</span>`;
  }
  const without = row.rank_without_largest_thread;
  const note = conservative || without == null || without === row.rank ? "" : ` · #${without} without it`;
  return `<span class="caution">${n} of ${row.raw_n} from ${link}${note}</span>`;
}

const inFamily = row => !state.family || modelFamily(row.id) === state.family;

function rankingRows({rows: ranked, conservative}) {
  const rows = ranked.filter(inFamily);
  if (state.family) {
    const {meta} = group();
    rows.sort((a, b) => meta[b.id].launch.localeCompare(meta[a.id].launch));
  }
  return rows.map(row => {
    const selected = row.id === state.first || row.id === state.second;
    const model = group().meta[row.id];
    const date = state.arena === "llm" && model.launch ? `<span class="released">${releaseLink(model)}</span>` : "";
    const sparse = usesJudgmentAxes(state.arena) && row.raw_n < 15 ? '<span class="caution">Limited evidence</span>' : "";
    return `<tr class="${selected ? "selected" : ""}">
      <td class="rank">${row.rank}</td>
      <th scope="row" class="name">
        <button type="button" class="read" data-id="${escapeHTML(row.id)}" aria-label="Read comparisons for ${label(row.id)}">${label(row.id)}</button>
        ${date}${sparse}${concentration(row, conservative)}
      </th>
      <td class="count">${row.raw_n}</td>
      <td class="authors">${row.authors_n}</td>
      <td class="score">${Math.round(row.elo)}</td>
      ${conservative ?
        `<td class="penalty" title="Model standard error: ${row.elo_se_fisher.toFixed(2)}">${Math.round(row.penalty)}</td>
         <td class="range" title="${row.elo.toFixed(2)} − 1.96 × ${row.elo_se_fisher.toFixed(2)}"><strong>${Math.round(row.score)}</strong></td>` :
        `<td class="range">${rankInterval(row, ranked.length)}</td>`}
    </tr>`;
  }).join("");
}

function methodText(fit) {
  const stats = fit.sample_counts;
  const axisView = usesJudgmentAxes(state.arena);
  const noun = state.arena === "personal" ? "agent" : "model";
  const shared = `All uses one primary verdict per distinct pair. Each view shares one unit of starting weight equally across the eligible pairs in a comment. Mixed or missing answers sit out the corresponding filter. Every eligible comparison enters the fit. We rank the largest connected group where each ${noun} has comparisons from at least five authors within the group.`;
  const specific = {
    llm: shared + " Selecting a family shows its releases in date order with their ranks against the full field.",
    harness: "Recent comparisons count more. A vote loses half its weight every 180 days. The adjusted view estimates a separate effect for the model family in bundled comparisons. Same model and Interface use distinct sets of comments.",
    personal: "All includes both managed and self-hosted agents. " + shared + " A matchup’s Elo range is the middle 95% of score differences in the same author resamples.",
    lang: "All includes general preferences. Each narrower view uses only comparisons tagged for that topic.",
  };
  const draws = fit.bootstrap_B.toLocaleString("en-US");
  const kept = fit.bootstrap_kept === fit.bootstrap_B ? "" :
    ` We could rank the same field in ${fit.bootstrap_kept.toLocaleString("en-US")} of those resamples. Only those runs count here.`;
  const weighting = axisView ?
    "If an author's weights for a pair add to more than one, we scale those weights down proportionally to one. Ties split their weight between the two contenders." :
    `We average repeat judgments from one author about the same pair, leaving ${count(stats.net_votes, "vote")}. Ties split a vote.`;
  const uncertainty = fit.bootstrap_kept ?
    "Where available, ranges show the middle 95% of ranks. The first-place share measures how often the leader stayed first in these samples." :
    "Rank ranges and first-place shares are unavailable.";
  const ordering = axisView ? `<p>Conservative subtracts 1.96 times the fitted model’s standard error from estimated Elo. This rewards more precise estimates. It’s a sorting rule, not a guaranteed confidence bound. We sort before rounding and break ties by estimated rank. ${state.arena === "llm" ? "The timeline, rank ranges" : "Rank ranges"}, first-place shares and discussion checks always use estimated Elo.</p>` : "";
  const resampling = state.arena === "personal" && !fit.leaderboard.some(isRanked) ?
    "No rank ranges or first-place shares without a ranking." :
    `We sampled authors with replacement ${draws} times, keeping each author’s comparisons together.${kept} ${uncertainty}`;
  return `<p>${specific[state.arena]}</p>${ordering}
    <p>${count(stats.unique_authors, "author")} wrote ${count(stats.comments, "comment")} across ${count(stats.threads, "thread")}, yielding ${count(stats.raw_quotes, "comparison")}. ${weighting}</p>
    <p>Bradley–Terry gives more credit for beating a strong opponent. A small penalty keeps extreme scores in check. Elo is relative to the comparison field in this view. Shared opponents can separate two ${noun}s, even when nobody compared them directly. Comparisons with unranked ${noun}s are still available to read.</p>
    <p>${resampling}</p>
    <p>We also remove one discussion at a time and fit again. The table flags contenders whose comparisons mostly come from one thread. These checks measure stability within the selected comments. The selection and our reading of each comment can still affect the result.</p>`;
}

function renderRanking() {
  const decisions = state.arena === "decision";
  const personal = state.arena === "personal";
  const timeline = hasTimeline();
  el("decision-table").hidden = !decisions;
  el("rank-table").hidden = decisions;
  el("rank-controls").hidden = !usesJudgmentAxes(state.arena);
  el("family-filter").hidden = state.arena !== "llm";
  el("decision-links").hidden = !decisions || state.key !== "all";
  el("comments-title").textContent = decisions ? "Read the reports" : "Read the comparisons";
  el("top").textContent = decisions ? "↑ Overview" : "↑ Rankings";
  el("timeline").hidden = !timeline;
  el("gap-filter").hidden = !timeline;
  el("ranking-links").hidden = !timeline && !personal;
  el("jump-time").hidden = !timeline;
  for (const button of el("views").querySelectorAll("button")) {
    button.setAttribute("aria-pressed", String(button.dataset.view === state.key));
  }
  if (decisions) return renderDecisions();
  if (timeline) renderTimeline();
  const fit = current();
  const stats = fit.sample_counts;
  const order = displayOrder(fit);
  const first = order.rows[0];
  const choices = views[state.arena];
  const partial = fit.bootstrap_kept < fit.bootstrap_B;
  const scope = partial ? "of comparable author resamples" : "of the time when we resampled authors";
  document.title = `${families.get(state.family) || group().title} · ${choices[state.key][0]} · Anecdata Arena`;
  const ranked = order.rows.length;
  el("sample").textContent = usesJudgmentAxes(state.arena) ? [
    count(stats.raw_quotes, "comparison"), count(stats.comments, "comment"), `${count(ranked, entityNoun(state.arena))} ranked`,
  ].join(" · ") : [
    count(stats.raw_quotes, "comparison"), count(stats.unique_authors, "author"), count(stats.threads, "thread"),
  ].join(" · ");
  el("headline").innerHTML = order.conservative ?
    `${label(first.id)} leads with a conservative score of <strong>${Math.round(first.score)}</strong>.` :
    first && fit.bootstrap_kept && Number.isFinite(first.prob_rank_1) ?
    `${label(first.id)} came first ${partial ? "in " : ""}<strong>${escapeHTML(percentage(first.prob_rank_1))}</strong> ${scope}.` :
    first ? `${label(first.id)} ranks first. Too few comparable resamples for a first-place share.` :
    "Too few linked comparisons for a ranking.";
  const usable = partial && !order.conservative && (!personal || first) ?
    ` We could rank the same group in ${fit.bootstrap_kept.toLocaleString("en-US")} of ${count(fit.bootstrap_B, "resample")}.` : "";
  let scopeNote = choices[state.key][1];
  if (personal && !ranked && stats.raw_quotes) {
    scopeNote += " A ranking needs a connected group with at least five authors per agent. The direct comments are available below.";
  }
  let leader = first;
  if (state.arena === "llm") {
    if (state.key === "all") {
      scopeNote = "We reviewed all four criteria for every pair. All uses explicit choice first, then quality, speed and cost, skipping mixed or missing answers.";
    } else if (state.key === "quality") {
      scopeNote += ` We leave out ${stats.unreported} comparisons without a quality judgment and ${stats.mixed} with mixed results.`;
    } else {
      scopeNote += " Models without Elo can still have direct comparisons in this view.";
    }
    if (state.family) {
      const family = families.get(state.family);
      const releases = order.rows.filter(inFamily);
      leader = releases[0];
      const pairs = viewPairs("llm", state.key).filter(involvesFamily);
      const within = pairs.filter(r => modelFamily(r.a) === modelFamily(r.b)).length;
      const best = releases.length > 1 ? ` highest in the ${family} family` : "";
      el("headline").innerHTML = leader ?
        `${label(leader.id)} ranks${escapeHTML(best)} at <strong>#${leader.rank} of ${ranked}</strong>.` :
        `No ranked ${escapeHTML(family)} releases in this view.`;
      const internal = within ? `, including ${within} between its own releases` : "";
      scopeNote = `${family} appears in ${count(pairs.length, "comparison")}${internal}. ` +
        (hasTimeline() ? "The ranking and timeline use the full field." : scopeNote);
    }
  }
  if (usesJudgmentAxes(state.arena) && leader?.threads_n === 1) {
    el("headline").innerHTML += ` Evidence: ${count(leader.raw_n, "comparison")} from ${hnLink(leader.largest_thread_id, "one thread")}.`;
  }
  el("question").textContent = scopeNote + usable;
  el("column").textContent = names[state.arena];
  renderTable(order);
  const source = partial ? "those resamples" : count(fit.bootstrap_kept, "resample");
  const intervals = fit.leaderboard.some(row => isRanked(row) && hasRankInterval(row.rank_low, row.rank_high));
  el("key").textContent = personal && !ranked ? "" :
    (order.conservative ? "Scores use unrounded values. Switch to Estimated for rank ranges." :
      intervals ? `Where available, ranges show the middle 95% of ranks across ${source}.` :
      "Rank ranges are unavailable in this view.") + " Select a name to read comments.";
  el("method").innerHTML = methodText(fit);
}

function renderTable(order) {
  const fit = current();
  const rows = fit.leaderboard.filter(inFamily);
  if (usesJudgmentAxes(state.arena)) {
    const scores = ratings(fit), {models} = viewEvidence(state.arena, state.key);
    for (const id of group().entities) {
      if (!scores.has(id) && inFamily({id})) rows.push({id, raw_n: models.get(id)?.length ?? 0});
    }
  }
  const ranked = order.rows.length;
  if (state.arena === "personal" && !ranked) {
    el("rank-controls").hidden = el("rank-table").hidden = true;
  }
  el("conservative").disabled = !order.available;
  el("conservative").setAttribute("aria-pressed", String(order.conservative));
  el("estimated").setAttribute("aria-pressed", String(!order.conservative));
  el("rank-table").dataset.order = order.conservative ? "conservative" : "estimated";
  el("rank-metric").textContent = order.conservative ? "Score" : "Rank range";
  el("penalty").hidden = !order.conservative;
  el("order-note").textContent = order.conservative ?
    "Score = Elo − 1.96 × model standard error. Less certain estimates get a larger penalty." :
    order.available ? "Ranked by estimated Elo, without an uncertainty penalty." :
    `Conservative ranking needs a standard error for every ranked ${entityNoun(state.arena)}.`;
  el("family").value = state.family;
  el("family-count").textContent = state.family ?
    `${rows.filter(isRanked).length} ranked · Newest first · Ranks out of ${ranked}` : "";
  el("leaders").innerHTML = rankingRows(order);
  const missing = rows.filter(r => !r.raw_n).map(r => label(r.id));
  const unranked = rows.filter(r => r.raw_n && !isRanked(r));
  const plain = state.arena === "personal" && !ranked;
  const noun = state.arena === "personal" ? "agent" : "model";
  el("missing").hidden = !missing.length && !unranked.length;
  el("missing").innerHTML = missing.length > 8 ?
    `<details><summary>${count(missing.length, noun)} without comparisons in this view</summary>${missing.join(", ")}</details>` :
    missing.length ? `No comparisons in this view for ${missing.join(", ")}.` : "";
  if (unranked.length) {
    const links = unranked.map(r => `<button type="button" class="text-button" data-id="${escapeHTML(r.id)}">${label(r.id)} (${r.raw_n})</button>`);
    const scope = plain ? "with comments" : "with comments outside the ranked group";
    el("missing").innerHTML += `<details${state.family || plain ? " open" : ""}><summary>${count(links.length, noun)} ${scope}</summary>${links.join(", ")}</details>`;
  }
}

function renderFilters() {
  const noun = state.family && !state.gap ? escapeHTML(families.get(state.family)) + " model" : entityNoun(state.arena);
  const option = id => `<option value="${escapeHTML(id)}">${label(id)}</option>`;
  const entities = [...group().entities].sort((a, b) => group().meta[a].label.localeCompare(group().meta[b].label, "en"));
  if (state.arena === "decision") return decisionFilters(entities, option);
  el("first").innerHTML = `<option value="">Any ${noun}</option>` + entities.map(option).join("");
  el("first").value = state.first;
  el("second").innerHTML = '<option value="">Any opponent</option>' +
    entities.filter(id => id !== state.first).map(option).join("");
  el("second").value = state.second;
  el("second").disabled = !state.first;
  el("search").value = state.search;
}

function selectedPairs() {
  const band = hasTimeline() && gapBand();
  const {rows, models, opponents} = viewEvidence(state.arena, state.key);
  const active = state.second ? opponents.get(state.first)?.get(state.second) || [] :
    state.first ? models.get(state.first) || [] : rows;
  if (band) return active.filter(r => inBand(r.gap, band));
  return state.family && !state.first ? active.filter(involvesFamily) : active;
}

function authorCount(pairs) {
  const exact = usesJudgmentAxes(state.arena);
  return new Set(pairs.map(p => exact ? p.au : p.au.toLowerCase())).size;
}

function matchup(pairs) {
  if (!state.first) return "";
  if (state.arena === "decision") return decisionMatchup(pairs);
  if (hasTimeline() && state.gap && !pairs.length) {
    return "<p>No direct comparisons in this release gap. Try Any gap.</p>";
  }
  if (!pairs.length) {
    if (state.second) {
      return `<p>No direct comparisons between ${short(state.first)} and ${short(state.second)} in this view.</p>`;
    }
    return `<p>No comparisons for ${short(state.first)} in this view.</p>`;
  }
  if (!state.second && state.gap) {
    const people = new Set(pairs.map(p => p.au)).size;
    const date = shownDate(group().meta[state.first].launch);
    return `<p><strong>${label(state.first)}</strong> · ${date} · ${count(pairs.length, "comparison")} by ${count(people,"author")}</p>`;
  }
  if (!state.second) {
    const fit = current();
    const row = ratings(fit).get(state.first);
    const authors = row?.authors_n ?? authorCount(pairs);
    const threads = row?.threads_n;
    const note = [];
    if (!isRanked(row)) note.push("No rank or Elo in this view.");
    const axisView = usesJudgmentAxes(state.arena);
    if (isRanked(row) && fit.bootstrap_kept && Number.isFinite(row.prob_rank_1)) note.push(`${axisView ? "Estimated Elo ranked first" : "First"} in ${escapeHTML(percentage(row.prob_rank_1))} of ${count(fit.bootstrap_kept, "comparable resample")}.`);
    if (axisView && threads === 1) {
      note.push(`Leaving out this thread removes every comparison for this ${entityNoun(state.arena)}.`);
    } else if (isRanked(row) && hasRankInterval(row.thread_rank_low, row.thread_rank_high)) {
      const place = range(row.thread_rank_low, row.thread_rank_high);
      const total = fit.sample_counts.threads;
      const runs = fit.thread_fits === total ? "" : ` (${fit.thread_fits} of ${total} runs kept the same contenders)`;
      note.push(`${axisView ? "Estimated rank" : "Rank"} ${place} when we left out one thread at a time${runs}.`);
    }
    return `<p><strong>${label(state.first)}</strong> · ${count(authors, "author")}${threads == null ? "" : ` · ${count(threads, "thread")}`}</p>` +
      (note.length ? `<p>${note.join(" ")}</p>` : "");
  }
  let wins = 0, ties = 0;
  for (const r of pairs) {
    if (r.y === .5) ties++;
    else if ((r.y === 1 ? r.a : r.b) === state.first) wins++;
  }
  const other = pairs.length - ties - wins;
  const tally = [`<strong>${wins}</strong> for ${short(state.first)}`, `<strong>${other}</strong> for ${short(state.second)}`];
  if (ties) tally.push(count(ties, "tie"));
  const authors = authorCount(pairs);
  return `<p>${tally.join(" · ")}</p>
    <p>${count(pairs.length, "direct comment")} by ${count(authors, "author")}, before weighting.</p>`;
}

function commentGroups(pairs) {
  const groups = new Map();
  for (const r of pairs) {
    if (!groups.has(r.u)) groups.set(r.u, []);
    groups.get(r.u).push(r);
  }
  const term = state.search.trim().toLowerCase();
  return [...groups.values()].filter(rows => {
    if (!term) return true;
    const r = rows[0];
    if (usesJudgmentAxes(state.arena) && /^\d{4}-\d\d(?:-\d\d)?$/.test(term)) return r.d.startsWith(term);
    const text = [r.au, r.u, r.st, group().context?.[r.u]];
    for (const p of rows) {
      text.push(p.q, p.note, p.task, group().meta[p.a].label, group().meta[p.b]?.label);
    }
    return text.join(" ").toLowerCase().includes(term);
  }).sort(([a], [b]) => b.d.localeCompare(a.d) || b.u.localeCompare(a.u));
}

function verdict(r) {
  if (state.arena === "decision") return decisionVerdict(r);
  const main = r.y === .5 ? `${short(r.a)} and ${short(r.b)} tied` :
    r.y === 1 ? `${short(r.a)} over ${short(r.b)}` : `${short(r.b)} over ${short(r.a)}`;
  const parts = [];
  const primary = r.y === .5 ? "tie" : r.y === 1 ? r.a : r.b;
  if (hasTimeline()) {
    parts.push(r.gap === 0 ? "Same release day" : count(r.gap, "day") + " apart");
  }
  if (r.judgments) {
    for (const key of judgmentAxes[state.arena]) {
      const answer = r.judgments[key];
      if (answer == null) continue;
      if (state.key !== "all" && answer === primary) continue;
      const name = views[state.arena][key][0];
      const decision = (answer === "tie" || answer === "mixed") ? answer : short(answer);
      parts.push(answer === primary ? name : `${name} → ${decision}`);
    }
  } else if ((state.key === "all" || state.key === "adjusted") && r.tag !== "overall") {
    parts.push(r.tag === "bundled" ? "Bundled" : views[state.arena][r.tag][0]);
  }
  const extra = parts.length ? `<span class="qualifiers"> · ${parts.join(" · ")}</span>` : "";
  return `<p class="verdict">${main}${extra}</p>`;
}

function commentCard(rows) {
  const r = rows[0];
  const report = rows.find(p => p.report?.startsWith("https://"))?.report;
  const reportLink = report ?
    ` · <a href="${escapeHTML(report)}" target="_blank" rel="noopener noreferrer">Author’s report ↗</a>` : "";
  const item = r.u.match(/^https:\/\/news\.ycombinator\.com\/item\?id=(\d+)$/)?.[1];
  const excerpts = [...new Set(rows.map(p => p.q.trim()))];
  const quotes = excerpts.filter(q => !excerpts.some(other => other !== q && other.includes(q)));
  const full = group().context?.[r.u];
  const expand = full && !quotes.includes(full) ?
    `<details class="full"><summary>Full comment</summary><p>${escapeHTML(full)}</p></details>` : "";
  return `<article>
    ${rows.map(verdict).join("")}
    ${[...new Set(rows.map(p => p.note).filter(Boolean))].map(note => `<p class="reading">${escapeHTML(note)}</p>`).join("")}
    ${quotes.map(q => `<blockquote>${escapeHTML(q)}</blockquote>`).join("")}
    ${expand}
    <p class="source">${escapeHTML(r.au)} · <time>${escapeHTML(r.d)}</time> · ${hnLink(item, (r.st || "Hacker News") + " ↗")}${reportLink}</p>
  </article>`;
}

function renderActivity(pairs) {
  el("activity").hidden = !usesJudgmentAxes(state.arena) || !pairs.length;
  if (el("activity").hidden) return;
  el("screened-before").textContent = group().screenedBefore;
  const monthly = new Map(), comments = new Set();
  for (const {u, d} of pairs) {
    if (comments.has(u)) continue;
    comments.add(u);
    const month = d.slice(0, 7);
    monthly.set(month, (monthly.get(month) || 0) + 1);
  }
  const names = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
  const years = [...new Set(group().window.map(d => d.slice(0, 4)).concat([...monthly.keys()].map(k => k.slice(0, 4))))].sort();
  const totals = [];
  el("months").innerHTML = years.map(year => {
    let total = 0;
    const cells = names.map((name, i) => {
      const month = year + "-" + String(i + 1).padStart(2, "0");
      const n = monthly.get(month) || 0;
      total += n;
      return `<button type="button" data-month="${month}" aria-pressed="${state.search === month}" ` +
        `aria-label="${name} ${year}: ${count(n, "comment")}"${n ? "" : " disabled"}>${name}<br>${n || "–"}</button>`;
    });
    totals.push(year + ": " + total.toLocaleString("en-US"));
    return `<div><strong>${year}</strong><div class="months">${cells.join("")}</div></div>`;
  }).join("");
  el("activity-label").textContent = "Comments by posting month · " + totals.join(" · ");
}

function renderEvidence() {
  const pairs = selectedPairs();
  renderActivity(pairs);
  const groups = commentGroups(pairs);
  const pages = Math.max(1, Math.ceil(groups.length / pageSize));
  state.page = Math.max(0, Math.min(pages - 1, state.page));
  const startAt = state.page * pageSize;
  const tallyRows = state.arena === "decision" && state.search.trim() ? groups.flat() : pairs;
  el("matchup").innerHTML = matchup(tallyRows) + pairEstimate();
  const matches = usesJudgmentAxes(state.arena) ? groups.reduce((total, rows) => total + rows.length, 0) : 0;
  const prefix = matches > groups.length ? count(matches, "comparison") + " in " : "";
  el("found").textContent = !pairs.length ? "" : groups.length ?
    prefix + count(groups.length, "comment") + (state.search.trim() ? " matching your search" : " · newest first") :
    "No comments match your search.";
  el("comments").innerHTML = groups.slice(startAt, startAt + pageSize).map(commentCard).join("");
  el("pager").hidden = pages === 1;
  el("prev").disabled = state.page === 0;
  el("next").disabled = state.page === pages - 1;
  el("page").textContent = `${state.page + 1} of ${pages}`;
  el("clear").disabled = !state.first && !state.search && !state.gap && !state.family;
}

function showComments() {
  el("evidence").focus({preventScroll: true});
  el("evidence").scrollIntoView({block: "start"});
}

function selectPair(first = "", second = "") {
  state.first = first;
  state.second = first && second !== first ? second : "";
  if (state.arena === "decision" && state.second && !selectedPairs().length) state.second = "";
  if (hasTimeline() && isRanked(ratings(current()).get(state.second)) && state.second !== state.base) {
    state.base = el("baseline").value = state.second;
    renderPlot();
    renderReleases();
  }
  state.page = 0;
  state.search = "";
  saveRoute();
  renderFilters();
  if (state.arena === "decision") renderDecisionTable();
  else el("leaders").innerHTML = rankingRows(displayOrder(current()));
  renderEvidence();
}

function renderArena() {
  const data = group();
  for (const tab of document.querySelectorAll("[data-arena]")) {
    if (tab.dataset.arena === state.arena) tab.setAttribute("aria-current", "page");
    else tab.removeAttribute("aria-current");
  }
  const buttons = Object.keys(DATA[state.arena].views).map(key =>
    `<button type="button" data-view="${key}">${views[state.arena][key][0]}</button>`);
  el("views").innerHTML = buttons.join("");
  const [from, through] = data.window.map(day => new Date(day + "T00:00:00Z"));
  const month = date => date.toLocaleString("en-US", {month: "short", timeZone: "UTC"});
  const sameYear = from.getUTCFullYear() === through.getUTCFullYear();
  const fromLabel = month(from) + (sameYear ? "" : " " + from.getUTCFullYear());
  const throughLabel = month(through) + " " + through.getUTCFullYear();
  el("period").textContent = "· " + (sameYear && month(from) === month(through) ?
    throughLabel : fromLabel + "–" + throughLabel);
  el("window").textContent = "Hacker News · " + data.window.join(" to ");
  el("report").href = `https://github.com/spoj/anecdata-arena/tree/main/${state.arena}`;
  el("how").open = false;
  renderRanking();
  renderFilters();
  renderEvidence();
}

el("views").addEventListener("click", event => {
  const key = event.target.dataset.view;
  if (!Object.hasOwn(group().views, key) || key === state.key) return;
  const inTime = hasTimeline() && el("timeline").getBoundingClientRect().top <= el("toolbar").offsetHeight + 40;
  const reading = el("evidence").getBoundingClientRect().top <= el("toolbar").offsetHeight + 40;
  state.key = key;
  if (state.arena === "decision") {
    if (!selectedPairs().length) state.second = "";
    if (!selectedPairs().length) state.first = "";
    renderFilters();
  }
  state.page = 0;
  if (!hasTimeline()) state.gap = state.quarter = "";
  else {
    const fit = current();
    state.base = validBaseline(fit, isRanked(ratings(fit).get(state.second)) ? state.second : state.base);
    if (!validGap(state.gap, fit.gaps)) state.gap = "";
  }
  saveRoute(hasTimeline() && inTime && !reading);
  renderRanking();
  renderEvidence();
  if (reading) el("evidence").scrollIntoView({block: "start"});
  else if (inTime && hasTimeline()) showTimeline();
  else window.scrollTo(0, 0);
});
for (const mode of ["conservative", "estimated"]) {
  el(mode).addEventListener("click", () => {
    if (el("rank-controls").hidden || el(mode).disabled) return;
    state.estimated = mode === "estimated";
    saveRoute(state.timeline);
    renderRanking();
    renderEvidence();
  });
}
el("family").addEventListener("change", event => {
  state.family = families.has(event.target.value) ? event.target.value : "";
  state.gap = el("gap").value = "";
  selectPair();
  renderRanking();
});
function readModel(event) {
  const id = event.target.dataset.id;
  if (!group().entities.includes(id)) return;
  state.gap = el("gap").value = "";
  selectPair(id);
  showComments();
}
el("decision-rows").addEventListener("click", readDecision);
el("leaders").addEventListener("click", readModel);
el("missing").addEventListener("click", readModel);
el("first").addEventListener("change", event => selectPair(event.target.value, state.second));
el("second").addEventListener("change", event => selectPair(state.first, event.target.value));
el("months").addEventListener("click", event => {
  const month = event.target.dataset.month;
  if (!month || !/^\d{4}-\d\d$/.test(month)) return;
  state.search = el("search").value = state.search === month ? "" : month;
  state.page = 0;
  renderEvidence();
  el("months").querySelector?.(`[data-month="${month}"]`)?.focus({preventScroll: true});
});
el("search").addEventListener("input", event => {
  state.search = event.target.value;
  state.page = 0;
  renderEvidence();
});
el("clear").addEventListener("click", () => {
  if (state.family && !state.first && !state.gap && !state.search) {
    state.family = "";
    renderRanking();
  }
  state.gap = el("gap").value = "";
  selectPair();
  el("first").focus();
});
el("top").addEventListener("click", () => {
  el("views").querySelector('[aria-pressed="true"]').focus({preventScroll: true});
  window.scrollTo(0, 0);
});
for (const [id, delta] of [["prev", -1], ["next", 1]]) {
  el(id).addEventListener("click", () => {
    state.page += delta;
    renderEvidence();
    showComments();
  });
}
function showTimeline() {
  el("timeline").focus({preventScroll:true});
  el("timeline").scrollIntoView({block:"start"});
}
el("jump-time").addEventListener("click", () => {
  saveRoute(true);
  showTimeline();
});
el("jump-evidence").addEventListener("click", showComments);
el("jump-comments").addEventListener("click", showComments);
el("baseline").addEventListener("change", e => {
  if (!hasTimeline() || !isRanked(ratings(current()).get(e.target.value))) return;
  state.base = e.target.value;
  state.gap = el("gap").value = "";
  selectPair();
  saveRoute(true);
  renderPlot();
  renderReleases();
});
el("coverage").addEventListener("click", e => {
  if (!hasTimeline() || !validGap(e.target.dataset.gap, current().gaps)) return;
  state.gap = el("gap").value = e.target.dataset.gap;
  selectPair();
  showComments();
});
el("gap").addEventListener("change", e => {
  if (!hasTimeline()) return;
  state.gap = validGap(e.target.value, current().gaps) ? e.target.value : "";
  state.page = 0;
  saveRoute();
  renderFilters();
  renderEvidence();
});
el("release-rows").addEventListener("click", e => {
  const id = e.target.dataset.model;
  if (!group().entities.includes(id)) return;
  state.gap = el("gap").value = "";
  selectPair(id, state.base);
  showComments();
});
function showReleases(quarter) {
  state.quarter = quarter;
  renderPlot();
  renderReleases();
  if (!quarter) return showTimeline();
  el("releases").focus({preventScroll:true});
  el("releases").scrollIntoView({block:"start"});
}
el("plot").addEventListener("click", e => {
  const q = e.target.dataset.quarter || e.target.parentElement?.dataset.quarter;
  if (q) showReleases(q === state.quarter ? "" : q);
});
el("all-releases").addEventListener("click", () => showReleases(""));
el("change-base").addEventListener("click", () => {
  showTimeline();
  el("baseline").focus({preventScroll:true});
});
function openRoute() {
  state = readRoute();
  renderArena();
  if (state.timeline) showTimeline();
  else if (state.first || state.gap) showComments();
  else window.scrollTo(0, 0);
}
window.addEventListener("hashchange", openRoute);
openRoute();
