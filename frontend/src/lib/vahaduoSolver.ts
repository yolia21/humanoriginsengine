/**
 * 100% Client-Side Vahaduo-Style G25 Distance & Simplex-NNLS Admixture Solver.
 * Zero external dependencies, zero backend calls.
 */

export interface G25Row {
  label: string;
  coords: number[]; // length 25
}

export interface G25DistanceEntry {
  label: string;
  distance: number;
}

export interface VahaduoComponent {
  label: string;
  percentage: number;
  color: string;
}

export interface VahaduoResult {
  targetLabel: string;
  sourceCount: number;
  fitDistance: number;
  adc: number;
  aggregated: boolean;
  components: VahaduoComponent[];
  distances: G25DistanceEntry[];
}

export type AdcPenalty = 0 | 0.25 | 0.5 | 1 | 2;

const PALETTE = [
  "#2dd4bf",
  "#f59e0b",
  "#e879f9",
  "#38bdf8",
  "#10b981",
  "#fb7185",
  "#818cf8",
  "#facc15",
  "#fb923c",
  "#a3e635",
  "#22d3ee",
  "#c084fc",
];

function colorForIndex(idx: number): string {
  return PALETTE[idx % PALETTE.length];
}

/**
 * Parse standard comma-separated G25 lines (`Label,c1,c2,...,c25`),
 * ignoring blank lines, comments, and header rows.
 */
export function parseG25Rows(text: string): G25Row[] {
  const rows: G25Row[] = [];
  const lines = text.split(/\r?\n/);

  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (!line || line.startsWith("#")) continue;

    const parts = line.split(",").map((p) => p.trim());
    if (parts.length < 26) continue;

    const label = parts[0];
    if (!label) continue;

    // Parse last 25 or columns 1..25 as finite floats
    const coords: number[] = [];
    let valid = true;
    for (let i = 1; i <= 25; i++) {
      const val = Number(parts[i]);
      if (!Number.isFinite(val)) {
        valid = false;
        break;
      }
      coords.push(val);
    }
    if (!valid || coords.length !== 25) continue;

    rows.push({ label, coords });
  }

  return rows;
}

function euclidean25(a: number[], b: number[]): number {
  let sum = 0;
  for (let d = 0; d < 25; d++) {
    const diff = a[d] - b[d];
    sum += diff * diff;
  }
  return Math.sqrt(sum);
}

/**
 * Compute exact 25D Euclidean distances between target and all sources,
 * sorted closest-first.
 */
export function computeDistances(
  target: G25Row,
  sources: G25Row[]
): G25DistanceEntry[] {
  const out: G25DistanceEntry[] = sources.map((src) => ({
    label: src.label,
    distance: euclidean25(target.coords, src.coords),
  }));
  out.sort((a, b) => a.distance - b.distance);
  return out;
}

/**
 * Euclidean projection onto the probability simplex { w >= 0, sum(w) = 1 }
 * (Duchi et al., 2008).
 */
function projectOntoSimplex(v: Float64Array): Float64Array {
  const n = v.length;
  const u = Array.from(v).sort((a, b) => b - a);
  let cssv = 0;
  let rho = 0;
  for (let i = 0; i < n; i++) {
    cssv += u[i];
    if (u[i] - (cssv - 1) / (i + 1) > 0) {
      rho = i + 1;
    }
  }
  let sumRho = 0;
  for (let i = 0; i < rho; i++) sumRho += u[i];
  const theta = (sumRho - 1) / Math.max(1, rho);

  const out = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    const val = v[i] - theta;
    out[i] = val > 0 ? val : 0;
  }
  return out;
}

/**
 * Solve custom simplex-constrained NNLS admixture with optional ADC penalty
 * and prefix aggregation (Vahaduo-compatible).
 */
