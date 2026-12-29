import { RESAMPLES, compare, resample, smallestGap, tasksNeeded, parseColumns, mean, percentile } from "./stats.js";
const $ = s => document.querySelector(s);
const NAME = { keyword: "Keyword", vector: "Vector", hybrid: "Hybrid" };
const WHAT = { keyword: "BM25 word matching", vector: "MiniLM embeddings", hybrid: "both rankings fused" };
const color = s => `var(--${s})`;
const pct = (v, d = 1) => (v * 100).toFixed(d).replace(/^-(0\.?0*)$/, "$1");
const signed = v => (v < 0 && pct(v) !== "0.0" ? "\u2212" : "+") + pct(Math.abs(v));
const int = n => Math.round(n).toLocaleString("en-US");
const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const verdict = sep => `<span class="verdict${sep ? " sep" : ""}">${sep ? "Lead holds" : "Too close to call"}</span>`;
// A lead can flip rarely and still miss the bar, which reads like a contradiction without this line.
const nearMiss = g => !g.separate && g.flip < .05 ? " To hold, a lead has to flip in fewer than about 2.5%, so this one just misses." : "";
const svg = (w, h, body, label) => `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(label)}">${body}</svg>`;
const wide = () => Math.max(300, Math.min(760, $("#board .fig").clientWidth));
let S, picked = 0, grader = "row";

const diffs = (a, b, m) => S.tasks.map(t => t.scores[a][m] - t.scores[b][m]);
const gapNow = () => S.gaps.row[picked];

function tip(el, text) {
  const t = $("#tip");
  el.addEventListener("pointermove", e => { t.textContent = text(e); t.hidden = false; const r = t.getBoundingClientRect(); t.style.left = Math.min(innerWidth - r.width - 8, Math.max(8, e.clientX - r.width / 2)) + "px"; t.style.top = Math.max(8, e.clientY - r.height - 14) + "px"; });
  el.addEventListener("pointerleave", () => { t.hidden = true; });
}

