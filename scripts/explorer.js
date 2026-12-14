"use strict";

const el = id => document.getElementById(id);
const DATA = JSON.parse(el("arena-data").textContent);
const start = document.documentElement.dataset.start;
const pageSize = 8;
const names = {llm: "Model", harness: "Harness", personal: "Agent", lang: "Language"};
const views = {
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
    all: ["All", "All agent comparisons, including managed and self-hosted setups."],
    capability: ["Capability", "Which agent could handle more of the work on its own?"],
    polish: ["Setup", "Which agent was easier to set up and use?"],
    trust: ["Trust", "Which agent did people trust with their data and accounts?"],
  },
  lang: {
    all: ["All", "All comparisons, including general preferences and specific tradeoffs."],
    velocity: ["Ease of use", "Which language made it easier to get work done?"],
    performance: ["Performance", "Which gave better performance or more control over resources?"],
    safety: ["Safety", "Which helped prevent mistakes and keep code maintainable?"],
  },
};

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
function viewPairs(arena, key) {
  if (arena === "llm" && key === "history") return historyPairs;
  const pairs = DATA[arena].pairs;
  if (key === "all" || key === "adjusted") return pairs;
  if (arena !== "llm") return pairs.filter(r => r.tag === key);
  const active = [];
  for (const r of pairs) {
    const answer = r.judgments[key];
    if (answer === "tie" || answer === r.a || answer === r.b) {
      active.push({...r, y: answer === "tie" ? .5 : Number(answer === r.a)});
    }
  }
  return active;
}

// The current quality subset reuses both the judgments and the full source text.
Object.assign(DATA.llm.history.context, DATA.llm.context);
const historyPairs = historicalPairs();
const isHistory = () => state.arena === "llm" && state.key === "history";
const validGap = value => value === "long" || DATA.llm.history.stats.gaps.some(b => String(b.start) === value);
const gapBand = () => state.gap === "long" ? {start:90, end:null} :
  DATA.llm.history.stats.gaps.find(b => String(b.start) === state.gap);

function readRoute() {
  const [category, requested, a, b, gapId] = window.location.hash.slice(1).split("/");
  const arena = Object.hasOwn(DATA, category) ? category : start;
  const data = DATA[arena];
  const past = arena === "llm" && requested === "history";
  const key = past || Object.hasOwn(data.views, requested) ? requested : Object.keys(data.views)[0];
  const entities = past ? data.history.entities : data.entities;
  const first = entities.includes(a) ? a : "";
  const second = first && a !== b && entities.includes(b) ? b : "";
  const base = past && a === "base" && entities.includes(b) ? b : (past && second) || "gpt-4o";
  const candidate = a === "gap" ? b : gapId;
  const gap = past && validGap(candidate) ? candidate : "";
  return {arena, key, first, second, page: 0, search: "", gap, base, quarter: ""};
}

let state = readRoute();
const group = () => isHistory() ? DATA.llm.history : DATA[state.arena];
const current = () => group().views[state.key];
const short = id => escapeHTML(group().meta[id].short);
const label = id => escapeHTML(group().meta[id].label);

function saveRoute() {
  const parts = [state.arena];
  if (isHistory() || state.first || state.key !== Object.keys(group().views)[0]) parts.push(state.key);
  if (state.first) {
    parts.push(state.first);
    if (state.second || state.gap) parts.push(state.second);
    if (state.gap) parts.push(state.gap);
  } else if (isHistory()) {
    if (state.gap) parts.push("gap", state.gap);
    else if (state.base !== "gpt-4o") parts.push("base", state.base);
  }
  try {
    history.replaceState(null, "", "#" + parts.join("/"));
  } catch {
    // Some local file viewers restrict history changes. Filtering still works.
  }
}