export function solveCustomAdmixture(
  target: G25Row,
  sources: G25Row[],
  options?: {
    adc?: AdcPenalty;
    aggregate?: boolean;
    maxIter?: number;
  }
): VahaduoResult {
  if (sources.length === 0) {
    throw new Error("Please provide at least 1 valid G25 source row.");
  }

  const adc = options?.adc ?? 0;
  const aggregate = options?.aggregate ?? true;
  const maxIter = options?.maxIter ?? 1200;

  const distances = computeDistances(target, sources);
  const k = sources.length;
  const dim = adc > 0 ? 26 : 25;

  // Build column-major / flat matrix A (dim x k) and augmented target vector
  const targetAug = new Float64Array(dim);
  for (let d = 0; d < 25; d++) targetAug[d] = target.coords[d];
  if (dim === 26) targetAug[25] = 0.0;

  // A[s * dim + d] = coordinate d of source s
  const A = new Float64Array(k * dim);
  for (let s = 0; s < k; s++) {
    const sc = sources[s].coords;
    const off = s * dim;
    for (let d = 0; d < 25; d++) {
      A[off + d] = sc[d];
    }
    if (dim === 26) {
      A[off + 25] = adc * euclidean25(target.coords, sc);
    }
  }

  // Estimate Lipschitz constant L = ||A^T A||_2 via power iteration (fast O(k*dim))
  const vPow = new Float64Array(k);
  vPow.fill(1 / Math.sqrt(k));
  const tmpDim = new Float64Array(dim);
  let lipschitz = 1.0;

  for (let it = 0; it < 20; it++) {
    // tmpDim = A @ vPow
    tmpDim.fill(0);
    for (let s = 0; s < k; s++) {
      const vs = vPow[s];
      const off = s * dim;
      for (let d = 0; d < dim; d++) tmpDim[d] += A[off + d] * vs;
    }
    // vNext = A^T @ tmpDim
    let normSq = 0;
    for (let s = 0; s < k; s++) {
      let acc = 0;
      const off = s * dim;
      for (let d = 0; d < dim; d++) acc += A[off + d] * tmpDim[d];
      vPow[s] = acc;
      normSq += acc * acc;
    }
    const norm = Math.sqrt(normSq);
    if (norm <= 1e-12) break;
    lipschitz = norm;
    for (let s = 0; s < k; s++) vPow[s] /= norm;
  }

  const step = 1.0 / Math.max(lipschitz, 1e-8);

  // FISTA with adaptive gradient restart
  let w: Float64Array = new Float64Array(k);
  w.fill(1 / k);
  let y: Float64Array = new Float64Array(w);
  let tFista = 1.0;
  const residualVec = new Float64Array(dim);
  const cand = new Float64Array(k);

  for (let iter = 0; iter < maxIter; iter++) {
    // residualVec = A @ y - targetAug
    for (let d = 0; d < dim; d++) residualVec[d] = -targetAug[d];
    for (let s = 0; s < k; s++) {
      const ys = y[s];
      if (ys === 0) continue;
      const off = s * dim;
      for (let d = 0; d < dim; d++) residualVec[d] += A[off + d] * ys;
    }

    // cand = y - step * (A^T @ residualVec)
    for (let s = 0; s < k; s++) {
      let g = 0;
      const off = s * dim;
      for (let d = 0; d < dim; d++) g += A[off + d] * residualVec[d];
      cand[s] = y[s] - step * g;
    }

    const wNext = projectOntoSimplex(cand);

    let maxDiff = 0;
    let restartDot = 0;
    for (let s = 0; s < k; s++) {
      const diff = wNext[s] - w[s];
      const absD = Math.abs(diff);
      if (absD > maxDiff) maxDiff = absD;
      restartDot += (y[s] - wNext[s]) * diff;
    }

    if (maxDiff < 1e-9) {
      w = wNext;
      break;
    }

    if (restartDot > 0) {
      tFista = 1.0;
      y = new Float64Array(wNext);
    } else {
      const tNext = 0.5 * (1.0 + Math.sqrt(1.0 + 4.0 * tFista * tFista));
      const beta = (tFista - 1.0) / tNext;
      const yNext = new Float64Array(k);
      for (let s = 0; s < k; s++) {
        yNext[s] = wNext[s] + beta * (wNext[s] - w[s]);
      }
      y = yNext;
      tFista = tNext;
    }
    w = wNext;
  }

  // Exact Fit Distance on original 25D coordinates (WITHOUT ADC column)
  const recon25 = new Float64Array(25);
  for (let s = 0; s < k; s++) {
    const ws = w[s];
    if (ws <= 0) continue;
    const sc = sources[s].coords;
    for (let d = 0; d < 25; d++) recon25[d] += ws * sc[d];
  }
  let fitSq = 0;
  for (let d = 0; d < 25; d++) {
    const diff = recon25[d] - target.coords[d];
    fitSq += diff * diff;
  }
  const fitDistance = Math.sqrt(fitSq);

  // Aggregate by prefix before ':' if enabled
  const grouped = new Map<string, number>();
  for (let s = 0; s < k; s++) {
    const rawLabel = sources[s].label;
    const key = aggregate ? rawLabel.split(":")[0].trim() : rawLabel;
    grouped.set(key, (grouped.get(key) ?? 0) + w[s] * 100.0);
  }

  // Keep >= 0.2%, sort descending, renormalize to 100.0%
  let kept = Array.from(grouped.entries()).filter(([, pct]) => pct >= 0.2);
  kept.sort((a, b) => b[1] - a[1]);
  if (kept.length === 0) {
    const best = Array.from(grouped.entries()).sort((a, b) => b[1] - a[1])[0];
    kept = best ? [best] : [];
  }

  const totalKept = kept.reduce((acc, [, pct]) => acc + pct, 0) || 1;
  const components: VahaduoComponent[] = kept.map(([label, pct], idx) => ({
    label: label.replace(/_/g, " "),
    percentage: Number(((pct / totalKept) * 100.0).toFixed(1)),
    color: colorForIndex(idx),
  }));

  // Reconcile 0.1% rounding residual on the largest component
  if (components.length > 0) {
    const sumPct = components.reduce((acc, c) => acc + c.percentage, 0);
    const residual = Number((100.0 - sumPct).toFixed(1));
    if (Math.abs(residual) <= 0.5) {
      components[0].percentage = Number(
        (components[0].percentage + residual).toFixed(1)
      );
    }
  }

  return {
    targetLabel: target.label,
    sourceCount: sources.length,
    fitDistance: Number(fitDistance.toFixed(4)),
    adc,
    aggregated: aggregate,
    components,
    distances,
  };
}
