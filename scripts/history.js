"use strict";

// History is a separate, quality-only fit. References to the current models
// reuse the existing judgment rows so a refresh cannot leave a stale copy.
function historicalPairs() {
  const h = DATA.llm.history;
  const pairs = [...h.pairs, ...viewPairs("llm", "quality")];
  return pairs.map(p => ({...p, gap: releaseDistance(p.a, p.b)}));
}

function releaseDistance(a, b) {
  const meta = DATA.llm.history.meta;
  return Math.abs(Date.parse(meta[a].launch) - Date.parse(meta[b].launch)) / 86400000;
}

function inBand(days, band) {
  return !band || days >= band.start && (band.end == null || days <= band.end);
}

function releaseQuarter(date) {
  const year = date.slice(0, 4);
  return year === "2024" ? "2024" : "Q" + Math.ceil(Number(date.slice(5, 7)) / 3) + " " + year;
}

function signed(value) {
  const n = Math.round(value);
  return n > 0 ? "+" + n : n < 0 ? "−" + -n : "0";
}

function shownDate(d) {
  const [y, m, day] = d.split("-");
  return Number(day) + " " + "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ")[Number(m)-1] + " " + y;
}

function renderGaps() {
  const {gaps} = group().stats;
  const sum = (field, distant) => gaps.filter(b => (b.start >= 90) === distant).reduce((s, b) => s + b[field], 0);
  const share = distant => percentage(sum("observed", distant) / sum("possible", distant));
  el("coverage-note").innerHTML = `We found direct comparisons for <strong>${share(false)}</strong> of pairs released less than 90 days apart. For releases at least 90 days apart, coverage fell to <strong>${share(true)}</strong> (${sum("observed", true)} of ${sum("possible", true)} pairs). <button type="button" data-gap="long">Read all ${sum("comparisons", true)} comparisons across 90+ days</button>.`;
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

function renderHistory() {
  const h = group(), fit = h.stats, size = fit.sample_counts;
  document.title = "LLM history · Anecdata Arena";
  el("sample").textContent = count(size.raw_quotes, "comparison") + " · " +
    count(size.unique_authors, "author") + " · " + count(h.entities.length, "model");
  el("baseline").innerHTML = h.entities.map(id =>
    `<option value="${id}">${label(id)}</option>`).join("");
  el("baseline").value = state.base;
  renderPlot();
  renderGaps();
  renderReleases();
  el("history-explanation").innerHTML = `<p>History combines earlier comparisons with the current Quality judgments. We fit all releases together. Each author gets at most one vote per pair, with ties split evenly. Direct counts show the raw judgments.</p>
    <p>Bradley–Terry estimates quality through both direct comparisons and shared opponents. An estimated 100 Elo lead corresponds to about a 64% chance of winning under the model. Each gap is measured against the selected baseline within this fit. The current leaderboard uses a smaller set of models and its own scale.</p>
    <p>The intervals use score differences within each resample. ${fit.bootstrap_kept.toLocaleString("en-US")} of ${fit.bootstrap_B.toLocaleString("en-US")} author resamples kept all models connected. The middle 95% shows sensitivity to which authors were sampled. People, tasks and model versions also changed over time.</p>
    <p>Release dates refer to the first public version of each named model. The 2024 models were still in use in 2025. Selecting a quarter filters the model list. The graph and the release-gap counts always use the full sample.</p>`;
}

function renderPlot() {
  const {stats, meta, entities} = group();
  const base = state.base;
  const elo = Object.fromEntries(stats.leaderboard.map(r => [r.id, r.elo]));
  const gap = id => elo[id] - elo[base];
  const values = entities.map(gap);
  const step = Math.max(100, Math.ceil((Math.max(...values) - Math.min(...values)) / 400) * 100);
  const min = step * Math.floor(Math.round(Math.min(...values)) / step);
  const max = step * Math.ceil(Math.round(Math.max(...values)) / step);
  const y = v => 100 * (max - v) / Math.max(1, max - min);
  const quarters = new Map();
  for (const id of entities) {
    const q = releaseQuarter(meta[id].launch);
    if (!quarters.has(q)) quarters.set(q, []);
    quarters.get(q).push(id);
  }
  let lines = "";
  for (let tick = min; tick <= max; tick += step) {
    lines += `<span class="grid-line${tick ? "" : " zero"}" style="top:${y(tick)}%"><span>${signed(tick)}</span></span>`;
  }
  el("chart-key").innerHTML = `Each dot shows estimated quality in Elo relative to <strong>${label(base)}</strong> (<span class="diamond">◆</span>). Higher is better.`;
  el("plot").innerHTML = lines + [...quarters].map(([q, ids]) => {
    const dots = ids.map((id, i) => {
      const x = 13 + 74 * (i + .5) / ids.length;
      return `<span class="point${id === base ? " anchor" : ""}" style="top:${y(gap(id))}%;left:${x}%"
        title="${label(id)} · ${signed(gap(id))} Elo"></span>`;
    }).join("");
    const [period, year] = q.split(" ");
    const badge = year ? `${period}<br>’${year.slice(2)}` : "’24";
    const summary = ids.map(id => label(id) + " " + signed(gap(id)) + " Elo").join(", ");
    return `<button type="button" class="quarter" data-quarter="${q}" aria-pressed="${state.quarter===q}"
      aria-label="Show ${q}, ${summary}">${dots}<span class="period">${badge}</span></button>`;
  }).join("");
  el("plot-caption").textContent = "Select a quarter to see its models. Estimates include indirect comparisons through shared opponents.";
  el("all-releases").disabled = !state.quarter;
}

function renderReleases() {
  const {stats, entities, meta} = group(), base = state.base;
  const ratings = new Map(stats.leaderboard.map(r => [r.id, r]));
  const byPair = new Map();
  for (const r of historyPairs) {
    if (r.a !== base && r.b !== base) continue;
    const id = r.a === base ? r.b : r.a;
    if (!byPair.has(id)) byPair.set(id, [0,0,0]);
    const win = (r.y === 1 ? r.a : r.b) === id;
    byPair.get(id)[r.y === .5 ? 2 : win ? 0 : 1]++;
  }
  const ranges = stats.difference_ranges[base] || {};
  const diff = id => ratings.get(id).elo - ratings.get(base).elo;
  const latest = entities[entities.length - 1];
  const other = base === latest ? entities[0] : latest;
  const n = (byPair.get(other) || []).reduce((a,b) => a+b, 0);
  const support = n ? count(n, "direct comparison") : "Indirect estimate only";
  const limits = ranges[other];
  const interval = limits ? ` (middle 95% from ${signed(limits[0])} to ${signed(limits[1])})` : "";
  el("latest").innerHTML = `<a href="#llm/history/${other}/${base}">${label(other)} vs ${label(base)}</a> · ${signed(diff(other))} Elo${interval}. ${support}.`;
  const ends = [...Object.values(ranges).flat(), ...entities.map(diff)];
  const lo = Math.min(...ends), hi = Math.max(...ends);
  const x = value => 100 * (value - lo) / Math.max(1, hi - lo);
  el("release-title").textContent = state.quarter || "All releases";
  el("release-note").innerHTML = `Select a model to compare it with <strong>${label(base)}</strong>. Direct counts show wins, losses and ties for the row model. A dash means no direct evidence. Ranges show the middle 95% of resampled Elo gaps.`;
  const visible = entities.filter(id => !state.quarter || releaseQuarter(meta[id].launch) === state.quarter);
  el("release-rows").innerHTML = visible.reverse().map(id => {
    const r = ratings.get(id), ref = id === base, interval = ranges[id];
    const direct = byPair.get(id);
    const band = interval ? `<span class="band" style="left:${x(interval[0])}%; width:${x(interval[1])-x(interval[0])}%"></span>` : "";
    const estimate = ref ? "Base" : signed(diff(id));
    const span = interval ? `<small>${signed(interval[0])} to ${signed(interval[1])}</small>` : "";
    const date = shownDate(meta[id].launch);
    const sparse = r.raw_n < 15 ? '<small class="caution">Limited evidence</small>' : "";
    return `<tr class="${ref ? "selected" : ""}">
      <th scope="row"><button type="button" class="read" data-model="${id}">${label(id)}</button>
        <small>${hnLink(String(meta[id].story),date)} · ${r.raw_n} total</small>${sparse}</th>
      <td class="wide">${r.authors_n}</td>
      <td class="wide"><span class="track"><span class="zero-mark" style="left:${x(0)}%"></span>${band}
        <span class="dot" style="left:${x(diff(id))}%"></span></span></td>
      <td>${estimate}${span}</td>
      <td>${ref ? "" : direct ? direct.join(" · ") : "—"}</td>
    </tr>`;
  }).join("");
}

// Show one short route through actual comments when no one discussed this pair.
// Among equally short paths, prefer the one with the most support on its weakest edge.
function indirectPath(first, second) {
  const edges = new Map(group().entities.map(id => [id, new Map()]));
  for (const {a, b} of historyPairs) {
    const n = (edges.get(a).get(b) || 0) + 1;
    edges.get(a).set(b, n);
    edges.get(b).set(a, n);
  }
  if (edges.get(first).has(second)) return "";
  const seen = new Set();
  let level = new Map([[first, {support: Infinity, links: []}]]);
  while (level.size && !level.has(second)) {
    const next = new Map();
    for (const a of level.keys()) seen.add(a);
    for (const [a, path] of level) {
      for (const [b, n] of edges.get(a)) {
        const support = Math.min(n, path.support);
        if (seen.has(b) || support <= (next.get(b)?.support || 0)) continue;
        next.set(b, {support, links: [...path.links, {a, b, n}]});
      }
    }
    level = next;
  }
  if (!level.size) return "";
  const links = level.get(second).links.map(({a, b, n}) =>
    `<a href="#llm/history/${a}/${b}">${label(a)} vs ${label(b)} · ${count(n, "comment")} ↗</a>`);
  return `<div class="path">One way the comments connect these models${links.join("")}</div>`;
}

function historyPairText() {
  const {first, second} = state;
  if (!first || !second) return "";
  const h = group(), scores = h.stats.leaderboard;
  const elo = id => scores.find(row => row.id === id).elo;
  const diff = elo(first) - elo(second);
  const ci = h.stats.difference_ranges[second]?.[first];
  const estimate = `${label(first)} vs ${label(second)} · ${signed(diff)} Elo`;
  const uncertainty = ci ? ` (middle 95% from ${signed(ci[0])} to ${signed(ci[1])})` : "";
  const days = releaseDistance(first, second);
  const dates = [first, second].map(id => shownDate(h.meta[id].launch));
  const gap = days ? `${dates.join(" and ")} · ${count(days, "day")} apart` : `Both released ${dates[0]}`;
  return `<p>${gap}</p><p>Estimate using all comparisons for ${estimate}${uncertainty}.</p>` +
    indirectPath(first, second);
}
