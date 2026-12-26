// Paired bootstrap. Runs in the browser and in Node. Same generator and seed as build/05_score.py.
export const RESAMPLES = 2000, SEED = 7;
export function mulberry32(a) {
  return () => {
    a |= 0; a = a + 0x6D2B79F5 | 0;
    let t = Math.imul(a ^ a >>> 15, 1 | a);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
}
export const mean = x => x.reduce((s, v) => s + v, 0) / x.length;
export const sd = x => { const m = mean(x); return Math.sqrt(x.reduce((s, v) => s + (v - m) ** 2, 0) / (x.length - 1)); };
// Linear interpolation between closest ranks, the numpy default.
export function percentile(sorted, p) {
  const k = (sorted.length - 1) * p / 100, f = Math.floor(k);
  return f + 1 < sorted.length ? sorted[f] + (sorted[f + 1] - sorted[f]) * (k - f) : sorted[f];
}
// Mean of `size` tasks drawn with replacement, repeated B times.
export function resample(diffs, size = diffs.length, B = RESAMPLES, seed = SEED) {
  const r = mulberry32(seed), n = diffs.length, out = new Float64Array(B);
  for (let b = 0; b < B; b++) { let s = 0; for (let i = 0; i < size; i++) s += diffs[Math.floor(r() * n)]; out[b] = s / size; }
  return out;
}
export function compare(diffs, B = RESAMPLES, seed = SEED) {
  const draws = resample(diffs, diffs.length, B, seed), sorted = Float64Array.from(draws).sort();
  let below = 0, level = 0;
  for (const d of draws) { if (d < -1e-12) below++; else if (d <= 1e-12) level++; }
  const lo = percentile(sorted, 2.5), hi = percentile(sorted, 97.5);
  return { gap: mean(diffs), lo, hi, flip: (below + level / 2) / B, draws, separate: lo > 0 || hi < 0 };
}
// Smallest gap whose 95% interval would clear zero with `size` tasks, given how much these tasks disagree.
export function smallestGap(diffs, size, B = RESAMPLES, seed = SEED) {
  const m = mean(diffs), s = resample(diffs.map(d => d - m), size, B, seed).map(Math.abs).sort();
  return percentile(s, 95);
}
// Tasks needed for a pass or fail benchmark where the two systems disagree on `share` of tasks.
export const tasksNeeded = (gap, share) => gap ** 2 >= share ? null : Math.ceil(1.959964 ** 2 * (share - gap ** 2) / gap ** 2);
export function parseColumns(text) {
  const a = [], b = [], bad = [];
  text.split(/\r?\n/).forEach((line, i) => {
    if (!line.trim()) return;
    const parts = line.trim().split(/[\s,;]+/).filter(Boolean), nums = parts.map(Number);
    if (parts.length === 2 && nums.every(Number.isFinite)) { a.push(nums[0]); b.push(nums[1]); }
    else if (a.length || bad.length) bad.push(i + 1);       // a first line of words is a header
    else if (parts.some(p => Number.isFinite(Number(p)))) bad.push(i + 1);
  });
  return { a, b, bad };
}
