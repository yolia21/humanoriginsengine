/// <reference lib="webworker" />

export interface K36ComponentMeta {
  name: string;
  lat: number;
  lon: number;
  color: string;
}

export interface K36MetaFile {
  version: number;
  num_snps: number;
  components: K36ComponentMeta[];
  g25_matrix: number[][]; // 36 x 25 scaled unit-weight matrix
}

export interface K36ComponentResult {
  name: string;
  percentage: number;
  lat: number;
  lon: number;
  color: string;
}

export interface K36WorkerResult {
  matchedSnps: number;
  totalPanelSnps: number;
  lowCoverageWarning: boolean;
  iterations: number;
  components: K36ComponentResult[];
  simulatedG25: number[];
  simulatedG25Csv: string;
}

type WorkerOutMessage =
  | { type: "progress"; stage: string; percent: number }
  | { type: "result"; payload: K36WorkerResult }
  | { type: "error"; message: string };

const K = 36;
const BASE_CODE: Record<string, number> = { A: 1, C: 2, G: 3, T: 4 };
const COMPLEMENT_CODE: Record<number, number> = { 1: 4, 4: 1, 2: 3, 3: 2 };

interface LoadedPanel {
  numSnps: number;
  rsids: Uint32Array;
  alleles: Uint8Array;
  freqs: Uint8Array;
  meta: K36MetaFile;
}

let cachedPanel: LoadedPanel | null = null;

function postMsg(msg: WorkerOutMessage) {
  self.postMessage(msg);
}

async function loadK36Panel(): Promise<LoadedPanel> {
  if (cachedPanel) return cachedPanel;

  postMsg({ type: "progress", stage: "Loading K36 Panel…", percent: 8 });

  const [metaRes, binRes] = await Promise.all([
    fetch("/data/k36_meta.json"),
    fetch("/data/k36_panel.bin.gz"),
  ]);

  if (!metaRes.ok) {
    throw new Error(`Failed to load K36 metadata (${metaRes.status})`);
  }
  if (!binRes.ok || !binRes.body) {
    throw new Error(`Failed to load K36 reference panel (${binRes.status})`);
  }

  const meta = (await metaRes.json()) as K36MetaFile;

  postMsg({ type: "progress", stage: "Decompressing K36 Panel…", percent: 20 });

  // Decompress .bin.gz using native browser DecompressionStream
  // Handle case where CDN already transparently decompressed gzip via Content-Encoding
  const rawBytes = new Uint8Array(await binRes.arrayBuffer());
  let decompressedBytes: Uint8Array;

  if (rawBytes.length >= 2 && rawBytes[0] === 0x1f && rawBytes[1] === 0x8b) {
    const ds = new DecompressionStream("gzip");
    const stream = new Blob([rawBytes]).stream().pipeThrough(ds);
    const outBuf = await new Response(stream).arrayBuffer();
    decompressedBytes = new Uint8Array(outBuf);
  } else {
    decompressedBytes = rawBytes;
  }

  if (decompressedBytes.byteLength < 12) {
    throw new Error("K36 binary panel is truncated.");
  }

  const view = new DataView(
    decompressedBytes.buffer,
    decompressedBytes.byteOffset,
    decompressedBytes.byteLength
  );
  const magic = String.fromCharCode(
    view.getUint8(0),
    view.getUint8(1),
    view.getUint8(2),
    view.getUint8(3)
  );
  if (magic !== "K36B") {
    throw new Error(`Invalid K36 panel header: ${magic}`);
  }

  const numSnps = view.getUint32(8, true);
  const rsidOffset = 12;
  const allelesOffset = rsidOffset + numSnps * 4;
  const freqsOffset = allelesOffset + numSnps;

  // Copy aligned views
  const rsids = new Uint32Array(
    decompressedBytes.buffer.slice(
      decompressedBytes.byteOffset + rsidOffset,
      decompressedBytes.byteOffset + allelesOffset
    )
  );
  const alleles = decompressedBytes.subarray(allelesOffset, freqsOffset);
  const freqs = decompressedBytes.subarray(
    freqsOffset,
    freqsOffset + numSnps * K
  );

  cachedPanel = { numSnps, rsids, alleles, freqs, meta };
  return cachedPanel;
}