function drawBoard() {
  const by = m => Object.fromEntries(S.boards[m].map(x => [x.setup, x.mean])), D = by("discovery"), I = by("item"), top = S.boards.row[0].mean;
  $("#rows").innerHTML = `<div class="lead head"><span>Search setup</span><span class="bar">Row F1</span><span class="r">Entity F1</span><span class="r">Cell F1</span></div>` +
    S.boards.row.map(x => `<div class="lead"><span><b>${NAME[x.setup]}</b><small>${WHAT[x.setup]}</small></span>
      <span class="bar"><i style="width:calc((100% - 4.5rem) * ${x.mean / top});background:${color(x.setup)}"></i><span>${pct(x.mean)}</span></span>
      <span class="r">${pct(D[x.setup])}</span><span class="r">${pct(I[x.setup])}</span></div>`).join("");
  $("#gaps").innerHTML = S.gaps.row.map((g, i) => `<button class="gap" role="radio" data-i="${i}"><b>${NAME[g.leader]} over ${NAME[g.other].toLowerCase()}, ${signed(g.gap)} points</b>${verdict(g.separate)}
      <span class="d">95% interval ${signed(g.lo)} to ${signed(g.hi)}. The order flips in ${pct(g.flip, 1)}% of redraws.${nearMiss(g)}</span></button>`).join("");
  document.querySelectorAll(".cmp").forEach(c => { c.innerHTML = S.gaps.row.map((g, i) => `<option value="${i}">${NAME[g.leader]} and ${NAME[g.other].toLowerCase()}</option>`).join(""); c.addEventListener("change", () => pick(+c.value)); });
  $("#gaps").addEventListener("click", e => { const b = e.target.closest(".gap"); if (b) pick(+b.dataset.i); });
  arrows($("#gaps"), i => pick(i));
}
function arrows(group, go) {
  group.addEventListener("keydown", e => {
    const step = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[e.key]; if (!step) return;
    e.preventDefault(); const all = [...group.querySelectorAll("[role=radio]")], i = (all.indexOf(document.activeElement) + step + all.length) % all.length; go(i); all[i].focus();
  });
}
function pick(i) {
  picked = i;
  document.querySelectorAll(".gap").forEach((b, k) => { b.setAttribute("aria-checked", k === i); b.tabIndex = k === i ? 0 : -1; });
  document.querySelectorAll(".cmp").forEach(c => { c.value = i; });
  drawTally(); drawHist($("#hist"), diffs(gapNow().leader, gapNow().other, "row"), NAME[gapNow().leader], NAME[gapNow().other], color(gapNow().leader), color(gapNow().other));
  drawCount(); drawGrader();
}
function drawTally() {
  const g = gapNow(), flips = Math.round(g.flip * 100);
  $("#tally").innerHTML = `<h3>Out of every 100 redraws of the 40 tasks</h3><div class="ticks" role="img" aria-label="${NAME[g.leader]} leads in ${100 - flips} of 100 redraws, ${NAME[g.other]} in ${flips}">` +
    Array.from({ length: 100 }, (_, i) => `<i style="background:${color(i < 100 - flips ? g.leader : g.other)}"></i>`).join("") +
    `</div><p class="key"><span><i style="background:${color(g.leader)}"></i>${NAME[g.leader]} leads in ${100 - flips}</span><span><i style="background:${color(g.other)}"></i>${NAME[g.other]} leads in ${flips}</span></p>`;
}
function drawHist(box, d, a, b, ca, cb) {
  const r = compare(d), W = wide(), H = 190, L = 6, R = W - 6, base = 138;
  const lim = Math.max(...Array.from(r.draws, Math.abs)) * 1.02 || .01, bins = 41, n = new Array(bins).fill(0);     // zero sits in the middle of a bin
  const at = v => L + (v + lim) / (2 * lim) * (R - L);
  for (const v of r.draws) n[Math.min(bins - 1, Math.floor((v + lim) / (2 * lim) * bins))]++;
  const max = Math.max(...n), w = (R - L) / bins;
  const bars = n.map((c, i) => { const mid = -lim + (i + .5) * 2 * lim / bins, h = c / max * 104, fill = Math.abs(mid) < 1e-9 ? "var(--soft)" : mid > 0 ? ca : cb;
    return c ? `<rect class="hb" data-t="${signed(mid)} points: ${int(c)} of ${int(RESAMPLES)} redraws" x="${L + i * w + 1}" y="${base - h}" width="${w - 2}" height="${h}" rx="2" fill="${fill}"/>` : ""; }).join("");
  const zero = at(0), lx = at(r.lo), hx = at(r.hi);
  box.innerHTML = `<h3>Where the gap lands across 2,000 redraws</h3>` + svg(W, H, `${bars}<line x1="${L}" x2="${R}" y1="${base}" y2="${base}" stroke="var(--line)"/>
    <line x1="${zero}" x2="${zero}" y1="22" y2="${base + 6}" stroke="var(--ink)" stroke-width="1.5"/><text class="ink" x="${zero}" y="14" text-anchor="middle">No gap</text>
    <text x="${L}" y="14">${esc(b)} ahead</text><text x="${R}" y="14" text-anchor="end">${esc(a)} ahead</text>
    <line x1="${lx}" x2="${hx}" y1="${base + 16}" y2="${base + 16}" stroke="var(--ink)" stroke-width="4" stroke-linecap="round"/>
    <text class="ink" x="${Math.max(150, Math.min(W - 150, (lx + hx) / 2))}" y="${base + 42}" text-anchor="middle">95% interval, ${signed(r.lo)} to ${signed(r.hi)} points</text>`,
    `Histogram of the resampled gap. 95% interval ${signed(r.lo)} to ${signed(r.hi)} points.`);
  box.querySelectorAll(".hb").forEach(el => tip(el, () => el.dataset.t));
  return r;
}
function drawCase() {
  const c = S.case; if (!c) { $("#case").hidden = true; return; }
  $("#case").innerHTML = `<h3>Same headline score, different answers</h3><p>${esc(c.question)} The answer has ${c.rows} rows.</p>
    <p>${NAME[c.a]} and ${NAME[c.b].toLowerCase()} both score ${pct(c.row)} on row F1. ${NAME[c.a]} found ${c.found_a} of the names in ${c.pred_a} rows and ${NAME[c.b].toLowerCase()} found ${c.found_b} in ${c.pred_b}, so entity F1 reads ${pct(c.discovery_a)} against ${pct(c.discovery_b)}.</p>`;
}

