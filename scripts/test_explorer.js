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

function loadPage(route) {
  const html = fs.readFileSync(path.join(root, "docs", route, "index.html"), "utf8");
  const [markup, tail] = html.split('<script id="arena-data" type="application/json">');
  const [payload, source] = tail.split("</script>\n<script>\n");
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
  const api = vm.runInContext(source.split("\n</script>")[0] +
    "\n;({DATA, viewPairs, selectedPairs, commentGroups, commentCard, hnLink, state: () => state})",
    context, {filename: "explorer.js", timeout: 4000});
  assert.equal(api.state().arena, start);
  const go = hash => { window.location.hash = hash; window.fire("hashchange"); };
  const choose = key => {
    const button = buttons.find(b => b.dataset.view === key);
    assert.ok(button, "missing view " + key);
    ids.views.fire("click", button);
    assert.equal(ids.views.querySelector().dataset.view, key);
  };
  const select = (id, value) => ids[id].fire("change", {value});
  return {ids, document, window, api, go, choose, select, payload};
}

const page = loadPage("");
const {api, ids, go, choose, select, window} = page;
const {DATA, viewPairs} = api;
const checked = {};
const matchups = {tested: 0, no_direct_evidence: 0};
// Decision reports contain independent verdicts or no verdict at all.
// Count the actual comments behind every table cell in either orientation.
function auditDecisions(arena) {
  const rows = arena.pairs;
  assert.equal(ids["rank-table"].hidden, true);
  assert.equal(ids["decision-table"].hidden, false);
  assert.equal(ids.timeline.hidden, true);
  assert.equal(ids["family-filter"].hidden, true);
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

for (const [name, arena] of Object.entries(DATA)) {
  assert.equal(loadPage(name).payload, page.payload);
  go("#" + name);
  if (name === "decision") {
    auditDecisions(arena);
    continue;
  }
  assert.equal(ids["rank-table"].hidden, false);
  assert.equal(ids["decision-table"].hidden, true);
  for (const [key, fit] of Object.entries(arena.views)) {
    choose(key);
    const entities = arena.entities;
    const rows = viewPairs(name, key);
    const groups = api.commentGroups(rows);
    const size = fit.sample_counts;
    assert.equal(rows.length, size.raw_quotes);
    assert.equal(groups.length, size.comments);
    assert.equal(new Set(rows.map(r => r.gid)).size, size.net_votes);
    const table = ids.leaders.innerHTML;
    if (fit.gaps) {
      const sparse = fit.leaderboard.filter(r => r.raw_n && r.raw_n < 15).length;
      assert.equal((table.match(/Limited evidence/g) || []).length, sparse);
    }
    assert.equal((table.match(/<tr /g) || []).length, fit.leaderboard.filter(r => r.rank != null).length);
    assert.doesNotMatch(table, /NaN|undefined/);
    assert.ok(ids.headline.innerHTML.includes(fit.bootstrap_kept ? "%" : "Too few"));
    const leader = fit.leaderboard.find(r => r.rank === 1);
    if (name === "llm" && leader?.threads_n === 1) {
      assert.ok(ids.headline.innerHTML.includes(`item?id=${leader.largest_thread_id}`));
      assert.match(ids.headline.innerHTML, /one thread/);
    }
    if (fit.bootstrap_kept < fit.bootstrap_B) {
      assert.ok(ids.question.textContent.includes(fit.bootstrap_kept.toLocaleString("en-US")));
      assert.ok(ids.question.textContent.includes(fit.bootstrap_B.toLocaleString("en-US")));
    }
    for (const row of fit.leaderboard) {
      const selected = rows.filter(r => [r.a, r.b].includes(row.id));
      assert.equal(selected.length, row.raw_n);
      assert.equal(table.includes('data-id="' + row.id + '"'), row.rank != null);
      if (row.rank == null && row.raw_n) {
        assert.ok(ids.missing.innerHTML.includes('data-id="' + row.id + '"'));
        ids.missing.fire("click", {dataset: {id: row.id}});
        assert.equal(api.selectedPairs().length, selected.length);
        ids.clear.fire("click");
      }
    }
    assert.ok(!groups.map(api.commentCard).join("").match(/<script\b|<img\b/i));
    // Test both orders. Changing the order may change the labels on the
    // tally, but should never change the winner or the source comments.
    for (const a of entities) {
      ids.leaders.fire("click", {dataset: {id: a}});
      for (const b of entities) {
        if (a === b) continue;
        select("second", b);
        const direct = rows.filter(r => (r.a === a && r.b === b) || (r.a === b && r.b === a));
        matchups.tested++;
        if (!direct.length) {
          matchups.no_direct_evidence++;
          assert.match(ids.matchup.innerHTML, /No direct comparisons/);
          assert.equal(ids.comments.innerHTML, "");
          if (fit.gaps) {
            const links = [...ids.matchup.innerHTML.matchAll(/href="#llm\/(?:all|quality)\/([^/"]+)\/([^/"]+)"/g)];
            assert.ok(links.length >= 2);
            let current = a;
            for (const [, from, to] of links) {
              assert.equal(from, current);
              assert.ok(rows.some(r => (r.a === from && r.b === to) || (r.b === from && r.a === to)));
              current = to;
            }
            assert.equal(current, b);
          }
          continue;
        }
        const tally = [...ids.matchup.innerHTML.matchAll(/<strong>(\d+)<\/strong>/g)].map(m => +m[1]);
        const winners = direct.map(r => r.y === 1 ? r.a : r.y === 0 ? r.b : null);
        assert.deepEqual(tally, [a, b].map(id => winners.filter(w => w === id).length));
        const nTies = winners.filter(w => !w).length;
        if (nTies) assert.ok(ids.matchup.innerHTML.includes(nTies + " tie"));
        assert.equal(api.selectedPairs().length, direct.length);
        assert.equal((ids.comments.innerHTML.match(/<article>/g) || []).length, Math.min(direct.length, 8));
      }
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
assert.ok(ids.leaders.innerHTML.includes('data-id="gpt-4o"'));
assert.ok(ids.leaders.innerHTML.includes('data-id="gpt-6.3-astra"'));
assert.ok(!ids.views.querySelectorAll().some(x => x.dataset.view === "history"));
for (const row of h.views.all.leaderboard.filter(r => r.threads_n === 1)) {
  go("#llm/all/" + row.id);
  assert.match(ids.matchup.innerHTML, /removes every comparison/);
  assert.doesNotMatch(ids.matchup.innerHTML, /when we left out one thread/);
}
go("#llm");
// Two judgments from one author's report share the note and source link.
const ctRows = h.pairs.filter(p => p.u.endsWith("=50917778"));
assert.ok(ctRows.length >= 2);
const card = api.commentCard(ctRows);
assert.equal(card.match(/href="https:\/\/radaibench\.org\//g)?.length, 1);
assert.equal(card.match(/RadAIBench test/g)?.length, 1);
assert.doesNotMatch(api.commentCard([{...ctRows[0], report: "javascript:alert(1)"}]), /Author’s report/);
for (const [family, newest, minimum] of [
  ["qwen", "qwen4-35b", 7], ["deepseek", "deepseek-v4.1-flash-1214", 7], ["kimi", "kimi-k3.1-pro", 7],
  ["gemini", "gemini-helium", 6], ["muse", "muse-glimmer-1.5", 2],
]) {
  go("#llm/all/family/" + family);
  assert.equal(ids.family.value, family);
  const matches = viewPairs("llm", "all").filter(p => p.a.startsWith(family) || p.b.startsWith(family));
  assert.equal(api.selectedPairs().length, matches.length);
  assert.ok(ids.question.textContent.includes(matches.length + " comparisons"));
  const expected = h.entities.filter(id => id.startsWith(family));
  assert.ok(expected.length >= minimum && expected.includes(newest));
  const rows = [...ids.leaders.innerHTML.matchAll(/class="rank">(\d+)[\s\S]*?data-id="([^"]+)"/g)];
  assert.equal(rows.length, expected.length);
  assert.equal(rows[0][2], newest);
  if (expected.length === 1) {
    assert.doesNotMatch(ids.headline.innerHTML, /highest/);
    assert.doesNotMatch(ids.question.textContent, /including 0/);
  }
  let last = "9999";
  for (const [, rank, id] of rows) {
    assert.ok(expected.includes(id));
    assert.ok(last >= h.meta[id].launch);
    last = h.meta[id].launch;
    assert.equal(Number(rank), h.views.all.leaderboard.find(r => r.id === id).rank);
  }
  choose("quality");
  assert.equal(api.state().family, family);
  assert.equal((ids.leaders.innerHTML.match(/<tr /g) || []).length, expected.length);
  select("family", "");
  assert.equal(api.selectedPairs().length, h.views.quality.sample_counts.raw_quotes);
  assert.equal(window.location.hash, "#llm/quality");
  assert.equal((ids.leaders.innerHTML.match(/<tr /g) || []).length, h.entities.length);
}
go("#llm/all/family/__proto__");
assert.equal(ids.family.value, "");
select("family", "qwen");
assert.equal(window.location.hash, "#llm/all/family/qwen");
go("#lang");
assert.equal(ids["family-filter"].hidden, true);
for (const key of ["all", "quality"]) {
  go("#llm/" + key);
  const fit = h.views[key], full = viewPairs("llm", key);
  assert.equal(ids.timeline.hidden, false);
  assert.equal(ids.releases.hidden, true);
  assert.equal(ids.baseline.value, "gpt-4o");
  assert.ok(ids.sample.textContent.includes(fit.sample_counts.comments.toLocaleString("en-US") + " comments"));
  assert.equal(ids.plot.innerHTML.match(/class="point/g).length, h.entities.length);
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
  select("baseline", "claude-opus-4.5");
  assert.equal(window.location.hash, "#llm/" + key + "/time/claude-opus-4.5");
  ids.plot.fire("click", {dataset: {quarter: "Q1 2025"}});
  assert.equal(ids.releases.hidden, false);
  assert.match(ids["release-rows"].innerHTML, /deepseek-r1/);
  assert.doesNotMatch(ids["release-rows"].innerHTML, /gpt-4o/);
  ids["release-rows"].fire("click", {dataset: {model: "deepseek-r1"}});
  assert.equal(window.location.hash, "#llm/" + key + "/deepseek-r1/claude-opus-4.5");
  ids["all-releases"].fire("click");
  assert.equal(ids.releases.hidden, true);
}
go("#llm/history");
assert.equal(api.state().key, "quality");
assert.ok(api.state().timeline);
go("#llm/history/base/claude-opus-4.5");
assert.equal(ids.baseline.value, "claude-opus-4.5");
go("#llm/history/deepseek-r1/gpt-4o");
assert.ok(api.selectedPairs().length);
assert.equal(api.state().key, "quality");
go("#llm/history/gap/long");
assert.ok(api.selectedPairs().every(r => r.gap >= 90));
choose("preference");
assert.equal(ids.timeline.hidden, true);
assert.equal(api.state().gap, "");
assert.equal(api.selectedPairs().length, h.views.preference.sample_counts.raw_quotes);

// A comparison with different winners for quality and choice.
go("#llm");
const fable = "claude-fable-5.2", opus = "claude-opus-5.5";
ids.leaders.fire("click", {dataset: {id: fable}});
assert.equal(ids.first.value, fable);
select("second", opus);
choose("quality");
assert.equal(ids.first.value, fable);
assert.equal(ids.second.value, opus);
assert.match(window.location.hash, /#llm\/quality\/claude-fable-5\.2\/claude-opus-5\.5$/);
const comment = "50787676";
const vote = () => api.selectedPairs().find(r => r.u.endsWith("=" + comment));
assert.equal(vote().y, Number(vote().a === fable));
ids.search.fire("input", {value: comment});
assert.match(ids.comments.innerHTML, /Fable 5\.2 over Opus 5\.5/);
choose("preference");
assert.equal(vote().y, Number(vote().a === opus));
assert.match(ids.comments.innerHTML, /Opus 5\.5 over Fable 5\.2/);
choose("speed");
assert.equal(vote(), undefined);
assert.match(ids.found.textContent, /No comments match/);
choose("cost");
assert.equal(vote().y, Number(vote().a === opus));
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

go("#llm/all/gpt-6.3-astra/gemini-4-neon");
if (!api.selectedPairs().length) assert.match(ids.matchup.innerHTML, /No direct comparisons/);
go("#llm/quality/unknown");
assert.equal(ids.first.value, "");
go("#__proto__/constructor");
assert.equal(api.state().arena, "llm");
assert.equal(api.state().key, "all");
assert.doesNotMatch(api.hnLink("anything", "<script>"), /<script>|href/);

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

const llm_weights = {};
function scores(arena, key, lambda, halfLife = "inf") {
  const rows = canonical(viewPairs(arena, key));
  const {W} = solvers.buildWinMatrixJS(rows, DATA[arena].entities, halfLife, arena === "llm");
  if (arena === "llm") llm_weights[key] = W.reduce((s, row) => s + row.reduce((a, b) => a + b, 0), 0);
  return solvers.fitBTJS(W, lambda).beta;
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
console.log(JSON.stringify({checked, matchups, betas, llm_weights}));
