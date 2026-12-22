// Independent numerical check for the explorer data. Only verify_all.py runs this file.
const ELO_BASE = 1500;
const ELO_SCALE = 400 / Math.log(10);

function sigmoid(x) {
  if (x >= 0) { const z = Math.exp(-x); return 1.0 / (1.0 + z); }
  const z = Math.exp(x); return z / (1.0 + z);
}
function logSigmoid(x) {
  return x >= 0 ? -Math.log1p(Math.exp(-x)) : x - Math.log1p(Math.exp(x));
}
function solveLinear(A_in, b_in) {
  const n = b_in.length;
  const A = A_in.map((row, i) => row.slice().concat([b_in[i]]));
  for (let col = 0; col < n; col++) {
    let piv = col, maxA = Math.abs(A[col][col]);
    for (let r = col + 1; r < n; r++) {
      if (Math.abs(A[r][col]) > maxA) { maxA = Math.abs(A[r][col]); piv = r; }
    }
    if (maxA < 1e-14) return null;
    if (piv !== col) { const t = A[col]; A[col] = A[piv]; A[piv] = t; }
    const d = A[col][col];
    for (let r = col + 1; r < n; r++) {
      const f = A[r][col] / d;
      for (let c = col; c <= n; c++) A[r][c] -= f * A[col][c];
    }
  }
  const x = new Array(n).fill(0);
  for (let r = n - 1; r >= 0; r--) {
    let s = A[r][n];
    for (let c = r + 1; c < n; c++) s -= A[r][c] * x[c];
    x[r] = s / A[r][r];
  }
  return x;
}
function invertMatrix(M_in) {
  const n = M_in.length;
  const inv = Array.from({length: n}, () => new Array(n).fill(0));
  for (let j = 0; j < n; j++) {
    const e = new Array(n).fill(0); e[j] = 1;
    const col = solveLinear(M_in, e);
    if (!col) return null;
    for (let i = 0; i < n; i++) inv[i][j] = col[i];
  }
  return inv;
}
function helmertSE(H, M, extraFree) {
  const d = (M - 1) + extraFree;
  const N = M + extraFree;
  const Q = Array.from({length: N}, () => new Array(d).fill(0));
  for (let k = 0; k < M - 1; k++) {
    const norm = Math.sqrt((k + 1) * (k + 2));
    for (let i = 0; i <= k; i++) Q[i][k] = 1.0 / norm;
    Q[k + 1][k] = -(k + 1) / norm;
  }
  for (let e = 0; e < extraFree; e++) Q[M + e][(M - 1) + e] = 1.0;
  const Hsub = Array.from({length: d}, () => new Array(d).fill(0));
  for (let a = 0; a < d; a++) {
    for (let b = 0; b < d; b++) {
      let s = 0;
      for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) s += Q[i][a] * H[i][j] * Q[j][b];
      Hsub[a][b] = s;
    }
  }
  const covSub = invertMatrix(Hsub);
  if (!covSub) return new Array(N).fill(NaN);
  const se = new Array(N).fill(0);
  for (let i = 0; i < N; i++) {
    let v = 0;
    for (let a = 0; a < d; a++) for (let b = 0; b < d; b++) v += Q[i][a] * covSub[a][b] * Q[i][b];
    se[i] = Math.sqrt(Math.max(v, 0));
  }
  return se;
}

function decayW(age, hl) {
  if (hl === null || hl === undefined || hl === "inf") return 1.0;
  return Math.pow(2.0, -age / Number(hl));
}