const SIZES = [10, 15, 20, 30, 40, 53, 75, 100, 150, 200, 300, 400, 480, 547, 650, 800], curves = {};
function drawCount() {
  const g = gapNow(), d = diffs(g.leader, g.other, "row"), n = +$("#n").value, key = picked;
  const pts = curves[key] ??= SIZES.map(s => [s, smallestGap(d, s, 600)]);
  const near = smallestGap(d, n, 1000), W = wide(), H = 280, L = 46, R = W - 14, T = 14, B = 236, top = Math.ceil(pts[0][1] * 100 / 5) * 5 / 100;
  const x = v => L + (v - 10) / 790 * (R - L), y = v => B - Math.min(v, top) / top * (B - T);
  $("#n-out").textContent = n;
  document.querySelectorAll("#presets button").forEach(b => b.setAttribute("aria-pressed", +b.dataset.n === n));
  $("#count-say").innerHTML = `With <b>${n} tasks</b>, a gap smaller than about <b>${pct(near)} points</b> is too close to call. The ${NAME[g.leader].toLowerCase()} lead over ${NAME[g.other].toLowerCase()} is ${pct(g.gap)}, so it ${g.gap > near ? "would clear that bar" : "would not clear it"}.` + (n === 40 ? " This is the size that was measured." : " This size is simulated.");
  const step = top > .2 ? .1 : .05; let grid = "";
  for (let v = 0; v <= top + 1e-9; v += step) grid += `<line x1="${L}" x2="${R}" y1="${y(v)}" y2="${y(v)}" stroke="var(--grid)"/><text x="${L - 8}" y="${y(v) + 5}" text-anchor="end">${pct(v, 0)}</text>`;
  for (const v of [40, 200, 400, 600, 800]) grid += `<text x="${x(v)}" y="${B + 22}" text-anchor="${v === 800 ? "end" : "middle"}">${v}</text>`;
  const line = pts.map(([s, v], i) => `${i ? "L" : "M"}${x(s)},${y(v)}`).join(""), gy = y(g.gap), right = n > 520;
  $("#curve").innerHTML = svg(W, H, `${grid}<line x1="${L}" x2="${R}" y1="${gy}" y2="${gy}" stroke="${color(g.leader)}" stroke-width="2" stroke-dasharray="2 5" stroke-linecap="round"/>
    <text class="ink" x="${R}" y="${T + 4}" text-anchor="end">Smallest gap that would clear zero, in points</text>
    <path d="${line}" fill="none" stroke="var(--ink)" stroke-width="2"/><line x1="${x(n)}" x2="${x(n)}" y1="${y(near)}" y2="${B}" stroke="var(--ink)"/>
    <circle cx="${x(n)}" cy="${y(near)}" r="6" fill="var(--ink)" stroke="var(--page)" stroke-width="2"/><text class="ink" x="${x(n) + (right ? -4 : 10)}" y="${y(near) - 12}" text-anchor="${right ? "end" : "start"}">${pct(near)}</text>
    <text x="${(L + R) / 2}" y="${H - 2}" text-anchor="middle">Tasks in the benchmark</text>`, `Curve of the smallest gap that clears zero by task count. At ${n} tasks it is ${pct(near)} points.`) +
    `<p class="key"><span><i class="dots" style="color:${color(g.leader)}"></i>Measured ${NAME[g.leader].toLowerCase()} lead, ${pct(g.gap)} points</span></p>`;
}

const MARGINS = [["WebCode", 5.6, 500], ["ATLAS", 4.8, 547], ["WideSearch", 1.3, 500], ["DSQA", .6, 500], ["BrowseComp", .3, 500]];
function drawMargins() {
  $("#margin-table tbody").innerHTML = MARGINS.map(([name, m, n], i) => `<tr><th scope="row">${name}</th><td class="r" data-l="Margin">+${m.toFixed(1)}</td>
    <td data-l="Tasks${name === "ATLAS" ? " (published)" : " (assumed)"}"><input type="number" class="mn" min="1" step="1" value="${n}" aria-label="Tasks in ${name}"></td>
    <td data-l="Disagree (assumed)"><input type="number" class="mp" min="1" max="100" step="1" value="20" aria-label="Disagreement rate for ${name}, percent">&nbsp;%</td>
    <td class="r need" data-l="Tasks needed"></td><td class="lab" data-l="With these inputs"></td></tr>`).join("");
  const calc = () => document.querySelectorAll("#margin-table tbody tr").forEach((tr, i) => {
    const g = MARGINS[i][1] / 100, n = +tr.querySelector(".mn").value, p = +tr.querySelector(".mp").value / 100, need = tr.querySelector(".need"), lab = tr.querySelector(".lab");
    if (!(n >= 1) || !(p > 0 && p <= 1)) { need.textContent = ""; lab.textContent = "Enter a count and a rate from 1 to 100"; return; }
    if (p < g) { need.textContent = ""; lab.textContent = `Rate can't be below the ${MARGINS[i][1]}-point margin`; return; }
    const t = tasksNeeded(g, p) ?? 1; need.textContent = int(t); lab.innerHTML = verdict(n >= t);
  });
  $("#margin-table").addEventListener("input", calc);
  $("#all-p").addEventListener("input", e => { if (e.target.value) { document.querySelectorAll(".mp").forEach(x => x.value = e.target.value); calc(); } });
  calc();
}