function rankInterval(row, size) {
  if (row.rank_low == null) return "—";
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

function concentration(row) {
  const n = row.largest_thread_n;
  if (n <= row.raw_n / 2) return "";
  const link = hnLink(row.largest_thread_id, "one thread");
  if (row.threads_n === 1) {
    return `<span class="caution">${count(n, "comparison")} from ${link}</span>`;
  }
  const without = row.rank_without_largest_thread;
  const note = without == null || without === row.rank ? "" : ` · #${without} without it`;
  return `<span class="caution">${n} of ${row.raw_n} from ${link}${note}</span>`;
}

function rankingRows(fit) {
  const rows = fit.leaderboard.filter(r => r.rank != null);
  return rows.map(row => {
    const selected = row.id === state.first || row.id === state.second;
    return `<tr class="${selected ? "selected" : ""}">
      <td class="rank">${row.rank}</td>
      <th scope="row" class="name">
        <button type="button" class="read" data-id="${escapeHTML(row.id)}" aria-label="Read comparisons for ${label(row.id)}">${label(row.id)}</button>
        ${concentration(row)}
      </th>
      <td class="count">${row.raw_n}</td>
      <td class="authors">${row.authors_n}</td>
      <td class="score">${Math.round(row.elo)}</td>
      <td class="range">${rankInterval(row, rows.length)}</td>
    </tr>`;
  }).join("");
}

function methodText(fit) {
  const stats = fit.sample_counts;
  const specific = {
    llm: "The All view keeps the original verdict for each comparison. We read each comment separately for quality, choice, speed and cost. A comment can answer several questions. Mixed or missing answers sit out that view. Only explicit ties count as ties.",
    harness: "Recent comparisons count more. A vote loses half its weight every 180 days. The adjusted view estimates a separate effect for the model family in bundled comparisons. Same model and Interface use distinct sets of comments.",
    personal: "All includes both managed and self-hosted agents. Each narrower view uses only comparisons tagged for that topic.",
    lang: "All includes general preferences. Each narrower view uses only comparisons tagged for that topic.",
  };
  const draws = fit.bootstrap_B.toLocaleString("en-US");
  const kept = fit.bootstrap_kept === fit.bootstrap_B ? "" :
    ` We could rank the same field in ${fit.bootstrap_kept.toLocaleString("en-US")} of those resamples. Only those runs count here.`;
  return `<p>${specific[state.arena]}</p>
    <p>${count(stats.comments, "comment")} yielded ${count(stats.raw_quotes, "comparison")}. We average repeat judgments from one author about the same pair, leaving ${count(stats.net_votes, "vote")}. Ties split a vote.</p>
    <p>Bradley–Terry gives more credit for beating a strong opponent. A small penalty keeps extreme scores in check. Elo is relative to this group. A model can rank above another through shared opponents, even when nobody compared them directly.</p>
    <p>We sampled authors with replacement ${draws} times, keeping each author’s comparisons together.${kept} The range shows the middle 95% of those ranks. The first-place share measures how often the leader stayed first in these samples.</p>
    <p>We also remove one discussion at a time and fit again. The table flags contenders whose comparisons mostly come from one thread. These checks measure stability within the selected comments. The selection and our reading of each comment can still affect the result.</p>`;
}

function renderRanking() {
  el("ranking").hidden = isHistory();
  el("timeline").hidden = !isHistory();
  el("gap-filter").hidden = !isHistory();
  el("top").textContent = isHistory() ? "↑ Timeline" : "↑ Rankings";
  for (const button of el("views").querySelectorAll("button")) {
    button.setAttribute("aria-pressed", String(button.dataset.view === state.key));
  }
  if (isHistory()) return renderHistory();
  const fit = current();
  const stats = fit.sample_counts;
  const first = fit.leaderboard.find(row => row.rank === 1);
  const choices = views[state.arena];
  const partial = fit.bootstrap_kept < fit.bootstrap_B;
  const scope = partial ? "of comparable author resamples" : "of the time when we resampled authors";
  document.title = `${group().title} · ${choices[state.key][0]} · Anecdata Arena`;
  el("sample").textContent = [
    count(stats.raw_quotes, "comparison"), count(stats.unique_authors, "author"), count(stats.threads, "thread"),
  ].join(" · ");
  el("headline").innerHTML = first && first.prob_rank_1 != null ?
    `${label(first.id)} came first ${partial ? "in " : ""}<strong>${escapeHTML(percentage(first.prob_rank_1))}</strong> ${scope}.` :
    "Too few linked comparisons for a stable ranking.";
  const usable = partial ?
    ` We could rank the same group in ${fit.bootstrap_kept.toLocaleString("en-US")} of ${count(fit.bootstrap_B, "resample")}.` : "";
  el("question").textContent = choices[state.key][1] + usable;
  el("column").textContent = names[state.arena];
  el("leaders").innerHTML = rankingRows(fit);
  const missing = fit.leaderboard.filter(r => !r.raw_n).map(r => label(r.id));
  el("missing").hidden = !missing.length;
  el("missing").innerHTML = missing.length ? `No comparisons in this view for ${missing.join(", ")}.` : "";
  const source = partial ? "those resamples" : count(fit.bootstrap_kept, "resample");
  el("key").textContent = `Ranges show the middle 95% of ranks across ${source}. Select a name to read comments.`;
  el("method").innerHTML = methodText(fit);
}

function renderFilters() {
  const noun = names[state.arena].toLowerCase();
  const option = id => `<option value="${escapeHTML(id)}">${label(id)}</option>`;
  const entities = [...group().entities].sort((a, b) => group().meta[a].label.localeCompare(group().meta[b].label, "en"));
  el("first").innerHTML = `<option value="">Any ${noun}</option>` + entities.map(option).join("");
  el("first").value = state.first;
  el("second").innerHTML = '<option value="">Any opponent</option>' +
    entities.filter(id => id !== state.first).map(option).join("");
  el("second").value = state.second;
  el("second").disabled = !state.first;
  el("search").value = state.search;
}

function selectedPairs() {
  const band = isHistory() && gapBand();
  return viewPairs(state.arena, state.key).filter(r =>
    inBand(r.gap, band) &&
    (!state.first || r.a === state.first || r.b === state.first) &&
    (!state.second || r.a === state.second || r.b === state.second)
  );
}

function matchup(pairs) {
  if (!state.first) return "";
  if (isHistory() && state.gap && !pairs.length) {
    return "<p>No direct comparisons in this release gap. Try Any gap.</p>";
  }
  if (!pairs.length) {
    if (state.second) {
      return `<p>No direct comparisons between ${short(state.first)} and ${short(state.second)} in this view.</p>`;
    }
    return `<p>No comparisons for ${short(state.first)} in this view.</p>`;
  }
  if (!state.second && isHistory()) {
    const people = new Set(pairs.map(p => p.au.toLowerCase())).size;
    const date = shownDate(group().meta[state.first].launch);
    return `<p><strong>${label(state.first)}</strong> · ${date} · ${count(pairs.length, "comparison")} by ${count(people,"author")}</p>`;
  }
  if (!state.second) {
    const fit = current();
    const row = fit.leaderboard.find(r => r.id === state.first);
    const note = [];
    if (row.prob_rank_1 != null) note.push(`First in ${escapeHTML(percentage(row.prob_rank_1))} of ${count(fit.bootstrap_kept, "comparable resample")}.`);
    if (row.thread_rank_low != null) {
      const place = range(row.thread_rank_low, row.thread_rank_high);
      const total = fit.sample_counts.threads;
      const runs = fit.thread_fits === total ? "" : ` (${fit.thread_fits} of ${total} runs kept the same contenders)`;
      note.push(`Rank ${place} when we left out one thread at a time${runs}.`);
    }
    return `<p><strong>${label(state.first)}</strong> · ${count(row.authors_n, "author")} · ${count(row.threads_n, "thread")}</p>
      <p>${note.join(" ")}</p>`;
  }
  let wins = 0, ties = 0;
  for (const r of pairs) {
    if (r.y === .5) ties++;
    else if ((r.y === 1 ? r.a : r.b) === state.first) wins++;
  }
  const other = pairs.length - ties - wins;
  const tally = [`<strong>${wins}</strong> for ${short(state.first)}`, `<strong>${other}</strong> for ${short(state.second)}`];
  if (ties) tally.push(count(ties, "tie"));
  const authors = new Set(pairs.map(r => r.gid)).size;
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
    const text = [r.au, r.u, r.st, group().context?.[r.u]];
    for (const p of rows) {
      text.push(p.q, p.note, group().meta[p.a].label, group().meta[p.b].label);
    }
    return text.join(" ").toLowerCase().includes(term);
  }).sort(([a], [b]) => b.d.localeCompare(a.d) || b.u.localeCompare(a.u));
}

