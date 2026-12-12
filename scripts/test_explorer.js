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
    assert.equal(ids.views.querySelector(), button);
  };
  const select = (id, value) => ids[id].fire("change", {value});
  return {ids, document, window, api, go, choose, select, payload};
}

const page = loadPage("");
const {api, ids, go, choose, select, window} = page;
const {DATA, viewPairs} = api;
const checked = {};
const matchups = {tested: 0, no_direct_evidence: 0};
for (const [name, arena] of Object.entries(DATA)) {
  assert.equal(loadPage(name).payload, page.payload);
  go("#" + name);
  for (const [key, fit] of Object.entries(arena.views)) {
    choose(key);
    const rows = viewPairs(name, key);
    const groups = api.commentGroups(rows);
    const size = fit.sample_counts;
    assert.equal(rows.length, size.raw_quotes);
    assert.equal(groups.length, size.comments);
    assert.equal(new Set(rows.map(r => r.gid)).size, size.net_votes);
    assert.equal((ids.leaders.innerHTML.match(/<tr /g) || []).length,
                 fit.leaderboard.filter(r => r.rank != null).length);
    assert.ok(!ids.leaders.innerHTML.match(/NaN|undefined/));
    assert.ok(ids.headline.innerHTML.includes(fit.bootstrap_kept ? "%" : "Too few"));
    if (fit.bootstrap_kept < fit.bootstrap_B) {
      assert.ok(ids.question.textContent.includes(fit.bootstrap_kept.toLocaleString("en-US")));
      assert.ok(ids.question.textContent.includes(fit.bootstrap_B.toLocaleString("en-US")));
    }
    for (const row of fit.leaderboard) {
      const selected = rows.filter(r => [r.a, r.b].includes(row.id));
      assert.equal(selected.length, row.raw_n);
      assert.equal(ids.leaders.innerHTML.includes('data-id="' + row.id + '"'), row.rank != null);
    }
    assert.ok(!groups.map(api.commentCard).join("").match(/<script\b|<img\b/i));
    // Test both orders. Changing the order may change the labels on the
    // tally, but should never change the winner or the source comments.
    for (const a of arena.entities) {
      ids.leaders.fire("click", {dataset: {id: a}});
      for (const b of arena.entities) {
        if (a === b) continue;
        select("second", b);
        const direct = rows.filter(r => (r.a === a && r.b === b) || (r.a === b && r.b === a));
        matchups.tested++;
        if (!direct.length) {
          matchups.no_direct_evidence++;
          assert.match(ids.matchup.innerHTML, /No direct comparisons/);
          assert.equal(ids.comments.innerHTML, "");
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
function scores(arena, key, lambda, halfLife = "inf") {
  const rows = canonical(viewPairs(arena, key));
  const {W} = solvers.buildWinMatrixJS(rows, DATA[arena].entities, halfLife);
  return solvers.fitBTJS(W, lambda).beta;
}
const betas = {};
for (const name of Object.keys(DATA)) {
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
console.log(JSON.stringify({checked, matchups, betas}));