function drawGrader() {
  const g = gapNow(), a = g.leader, b = g.other, st = compare(diffs(a, b, "row")), le = compare(diffs(a, b, "lenient")), W = wide(), H = 150;
  document.querySelectorAll(".seg button").forEach(x => { x.setAttribute("aria-checked", x.dataset.g === grader); x.tabIndex = x.dataset.g === grader ? 0 : -1; });
  const lim = Math.max(...[st, le].flatMap(r => [Math.abs(r.lo), Math.abs(r.hi)])) * 1.12, L = 74, R = W - 10, x = v => L + (v + lim) / (2 * lim) * (R - L);
  const row = (r, y, name, on) => `<g><text class="${on ? "ink" : ""}" x="0" y="${y + 5}">${name}</text><g opacity="${on ? 1 : .45}"><line x1="${x(r.lo)}" x2="${x(r.hi)}" y1="${y}" y2="${y}" stroke="var(--ink)" stroke-width="4" stroke-linecap="round"/><circle cx="${x(r.gap)}" cy="${y}" r="8" fill="${color(r.gap >= 0 ? a : b)}" stroke="var(--page)" stroke-width="2"/></g><text class="${on ? "ink" : ""}" x="${Math.abs(x(r.gap) - x(0)) < 24 ? x(0) + (r.gap < 0 ? -24 : 24) : x(r.gap)}" y="${y - 15}" text-anchor="middle">${signed(r.gap)}</text></g>`;
  $("#grade-chart").innerHTML = svg(W, H, `<line x1="${x(0)}" x2="${x(0)}" y1="6" y2="118" stroke="var(--ink)" stroke-width="1.5"/>${row(st, 42, "Strict", grader === "row")}${row(le, 96, "Lenient", grader === "lenient")}
    <text x="${x(0)}" y="138" text-anchor="middle">No gap</text><text x="${L}" y="138">${NAME[b]} ahead</text><text x="${R}" y="138" text-anchor="end">${NAME[a]} ahead</text>`, `Gap between ${NAME[a]} and ${NAME[b]}: ${signed(st.gap)} strict, ${signed(le.gap)} lenient`);
  const now = grader === "row" ? st : le, avg = m => pct(mean(S.tasks.map(t => t.scores[m][grader])));
  const shift = Math.abs(le.gap - st.gap), noise = (now.hi - now.lo) / 2, share = shift / (shift + noise);
  $("#grade-say").innerHTML = `Under the ${grader === "row" ? "strict" : "lenient"} grader, ${NAME[a].toLowerCase()} scores ${avg(a)} and ${NAME[b].toLowerCase()} scores ${avg(b)}.<br>${verdict(now.separate)}`;
  $("#grade-split").innerHTML = `<h3>What moves this gap more?</h3>` + [["Changing the grader", shift], ["Redrawing the tasks", noise]].map(([l, v]) => `<div class="lead" style="grid-template-columns:10.5rem minmax(0,1fr)"><span>${l}</span><span class="bar" style="grid-column:auto;grid-row:auto"><i style="width:calc((100% - 4.5rem) * ${v / Math.max(shift, noise)});background:var(--soft)"></i><span>${pct(v)}</span></span></div>`).join("") +
    `<p class="fine">In points. The first bar is the lenient gap minus the strict gap. The second is half the width of the 95% interval. Of the two together, grading is ${pct(share, 0)}%.</p>`;
}