function binarySearchRsid(rsids: Uint32Array, target: number): number {
  let lo = 0;
  let hi = rsids.length - 1;
  while (lo <= hi) {
    const mid = (lo + hi) >>> 1;
    const val = rsids[mid];
    if (val === target) return mid;
    if (val < target) lo = mid + 1;
    else hi = mid - 1;
  }
  return -1;
}

function isAmbiguousPair(c1: number, c2: number): boolean {
  return (
    (c1 === 1 && c2 === 4) ||
    (c1 === 4 && c2 === 1) ||
    (c1 === 2 && c2 === 3) ||
    (c1 === 3 && c2 === 2)
  );
}

function parseLineToRsidAndBases(
  line: string
): [number, number, number] | null {
  if (!line || line.charCodeAt(0) === 35) return null; // '#' comment

  // Fast skip header lines
  const firstCh = line.charCodeAt(0);
  if (
    firstCh !== 114 && // 'r'
    firstCh !== 82 && // 'R'
    firstCh !== 34 // '"' (FTDNA/MyHeritage quoted CSV)
  ) {
    return null;
  }

  let parts: string[];
  if (line.includes("\t")) {
    parts = line.split("\t");
  } else if (line.includes(",")) {
    parts = line.split(",");
  } else {
    parts = line.split(/\s+/);
  }
  if (parts.length < 4) return null;

  let rsRaw = parts[0].trim();
  if (rsRaw.charCodeAt(0) === 34 && rsRaw.charCodeAt(rsRaw.length - 1) === 34) {
    rsRaw = rsRaw.slice(1, -1);
  }
  if (
    rsRaw.length < 3 ||
    (rsRaw.charCodeAt(0) !== 114 && rsRaw.charCodeAt(0) !== 82) ||
    (rsRaw.charCodeAt(1) !== 115 && rsRaw.charCodeAt(1) !== 83)
  ) {
    return null;
  }

  // Parse numeric rsID without regex allocation
  let rsNum = 0;
  for (let i = 2; i < rsRaw.length; i++) {
    const d = rsRaw.charCodeAt(i) - 48;
    if (d < 0 || d > 9) return null;
    rsNum = rsNum * 10 + d;
  }
  if (rsNum <= 0 || rsNum > 0xffffffff) return null;

  // Support 4-column (23andMe / MyHeritage / FTDNA: rsid, chr, pos, genotype)
  // AND 5-column (AncestryDNA: rsid, chr, pos, allele1, allele2)
  let a1Str = parts[3].trim();
  if (a1Str.charCodeAt(0) === 34 && a1Str.charCodeAt(a1Str.length - 1) === 34) {
    a1Str = a1Str.slice(1, -1);
  }

  let b1 = 0;
  let b2 = 0;
  if (parts.length >= 5 && a1Str.length === 1) {
    let a2Str = parts[4].trim();
    if (
      a2Str.charCodeAt(0) === 34 &&
      a2Str.charCodeAt(a2Str.length - 1) === 34
    ) {
      a2Str = a2Str.slice(1, -1);
    }
    b1 = BASE_CODE[a1Str.toUpperCase()] ?? 0;
    b2 = BASE_CODE[a2Str.toUpperCase()] ?? 0;
  } else if (a1Str.length >= 2) {
    const up = a1Str.toUpperCase();
    b1 = BASE_CODE[up[0]] ?? 0;
    b2 = BASE_CODE[up[1]] ?? 0;
  } else {
    return null;
  }

  if (b1 === 0 || b2 === 0) return null; // skip '--', '00', 'NN', 'I', 'D'
  return [rsNum, b1, b2];
}

