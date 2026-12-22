// Exercise the actual script from each generated page without network or npm dependencies.
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const root = path.join(__dirname, "..");

function element(dataset = {}) {
  const listeners = {}, attrs = {};
  return {
    dataset, attrs, value: "", innerHTML: "", textContent: "", offsetHeight: 64,
    addEventListener(event, handler) { listeners[event] = handler; },
    fire(type, target = this) { listeners[type]({target}); },
    setAttribute(key, val) { attrs[key] = val; },
    removeAttribute(key) { delete attrs[key]; },
    getBoundingClientRect() { return {top: 0}; },
    focus() {}, scrollIntoView() {}, scrollTo() {},
  };
}

const scriptFile = file => fs.readFileSync(path.join(__dirname, file), "utf8");
const template = scriptFile("explorer.html");
const liveSource = ["history.js", "decision.js", "explorer.js"].map(scriptFile).join("\n");
function loadPage(route, {live = false, data} = {}) {
  const html = data ? "" : fs.readFileSync(path.join(root, "docs", route, "index.html"), "utf8");
  const [publishedMarkup, tail] = html.split('<script id="arena-data" type="application/json">');
  const [payload, source] = data ? [JSON.stringify(data), ""] : tail.split("</script>\n<script>\n");
  const markup = live ? template.replace("@@INITIAL@@", route || "llm") : publishedMarkup;
  const start = markup.match(/data-start="(\w+)"/)[1];
  assert.equal(start, route || "llm");
  const ids = Object.fromEntries([...markup.matchAll(/\bid="([^"]+)"/g)].map(m => [m[1], element()]));
  const tabs = [...markup.matchAll(/data-arena="(\w+)"/g)].map(m => element({arena: m[1]}));
  ids["arena-data"] = {textContent: payload};
  let buttons = [];
  Object.defineProperty(ids.views, "innerHTML", {
    set(html) { buttons = [...html.matchAll(/data-view="(\w+)"/g)].map(m => element({view: m[1]})); },
  });
  ids.views.querySelectorAll = () => buttons;
  ids.views.querySelector = () => buttons.find(b => b.attrs["aria-pressed"] === "true");
  const document = {
    getElementById(id) { assert.ok(ids[id], "missing #" + id); return ids[id]; },
    documentElement: {dataset: {start}}, querySelectorAll: () => tabs,
  };
  const window = Object.assign(element(), {location: {hash: ""}});
  const history = {replaceState(_state, _title, hash) { window.location.hash = hash; }};
  const context = vm.createContext({document, window, history});
  const api = vm.runInContext((live ? liveSource : source.split("\n</script>")[0]) +
    "\n;({DATA, viewPairs, selectedPairs, commentGroups, commentCard, hnLink, modelFamily, releaseQuarter, state: () => state})",
    context, {filename: "explorer.js", timeout: 4000});
  assert.equal(api.state().arena, start);
  const go = hash => { window.location.hash = hash; window.fire("hashchange"); };
  const choose = key => {
    const button = buttons.find(b => b.dataset.view === key);
    assert.ok(button, "missing view " + key);
    ids.views.fire("click", button);
    assert.equal(ids.views.querySelector().dataset.view, key);
  };
  const select = (id, value) => {
    ids[id].value = value;
    ids[id].fire("change");
  };
  return {ids, document, window, api, go, choose, select, payload};
}

const useSource = process.argv.includes("--source");
const page = loadPage("", {live: useSource});
const {api, ids, go, choose, select, window} = page;
const {DATA, viewPairs} = api;
const checked = {};
const matchups = {tested: 0, no_direct_evidence: 0};
const ranked = row => Number.isInteger(row?.rank) && row.rank > 0 && Number.isFinite(row.elo);
const sample = (items, max) => items.length <= max ? items :
  Array.from({length: max}, (_, i) => items[Math.floor(i * (items.length - 1) / (max - 1))]);
const pairKey = (a, b) => a < b ? `${a}/${b}` : `${b}/${a}`;
const noInvalidValues = /\b(?:NaN|Infinity|undefined|null)\b/;
// Decision reports contain independent verdicts or no verdict at all.
// Count the actual comments behind every table cell in either orientation.
function auditDecisions(arena) {
  const rows = arena.pairs;
  assert.equal(ids["rank-table"].hidden, true);
  assert.equal(ids["decision-table"].hidden, false);
  assert.equal(ids.timeline.hidden, true);
  assert.equal(ids["family-filter"].hidden, true);
  assert.equal(ids["rank-controls"].hidden, true);
  const distinct = (a, key) => new Set(a.map(r => String(r[key]).toLowerCase())).size;
  for (const [key, view] of Object.entries(arena.views)) {
    choose(key);
    const group = viewPairs("decision", key);
    const reports = group.filter(r => !Object.keys(r.judgments).length);
    assert.equal(distinct(group, "au"), view.authors);
    assert.equal(distinct(group, "story"), view.threads);
    assert.equal(distinct(group, "u"), view.comments);
    assert.equal(group.length - reports.length, view.comparisons);
    assert.equal(reports.length, view.notes);
    assert.equal(group.length, api.selectedPairs().length);
    assert.doesNotMatch(ids["decision-rows"].innerHTML, /\bNaN\b|\bundefined\b|<script|<img/i);
    assert.doesNotMatch(api.commentGroups(group).map(api.commentCard).join(""), /\bNaN\b|\bundefined\b|<script\b|<img\b/i);
    for (const row of group) {
      const tag = !Object.keys(row.judgments).length ? "notes" : arena.meta[row.b].baseline ? "baseline" : "direct";
      assert.equal(row.tag, tag);
      assert.ok(!arena.meta[row.a].baseline);
      assert.ok(key === "all" || key === tag);
    }
    if (view.models) {
      const active = new Set(group.flatMap(r => [r.a, r.b]).filter(id => id && !arena.meta[id].baseline));
      assert.equal(view.models.length, active.size);
      for (const m of view.models) {
        assert.ok(active.delete(m.id));
        ids["decision-rows"].fire("click", {dataset: {id: m.id}});
        const selected = group.filter(r => [r.a, r.b].includes(m.id));
        assert.equal(api.selectedPairs().length, selected.length);
        assert.equal(distinct(selected, "u"), m.comments);
        assert.equal(distinct(selected, "au"), m.authors);
        assert.equal(m.direct, selected.filter(r => r.tag === "direct").length);
        assert.equal(m.baseline, selected.filter(r => r.tag === "baseline").length);
        assert.equal(ids.first.value, m.id);
      }
    } else {
      assert.equal(view.matchups.length, new Set(group.map(r => [r.a, r.b].sort().join("/"))).size);
      for (const p of view.matchups) {
        const direct = group.filter(r => [r.a, r.b].includes(p.a) && [r.a, r.b].includes(p.b));
        assert.equal(p.comments, direct.length);
        assert.equal(p.authors, distinct(direct, "au"));
        for (const [axis, tally] of Object.entries(p.tallies)) {
          assert.deepEqual(Array.from(tally), [p.a,p.b,"tie"].map(v => direct.filter(r => r.judgments[axis] === v).length));
        }
        ids["decision-rows"].fire("click", {dataset: {id: p.a, opponent: p.b}});
        assert.equal(window.location.hash, `#decision/${key}/${p.a}/${p.b}`);
        assert.equal(api.selectedPairs().length, p.comments);
        go(`#decision/${key}/${p.b}/${p.a}`);
        assert.equal(api.selectedPairs().length, p.comments);
        for (const [axis, [w,l,t]] of Object.entries(p.tallies)) {
          if (w+l+t) assert.ok(ids.matchup.innerHTML.toLowerCase().includes(`${axis} ${l}–${w}`));
        }
      }
    }
    ids.clear.fire("click");
    checked["decision/" + key] = group.length;
  }
  assert.equal(arena.views.all.comparisons, arena.views.direct.comparisons + arena.views.baseline.comparisons);
  go("#decision");
  ids["decision-rows"].fire("click", {dataset: {id: "jev", section: "direct"}});
  assert.equal(window.location.hash, "#decision/direct/jev");
  select("second", "gemini-decision-1");
  ids.search.fire("input", {value: "50461867"});
  assert.match(ids.matchup.innerHTML, /Quality 0–1/);
  assert.match(ids.comments.innerHTML, /Quality → Gemini Decision 1/);
  assert.match(ids.comments.innerHTML, /Cost → Jev/);
  assert.match(ids.comments.innerHTML, /Full comment/);
  ids.search.fire("input", {value: "no_such_task_ever"});
  assert.equal(ids.matchup.innerHTML, "");
  assert.match(ids.found.textContent, /No comments match/);
  ids.clear.fire("click");
  go("#decision/notes/gemini-decision-2");
  assert.match(ids.comments.innerHTML, /Field note/);
  assert.doesNotMatch(ids.matchup.innerHTML, /Quality|Speed|Cost|Choice/);
  go("#decision/all/__proto__");
  assert.equal(ids.first.value, "");
  assert.equal(api.selectedPairs().length, rows.length);
}

const readRanking = (table = ids.leaders) => [...table.innerHTML.matchAll(/class="rank">(\d+)[\s\S]*?data-id="([^"]+)"/g)]
  .map(([, rank, id]) => [Number(rank), id]);
function conservativeRows(fit) {
  // Compare integer ten-thousandths, independently of the displayed rounding.
  const score = r => 100 * Math.round(r.elo * 100) - 196 * Math.round(r.elo_se_fisher * 100);
  return Array.from(fit.leaderboard).filter(ranked)
    .sort((a, b) => score(b) - score(a) || a.rank - b.rank);
}

const personalAxes = ["capability", "preference", "polish", "trust"];
const primaryPersonal = ["preference", "capability", "polish", "trust"];
const answerOutcome = (row, answer) => answer === "tie" ? .5 : Number(answer === row.a);
const eligible = (row, answer) => [row.a, row.b, "tie"].includes(answer);
for (const [name, arena] of Object.entries(DATA)) {
  assert.equal(loadPage(name, {live: useSource}).payload, page.payload);
  go("#" + name);
  const isPersonal = name === "personal";
  const usesCommentBudget = name === "llm" || isPersonal;
  assert.equal(ids["family-filter"].hidden, name !== "llm");
  if (isPersonal) {
    assert.deepEqual(Object.keys(arena.views), ["all", ...personalAxes]);
    for (const row of arena.pairs) {
      assert.ok(!Object.hasOwn(row, "tag"));
      assert.deepEqual(Object.keys(row.judgments).sort(), [...personalAxes].sort());
      const answer = primaryPersonal.map(key => row.judgments[key]).find(v => eligible(row, v));
      assert.ok(answer);
      assert.equal(row.y, answerOutcome(row, answer));
    }
  }
  if (name === "decision") {
    auditDecisions(arena);
    continue;
  }
  assert.equal(ids["decision-table"].hidden, true);
  for (const [key, fit] of Object.entries(arena.views)) {
    choose(key);
    const entities = arena.entities;
    const rows = viewPairs(name, key);
    const groups = api.commentGroups(rows);
    const size = fit.sample_counts;
    const hasRanking = fit.leaderboard.some(ranked);
    assert.equal(ids["rank-table"].hidden, isPersonal && !hasRanking);
    assert.equal(ids["rank-controls"].hidden, !usesCommentBudget || (isPersonal && !hasRanking));
    assert.equal(ids.activity.hidden, !usesCommentBudget || !rows.length);
    if (usesCommentBudget) {
      assert.equal(new Set(rows.map(r => r.au)).size, size.unique_authors);
      assert.match(arena.screenedBefore, /^\d{4}-\d\d-\d\d \d\d:\d\d UTC$/);
      if (rows.length) assert.equal(ids["screened-before"].textContent, arena.screenedBefore);
    }
    if (isPersonal && key !== "all") {
      assert.deepEqual(Array.from(rows, r => [r.u, r.a, r.b, r.y]),
        Array.from(arena.pairs.filter(r => eligible(r, r.judgments[key])), r =>
          [r.u, r.a, r.b, answerOutcome(r, r.judgments[key])]));
    }
    assert.equal(rows.length, size.raw_quotes);
    assert.equal(groups.length, size.comments);
    assert.equal(new Set(rows.map(r => r.gid)).size, size.net_votes);
    const table = ids.leaders.innerHTML;
    if (usesCommentBudget) {
      const sparse = fit.leaderboard.filter(r => ranked(r) && r.raw_n < 15).length;
      assert.equal((table.match(/Limited evidence/g) || []).length, sparse);
    }
    assert.equal((table.match(/<tr /g) || []).length, fit.leaderboard.filter(ranked).length);
    assert.doesNotMatch(table, noInvalidValues);
    const leader = fit.leaderboard.find(r => ranked(r) && r.rank === 1);
    if (usesCommentBudget && hasRanking) {
      const expected = conservativeRows(fit);
      assert.ok(expected.every(r => Number.isFinite(r.elo_se_fisher) && r.elo_se_fisher >= 0));
      assert.deepEqual(readRanking(), expected.map((r, i) => [i + 1, r.id]));
      assert.equal(ids.conservative.attrs["aria-pressed"], "true");
      assert.equal(ids["rank-metric"].textContent, "Score");
      assert.equal(ids.penalty.hidden, false);
      assert.match(ids["order-note"].textContent, /1\.96/);
      assert.ok(ids.headline.innerHTML.includes(arena.meta[expected[0].id].label));
      assert.doesNotMatch(ids.headline.innerHTML, /%|resample/);
      assert.doesNotMatch(table, /class="extent"|#\d+ without it/);
      const scores = [...table.matchAll(/class="range"[^>]*><strong>(-?\d+)<\/strong>/g)];
      assert.deepEqual(scores.map(m => +m[1]), expected.map(r =>
        Math.round((100 * Math.round(r.elo * 100) - 196 * Math.round(r.elo_se_fisher * 100)) / 10000)));
      ids.estimated.fire("click");
      assert.equal(ids.estimated.attrs["aria-pressed"], "true");
      assert.equal(ids["rank-metric"].textContent, "Rank range");
      assert.equal(ids.penalty.hidden, true);
      assert.deepEqual(readRanking(), Array.from(fit.leaderboard).filter(ranked).map(r => [r.rank, r.id]));
      assert.equal(api.selectedPairs().length, size.raw_quotes);
    }
    assert.ok(ids.headline.innerHTML.includes(leader && leader.prob_rank_1 != null && fit.bootstrap_kept ? "%" : "Too few"));
    if (usesCommentBudget && leader?.threads_n === 1) {
      assert.ok(ids.headline.innerHTML.includes(`item?id=${leader.largest_thread_id}`));
      assert.match(ids.headline.innerHTML, /one thread/);
    }
    if (fit.bootstrap_kept < fit.bootstrap_B && (!isPersonal || hasRanking)) {
      assert.ok(ids.question.textContent.includes(fit.bootstrap_kept.toLocaleString("en-US")));
      assert.ok(ids.question.textContent.includes(fit.bootstrap_B.toLocaleString("en-US")));
    }
    if (usesCommentBudget && hasRanking) {
      ids.conservative.fire("click");
      assert.equal(ids.leaders.innerHTML, table);
    }
    const byPair = new Map(), rawCounts = new Map(), neighbors = new Map(entities.map(id => [id, new Set()]));
    for (const row of rows) {
      const key = pairKey(row.a, row.b);
      if (!byPair.has(key)) byPair.set(key, []);
      byPair.get(key).push(row);
      for (const [a, b] of [[row.a, row.b], [row.b, row.a]]) {
        rawCounts.set(a, (rawCounts.get(a) || 0) + 1);
        neighbors.get(a).add(b);
      }
    }
    const component = new Map();
    for (const model of entities) {
      if (component.has(model)) continue;
      const reach = new Set([model]);
      for (const a of reach) {
        component.set(a, model);
        for (const b of neighbors.get(a)) reach.add(b);
      }
    }
    const unranked = [];
    for (const row of fit.leaderboard) {
      assert.equal(rawCounts.get(row.id) || 0, row.raw_n);
      assert.equal(table.includes('data-id="' + row.id + '"'), ranked(row));
      if (!ranked(row) && row.raw_n) {
        assert.ok(ids.missing.innerHTML.includes('data-id="' + row.id + '"'));
        unranked.push(row);
      }
    }
    for (const row of sample(unranked, 12)) {
      ids.missing.fire("click", {dataset: {id: row.id}});
      assert.equal(api.selectedPairs().length, row.raw_n);
    }
    ids.clear.fire("click");
    assert.ok(!groups.map(api.commentCard).join("").match(/<script\b|<img\b/i));
    // Both orientations; bound DOM renders on large fields. Include direct,
    // indirect, and disconnected pairs when present.
    const bins = [[], [], []];
    for (const [i, a] of entities.entries()) {
      for (let j = i + 1; j < entities.length; j++) {
        const b = entities[j];
        const bin = byPair.has(pairKey(a, b)) ? 0 : component.get(a) === component.get(b) ? 1 : 2;
        bins[bin].push([a, b]);
      }
    }
    const checkMatchup = (a, b) => {
      select("first", a);
      select("second", b);
      const direct = byPair.get(pairKey(a, b)) || [];
      matchups.tested++;
      assert.doesNotMatch(ids.matchup.innerHTML, noInvalidValues);
      assert.deepEqual(Array.from(api.selectedPairs()), direct);
      if (isPersonal) {
        const supported = [a, b].every(id => fit.leaderboard.some(r => r.id === id && ranked(r)));
        assert.equal(ids.matchup.innerHTML.includes("Elo gap unavailable"), !supported);
        assert.equal(ids.matchup.innerHTML.includes("middle 95%"), supported && fit.bootstrap_kept > 0);
        assert.doesNotMatch(ids.matchup.innerHTML, /days? apart|Both released/);
      }
      if (!direct.length) {
        matchups.no_direct_evidence++;
        assert.match(ids.matchup.innerHTML, /No direct comparisons/);
        assert.equal(ids.comments.innerHTML, "");
        if (fit.gaps || isPersonal) {
          const route = new RegExp('href="#' + name + '/' + key + '/([^/"]+)/([^/"]+)"', "g");
          const links = [...ids.matchup.innerHTML.matchAll(route)];
          if (component.get(a) !== component.get(b)) {
            assert.equal(links.length, 0);
          } else {
            assert.ok(links.length >= 2);
            let current = a;
            for (const [, from, to] of links) {
              assert.equal(from, current);
              assert.ok(byPair.has(pairKey(from, to)));
              current = to;
            }
            assert.equal(current, b);
          }
        }
        return;
      }
      const tally = [...ids.matchup.innerHTML.matchAll(/<strong>(\d+)<\/strong>/g)].map(m => +m[1]);
      const winners = direct.map(r => r.y === 1 ? r.a : r.y === 0 ? r.b : null);
      assert.deepEqual(tally, [a, b].map(id => winners.filter(w => w === id).length));
      const nTies = winners.filter(w => !w).length;
      if (nTies) assert.ok(ids.matchup.innerHTML.includes(nTies + " tie"));
      if (usesCommentBudget) {
        const authors = new Set(direct.map(r => r.au)).size;
        assert.match(ids.matchup.innerHTML, new RegExp(`by ${authors.toLocaleString("en-US")} author`));
      }
      assert.equal((ids.comments.innerHTML.match(/<article>/g) || []).length, Math.min(new Set(direct.map(r => r.u)).size, 8));
    };
    for (const bin of bins) for (const [a, b] of sample(bin, 24)) {
      checkMatchup(a, b);
      checkMatchup(b, a);
    }
    ids.clear.fire("click");
    checked[name + "/" + key] = rows.length;
  }
}

// Both timelines are summaries of the active ranking, with no separate history view.
const h = DATA.llm;
assert.equal(h.history, undefined);
assert.equal(h.views.history, undefined);
go("#llm");
assert.equal(api.state().key, "all");
assert.ok(!ids.views.querySelectorAll().some(x => x.dataset.view === "history"));
for (const row of h.views.all.leaderboard.filter(r => r.threads_n === 1)) {
  go("#llm/all/" + row.id);
  assert.match(ids.matchup.innerHTML, /removes every comparison/);
  assert.doesNotMatch(ids.matchup.innerHTML, /when we left out one thread/);
}
go("#llm");
// Two judgments from one author's report share the note and source link.
const reportFixture = {
  ...h.pairs[0], report: "https://example.com/test", note: "One test report"
};
const card = api.commentCard([reportFixture, {...reportFixture}]);
assert.equal(card.match(/href="https:\/\/example\.com\/test"/g)?.length, 1);
assert.equal(card.match(/One test report/g)?.length, 1);
assert.doesNotMatch(api.commentCard([{...reportFixture, report: "javascript:alert(1)"}]), /Author’s report/);
const familyOptions = [...ids.family.innerHTML.matchAll(/<option value="([^"]+)"/g)].map(m => m[1]);
assert.ok(familyOptions.length > 0);
for (const family of sample(familyOptions, 10)) {
  go("#llm/all/family/" + family);
  assert.equal(ids.family.value, family);
  const member = id => api.modelFamily(id) === family;
  const matches = viewPairs("llm", "all").filter(p => member(p.a) || member(p.b));
  assert.equal(api.selectedPairs().length, matches.length);
  const n = matches.length;
  assert.ok(ids.question.textContent.includes(`${n.toLocaleString("en-US")} comparison${n === 1 ? "" : "s"}`));
  const expected = conservativeRows(h.views.all).map((r, i) => ({...r, rank: i + 1})).filter(r => member(r.id));
  if (expected.length) {
    assert.ok(ids.headline.innerHTML.includes(h.meta[expected[0].id].label));
    assert.ok(ids.headline.innerHTML.includes("#" + expected[0].rank + " of "));
  }
  const rows = [...ids.leaders.innerHTML.matchAll(/class="rank">(\d+)[\s\S]*?data-id="([^"]+)"/g)];
  assert.equal(rows.length, expected.length);
  if (expected.length <= 1) assert.doesNotMatch(ids.headline.innerHTML, /highest/);
  let last = "9999";
  for (const [, rank, id] of rows) {
    const match = expected.find(r => r.id === id);
    assert.ok(match);
    assert.ok(last >= h.meta[id].launch);
    last = h.meta[id].launch;
    assert.equal(Number(rank), match.rank);
  }
  choose("quality");
  assert.equal(api.state().family, family);
  const qualified = h.views.quality.leaderboard.filter(ranked);
  assert.equal((ids.leaders.innerHTML.match(/<tr /g) || []).length, qualified.filter(r => member(r.id)).length);
  select("family", "");
  assert.equal(api.selectedPairs().length, h.views.quality.sample_counts.raw_quotes);
  assert.equal(window.location.hash, "#llm/quality");
  assert.equal((ids.leaders.innerHTML.match(/<tr /g) || []).length, qualified.length);
}
// Estimated ordering survives shareable routes and switching questions.
go("#llm/all?sort=estimated");
assert.equal(ids.estimated.attrs["aria-pressed"], "true");
choose("quality");
assert.equal(ids.estimated.attrs["aria-pressed"], "true");
assert.ok(window.location.hash.endsWith("?sort=estimated"));
select("family", familyOptions[0]);
assert.ok(window.location.hash.endsWith("/family/" + familyOptions[0] + "?sort=estimated"));
ids.conservative.fire("click");
assert.equal(window.location.hash, "#llm/quality/family/" + familyOptions[0]);
go("#llm/all?sort=unknown");
assert.equal(ids.conservative.attrs["aria-pressed"], "true");
go("#llm/all/family/__proto__");
assert.equal(ids.family.value, "");
select("family", familyOptions[0]);
assert.equal(window.location.hash, "#llm/all/family/" + familyOptions[0]);
go("#lang");
assert.equal(ids["family-filter"].hidden, true);
for (const key of ["all", "quality"]) {
  go("#llm/" + key);
  const fit = h.views[key], full = viewPairs("llm", key);
  assert.equal(ids.timeline.hidden, false);
  assert.equal(ids.releases.hidden, true);
  const scores = fit.leaderboard.filter(ranked);
  const base = scores.find(r => r.id === "gpt-4o") || scores.find(r => r.rank === 1);
  assert.equal(ids.baseline.value, base?.id || "");
  assert.equal(ids.activity.hidden, false);
  const postingMonth = full[0].d.slice(0, 7);
  const inMonth = new Set(full.filter(r => r.d.startsWith(postingMonth)).map(r => r.u));
  const monthly = [...ids.months.innerHTML.matchAll(/data-month="(\d{4}-\d{2})"[^>]*>\w+<br>(\d+|–)<\/button>/g)];
  assert.equal(monthly.reduce((sum, [, , n]) => sum + (Number(n) || 0), 0), fit.sample_counts.comments);
  assert.equal(Number(monthly.find(([, m]) => m === postingMonth)[2]), inMonth.size);
  ids.months.fire("click", {dataset: {month: postingMonth}});
  assert.equal(ids.search.value, postingMonth);
  assert.ok(ids.found.textContent.includes(inMonth.size.toLocaleString("en-US") + " comment"));
  assert.equal(api.selectedPairs().length, full.length);
  ids.months.fire("click", {dataset: {month: postingMonth}});
  assert.equal(ids.search.value, "");
  assert.ok(ids.sample.textContent.includes(fit.sample_counts.comments.toLocaleString("en-US") + " comments"));
  assert.equal((ids.plot.innerHTML.match(/class="point/g) || []).length, scores.length);
  assert.doesNotMatch(ids.plot.innerHTML, noInvalidValues);
  ids["jump-time"].fire("click");
  assert.equal(window.location.hash, "#llm/" + key + "/time");
  for (const band of fit.gaps) {
    ids.coverage.fire("click", {dataset: {gap: String(band.start)}});
    const rows = api.selectedPairs();
    assert.equal(rows.length, band.comparisons);
    assert.equal(new Set(rows.map(r => [r.a, r.b].sort().join("/"))).size, band.observed);
    assert.equal(rows.filter(r => r.y === .5).length, band.ties);
    if (band.start) {
      const newer = rows.filter(r => r.y !== .5 && (h.meta[r.a].launch > h.meta[r.b].launch) === (r.y === 1));
      assert.equal(newer.length, band.newer);
      assert.equal(rows.length - band.ties - newer.length, band.older);
    }
  }
  go("#llm/" + key + "/gap/long");
  assert.equal(api.selectedPairs().length, full.filter(r => r.gap >= 90).length);
  ids.clear.fire("click");
  assert.equal(api.selectedPairs().length, full.length);
  const alternate = scores.find(r => r.id !== base?.id);
  if (alternate) {
    select("baseline", alternate.id);
    assert.equal(window.location.hash, `#llm/${key}/time/${alternate.id}`);
  }
  const release = h.entities.find(id => id !== ids.baseline.value);
  const period = api.releaseQuarter(h.meta[release].launch);
  ids.plot.fire("click", {dataset: {quarter: period}});
  assert.equal(ids.releases.hidden, false);
  const visible = [...ids["release-rows"].innerHTML.matchAll(/data-model="([^"]+)"/g)].map(m => m[1]).sort();
  assert.deepEqual(visible, Array.from(h.entities.filter(id => api.releaseQuarter(h.meta[id].launch) === period)).sort());
  ids["release-rows"].fire("click", {dataset: {model: release}});
  assert.equal(window.location.hash, `#llm/${key}/${release}` + (ids.baseline.value ? `/${ids.baseline.value}` : ""));
  ids["all-releases"].fire("click");
  assert.equal(ids.releases.hidden, true);
}
go("#llm/history");
assert.equal(api.state().key, "quality");
assert.ok(api.state().timeline);
const qualityScores = h.views.quality.leaderboard.filter(ranked);
const firstQuality = qualityScores[0]?.id;
if (firstQuality) {
  go("#llm/history/base/" + firstQuality);
  assert.equal(ids.baseline.value, firstQuality);
}
const direct = viewPairs("llm", "quality")[0];
go(`#llm/history/${direct.a}/${direct.b}`);
assert.ok(api.selectedPairs().some(p => p.u === direct.u));
assert.equal(api.state().key, "quality");
go("#llm/history/gap/long");
assert.ok(api.selectedPairs().every(r => r.gap >= 90));
choose("preference");
assert.equal(ids.timeline.hidden, true);
assert.equal(api.state().gap, "");
assert.equal(api.selectedPairs().length, h.views.preference.sample_counts.raw_quotes);

// A comparison with different winners for quality and choice.
go("#llm");
const reversal = h.pairs.find(({a, b, judgments: j}) =>
  [a,b].includes(j.quality) && [a,b].includes(j.preference) &&
  j.quality !== j.preference && j.speed == null && j.cost === j.preference);
assert.ok(reversal, "expected a multi-criterion comparison in the full corpus");
const better = reversal.judgments.quality, preferred = reversal.judgments.preference;
ids.leaders.fire("click", {dataset: {id: better}});
assert.equal(ids.first.value, better);
select("second", preferred);
choose("quality");
assert.equal(ids.first.value, better);
assert.equal(ids.second.value, preferred);
assert.equal(window.location.hash, `#llm/quality/${better}/${preferred}`);
const comment = reversal.u.split("=")[1];
const vote = () => api.selectedPairs().find(r => r.u === reversal.u);
assert.equal(vote().y, Number(vote().a === better));
ids.search.fire("input", {value: comment});
assert.ok(ids.comments.innerHTML.includes(h.meta[better].short + " over " + h.meta[preferred].short));
choose("preference");
assert.equal(vote().y, Number(vote().a === preferred));
assert.ok(ids.comments.innerHTML.includes(h.meta[preferred].short + " over " + h.meta[better].short));
choose("speed");
assert.equal(vote(), undefined);
assert.match(ids.found.textContent, /No comments match/);
choose("cost");
assert.equal(vote().y, Number(vote().a === preferred));
ids.clear.fire("click");
assert.equal(ids.search.value, "");
assert.equal(ids.second.disabled, true);
assert.equal(ids.first.value, "");
const firstPage = ids.comments.innerHTML;
ids.next.fire("click");
assert.notEqual(firstPage, ids.comments.innerHTML);
ids.prev.fire("click");
assert.equal(firstPage, ids.comments.innerHTML);
ids.top.fire("click");

go(`#llm/all/${h.entities[0]}/${h.entities.at(-1)}`);
if (!api.selectedPairs().length) assert.match(ids.matchup.innerHTML, /No direct comparisons/);
go("#llm/quality/unknown");
assert.equal(ids.first.value, "");
go("#__proto__/constructor");
assert.equal(api.state().arena, "llm");
assert.equal(api.state().key, "all");
assert.doesNotMatch(api.hnLink("anything", "<script>"), /<script>|href/);

// Render a sparse payload with the working source, not the saved HTML. No
// generated data or snapshot update is needed to exercise changed behavior.
function auditSparseExplorer() {
  const base = "gpt-4o", first = "qwen-fixture", second = "claude-fixture", leaf = "atlas-early",
    island = "nebula-island", peer = "nebula-peer", latest = "atlas-cost";
  const model = (label, launch, extra = {}) => ({label, short: label, launch, story: 123, ...extra});
  const meta = {
    [second]: model("Claude Fixture", "2025-01-02"),
    [base]: model("GPT-4o", "2024-05-13"),
    [leaf]: model("Atlas Early", "2023-02-08", {
      family: "Retro Labs", launch_thread: null, story: null, announcement: "https://release.example/atlas?a=1&b=2",
    }),
    [first]: model("Qwen Fixture", "2025-01-01"),
    [island]: model("Nebula Island", "2022-01-01"),
    [peer]: model("Nebula Peer", "2022-04-01", {story: null, announcement: "javascript:alert(1)"}),
    [latest]: model("Atlas Cost", "2026-12-01", {family: "Retro Labs"}),
  };
  // The remaining releases have no votes in these views but are still browsable.
  for (let i = 0; i < 293; i++) {
    meta[`archive-model-${i}`] = model(`Archive Model ${i}`, "2024-01-01");
  }
  const pairs = [[leaf, first], [first, second], [island, peer], [base, first], [latest, first]].map(([a, b], i) => ({
    a, b, y: 1, au: "person" + i, d: "2026-12-02", u: `https://news.ycombinator.com/item?id=${1000 + i}`,
    st: "Fixture", q: "Comparison " + i, gid: `p${i}`, judgments: i < 3 ? {quality: a} : {cost: a},
  }));
  const fit = (key, order, scores, extras = {}) => {
    const rows = key === "all" ? pairs : pairs.filter(r => r.judgments.quality);
    return {
      bootstrap_B: 20, bootstrap_kept: 0,
      sample_counts: {raw_quotes: rows.length, comments: rows.length, threads: rows.length, net_votes: rows.length,
        unique_authors: rows.length, quality_only: 0, unreported: 2, mixed: 0},
      leaderboard: [...order, ...Object.keys(meta).filter(id => !order.includes(id))].map(id => {
        const at = order.indexOf(id), n = rows.filter(r => r.a === id || r.b === id).length;
        return {id, rank: at < 0 ? null : at + 1, elo: scores[id] ?? null, raw_n: n, authors_n: n,
          threads_n: n, largest_thread_n: n ? 1 : 0, largest_thread_id: "123",
          rank_low: at >= 0 ? 1 : null, rank_high: null};
      }),
      gaps: [{start: 0, end: 0, label: "Same day", possible: 0, observed: 0, comparisons: 0, newer: 0, older: 0, ties: 0}],
      ...extras,
    };
  };
  const data = {llm: {title: "LLMs", window: ["2025-01-01", "2026-12-02"], entities: Object.keys(meta), meta, pairs,
    views: {
      all: fit("all", [first, base, second], {[first]: 1520, [base]: 1500, [second]: 1480}, {
        bootstrap_kept: 3, difference_ranges: {[first]: {[second]: [-48, -21], [base]: [null, 10], [leaf]: [-200, -100]}},
      }),
      quality: fit("quality", [first, second], {[first]: 1510, [second]: 1490}, {difference_ranges: {[first]: null}}),
    },
  }};
  const p = loadPage("llm", {live: true, data}), e = p.ids;
  assert.equal(e.conservative.disabled, true);
  assert.equal(e.estimated.attrs["aria-pressed"], "true");
  assert.equal((e.plot.innerHTML.match(/class="point/g) || []).length, 3);
  assert.doesNotMatch(e.leaders.innerHTML, /class="extent"/);
  assert.match(e["chart-key"].innerHTML, /GPT-4o/);
  assert.match(e.latest.innerHTML, /Atlas Cost vs GPT-4o.*Elo gap unavailable/);
  assert.doesNotMatch(e.latest.innerHTML, /Indirect estimate only/);
  assert.doesNotMatch(e["coverage-note"].innerHTML, noInvalidValues);
  assert.match(e.family.innerHTML, /value="retro-labs">Retro Labs</);
  p.go("#llm/all/family/retro-labs");
  assert.match(e.headline.innerHTML, /No ranked Retro Labs releases/);
  assert.equal(p.api.selectedPairs().length, 2);
  p.go("#llm/all/time/" + leaf);
  assert.equal(e.baseline.value, base);
  assert.doesNotMatch(e.baseline.innerHTML, /atlas|nebula/);
  e.evidence.getBoundingClientRect = () => ({top: 999});
  p.choose("quality");
  assert.equal(e.baseline.value, first);
  assert.equal(p.window.location.hash, "#llm/quality/time");
  assert.match(e.headline.innerHTML, /ranks first.*Too few comparable resamples/);
  assert.doesNotMatch(e.plot.innerHTML, noInvalidValues);
  assert.equal((e.plot.innerHTML.match(/class="point/g) || []).length, 2);
  assert.match(e.plot.innerHTML, /data-quarter="2023"[^>]*\s+aria-label="Show 2023, 1 model, 0 plotted"/);
  assert.match(e.plot.innerHTML, /’22/);
  e.plot.fire("click", {dataset: {quarter: "2023"}});
  assert.match(e["release-rows"].innerHTML, /href="https:\/\/release\.example\/atlas\?a=1&amp;b=2"/);
  assert.match(e["release-rows"].innerHTML, /Unavailable/);
  assert.match(e["release-rows"].innerHTML, /1 · 0 · 0/);
  assert.doesNotMatch(e["release-rows"].innerHTML, /class="(?:dot|band)"|NaN|Infinity/);
  e["release-rows"].fire("click", {dataset: {model: leaf}});
  assert.equal(p.window.location.hash, `#llm/quality/${leaf}/${first}`);
  assert.match(e.matchup.innerHTML, /Elo gap unavailable/);
  assert.match(e.comments.innerHTML, /Comparison 0/);
  p.go(`#llm/quality/${first}/${leaf}`);
  assert.equal(e.baseline.value, first);
  assert.equal(e.second.value, leaf);
  assert.match(e.matchup.innerHTML, /<strong>0<\/strong> for Qwen Fixture/);
  assert.doesNotMatch(e.matchup.innerHTML, / −?\d+ Elo|middle 95%/);
  p.select("second", second);
  assert.equal(e.baseline.value, second);
  assert.match(e.matchup.innerHTML, /\+20 Elo; interval unavailable/);
  p.go(`#llm/all/${first}/${second}`);
  assert.match(e.matchup.innerHTML, /\+40 Elo \(middle 95% from \+21 to \+48\)/);
  p.go(`#llm/all/${first}/${base}`);
  assert.match(e.matchup.innerHTML, /\+20 Elo; interval unavailable/);
  p.go(`#llm/all/${leaf}/${first}`);
  assert.match(e.matchup.innerHTML, /Elo gap unavailable/);
  assert.doesNotMatch(e.matchup.innerHTML, /−200|middle 95%/);
  p.go(`#llm/quality/${leaf}/${second}`);
  assert.match(e.matchup.innerHTML, /Elo gap unavailable/);
  assert.match(e.matchup.innerHTML, /One way the comments connect these models/);
  p.go(`#llm/quality/${island}/${first}`);
  assert.match(e.matchup.innerHTML, /No direct comparisons/);
  assert.doesNotMatch(e.matchup.innerHTML, /class="path"/);
  p.go(`#llm/quality/${latest}`);
  assert.equal(e.first.value, latest);
  assert.match(e.matchup.innerHTML, /No comparisons/);
  p.go(`#llm/all/${latest}/${first}`);
  assert.match(e.matchup.innerHTML, /Elo gap unavailable/);
  assert.match(e.comments.innerHTML, /Comparison 4/);

  // A missing error never becomes an implicit zero. Exact score ties use
  // estimated rank. Sorting must not mutate a single rating or pair.
  const top = data.llm.views.all.leaderboard;
  top[0].elo_se_fisher = 25;
  top[1].elo_se_fisher = 0;
  top[2].elo_se_fisher = null;
  const partial = loadPage("llm", {live: true, data});
  assert.equal(partial.ids.conservative.disabled, true);
  assert.equal(partial.ids.estimated.attrs["aria-pressed"], "true");
  top[0].elo = top[1].elo + 49;
  top[2].elo_se_fisher = 12;
  const tie = loadPage("llm", {live: true, data});
  assert.equal(tie.ids.conservative.disabled, false);
  assert.ok(tie.ids.leaders.innerHTML.indexOf(first) < tie.ids.leaders.innerHTML.indexOf(base));
  const before = JSON.stringify(tie.api.DATA);
  tie.select("first", first);
  tie.select("second", second);
  tie.ids.search.value = "Comparison 1";
  tie.ids.search.fire("input");
  const matched = tie.ids.comments.innerHTML;
  tie.ids.estimated.fire("click");
  assert.equal(tie.ids.comments.innerHTML, matched);
  assert.equal(tie.ids.search.value, "Comparison 1");
  assert.equal(tie.window.location.hash, `#llm/all/${first}/${second}?sort=estimated`);
  tie.ids.conservative.fire("click");
  assert.equal(JSON.stringify(tie.api.DATA), before);

  data.llm.views.quality = fit("quality", [], {}, {difference_ranges: null});
  data.llm.views.quality.leaderboard = data.llm.views.quality.leaderboard.filter(r => r.id !== peer);
  data.llm.window[0] = "2026-01-01";
  const empty = loadPage("llm", {live: true, data});
  empty.go(`#llm/quality/time/${base}`);
  const f = empty.ids;
  assert.equal(f.baseline.value, "");
  assert.equal(f.baseline.disabled, true);
  assert.equal(f.latest.hidden, true);
  assert.match(f["chart-key"].innerHTML, /No ranked baseline/);
  assert.doesNotMatch(f.plot.innerHTML, /grid-line|class="point"|NaN|Infinity/);
  assert.match(f.plot.innerHTML, /data-quarter="2025"/);
  assert.match(f.plot.innerHTML, /data-quarter="Q4 2026"/);
  assert.match(f.missing.innerHTML, /Nebula Peer \(1\)/);
  f.plot.fire("click", {dataset: {quarter: "2022"}});
  assert.match(f["release-rows"].innerHTML, /Nebula Peer<\/button>\s*<small>1 Apr 2022 · 1 total/);
  assert.doesNotMatch(f["release-rows"].innerHTML, /javascript:|class="(?:dot|band)"/);
  f["release-rows"].fire("click", {dataset: {model: island}});
  assert.equal(empty.window.location.hash, `#llm/quality/${island}`);
  assert.match(f.matchup.innerHTML, /No rank or Elo/);
  assert.match(f.comments.innerHTML, /Comparison 2/);
  empty.go(`#llm/quality/${first}/${second}`);
  assert.match(f.matchup.innerHTML, /Elo gap unavailable/);
  assert.match(f.comments.innerHTML, /Comparison 1/);
}
auditSparseExplorer();

function auditPersonalExplorer() {
  const [a, b, c] = ["a-agent", "b-agent", "c-agent"];
  const meta = Object.fromEntries([[a, "A Agent"], [b, "B Agent"], [c, "C Agent"]]
    .map(([id, label]) => [id, {label, short: label}]));
  const url = id => `https://news.ycombinator.com/item?id=${id}`;
  const row = (id, au, d, opponent, y, answers, q) => ({
    a, b: opponent, y, au, d, u: url(id), gid: `${au}/${a}/${opponent}`, st: "Fixture", q,
    judgments: Object.fromEntries(personalAxes.map((key, i) => [key, answers[i]])),
  });
  const pairs = [
    row(100, "Pat", "2025-12-15", b, 0, [a, b, "mixed", "tie"], "More capable but I prefer B."),
    row(100, "Pat", "2025-12-15", c, 1, [null, null, a, c], "A is easier to use than C."),
    row(101, "pat", "2026-01-01", b, 1, ["mixed", null, a, null], "A was easier to set up."),
    row(102, "Kim", "2026-01-05", b, .5, [null, "tie", null, b], "I use both but trust B more."),
    row(103, "Lee", "2026-01-07", b, 0, [null, b, null, null], "I prefer B."),
    row(104, "Val", "2026-02-03", b, 1, [null, null, null, a], "I trust A more."),
  ];
  const fit = key => {
    const rows = key === "all" ? pairs : pairs.filter(r => eligible(r, r.judgments[key]));
    const comments = new Set(rows.map(r => r.u)).size;
    return {
      sample_counts: {raw_quotes: rows.length, comments, threads: comments, net_votes: rows.length,
        unique_authors: new Set(rows.map(r => r.au)).size},
      bootstrap_B: 20, bootstrap_kept: key === "all" ? 10 : 0, thread_fits: 0,
      difference_ranges: key === "all" ? {[b]: {[a]: [-12, 210]}} : {},
      leaderboard: [a, b, c].map((id, i) => {
        const active = rows.filter(r => r.a === id || r.b === id);
        const details = {id, raw_n: active.length, authors_n: new Set(active.map(r => r.au)).size,
          threads_n: new Set(active.map(r => r.u)).size, largest_thread_n: active.length ? 1 : 0, largest_thread_id: "100"};
        return {...details, ...(key === "all" && i < 2 ? {
          rank: i + 1, elo: i === 0 ? 1535 : 1465, elo_se_fisher: i === 0 ? 130 : 90,
          rank_low: 1, rank_high: 2, prob_rank_1: i === 0 ? .6 : .4,
        } : {rank: null, elo: null})};
      }),
    };
  };
  const data = {llm: {pairs: [], entities: []}, personal: {
    title: "Personal agents", window: ["2025-12-15", "2026-02-03"], meta, entities: [a, b, c], pairs,
    context: {[url(100)]: "More capable but I prefer B. A is easier to use than C. Full context <here>."},
    views: Object.fromEntries(["all", ...personalAxes].map(key => [key, fit(key)])),
  }};
  const p = loadPage("personal", {live: true, data}), e = p.ids;
  assert.equal(e["rank-controls"].hidden, false);
  assert.equal(e["family-filter"].hidden, true);
  assert.equal(e.timeline.hidden, true);
  assert.equal(e["jump-time"].hidden, true);
  assert.equal(e["gap-filter"].hidden, true);
  assert.match(e.method.innerHTML, /at least five authors/);
  assert.doesNotMatch(e.method.innerHTML, /timeline|release|family/);
  assert.deepEqual(readRanking(e.leaders), [[1, b], [2, a]]);
  assert.match(e.sample.textContent, /2 agents ranked/);
  assert.match(e.found.textContent, /6 comparisons in 5 comments/);
  assert.match(e["activity-label"].textContent, /2025: 1 · 2026: 4/);
  assert.match(e.months.innerHTML, /Jan 2026: 3 comments/);
  e.months.fire("click", {dataset: {month: "2025-12"}});
  assert.match(e.found.textContent, /2 comparisons in 1 comment matching/);
  assert.match(e.comments.innerHTML, /Full comment/);
  assert.match(e.comments.innerHTML, /Full context &lt;here&gt;/);
  assert.match(e.comments.innerHTML, /B Agent over A Agent.*Capability → A Agent.*Choice.*Setup → mixed.*Trust → tie/);
  e.search.fire("input", {value: "full context"});
  assert.match(e.found.textContent, /2 comparisons in 1 comment matching/);
  e.search.fire("input", {value: "2026-01-01"});
  assert.match(e.found.textContent, /^1 comment matching/);
  assert.match(e.comments.innerHTML, /A was easier to set up/);

  p.go(`#personal/all/${a}/${b}`);
  assert.match(e.matchup.innerHTML, /5 direct comments by 5 authors/);
  assert.match(e.matchup.innerHTML, /\+70 Elo \(middle 95% from −12 to \+210\)/);
  p.go(`#personal/all/${b}/${a}`);
  assert.match(e.matchup.innerHTML, /−70 Elo \(middle 95% from −210 to \+12\)/);
  p.go(`#personal/all/${a}/${b}`);
  assert.match(e.matchup.innerHTML, /1 tie/);
  e.estimated.fire("click");
  assert.equal(p.window.location.hash, `#personal/all/${a}/${b}?sort=estimated`);
  assert.deepEqual(readRanking(e.leaders), [[1, a], [2, b]]);
  assert.match(e.leaders.innerHTML, /class="extent">1–2/);
  p.choose("capability");
  assert.equal(p.window.location.hash, `#personal/capability/${a}/${b}?sort=estimated`);
  assert.equal(e["rank-table"].hidden, true);
  assert.equal(e["rank-controls"].hidden, true);
  assert.match(e.headline.innerHTML, /Too few linked comparisons/);
  assert.match(e.missing.innerHTML, /<details open><summary>2 agents with comments/);
  assert.match(e.matchup.innerHTML, /<strong>1<\/strong> for A Agent/);
  assert.match(e.comments.innerHTML, /A Agent over B Agent.*Choice → B Agent/);
  p.go(`#personal/polish/${a}`);
  assert.match(e.matchup.innerHTML, /No rank or Elo/);
  p.choose("trust");
  assert.match(e.comments.innerHTML, /A Agent and B Agent tied.*Choice → B Agent/);
  p.choose("preference");
  assert.match(e.comments.innerHTML, /A Agent and B Agent tied.*Trust → B Agent/);
  p.go(`#personal/all/${a}/${b}?sort=estimated`);
  assert.deepEqual(readRanking(e.leaders), [[1, a], [2, b]]);
}
auditPersonalExplorer();

// Repeat the fits in JS using exactly the comparison subsets displayed by the page.
const solvers = vm.runInNewContext(fs.readFileSync(path.join(__dirname, "verify_solvers.js"), "utf8") +
  "\n;({buildWinMatrixJS, fitBTJS, fitHarnessJointJS})");
function canonical(rows) {
  return rows.map(row => {
    const sp = [row.a, row.b].sort();
    return {...row, sp, cy: sp[0] === row.a ? row.y : 1 - row.y};
  });
}
// Three pairs on one comment, a reversed repeat on a different comment and
// a tie. The repeated pair scales from 4/3 to 1, keeping its 1:3 split.
const fixture = canonical([
  {a: "a", b: "b", gid: "alice/ab", u: "1", y: 1, au: "alice", age: 0},
  {a: "a", b: "c", gid: "alice/ac", u: "1", y: .5, au: "alice", age: 0},
  {a: "a", b: "d", gid: "alice/ad", u: "1", y: 0, au: "alice", age: 0},
  {a: "b", b: "a", gid: "alice/ab", u: "2", y: 1, au: "alice", age: 0},
]);
const expected = [[0, .25, 1/6, 0], [.75, 0, 0, 0], [1/6, 0, 0, 0], [1/3, 0, 0, 0]];
const fixtureMatrix = solvers.buildWinMatrixJS(fixture, ["a", "b", "c", "d"], "inf", true).W;
for (const [i, row] of fixtureMatrix.entries()) {
  for (const [j, weight] of row.entries()) assert.ok(Math.abs(weight - expected[i][j]) < 1e-12);
}

// A 90-day-old three-pair comment has 1/6 weight per pair. Its newer repeat
// caps at one, preserving the 1:6 split; Alice and alice are separate authors.
const decayedFixture = fixture.map((r, i) => ({...r, age: i < 3 ? 90 : 0})).concat(canonical([
  {a: "a", b: "b", gid: "Alice/ab", u: "3", y: 1, au: "Alice", age: 90},
]));
const decayed = solvers.buildWinMatrixJS(decayedFixture, ["a", "b", "c", "d"], 90, true);
assert.equal(decayed.nAuthors, 2);
assert.deepEqual(Array.from(decayed.authorsN), [2, 2, 1, 1]);
const decayedExpected = [[0, 1/7 + .5, 1/12, 0], [6/7, 0, 0, 0], [1/12, 0, 0, 0], [1/6, 0, 0, 0]];
for (const [i, row] of decayed.W.entries()) {
  for (const [j, weight] of row.entries()) assert.ok(Math.abs(weight - decayedExpected[i][j]) < 1e-12);
}

const llm_weights = {}, personal_weights = {};
const weights = {llm: llm_weights, personal: personal_weights};
function scores(arena, key, lambda, halfLife = "inf") {
  const rows = canonical(viewPairs(arena, key));
  const usesCommentBudget = Object.hasOwn(weights, arena);
  const {W} = solvers.buildWinMatrixJS(rows, DATA[arena].entities, halfLife, usesCommentBudget);
  if (usesCommentBudget) {
    const weightKey = halfLife === "inf" ? key : `${key}_${halfLife}`;
    weights[arena][weightKey] = W.reduce((s, row) => s + row.reduce((a, b) => a + b, 0), 0);
  }
  return solvers.fitBTJS(W, lambda, {betaOnly: true}).beta;
}
const betas = {};
for (const name of Object.keys(DATA)) {
  if (name === "decision") continue;
  for (const key of Object.keys(DATA[name].views)) {
    if (key === "adjusted") continue;
    const lam = key === "all" ? .02 : key === "quality" ? .05 : .08;
    betas[name + "/" + key] = scores(name, key, lam, name === "harness" ? 180 : "inf");
  }
}
betas["personal/all_90"] = scores("personal", "all", .02, 90);
const adjusted = solvers.fitHarnessJointJS(
  canonical(viewPairs("harness", "adjusted")), DATA.harness.entities,
  ["anthropic", "openai", "google", "oss_other"], 180, .02, .25
);
betas["harness/adjusted"] = adjusted.beta;
betas["harness/theta"] = adjusted.theta;
console.log(JSON.stringify({checked, matchups, betas, llm_weights, personal_weights}));
