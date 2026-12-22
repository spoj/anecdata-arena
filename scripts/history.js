"use strict";

function releaseDistance(a, b) {
  const meta = DATA.llm.meta;
  return Math.abs(Date.parse(meta[a].launch) - Date.parse(meta[b].launch)) / 86400000;
}

function inBand(days, band) {
  return !band || days >= band.start && (band.end == null || days <= band.end);
}

function releaseQuarter(date) {
  const year = date.slice(0, 4);
  return year < DATA.llm.window[0].slice(0, 4) ? year :
    "Q" + Math.ceil(Number(date.slice(5, 7)) / 3) + " " + year;
}

function signed(value) {
  const n = Math.round(value);
  return n > 0 ? "+" + n : n < 0 ? "−" + -n : "0";
}

function shownDate(d) {
  const [y, m, day] = d.split("-");
  return Number(day) + " " + "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ")[Number(m)-1] + " " + y;
}

function releaseLink(meta) {
  const date = shownDate(meta.launch);
  const story = meta.launch_thread ?? meta.story;
  if (/^\d+$/.test(story)) return hnLink(story, date);
  if (typeof meta.announcement === "string" && meta.announcement.startsWith("https://")) {
    return `<a href="${escapeHTML(meta.announcement)}" target="_blank" rel="noopener noreferrer">${date}</a>`;
  }
  return date;
}

function validInterval(lo, hi) {
  return Number.isFinite(lo) && Number.isFinite(hi) && lo <= hi;
}

function eloDifference(fit, first, second) {
  const a = ratings(fit).get(first), b = ratings(fit).get(second);
  return isRanked(a) && isRanked(b) ? a.elo - b.elo : null;
}

function differenceInterval(fit, first, second) {
  if (first === second || eloDifference(fit, first, second) === null) return null;
  const ranges = fit.difference_ranges;
  const valid = r => Array.isArray(r) && r.length === 2 && validInterval(...r);
  const direct = ranges?.[second]?.[first];
  if (valid(direct)) return direct;
  const reverse = ranges?.[first]?.[second];
  return valid(reverse) ? [-reverse[1], -reverse[0]] : null;
}

function intervalLabel(interval) {
  return interval ? ` (middle 95% from ${signed(interval[0])} to ${signed(interval[1])})` : "; interval unavailable";
}

function renderGaps() {
  const {gaps} = current();
  const sum = (field, distant) => gaps.filter(b => (b.start >= 90) === distant).reduce((s, b) => s + b[field], 0);
  const coverage = distant => {
    const found = sum("observed", distant), possible = sum("possible", distant);
    return possible ? `<strong>${escapeHTML(percentage(found / possible))}</strong> (${found} of ${possible} pairs)` : "no possible pairs";
  };
  const long = sum("comparisons", true);
  el("coverage-note").innerHTML = `Direct coverage: ${coverage(false)} for releases less than 90 days apart; ${coverage(true)} for releases at least 90 days apart.` +
    (long ? ` <button type="button" data-gap="long">Read all ${long} comparisons across 90+ days</button>.` : "");
  el("gap-rows").innerHTML = gaps.map(b => {
    const ratio = 100 * b.observed / Math.max(b.possible, 1);
    const action = b.comparisons ? `<button class="read" type="button" data-gap="${b.start}">${b.label}</button>` : b.label;
    return `<tr>
      <th scope="row">${action}</th>
      <td><span class="coverage-line" style="--coverage:${ratio}%">${b.observed} / ${b.possible}</span></td>
      <td>${b.comparisons}</td><td>${b.start ? b.newer : "—"}</td>
      <td>${b.start ? b.older : "—"}</td><td>${b.ties}</td>
    </tr>`;
  }).join("");
  el("gap").innerHTML = '<option value="">Any gap</option>' +
    gaps.map(b => `<option value="${b.start}">${b.label}</option>`).join("") +
    '<option value="long">90+ days</option>';
  el("gap").value = state.gap;
}

function renderTimeline() {
  const fit = current();
  el("progress-title").textContent = state.key === "all" ? "Progress over time" : "Quality over time";
  el("baseline").innerHTML = llmReleases.filter(id => isRanked(ratings(fit).get(id))).map(id =>
    `<option value="${escapeHTML(id)}">${label(id)}</option>`).join("") || '<option value="">No ranked baseline</option>';
  el("baseline").value = state.base;
  el("baseline").disabled = !state.base;
  renderPlot();
  renderGaps();
  renderReleases();
  const scope = state.key === "all"
    ? "All uses one verdict per pair: explicit choice, then quality, speed or cost. Choose Quality to compare the work itself."
    : "Quality counts clear judgments of the work itself, including explicit ties.";
  const uncertainty = fit.bootstrap_kept ?
    `Where available, the middle 95% uses score differences from the ${count(fit.bootstrap_kept, "comparable author resample")}.` :
    "Elo intervals are unavailable: no comparable author resamples.";
  el("history-explanation").innerHTML = `<p>${scope} The chart always compares estimated Elo between ranked models. Changing the ranking order does not change these differences. Direct counts include comparisons with unranked models, before weighting.</p>
    <p>${uncertainty} A 100 Elo lead corresponds to about a 64% chance of winning under the model.</p>
    <p>Dates mark the first documented availability used for each named model. Releases before the first year of the comment window are grouped by year; later releases by quarter. The same search rules apply throughout, but people, tasks and models change. See posting months below to check when the evidence was written.</p>`;
}