async function parseRawDnaAndMatch(
  file: File,
  panel: LoadedPanel
): Promise<{ matchedIndices: Int32Array; majorCounts: Uint8Array; count: number }> {
  postMsg({ type: "progress", stage: "Parsing Raw DNA…", percent: 30 });

  const { rsids, alleles, numSnps } = panel;
  // Track matched panel indices & major allele counts (0, 1, 2); deduplicate per panel index
  const seen = new Uint8Array(numSnps);
  const matchedIndices = new Int32Array(numSnps);
  const majorCounts = new Uint8Array(numSnps);
  let matchedCount = 0;

  let stream: ReadableStream<Uint8Array> = file.stream();
  if (file.name.toLowerCase().endsWith(".gz")) {
    stream = stream.pipeThrough(
      new DecompressionStream("gzip") as unknown as ReadableWritablePair<
        Uint8Array,
        Uint8Array
      >
    );
  }

  const reader = stream.getReader();
  const decoder = new TextDecoder("utf-8");
  let leftover = "";
  let bytesRead = 0;
  const totalBytes = Math.max(file.size, 1);
  let lastProgressPct = 30;

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    bytesRead += value.byteLength;

    const text = leftover + decoder.decode(value, { stream: true });
    const lines = text.split(/\r?\n/);
    leftover = lines.pop() ?? "";

    for (let i = 0; i < lines.length; i++) {
      const parsed = parseLineToRsidAndBases(lines[i]);
      if (!parsed) continue;
      const [rsNum, b1, b2] = parsed;

      const idx = binarySearchRsid(rsids, rsNum);
      if (idx === -1 || seen[idx] === 1) continue;

      const ab = alleles[idx];
      const minorCode = (ab >> 4) & 0x0f;
      const majorCode = ab & 0x0f;

      let c1 = b1;
      let c2 = b2;
      let ok1 = c1 === minorCode || c1 === majorCode;
      let ok2 = c2 === minorCode || c2 === majorCode;

      // Strand flip fallback only for non-ambiguous SNP pairs
      if ((!ok1 || !ok2) && !isAmbiguousPair(minorCode, majorCode)) {
        const fc1 = COMPLEMENT_CODE[c1] ?? 0;
        const fc2 = COMPLEMENT_CODE[c2] ?? 0;
        if (
          (fc1 === minorCode || fc1 === majorCode) &&
          (fc2 === minorCode || fc2 === majorCode)
        ) {
          c1 = fc1;
          c2 = fc2;
          ok1 = true;
          ok2 = true;
        }
      }

      if (!ok1 || !ok2) continue;

      const majCount = (c1 === majorCode ? 1 : 0) + (c2 === majorCode ? 1 : 0);
      seen[idx] = 1;
      matchedIndices[matchedCount] = idx;
      majorCounts[matchedCount] = majCount;
      matchedCount++;
    }

    const pct = Math.min(55, 30 + Math.floor((bytesRead / totalBytes) * 25));
    if (pct >= lastProgressPct + 3) {
      lastProgressPct = pct;
      postMsg({ type: "progress", stage: "Parsing Raw DNA…", percent: pct });
    }
  }

  // Process final leftover line
  if (leftover.trim()) {
    const parsed = parseLineToRsidAndBases(leftover);
    if (parsed) {
      const [rsNum, b1, b2] = parsed;
      const idx = binarySearchRsid(rsids, rsNum);
      if (idx !== -1 && seen[idx] === 0) {
        const ab = alleles[idx];
        const minorCode = (ab >> 4) & 0x0f;
        const majorCode = ab & 0x0f;
        let c1 = b1;
        let c2 = b2;
        let ok =
          (c1 === minorCode || c1 === majorCode) &&
          (c2 === minorCode || c2 === majorCode);
        if (!ok && !isAmbiguousPair(minorCode, majorCode)) {
          const fc1 = COMPLEMENT_CODE[c1] ?? 0;
          const fc2 = COMPLEMENT_CODE[c2] ?? 0;
          if (
            (fc1 === minorCode || fc1 === majorCode) &&
            (fc2 === minorCode || fc2 === majorCode)
          ) {
            c1 = fc1;
            c2 = fc2;
            ok = true;
          }
        }
        if (ok) {
          seen[idx] = 1;
          matchedIndices[matchedCount] = idx;
          majorCounts[matchedCount] =
            (c1 === majorCode ? 1 : 0) + (c2 === majorCode ? 1 : 0);
          matchedCount++;
        }
      }
    }
  }

  return {
    matchedIndices: matchedIndices.subarray(0, matchedCount),
    majorCounts: majorCounts.subarray(0, matchedCount),
    count: matchedCount,
  };
}

