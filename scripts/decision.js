"use strict";

const questions = {quality: "Quality", speed: "Speed", cost: "Cost", choice: "Choice"};

function renderDecisions() {
  const view = current();
  const [title, description] = views.decision[state.key];
  document.title = `Decision models · ${title} · Anecdata Arena`;
  el("sample").textContent = [count(view.comments, "comment"), count(view.authors, "author"),
    count(view.threads, "thread")].join(" · ");
  const heading = {
    all: `Decision models · <strong>${count(view.comparisons, "comparison")}</strong> and ${count(view.notes, "field note")}`,
    direct: `Decision model matchups · <strong>${count(view.comparisons, "comparison")}</strong>`,
    baseline: `Against other methods · <strong>${count(view.comparisons, "comparison")}</strong>`,
    notes: "Decision models in use",
  };
  el("headline").innerHTML = heading[state.key];
  let intro = description;
  if (state.key === "all") {
    const {direct} = group().views;
    const most = view.models.reduce((a, b) => a.direct >= b.direct ? a : b);
    intro += ` ${group().meta[most.id].short} appears in ${most.direct} of ${direct.comparisons} comparisons between decision models. With so few other matchups, we show direct results only.`;
  }
  el("question").textContent = intro;
  el("family-filter").hidden = el("missing").hidden = true;
  el("key").textContent = view.matchups ?
    "Select a matchup to see the tasks and comments. One comment can judge several criteria." :
    "Models are sorted by comment count. Select a name to read the reports.";
  el("method").innerHTML = `<p>We read Hacker News reports of models that classify, route or score an input. Head-to-head compares two decision models. A baseline is a different approach, such as a general language model doing the same job.</p>
    <p>Each comment can compare up to two distinct pairs. Each pair counts once, even when the author weighs quality, speed, cost and choice differently. Each author counts at most once per matchup and criterion. We leave missing judgments blank.</p>
    <p>Quality includes accuracy and how well probabilities matched outcomes. Speed covers time to a result, cost covers spending, and choice requires a stated preference. Field notes carry no verdict. The same model name can cover several versions when authors only name the product.</p>`;
  renderDecisionTable();
}

function renderDecisionTable() {
  const {models, matchups} = current();
  const head = el("decision-head"), body = el("decision-rows");
  const selected = id => state.first === id || state.second === id;
  if (models) {
    const all = state.key === "all";
    head.innerHTML = `<tr class="coverage"><th class="name" scope="col">Decision model</th>
      <th scope="col"><span class="wide">Comments</span><span class="narrow">Posts</span></th>
      <th scope="col" class="wide">Authors</th>${all ? '<th scope="col">vs peers</th><th scope="col">vs baselines</th>' : '<th scope="col">Threads</th>'}</tr>`;
    body.innerHTML = models.map(m => {
      const button = (key, n) => n ? `<button type="button" class="text-button" data-id="${m.id}" data-section="${key}"
        aria-label="${label(m.id)} · ${views.decision[key][0]} · ${count(n, "comparison")}">${n}</button>` : '<span class="empty">—</span>';
      const tasks = m.tasks.slice(0, 3).map(escapeHTML).join(" · ");
      return `<tr class="${selected(m.id) ? "selected" : ""}"><th scope="row" class="name">
        <button type="button" class="read" data-id="${m.id}">${label(m.id)}</button>
        <span class="reading">${tasks}</span></th>
        <td class="volume">${m.comments}</td><td class="wide">${m.authors}</td>
        ${all ? `<td>${button("direct", m.direct)}</td><td>${button("baseline", m.baseline)}</td>` : `<td>${m.threads}</td>`}</tr>`;
    }).join("");
    return;
  }
  head.innerHTML = `<tr><th scope="col" class="name">Matchup</th>${Object.values(questions).map(name =>
    `<th scope="col">${name}<span class="wl">W · L · T</span></th>`).join("")}</tr>`;
  body.innerHTML = matchups.map(p => {
    const {a, b} = p;
    const active = state.second ? selected(a) && selected(b) : selected(a) || selected(b);
    const cells = Object.keys(questions).map(axis => {
      const [w, l, t] = p.tallies[axis];
      if (!(w + l + t)) return '<td class="empty">—</td>';
      const value = (n, other) => n > other ? `<strong>${n}</strong>` : n;
      return `<td class="result" aria-label="${count(w, "win")}, ${l} ${l === 1 ? "loss" : "losses"}, ${count(t, "tie")}">${value(w,l)} · ${value(l,w)} · <small>${t}</small></td>`;
    }).join("");
    return `<tr class="${active ? "selected" : ""}"><th scope="row" class="name">
      <button type="button" class="read" data-id="${a}" data-opponent="${b}">${label(a)} <span class="vs">vs ${label(b)}</span></button>
      <span class="reading">${count(p.authors, "author")}${p.authors === p.comments ? "" : " · " + count(p.comments, "comment")}</span>
      </th>${cells}</tr>`;
  }).join("");
}