function buildWinMatrixJS(pairs, entities, hl, commentBudget = false) {
  const M = entities.length;
  const idx = Object.fromEntries(entities.map((e, i) => [e, i]));
  const W = Array.from({length: M}, () => new Array(M).fill(0));
  const rc = Array.from({length: M}, () => Array.from({length: M}, () => [0, 0, 0]));
  const rawN = new Array(M).fill(0);
  const authors = Array.from({length: M}, () => new Set());
  const allAuthors = new Set();
  const groups = new Map();
  const commentSizes = new Map();
  for (const r of pairs) {
    if (commentBudget) commentSizes.set(r.u, (commentSizes.get(r.u) || 0) + 1);
    if (!groups.has(r.gid)) groups.set(r.gid, []);
    groups.get(r.gid).push(r);
  }
  for (const rows of groups.values()) {
    const i = idx[rows[0].sp[0]], j = idx[rows[0].sp[1]];
    const ws = rows.map(r => decayW(r.age, hl) / (commentBudget ? commentSizes.get(r.u) : 1));
    const wSum = ws.reduce((a, b) => a + b, 0);
    const gW = commentBudget ? Math.min(1, wSum) : Math.max(...ws);
    const meanY = rows.reduce((s, r, k) => s + ws[k] * r.cy, 0) / wSum;
    W[i][j] += gW * meanY; W[j][i] += gW * (1 - meanY);
    const au = commentBudget ? rows[0].au : rows[0].au.toLowerCase();
    authors[i].add(au); authors[j].add(au); allAuthors.add(au);
    for (const r of rows) {
      rawN[i]++; rawN[j]++;
      if (r.cy > 0.75) { rc[i][j][0]++; rc[j][i][2]++; }
      else if (r.cy < 0.25) { rc[i][j][2]++; rc[j][i][0]++; }
      else { rc[i][j][1]++; rc[j][i][1]++; }
    }
  }
  return {W, rc, rawN, authorsN: authors.map(s => s.size), netVotes: groups.size, nAuthors: allAuthors.size};
}

function fitBTJS(W, lam, {betaOnly = false} = {}) {
  const M = W.length;
  function ev(beta) {
    let ll = 0;
    const g = new Array(M).fill(0);
    const H = Array.from({length: M}, () => new Array(M).fill(0));
    for (let i = 0; i < M; i++) {
      ll -= 0.5 * lam * beta[i] * beta[i];
      g[i] -= lam * beta[i];
      H[i][i] += lam;
      for (let j = 0; j < M; j++) {
        if (i === j) continue;
        const wij = W[i][j], nij = wij + W[j][i], diff = beta[i] - beta[j];
        if (wij > 0) ll += wij * logSigmoid(diff);
        if (nij > 0) {
          const p = sigmoid(diff);
          g[i] += wij - nij * p;
          const v = nij * p * (1 - p);
          H[i][i] += v; H[i][j] -= v;
        }
      }
    }
    return {ll, g, H};
  }
  let beta = new Array(M).fill(0);
  for (let it = 0; it < 80; it++) {
    const {ll, g, H} = ev(beta);
    if (Math.max(...g.map(Math.abs)) < 1e-12) break;
    let step = solveLinear(H, g) || g.slice();
    let slope = g.reduce((s, v, i) => s + v * step[i], 0);
    if (slope <= 0) { step = g.slice(); slope = g.reduce((s, v) => s + v * v, 0); }
    let a = 1.0;
    while (a > 1e-12) {
      const cand = beta.map((b, i) => b + a * step[i]);
      if (ev(cand).ll >= ll + 1e-4 * a * slope - 1e-12 * (1.0 + Math.abs(ll))) { beta = cand; break; }
      a *= 0.5;
    }
  }
  const mb = beta.reduce((a, b) => a + b, 0) / M;
  beta = beta.map(x => x - mb);
  if (betaOnly) return {beta};
  const fin = ev(beta);
  const seB = helmertSE(fin.H, M, 0);
  return {beta, elo: beta.map(b => ELO_BASE + ELO_SCALE * b), seElo: seB.map(s => ELO_SCALE * s)};
}