function runAdmixtureEM(
  matchedIndices: Int32Array,
  majorCounts: Uint8Array,
  count: number,
  panelFreqs: Uint8Array
): { weights: Float64Array; iterations: number } {
  postMsg({ type: "progress", stage: "Running EM Model…", percent: 58 });

  // Build compact Float32Array of matched SNP frequencies (contiguous for cache locality)
  const lut = new Float32Array(256);
  for (let v = 0; v < 256; v++) {
    if (v === 0) lut[v] = 1e-4;
    else if (v === 255) lut[v] = 1.0 - 1e-4;
    else lut[v] = v / 255.0;
  }

  const fMat = new Float32Array(count * K);
  for (let i = 0; i < count; i++) {
    const srcOff = matchedIndices[i] * K;
    const dstOff = i * K;
    for (let k = 0; k < K; k++) {
      fMat[dstOff + k] = lut[panelFreqs[srcOff + k]];
    }
  }

  const q = new Float64Array(K);
  q.fill(1.0 / K);
  const q1 = new Float64Array(K);
  const q2 = new Float64Array(K);
  const qProp = new Float64Array(K);

  const maxIter = 500;
  const tol = 1e-5;
  const inv2M = 1.0 / (2.0 * count);
  let iters = 0;

  const emStep = (src: Float64Array, dst: Float64Array) => {
    dst.fill(0.0);
    for (let i = 0; i < count; i++) {
      const off = i * K;
      let pMaj = 0.0;
      for (let k = 0; k < K; k++) {
        pMaj += src[k] * fMat[off + k];
      }
      if (pMaj < 1e-12) pMaj = 1e-12;
      else if (pMaj > 1.0 - 1e-12) pMaj = 1.0 - 1e-12;

      const gMaj = majorCounts[i];
      const gMin = 2 - gMaj;
      const cMaj = gMaj / pMaj;
      const cMin = gMin / (1.0 - pMaj);

      for (let k = 0; k < K; k++) {
        const f = fMat[off + k];
        dst[k] += f * cMaj + (1.0 - f) * cMin;
      }
    }
    let s = 0.0;
    for (let k = 0; k < K; k++) {
      const v = src[k] * dst[k] * inv2M;
      dst[k] = v;
      s += v;
    }
    if (s > 0) {
      for (let k = 0; k < K; k++) dst[k] /= s;
    }
  };

  // SQUAREM-accelerated EM (Varadhan & Roland 2008) — exact same MLE fixed point, 5-10x faster convergence
  for (let iter = 1; iter <= maxIter; iter++) {
    iters = iter;
    emStep(q, q1);
    emStep(q1, q2);

    let r2 = 0.0;
    let v2 = 0.0;
    for (let k = 0; k < K; k++) {
      const rk = q1[k] - q[k];
      const vk = q2[k] - q1[k] - rk;
      r2 += rk * rk;
      v2 += vk * vk;
    }

    let maxDelta = 0.0;
    if (v2 > 1e-18 && r2 > 1e-18) {
      let alpha = -Math.sqrt(r2 / v2);
      if (alpha > -1.0) alpha = -1.0;
      if (alpha < -50.0) alpha = -50.0;

      let s = 0.0;
      for (let k = 0; k < K; k++) {
        const rk = q1[k] - q[k];
        const vk = q2[k] - q1[k] - rk;
        let val = q[k] - 2.0 * alpha * rk + alpha * alpha * vk;
        if (val < 1e-12) val = 1e-12;
        qProp[k] = val;
        s += val;
      }
      for (let k = 0; k < K; k++) qProp[k] /= s;
      // Stabilizing EM step from accelerated proposal
      emStep(qProp, q1);
      for (let k = 0; k < K; k++) {
        const d = Math.abs(q1[k] - q[k]);
        if (d > maxDelta) maxDelta = d;
        q[k] = q1[k];
      }
    } else {
      for (let k = 0; k < K; k++) {
        const d = Math.abs(q2[k] - q[k]);
        if (d > maxDelta) maxDelta = d;
        q[k] = q2[k];
      }
    }

    if (iter % 10 === 0) {
      const pct = Math.min(95, 58 + Math.floor((iter / 150) * 37));
      postMsg({
        type: "progress",
        stage: `Running EM Model (iter ${iter})…`,
        percent: pct,
      });
    }

    if (maxDelta < tol) {
      break;
    }
  }

  return { weights: q, iterations: iters };
}