function renderPlot() {
  const {meta} = group(), fit = current(), base = state.base;
  const periods = new Map(), gaps = new Map();
  for (const id of llmReleases) {
    const period = releaseQuarter(meta[id].launch);
    if (!periods.has(period)) periods.set(period, []);
    periods.get(period).push(id);
    const gap = eloDifference(fit, id, base);
    if (gap !== null) gaps.set(id, gap);
  }
  const values = [0, ...gaps.values()];
  const low = Math.min(...values), high = Math.max(...values);
  const step = Math.max(100, Math.ceil((high - low) / 400) * 100);
  const min = low === high ? -step : step * Math.floor(low / step);
  const max = low === high ? step : step * Math.ceil(high / step);
  const y = v => 100 * (max - v) / (max - min);
  let lines = "";
  if (gaps.size) {
    for (let tick = min; tick <= max; tick += step) {
      lines += `<span class="grid-line${tick ? "" : " zero"}" style="top:${y(tick)}%"><span>${signed(tick)}</span></span>`;
    }
  }
  el("chart-key").innerHTML = base ?
    `Each dot shows a ranked model’s estimated Elo relative to <strong>${label(base)}</strong> (<span class="diamond">◆</span>). Higher is better.` :
    "No ranked baseline in this view. Elo gaps are unavailable; you can still browse releases and read comparisons.";
  el("plot").innerHTML = lines + [...periods].map(([q, ids]) => {
    const ranked = ids.filter(id => gaps.has(id));
    const dots = ranked.map((id, i) => {
      const x = 13 + 74 * (i + .5) / ranked.length;
      return `<span class="point${id === base ? " anchor" : ""}" style="top:${y(gaps.get(id))}%;left:${x}%"
        title="${label(id)} · ${signed(gaps.get(id))} Elo"></span>`;
    }).join("");
    const [period, year] = q.split(" ");
    const badge = year ? `${period}<br>’${year.slice(2)}` : `’${period.slice(2)}`;
    return `<button type="button" class="quarter" data-quarter="${q}" aria-pressed="${state.quarter===q}"
      aria-label="Show ${q}, ${count(ids.length, "model")}, ${ranked.length} plotted">${dots}<span class="period">${badge}</span></button>`;
  }).join("");
  el("plot-caption").textContent = "Select a release period to see all its models, including models without Elo. Estimates include indirect comparisons through shared opponents.";
}