function verdict(r) {
  const main = r.y === .5 ? `${short(r.a)} and ${short(r.b)} tied` :
    r.y === 1 ? `${short(r.a)} over ${short(r.b)}` : `${short(r.b)} over ${short(r.a)}`;
  const parts = [];
  const primary = r.y === .5 ? "tie" : r.y === 1 ? r.a : r.b;
  if (isHistory()) {
    parts.push(r.gap === 0 ? "Same release day" : count(r.gap, "day") + " apart");
  } else if (r.judgments) {
    for (const key of ["quality", "preference", "speed", "cost"]) {
      const answer = r.judgments[key];
      if (answer == null) continue;
      if (state.key !== "all" && answer === primary) continue;
      const name = views.llm[key][0];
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
    <p class="source">${escapeHTML(r.au)} · <time>${escapeHTML(r.d)}</time> · ${hnLink(item, (r.st || "Hacker News") + " ↗")}</p>
  </article>`;
}

function renderEvidence() {
  const pairs = selectedPairs();
  const groups = commentGroups(pairs);
  const pages = Math.max(1, Math.ceil(groups.length / pageSize));
  state.page = Math.max(0, Math.min(pages - 1, state.page));
  const startAt = state.page * pageSize;
  el("matchup").innerHTML = matchup(pairs) + (isHistory() ? historyPairText() : "");
  const matches = isHistory() ? groups.reduce((total, group) => total + group.length, 0) : 0;
  const prefix = matches > groups.length ? count(matches, "comparison") + " in " : "";
  el("found").textContent = !pairs.length ? "" : groups.length ?
    prefix + count(groups.length, "comment") + (state.search.trim() ? " matching your search" : " · newest first") :
    "No comments match your search.";
  el("comments").innerHTML = groups.slice(startAt, startAt + pageSize).map(commentCard).join("");
  el("pager").hidden = pages === 1;
  el("prev").disabled = state.page === 0;
  el("next").disabled = state.page === pages - 1;
  el("page").textContent = `${state.page + 1} of ${pages}`;
  el("clear").disabled = !state.first && !state.search && !state.gap;
}

function showComments() {
  el("evidence").focus({preventScroll: true});
  el("evidence").scrollIntoView({block: "start"});
}

function selectPair(first = "", second = "") {
  state.first = first;
  state.second = first && second !== first ? second : "";
  if (isHistory() && state.second && state.second !== state.base) {
    state.base = el("baseline").value = state.second;
    renderPlot();
    renderReleases();
  }
  state.page = 0;
  state.search = "";
  saveRoute();
  renderFilters();
  if (!isHistory()) el("leaders").innerHTML = rankingRows(current());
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
  if (state.arena === "llm") buttons.push('<button type="button" data-view="history">History</button>');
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
  if (isHistory()) el("report").href += "/history";
  el("how").open = false;
  renderRanking();
  renderFilters();
  renderEvidence();
}

el("views").addEventListener("click", event => {
  const key = event.target.dataset.view;
  const past = state.arena === "llm" && key === "history";
  if ((!past && !Object.hasOwn(DATA[state.arena].views, key)) || key === state.key) return;
  if (past || isHistory()) {
    state.key = key;
    state.page = 0;
    state.gap = state.quarter = state.search = "";
    if (!group().entities.includes(state.first)) state.first = state.second = "";
    if (!group().entities.includes(state.second)) state.second = "";
    if (state.second && past) state.base = state.second;
    saveRoute();
    renderArena();
    window.scrollTo(0, 0);
    return;
  }
  const reading = el("evidence").getBoundingClientRect().top <= el("toolbar").offsetHeight + 40;
  state.key = key;
  state.page = 0;
  saveRoute();
  renderRanking();
  renderEvidence();
  if (reading) el("evidence").scrollIntoView({block: "start"});
});
el("leaders").addEventListener("click", event => {
  const id = event.target.dataset.id;
  if (!group().entities.includes(id)) return;
  selectPair(id);
  showComments();
});
el("first").addEventListener("change", event => selectPair(event.target.value, state.second));
el("second").addEventListener("change", event => selectPair(state.first, event.target.value));
el("search").addEventListener("input", event => {
  state.search = event.target.value;
  state.page = 0;
  renderEvidence();
});
el("clear").addEventListener("click", () => {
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
el("jump-comments").addEventListener("click", showComments);
el("baseline").addEventListener("change", e => {
  state.base = e.target.value;
  state.gap = el("gap").value = "";
  selectPair();
  renderPlot();
  renderReleases();
});
el("coverage").addEventListener("click", e => {
  if (!validGap(e.target.dataset.gap)) return;
  state.gap = el("gap").value = e.target.dataset.gap;
  selectPair();
  showComments();
});
el("gap").addEventListener("change", e => {
  state.gap = e.target.value;
  state.page = 0;
  saveRoute();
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
  el("releases").focus({preventScroll:true});
  el("releases").scrollIntoView({block:"start"});
}
el("plot").addEventListener("click", e => {
  const q = e.target.dataset.quarter || e.target.parentElement?.dataset.quarter;
  if (q) showReleases(q === state.quarter ? "" : q);
});
el("all-releases").addEventListener("click", () => showReleases(""));
el("change-base").addEventListener("click", () => {
  window.scrollTo(0, 0);
  el("baseline").focus({preventScroll:true});
});
window.addEventListener("hashchange", () => {
  state = readRoute();
  renderArena();
  if (state.first || state.gap) showComments();
  else window.scrollTo(0, 0);
});
renderArena();
if (state.first || state.gap) showComments();