self.onmessage = async (event: MessageEvent<{ file: File }>) => {
  try {
    const file = event.data?.file;
    if (!file) {
      postMsg({ type: "error", message: "No raw DNA file provided." });
      return;
    }

    const panel = await loadK36Panel();
    const { matchedIndices, majorCounts, count } = await parseRawDnaAndMatch(
      file,
      panel
    );

    if (count < 500) {
      postMsg({
        type: "error",
        message: `Only ${count} autosomal K36 SNPs matched this file. Please upload a standard autosomal raw DNA file (23andMe, AncestryDNA, MyHeritage, or FTDNA .txt/.csv).`,
      });
      return;
    }

    const { weights, iterations } = runAdmixtureEM(
      matchedIndices,
      majorCounts,
      count,
      panel.freqs
    );

    postMsg({
      type: "progress",
      stage: "Generating Simulated G25…",
      percent: 98,
    });

    // Compute Simulated G25 (Scaled) = weights (1x36) @ g25_matrix (36x25)
    const g25Matrix = panel.meta.g25_matrix;
    const simG25 = new Array<number>(25).fill(0);
    for (let k = 0; k < K; k++) {
      const wk = weights[k];
      if (wk <= 0) continue;
      const row = g25Matrix[k];
      for (let d = 0; d < 25; d++) {
        simG25[d] += wk * row[d];
      }
    }
    const roundedG25 = simG25.map((v) => Number(v.toFixed(6)));
    const simulatedG25Csv = `Simulated_G25_K36,${roundedG25
      .map((v) => v.toFixed(6))
      .join(",")}`;

    // Build sorted 36-component breakdown summing to 100.0%
    const components: K36ComponentResult[] = panel.meta.components.map(
      (meta, idx) => ({
        name: meta.name,
        percentage: Number((weights[idx] * 100.0).toFixed(2)),
        lat: meta.lat,
        lon: meta.lon,
        color: meta.color,
      })
    );
    components.sort((a, b) => b.percentage - a.percentage);

    const sumPct = components.reduce((acc, c) => acc + c.percentage, 0);
    const residual = Number((100.0 - sumPct).toFixed(2));
    if (components.length > 0 && Math.abs(residual) <= 1.0) {
      components[0].percentage = Number(
        (components[0].percentage + residual).toFixed(2)
      );
    }

    postMsg({ type: "progress", stage: "Complete", percent: 100 });
    postMsg({
      type: "result",
      payload: {
        matchedSnps: count,
        totalPanelSnps: panel.numSnps,
        lowCoverageWarning: count < 20000,
        iterations,
        components,
        simulatedG25: roundedG25,
        simulatedG25Csv,
      },
    });
  } catch (err) {
    postMsg({
      type: "error",
      message: (err as Error).message || "Failed to run Eurogenes K36 model.",
    });
  }
};