function renderReleases() {
  const {meta} = group(), fit = current(), base = state.base;
  const entities = llmReleases, scores = ratings(fit);
  const {models} = viewEvidence("llm", state.key);
  const byPair = new Map();
  for (const r of models.get(base) || []) {
    const id = r.a === base ? r.b : r.a;
    if (!byPair.has(id)) byPair.set(id, [0,0,0]);
    const win = (r.y === 1 ? r.a : r.b) === id;
    byPair.get(id)[r.y === .5 ? 2 : win ? 0 : 1]++;
  }
  const diff = id => eloDifference(fit, id, base);
  const limits = id => differenceInterval(fit, id, base);
  const latest = entities[entities.length - 1];
  const other = latest === base ? entities[entities.length - 2] : latest;
  el("latest").hidden = !base || !other;
  el("latest").innerHTML = "";
  if (base && other) {
    const n = (byPair.get(other) || []).reduce((a, b) => a + b, 0);
    const gap = diff(other);
    const support = n ? count(n, "direct comparison") : gap === null ? "No direct comparison" : "Indirect estimate only";
    const estimate = gap === null ? "Elo gap unavailable" : `${signed(gap)} Elo${intervalLabel(limits(other))}`;
    el("latest").innerHTML = `<a href="#llm/${state.key}/${escapeHTML(other)}/${escapeHTML(base)}${sortSuffix()}">${label(other)} vs ${label(base)}</a> · ${estimate}. ${support}.`;
  }
  el("releases").hidden = !state.quarter;
  if (!state.quarter) {
    el("release-rows").innerHTML = "";
    return;
  }
  const ends = [0];
  for (const id of entities) {
    const gap = diff(id);
    if (gap !== null) ends.push(gap, ...(limits(id) || []));
  }
  const lo = Math.min(...ends), hi = Math.max(...ends);
  const x = value => hi === lo ? 50 : 100 * (value - lo) / (hi - lo);
  el("change-base").hidden = !base;
  el("release-title").textContent = state.quarter;
  el("release-note").innerHTML = base ?
    `Select a model to compare it with <strong>${label(base)}</strong>. Direct counts show wins, losses and ties for the row model. A dash means no direct evidence. When available, intervals show the middle 95% of resampled Elo gaps.` :
    "No ranked baseline in this view. Select a model to read its comparisons.";
  const visible = entities.filter(id => releaseQuarter(meta[id].launch) === state.quarter);
  el("release-rows").innerHTML = visible.reverse().map(id => {
    const r = scores.get(id), ref = id === base, interval = limits(id), gap = diff(id);
    const direct = byPair.get(id);
    const band = interval ? `<span class="band" style="left:${x(interval[0])}%; width:${x(interval[1])-x(interval[0])}%"></span>` : "";
    const estimate = ref ? "Base" : gap === null ? "Unavailable" : signed(gap);
    const span = interval ? `<small>${signed(interval[0])} to ${signed(interval[1])}</small>` :
      gap !== null && !ref ? '<small>Interval unavailable</small>' : "";
    const graphic = gap === null ? "" : `<span class="track" aria-hidden="true"><span class="zero-mark" style="left:${x(0)}%"></span>${band}
      <span class="dot" style="left:${x(gap)}%"></span></span>`;
    const total = r?.raw_n ?? models.get(id)?.length ?? 0;
    const authors = r?.authors_n ?? new Set(models.get(id)?.map(row => row.au)).size;
    const sparse = total > 0 && total < 15 ? '<small class="caution">Limited evidence</small>' : "";
    return `<tr class="${ref ? "selected" : ""}">
      <th scope="row"><button type="button" class="read" data-model="${escapeHTML(id)}">${label(id)}</button>
        <small>${releaseLink(meta[id])} · ${total} total</small>${sparse}</th>
      <td class="wide">${authors}</td>
      <td class="wide">${graphic}</td>
      <td>${estimate}${span}</td>
      <td>${ref || !base ? "" : direct ? direct.join(" · ") : "—"}</td>
    </tr>`;
  }).join("");
}

// Show one short route through actual comments when no one discussed this pair.
// Among equally short paths, prefer the one with the most support on its weakest edge.
function indirectPath(first, second) {
  const edges = viewEvidence(state.arena, state.key).opponents;
  if (!edges.has(second) || edges.get(first)?.has(second)) return "";
  const seen = new Set();
  let level = new Map([[first, {support: Infinity, links: []}]]);
  while (level.size && !level.has(second)) {
    const next = new Map();
    for (const a of level.keys()) seen.add(a);
    for (const [a, path] of level) {
      for (const [b, rows] of edges.get(a) || []) {
        const n = rows.length;
        const support = Math.min(n, path.support);
        if (seen.has(b) || support <= (next.get(b)?.support || 0)) continue;
        next.set(b, {support, links: [...path.links, {a, b, n}]});
      }
    }
    level = next;
  }
  if (!level.size) return "";
  const links = level.get(second).links.map(({a, b, n}) =>
    `<a href="#${state.arena}/${state.key}/${escapeHTML(a)}/${escapeHTML(b)}${sortSuffix()}">${label(a)} vs ${label(b)} · ${count(n, "comment")} ↗</a>`);
  return `<div class="path">One way the comments connect these ${entityNoun(state.arena)}s${links.join("")}</div>`;
}

function pairEstimate() {
  const {first, second} = state;
  if (!first || !second || !(hasTimeline() || state.arena === "personal")) return "";
  const h = group(), fit = current();
  const diff = eloDifference(fit, first, second);
  const names = `${label(first)} vs ${label(second)}`;
  const estimate = diff === null ? `Elo gap unavailable for ${names} in this view.` :
    `Estimate from the full ${views[state.arena][state.key][0]} ranking for ${names} · ${signed(diff)} Elo${intervalLabel(differenceInterval(fit, first, second))}.`;
  const comparison = `<p>${estimate}</p>` + indirectPath(first, second);
  if (!hasTimeline()) return comparison;
  const days = releaseDistance(first, second);
  const dates = [first, second].map(id => shownDate(h.meta[id].launch));
  const gap = days ? `${dates.join(" and ")} · ${count(days, "day")} apart` : `Both released ${dates[0]}`;
  return `<p>${gap}</p>` + comparison;
}