function readDecision(event) {
  const {id, opponent, section} = event.target.dataset;
  if (!group().entities.includes(id)) return;
  if (section) {
    state.key = section;
    renderRanking();
  }
  selectPair(id, opponent);
  showComments();
}

function decisionFilters(entities, option) {
  const rows = viewPairs("decision", state.key);
  const present = new Set(rows.flatMap(r => [r.a, r.b]));
  const options = ids => {
    const primary = ids.filter(id => !group().meta[id].baseline);
    const others = ids.filter(id => group().meta[id].baseline);
    return primary.map(option).join("") + (others.length ?
      `<optgroup label="Baselines">${others.map(option).join("")}</optgroup>` : "");
  };
  el("first").innerHTML = '<option value="">Any model</option>' +
    options(entities.filter(id => present.has(id) || id === state.first));
  el("first").value = state.first;
  const opponents = rows.filter(r => state.first && [r.a, r.b].includes(state.first));
  const choices = entities.filter(id => id !== state.first &&
    (id === state.second || opponents.some(r => [r.a, r.b].includes(id))));
  el("second").innerHTML = '<option value="">Any opponent</option>' + options(choices);
  el("second").value = state.second;
  el("second").disabled = !choices.length;
  el("search").value = state.search;
}

function decisionMatchup(rows) {
  const a = state.first, b = state.second;
  if (!rows.length && state.search.trim()) return "";
  if (!rows.length) return "<p>No reports for this selection. Try All or clear the filters.</p>";
  const authors = new Set(rows.map(r => r.au.toLowerCase())).size;
  const notes = rows.filter(r => r.tag === "notes").length;
  const numbers = [count(authors, "author")];
  if (rows.length > notes) numbers.push(count(rows.length - notes, "comparison"));
  if (notes) numbers.push(count(notes, "field note"));
  const title = b ? `${label(a)} vs ${label(b)}` : label(a);
  const detail = [];
  if (b) {
    for (const [axis, name] of Object.entries(questions)) {
      const votes = rows.map(r => r.judgments[axis]).filter(Boolean);
      if (!votes.length) continue;
      const n = id => votes.filter(v => v === id).length;
      const score = `${n(a)}–${n(b)}` + (n("tie") ? ` with ${count(n("tie"), "tie")}` : "");
      detail.push(`${name} ${score}`);
    }
  }
  return `<p><strong>${title}</strong> · ${numbers.join(" · ")}</p>` +
    (detail.length ? `<p>${detail.join(" · ")}</p>` : "");
}

function decisionVerdict(r) {
  const title = r.b ? `${short(r.a)} ${r.tag === "notes" ? "and" : "vs"} ${short(r.b)}` : label(r.a);
  const answers = Object.keys(questions).filter(key => r.judgments[key]).map(key => {
    const id = r.judgments[key];
    return `${questions[key]} → ${id === "tie" ? "tie" : short(id)}`;
  });
  return `<p class="verdict">${title} · ${escapeHTML(r.task)}
    <span class="qualifiers"> · ${answers.join(" · ") || "Field note"}</span></p>`;
}