function runOwn() {
  const { a, b, bad } = parseColumns($("#own").value), msg = $("#own-msg"), box = $("#own-chart"); box.innerHTML = "";
  if (bad.length) { msg.textContent = `Line ${bad.slice(0, 5).join(", ")} needs exactly two numbers.`; return; }
  if (a.length < 5) { msg.textContent = "Paste at least 5 tasks, one per line, with two scores on each."; return; }
  if (a.length > 5000) { msg.textContent = "That's more than 5,000 tasks. Paste a smaller set."; return; }
  const big = [...a, ...b].some(v => Math.abs(v) > 1), k = big ? 100 : 1;                 // scores out of 100 are read as percentages
  const flip = mean(a) < mean(b), d = a.map((v, i) => (flip ? b[i] - v : v - b[i]) / k), [x, y] = flip ? ["B", "A"] : ["A", "B"];
  if (d.every(v => v === 0)) { msg.textContent = "Both columns are identical, so there's no gap to test."; return; }
  const r = drawHist(box, d, "System " + x, "System " + y, "var(--keyword)", "var(--vector)");
  msg.innerHTML = `System ${x} leads by <b>${pct(r.gap)} points</b> over ${int(a.length)} tasks, and the order flips in ${pct(r.flip)}% of redraws.${nearMiss(r)}<br>${verdict(r.separate)}${a.length < 20 ? ". That's a small set, so treat the interval as rough." : ""}`;
}

function drawLimits() {
  const A = S.audit;
  $("#limits-body").innerHTML = `<p>This is a 40-task toy built on Wikidata. It isn't a test of Exa, Brave, Perplexity or any other search product, and none of them was run.</p>
    <p>Sizes above 40 are simulated by resampling these 40 tasks, so they inherit whatever is odd about them.</p>
    <p>A small model (${esc(S.model.split("/")[1].replace("-GGUF", ""))}) filled the tables. It makes mistakes that a stronger model wouldn't, so the setups here may differ by more than real search backends would. ${int(S.rows_from_memory)} of its ${int(S.rows_model)} rows named something that wasn't in the passages it was given, so it was going from memory or guessing.</p>
    <p>The grader stayed as first written. It's strict about labels, so "Warner Bros." is marked wrong against "Warner Bros. Records". One table also ran extra text into its titles. Scored again with both forgiven, the biggest rise was ${pct(S.forgiving.largest_rise)} points, and ${S.forgiving.calls_changed || "none"} of the three calls changed.</p>` +
    (A ? `<p>${esc(A.text)}</p>` : "");
}

async function start() {
  const res = await fetch("data/scores.json"); if (!res.ok) throw new Error("scores.json returned " + res.status);
  S = await res.json();
  $("#presets").innerHTML = [[40, "40, measured"], [100, "100"], [200, "200"], [400, "400"], [800, "800"]].map(([n, l]) => `<button data-n="${n}">${l}</button>`).join("");
  $("#presets").addEventListener("click", e => { const b = e.target.closest("button"); if (b) { $("#n").value = b.dataset.n; drawCount(); } });
  $("#n").addEventListener("input", drawCount);
  document.querySelectorAll(".seg button").forEach(b => b.addEventListener("click", () => { grader = b.dataset.g; drawGrader(); }));
  arrows($(".seg"), i => { grader = ["row", "lenient"][i]; drawGrader(); });
  $("#run").addEventListener("click", runOwn);
  // Both buttons replace what's in the box, so keep one step of undo.
  let saved = null;
  const replace = text => { const old = $("#own").value; if (old.trim() && old !== text) saved = { text: old, ran: !!$("#own-chart").innerHTML }; $("#own").value = text; $("#undo").hidden = !saved; };
  $("#example").addEventListener("click", () => { const g = gapNow(); replace(S.tasks.map(t => `${t.scores[g.leader].row}, ${t.scores[g.other].row}`).join("\n")); runOwn(); });
  $("#clear").addEventListener("click", () => { replace(""); $("#own-msg").textContent = ""; $("#own-chart").innerHTML = ""; $("#own").focus(); });
  $("#undo").addEventListener("click", () => { const { text, ran } = saved; saved = null; $("#undo").hidden = true; $("#own").value = text; $("#own-msg").textContent = ""; $("#own-chart").innerHTML = ""; if (ran) runOwn(); $("#own").focus(); });
  $("#own").addEventListener("input", () => { saved = null; $("#undo").hidden = true; });
  drawBoard(); drawCase(); drawMargins(); drawLimits();
  // Open on the closest race, because that is where a lead is easiest to misread.
  pick(S.gaps.row.reduce((m, g, i, all) => g.gap < all[m].gap ? i : m, 0));
  let w = innerWidth, timer; addEventListener("resize", () => { if (innerWidth === w) return; w = innerWidth; clearTimeout(timer); timer = setTimeout(() => { pick(picked); if ($("#own-chart").innerHTML) runOwn(); }, 120); });
}
start().catch(e => { const p = $("#error"); p.hidden = false; p.textContent = "The scores didn't load. Refresh the page, or open data/scores.json in the repo."; console.error(e); });