function fitHarnessJointJS(pairs, entities, ecosystems, hl, lamB, lamT) {
  const M = entities.length, E = ecosystems.length, N = M + E;
  const idx = Object.fromEntries(entities.map((e, i) => [e, i]));
  const ecoIdx = Object.fromEntries(ecosystems.map((e, i) => [e, i]));
  const groups = new Map();
  for (const r of pairs) {
    if (!groups.has(r.gid)) groups.set(r.gid, []);
    groups.get(r.gid).push(r);
  }
  const obs = [];
  for (const rows of groups.values()) {
    const m1 = rows[0].sp[0], m2 = rows[0].sp[1];
    const i = idx[m1], j = idx[m2];
    const ws = rows.map(r => decayW(r.age, hl));
    const gW = Math.max(...ws);
    const wSum = ws.reduce((a, b) => a + b, 0);
    const yBar = rows.reduce((s, r, k) => s + ws[k] * r.cy, 0) / wSum;
    const x = new Array(E).fill(0);
    for (let k = 0; k < rows.length; k++) {
      const r = rows[k];
      if (r.tag === "bundled") {
        let la = r.la, lb = r.lb;
        if (r.a !== m1) { const t = la; la = lb; lb = t; }
        if (la !== lb) {
          if (la in ecoIdx) x[ecoIdx[la]] += ws[k] / wSum;
          if (lb in ecoIdx) x[ecoIdx[lb]] -= ws[k] / wSum;
        }
      }
    }
    obs.push({i, j, y: yBar, w: gW, x});
  }
  function ev(phi) {
    let ll = 0;
    const g = new Array(N).fill(0);
    const H = Array.from({length: N}, () => new Array(N).fill(0));
    for (let i = 0; i < M; i++) { ll -= 0.5 * lamB * phi[i] * phi[i]; g[i] -= lamB * phi[i]; H[i][i] += lamB; }
    for (let e = 0; e < E; e++) { ll -= 0.5 * lamT * phi[M + e] * phi[M + e]; g[M + e] -= lamT * phi[M + e]; H[M + e][M + e] += lamT; }
    for (const o of obs) {
      let eta = phi[o.i] - phi[o.j];
      for (let e = 0; e < E; e++) eta += o.x[e] * phi[M + e];
      ll += o.w * (o.y * logSigmoid(eta) + (1 - o.y) * logSigmoid(-eta));
      const p = sigmoid(eta);
      const r = o.w * (o.y - p);
      g[o.i] += r; g[o.j] -= r;
      const v = o.w * p * (1 - p);
      H[o.i][o.i] += v; H[o.j][o.j] += v; H[o.i][o.j] -= v; H[o.j][o.i] -= v;
      for (let e = 0; e < E; e++) {
        const xe = o.x[e];
        if (xe === 0) continue;
        g[M + e] += r * xe;
        const vxe = v * xe;
        H[o.i][M + e] += vxe; H[M + e][o.i] += vxe;
        H[o.j][M + e] -= vxe; H[M + e][o.j] -= vxe;
        for (let e2 = 0; e2 < E; e2++) H[M + e][M + e2] += vxe * o.x[e2];
      }
    }
    return {ll, g, H};
  }
  let phi = new Array(N).fill(0);
  for (let it = 0; it < 80; it++) {
    const {ll, g, H} = ev(phi);
    if (Math.max(...g.map(Math.abs)) < 1e-12) break;
    const Hreg = H.map((row, i) => row.map((v, j) => v + (i === j ? 1e-12 : 0)));
    let step = solveLinear(Hreg, g) || g.slice();
    let slope = g.reduce((s, v, i) => s + v * step[i], 0);
    if (slope <= 0) { step = g.slice(); slope = g.reduce((s, v) => s + v * v, 0); }
    let a = 1.0;
    while (a > 1e-12) {
      const cand = phi.map((v, i) => v + a * step[i]);
      if (ev(cand).ll >= ll + 1e-4 * a * slope - 1e-12 * (1.0 + Math.abs(ll))) { phi = cand; break; }
      a *= 0.5;
    }
  }
  const mb = phi.slice(0, M).reduce((a, b) => a + b, 0) / M;
  for (let i = 0; i < M; i++) phi[i] -= mb;
  const fin = ev(phi);
  const se = helmertSE(fin.H, M, E);
  const beta = phi.slice(0, M), theta = phi.slice(M);
  return {
    beta, theta,
    elo: beta.map(b => ELO_BASE + ELO_SCALE * b),
    thetaElo: theta.map(t => ELO_SCALE * t),
    seElo: se.slice(0, M).map(s => ELO_SCALE * s),
  };
}
