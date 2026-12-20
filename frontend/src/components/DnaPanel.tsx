"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import {
  Activity,
  AlertCircle,
  Check,
  Copy,
  Dna,
  Download,
  Loader2,
  MapPin,
  Search,
  ShieldCheck,
  Upload,
  X,
} from "lucide-react";
import G25PcaPlot from "@/components/G25PcaPlot";
import { exportOriginsCardPng } from "@/lib/exportOriginsCard";
import {
  computeDistances,
  parseG25Rows,
  solveCustomAdmixture,
  type AdcPenalty,
  type G25DistanceEntry,
  type VahaduoResult,
} from "@/lib/vahaduoSolver";
import {
  computeG25Distance,
  fetchDeepHaplogroupDetail,
  fetchG25Presets,
  fetchHaplogroups,
  searchDeepHaplogroups,
  uploadRawDna,
  type AdmixtureEra,
  type AncientOriginsResult,
  type BiologicalSex,
  type DeepHaplogroupMatch,
  type DnaUploadResponse,
  type G25EraFilter,
  type G25Match,
  type G25Preset,
  type HaplogroupRecord,
} from "@/lib/api";

const ANCIENT_ORIGIN_COLORS: Record<string, string> = {
  Zagros_Neolithic_Farmer: "#f59e0b",
  Ancient_Ancestral_South_Indian: "#10b981",
  Anatolian_Neolithic_Farmer: "#38bdf8",
  "East_European_Hunter-Gatherer": "#818cf8",
  "West_European_Hunter-Gatherer": "#6366f1",
  "Caucasus_Hunter-Gatherer": "#e879f9",
  "Natufian_Hunter-Gatherer": "#fbbf24",
  North_African_Neolithic_Farmer: "#fb923c",
  Yellow_River_Neolithic_Farmer: "#f43f5e",
  Southeast_Asian_Neolithic_Farmer: "#14b8a6",
  "Baikal_Hunter-Gatherer": "#22d3ee",
  "Amur_River_Hunter-Gatherer": "#06b6d4",
  "East_Siberian_Hunter-Gatherer": "#60a5fa",
  "Jomon_Hunter-Gatherer": "#ec4899",
  East_African_Pastoralist: "#a3e635",
  "Sub-Saharan_African": "#84cc16",
  "North_American_Hunter-Gatherer": "#c084fc",
  "South_American_Hunter-Gatherer": "#a855f7",
  Melanesian: "#2dd4bf",
  Australian: "#34d399",
};

function getAncientOriginColor(groupKey: string): string {
  return ANCIENT_ORIGIN_COLORS[groupKey] ?? "#d8b56c";
}

function getFitQuality(fitDistance: number): {
  label: string;
  classes: string;
} {
  if (fitDistance < 0.025) {
    return {
      label: "Excellent",
      classes: "border-emerald-400/40 bg-emerald-500/15 text-emerald-200",
    };
  }
  if (fitDistance <= 0.045) {
    return {
      label: "Good",
      classes: "border-amber-400/40 bg-amber-500/15 text-amber-200",
    };
  }
  return {
    label: "Moderate",
    classes: "border-rose-400/40 bg-rose-500/15 text-rose-200",
  };
}

export type DnaSubMode = "haplogroups" | "g25" | "upload";
export type G25MapViewMode = "populations" | "hg_farmer";

interface DnaPanelProps {
  selectedHaplogroup: HaplogroupRecord | null;
  onSelectHaplogroup: (hap: HaplogroupRecord | null) => void;
  g25Matches: G25Match[];
  onSetG25Matches: (matches: G25Match[]) => void;
  ancientOrigins?: AncientOriginsResult | null;
  onSetAncientOrigins?: (ao: AncientOriginsResult | null) => void;
  g25MapView?: G25MapViewMode;
  onSetG25MapView?: (mode: G25MapViewMode) => void;
  pendingG25Csv?: string | null;
  onConsumePendingG25?: () => void;
  lockedMode?: DnaSubMode;
  onNavigateMode?: (mode: DnaSubMode) => void;
}

export default function DnaPanel({
  selectedHaplogroup,
  onSelectHaplogroup,
  g25Matches,
  onSetG25Matches,
  ancientOrigins: externalAncientOrigins,
  onSetAncientOrigins,
  g25MapView = "populations",
  onSetG25MapView,
  pendingG25Csv,
  onConsumePendingG25,
  lockedMode,
  onNavigateMode,
}: DnaPanelProps) {
  const [internalSubMode, setInternalSubMode] = useState<DnaSubMode>(
    lockedMode ?? "haplogroups"
  );
  const subMode: DnaSubMode = lockedMode ?? internalSubMode;
  const setSubMode = (next: DnaSubMode) => {
    setInternalSubMode(next);
    if (onNavigateMode) onNavigateMode(next);
  };

  // Haplogroups state (53 curated Globetrekker anchors + live 15,281-clade deep search)
  const [haplogroups, setHaplogroups] = useState<HaplogroupRecord[]>([]);
  const [hapFilter, setHapFilter] = useState<"ALL" | "Y-DNA" | "mtDNA">("ALL");
  const [hapQuery, setHapQuery] = useState("");
  const [deepResults, setDeepResults] = useState<DeepHaplogroupMatch[]>([]);
  const [isSearchingClades, setIsSearchingClades] = useState(false);
  const [cladeSearchError, setCladeSearchError] = useState<string | null>(null);

  // G25 state (1,872 populations: 1,003 Modern + 869 Ancient)
  const [presets, setPresets] = useState<G25Preset[]>([]);
  const [g25Counts, setG25Counts] = useState<{
    all: number;
    modern: number;
    ancient: number;
  }>({ all: 1872, modern: 1003, ancient: 869 });
  const [g25EraFilter, setG25EraFilter] = useState<G25EraFilter>("all");
  const [g25ActiveRefs, setG25ActiveRefs] = useState<number>(1872);
  const [g25Input, setG25Input] = useState("");
  const [activePresetLabel, setActivePresetLabel] = useState<string | null>(
    null
  );
  const [isComputingG25, setIsComputingG25] = useState(false);
  const [g25Error, setG25Error] = useState<string | null>(null);
  const [targetPc, setTargetPc] = useState<{ pc1: number; pc2: number } | null>(
    null
  );
  const [admixtureEra, setAdmixtureEra] = useState<AdmixtureEra>("neolithic");
  const [isSwitchingEra, setIsSwitchingEra] = useState(false);
  const lastCoordsRef = useRef<string | number[] | null>(null);
  const eraCacheRef = useRef<Partial<Record<AdmixtureEra, AncientOriginsResult>>>(
    {}
  );

  // Custom G25 Calculator (100% Client-Side Vahaduo Mode)
  const [g25SubTab, setG25SubTab] = useState<"standard" | "vahaduo">(
    "standard"
  );
  const [vahaduoSources, setVahaduoSources] = useState("");
  const [vahaduoTarget, setVahaduoTarget] = useState("");
  const [vahaduoAdc, setVahaduoAdc] = useState<AdcPenalty>(0);
  const [vahaduoAggregate, setVahaduoAggregate] = useState(true);
  const [vahaduoResult, setVahaduoResult] = useState<VahaduoResult | null>(
    null
  );
  const [vahaduoDistances, setVahaduoDistances] = useState<G25DistanceEntry[]>(
    []
  );
  const [vahaduoOutputTab, setVahaduoOutputTab] = useState<
    "single" | "distance"
  >("single");
  const [vahaduoDistLimit, setVahaduoDistLimit] = useState<25 | 50 | "all">(25);
  const [copiedVahaduoDist, setCopiedVahaduoDist] = useState(false);
  const [vahaduoError, setVahaduoError] = useState<string | null>(null);
  const [isLoadingHgPreset, setIsLoadingHgPreset] = useState(false);
  const [internalAncientOrigins, setInternalAncientOrigins] =
    useState<AncientOriginsResult | null>(null);
  const ancientOrigins =
    externalAncientOrigins !== undefined
      ? externalAncientOrigins
      : internalAncientOrigins;
  const setAncientOrigins = (ao: AncientOriginsResult | null) => {
    setInternalAncientOrigins(ao);
    if (onSetAncientOrigins) onSetAncientOrigins(ao);
  };

  // Raw DNA upload state
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [selectedSex, setSelectedSex] = useState<BiologicalSex | null>(null);
  const [lastUploadedFile, setLastUploadedFile] = useState<File | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadStatusText, setUploadStatusText] = useState<string>("");
  const [uploadResult, setUploadResult] = useState<DnaUploadResponse | null>(
    null
  );
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [showPositiveSnps, setShowPositiveSnps] = useState(true);
  const [showNegativeSnps, setShowNegativeSnps] = useState(false);
  const [showNovelVariants, setShowNovelVariants] = useState(false);

  useEffect(() => {
    fetchHaplogroups()
      .then((res) => setHaplogroups(res.haplogroups))
      .catch(() => {});
    fetchG25Presets()
      .then((res) => {
        setPresets(res.presets);
        if (res.reference_count) {
          setG25Counts({
            all: res.reference_count,
            modern: res.total_modern ?? 1003,
            ancient: res.total_ancient ?? 869,
          });
          setG25ActiveRefs(res.reference_count);
        }
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    const trimmed = hapQuery.trim();
    if (!trimmed) {
      setDeepResults([]);
      setIsSearchingClades(false);
      setCladeSearchError(null);
      return;
    }

    const controller = new AbortController();
    const timer = setTimeout(async () => {
      setIsSearchingClades(true);
      setCladeSearchError(null);
      try {
        const res = await searchDeepHaplogroups(
          trimmed,
          hapFilter,
          controller.signal
        );
        setDeepResults(res.results);
      } catch (err) {
        if ((err as Error).name !== "AbortError") {
          setCladeSearchError("Unable to search deep haplogroup tree.");
        }
      } finally {
        setIsSearchingClades(false);
      }
    }, 200);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [hapQuery, hapFilter]);

  const filteredHaplogroups = useMemo(() => {
    return haplogroups.filter((h) => {
      if (hapFilter !== "ALL" && h.type !== hapFilter) return false;
      return true;
    });
  }, [haplogroups, hapFilter]);

  const handleSelectDeepClade = (match: DeepHaplogroupMatch) => {
    const anchor = match.migration_anchor;
    if (!anchor) return;
    const enriched: HaplogroupRecord = {
      ...anchor,
      id: match.id,
      type: match.type,
      deep_clade: match,
    };
    onSelectHaplogroup(enriched);
  };

  const handleJumpToClade = async (
    cladeId: string,
    hapType?: "Y-DNA" | "mtDNA"
  ) => {
    setSubMode("haplogroups");
    setHapQuery(cladeId);
    if (hapType) setHapFilter(hapType);
    try {
      const detail = await fetchDeepHaplogroupDetail(cladeId, hapType);
      handleSelectDeepClade(detail);
    } catch {
      // Fallback: leave query in search box so user sees matches
    }
  };

  const handleRunG25 = async (
    coords: string | number[],
    presetLabel?: string | null,
    filterOverride?: G25EraFilter,
    eraOverride?: AdmixtureEra
  ) => {
    const targetFilter = filterOverride ?? g25EraFilter;
    const targetEra = eraOverride ?? admixtureEra;
    const coordsKey = typeof coords === "string" ? coords.trim() : coords.join(",");
    const prevKey =
      lastCoordsRef.current === null
        ? null
        : typeof lastCoordsRef.current === "string"
        ? lastCoordsRef.current.trim()
        : lastCoordsRef.current.join(",");
    if (coordsKey !== prevKey) {
      eraCacheRef.current = {};
      lastCoordsRef.current = coords;
    }

    setIsComputingG25(true);
    setG25Error(null);
    if (presetLabel !== undefined) {
      setActivePresetLabel(presetLabel);
    }
    try {
      const res = await computeG25Distance(coords, targetFilter, 30, targetEra);
      onSetG25Matches(res.matches);
      setG25ActiveRefs(res.total_references);
      const ao = res.ancient_origins ?? null;
      if (ao) {
        eraCacheRef.current[targetEra] = ao;
      }
      setAncientOrigins(ao);
      if (
        typeof res.target_pc1 === "number" &&
        typeof res.target_pc2 === "number"
      ) {
        setTargetPc({ pc1: res.target_pc1, pc2: res.target_pc2 });
      } else {
        setTargetPc(null);
      }
    } catch (err) {
      setG25Error((err as Error).message || "Failed to compute G25 distance.");
    } finally {
      setIsComputingG25(false);
    }
  };

  const handleSelectAdmixtureEra = async (nextEra: AdmixtureEra) => {
    setAdmixtureEra(nextEra);
    const cached = eraCacheRef.current[nextEra];
    if (cached) {
      setAncientOrigins(cached);
      return;
    }
    const activeCoords = lastCoordsRef.current ?? (g25Input.trim() || null);
    if (!activeCoords) return;
    setIsSwitchingEra(true);
    setG25Error(null);
    try {
      const res = await computeG25Distance(
        activeCoords,
        g25EraFilter,
        30,
        nextEra
      );
      const ao = res.ancient_origins ?? null;
      if (ao) {
        eraCacheRef.current[nextEra] = ao;
        setAncientOrigins(ao);
      }
    } catch (err) {
      setG25Error(
        (err as Error).message || `Failed to run ${nextEra} admixture model.`
      );
    } finally {
      setIsSwitchingEra(false);
    }
  };

  useEffect(() => {
    if (!pendingG25Csv || subMode !== "g25") return;
    setG25Input(pendingG25Csv);
    void handleRunG25(pendingG25Csv, "Simulated G25 (via Eurogenes K36)");
    if (onConsumePendingG25) onConsumePendingG25();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pendingG25Csv, subMode]);

  const handleSelectPreset = (preset: G25Preset) => {
    const formatted = `${preset.id},${preset.vector.join(",")}`;
    setG25Input(formatted);
    handleRunG25(preset.vector, preset.label, g25EraFilter);
  };

  const handleChangeG25Filter = (nextFilter: G25EraFilter) => {
    setG25EraFilter(nextFilter);
    if (g25Input.trim()) {
      handleRunG25(g25Input, activePresetLabel, nextFilter);
    }
  };

  const handleSwitchG25SubTab = (next: "standard" | "vahaduo") => {
    setG25SubTab(next);
    if (next === "vahaduo" && !vahaduoTarget.trim() && g25Input.trim()) {
      setVahaduoTarget(g25Input.trim());
    }
  };

  const handleLoadHgPanel = async () => {
    setIsLoadingHgPreset(true);
    setVahaduoError(null);
    try {
      const res = await fetch("/data/g25_hg_farmer.json");
      if (!res.ok) throw new Error(`Failed to load panel (${res.status})`);
      const data = (await res.json()) as {
        entries?: { id: string; coords: number[] }[];
      };
      const lines = (data.entries ?? []).map(
        (e) => `${e.id},${e.coords.join(",")}`
      );
      setVahaduoSources(lines.join("\n"));
    } catch (err) {
      setVahaduoError(
        (err as Error).message || "Failed to load Hunter-Gatherer panel."
      );
    } finally {
      setIsLoadingHgPreset(false);
    }
  };

  const handleRunVahaduo = () => {
    setVahaduoError(null);
    const parsedTargets = parseG25Rows(vahaduoTarget);
    if (parsedTargets.length === 0) {
      setVahaduoError(
        "Please paste a valid Target G25 row (Label followed by 25 comma-separated numbers)."
      );
      return;
    }
    const parsedSources = parseG25Rows(vahaduoSources);
    if (parsedSources.length === 0) {
      setVahaduoError(
        "Please paste at least 1 valid Source G25 row (or click 'Load Hunter-Gatherer Panel')."
      );
      return;
    }
    try {
      const targetRow = parsedTargets[0];
      const dists = computeDistances(targetRow, parsedSources);
      const res = solveCustomAdmixture(targetRow, parsedSources, {
        adc: vahaduoAdc,
        aggregate: vahaduoAggregate,
      });
      setVahaduoDistances(dists);
      setVahaduoResult({ ...res, distances: dists });
    } catch (err) {
      setVahaduoError(
        (err as Error).message || "Failed to solve custom G25 model."
      );
    }
  };

  const handleCopyVahaduoDistances = async () => {
    if (vahaduoDistances.length === 0) return;
    const slice =
      vahaduoDistLimit === "all"
        ? vahaduoDistances
        : vahaduoDistances.slice(0, vahaduoDistLimit);
    const text = slice
      .map((d, i) => `${i + 1}\t${d.distance.toFixed(4)}\t${d.label}`)
      .join("\n");
    try {
      await navigator.clipboard.writeText(text);
      setCopiedVahaduoDist(true);
      setTimeout(() => setCopiedVahaduoDist(false), 1800);
    } catch {
      // ignore clipboard errors
    }
  };

  const prefilterBigYVcfLocally = async (file: File): Promise<File> => {
    const low = file.name.toLowerCase();
    const isGz = low.endsWith(".vcf.gz") || low.endsWith(".gz");
    const isVcf = low.endsWith(".vcf") || low.endsWith(".vcf.gz");
    if (!isVcf) return file;

    setUploadStatusText("Filtering Big Y VCF locally…");

    let byteStream: ReadableStream<Uint8Array> = file.stream();
    if (isGz && typeof DecompressionStream !== "undefined") {
      byteStream = byteStream.pipeThrough(
        new DecompressionStream("gzip") as unknown as ReadableWritablePair<
          Uint8Array,
          Uint8Array
        >
      );
    } else if (isGz) {
      // Browser lacks DecompressionStream: fall back to backend streaming gzip
      return file;
    }

    const reader = byteStream.getReader();
    const decoder = new TextDecoder("utf-8");
    const keptLines: string[] = [];
    let carry = "";

    const validChroms = new Set([
      "Y",
      "CHRY",
      "24",
      "MT",
      "M",
      "CHRM",
      "CHRMT",
      "26",
    ]);

    const processLine = (line: string) => {
      if (!line) return;
      if (line.charCodeAt(0) === 35) {
        // '#' header
        const lowLine = line.toLowerCase();
        if (
          lowLine.startsWith("##fileformat=") ||
          lowLine.startsWith("##reference=") ||
          lowLine.startsWith("##contig=") ||
          lowLine.startsWith("#chrom\t")
        ) {
          keptLines.push(line);
        }
        return;
      }
      const t1 = line.indexOf("\t");
      if (t1 <= 0) return;
      const chrom = line.slice(0, t1).trim().toUpperCase();
      if (!validChroms.has(chrom)) return;

      // Fast-locate ALT column (index 4: after 4th tab)
      const t2 = line.indexOf("\t", t1 + 1);
      if (t2 < 0) return;
      const t3 = line.indexOf("\t", t2 + 1);
      if (t3 < 0) return;
      const t4 = line.indexOf("\t", t3 + 1);
      if (t4 < 0) return;
      const t5 = line.indexOf("\t", t4 + 1);
      if (t5 < 0) return;
      const alt = line.slice(t4 + 1, t5).trim().toUpperCase();
      if (!alt) return;
      // Drop pure gVCF reference blocks (<NON_REF> / <*>), and drop multi-base END= reference blocks.
      // Preserve single-site ALT="." rows so REF-derived and ancestral SNP calls are never stripped.
      if (alt === "<NON_REF>" || alt === "<*>") {
        return;
      }
      if (alt === ".") {
        if (line.includes("END=")) return;
        // For huge (>25MB) unfiltered gVCFs with millions of single-base "." lines, skip "." to prevent OOM
        if (file.size > 25 * 1024 * 1024) return;
      }
      keptLines.push(line);
    };

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        const chunk = carry + decoder.decode(value, { stream: true });
        let start = 0;
        let nl = chunk.indexOf("\n", start);
        while (nl !== -1) {
          let line = chunk.slice(start, nl);
          if (line.endsWith("\r")) line = line.slice(0, -1);
          processLine(line);
          start = nl + 1;
          nl = chunk.indexOf("\n", start);
        }
        carry = chunk.slice(start);
      }
      const tail = carry + decoder.decode();
      if (tail) {
        processLine(tail.endsWith("\r") ? tail.slice(0, -1) : tail);
      }
    } finally {
      reader.releaseLock();
    }

    const outName = low.endsWith(".gz") ? file.name.slice(0, -3) : file.name;
    return new File([keptLines.join("\n") + "\n"], outName, {
      type: "text/plain",
    });
  };

  const runDnaUpload = async (file: File, sex: BiologicalSex) => {
    setIsUploading(true);
    setUploadStatusText("");
    setUploadError(null);
    setUploadResult(null);
    setShowPositiveSnps(true);
    setShowNegativeSnps(false);
    setShowNovelVariants(false);
    try {
      const preparedFile = await prefilterBigYVcfLocally(file);
      setUploadStatusText(
        sex === "male" ? "Analyzing Y-SNPs & mtDNA…" : "Analyzing mtDNA…"
      );
      const res = await uploadRawDna(preparedFile, sex);
      setUploadResult(res);
      if (res.predicted_haplogroup) {
        const terminalLabel =
          res.ydna?.status === "called" && res.ydna.terminal_haplogroup
            ? res.ydna.terminal_haplogroup
            : res.mtdna?.status === "called" && res.mtdna.terminal_haplogroup
            ? res.mtdna.terminal_haplogroup
            : res.predicted_haplogroup.id;
        onSelectHaplogroup({
          ...res.predicted_haplogroup,
          id: terminalLabel,
        });
      } else if (sex === "female") {
        onSelectHaplogroup(null);
      }
    } catch (err) {
      setUploadError((err as Error).message || "Failed to parse raw DNA file.");
    } finally {
      setIsUploading(false);
      setUploadStatusText("");
    }
  };

  const handleFileSelected = async (file: File | undefined) => {
    if (!file) return;
    if (!selectedSex) {
      setUploadError(
        "Please select Biological Sex (Male or Female) above before uploading a raw DNA file."
      );
      return;
    }
    setLastUploadedFile(file);
    await runDnaUpload(file, selectedSex);
  };

  const handleSelectSex = async (sex: BiologicalSex) => {
    setSelectedSex(sex);
    setUploadError(null);
    if (lastUploadedFile) {
      await runDnaUpload(lastUploadedFile, sex);
    }
  };

  const maxDist =
    g25Matches.length > 0
      ? Math.max(...g25Matches.map((m) => m.distance), 0.12)
      : 0.25;

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      {/* Sub-mode Segmented Control (hidden when locked to a dedicated tool tab) */}
      {!lockedMode && (
        <div className="border-b border-white/10 px-4 py-3">
          <div className="grid grid-cols-3 gap-1 rounded-lg border border-white/10 bg-white/[0.03] p-0.5">
            <button
              type="button"
              onClick={() => setSubMode("haplogroups")}
              className={`rounded-md py-1.5 font-mono text-[9.5px] uppercase tracking-wider transition ${
                subMode === "haplogroups"
                  ? "bg-[#e879f9]/20 text-[#f5d0fe] ring-1 ring-[#e879f9]/45"
                  : "text-[#9c9789] hover:text-[#e6e2d8]"
              }`}
            >
              Clades
            </button>
            <button
              type="button"
              onClick={() => setSubMode("g25")}
              className={`rounded-md py-1.5 font-mono text-[9.5px] uppercase tracking-wider transition ${
                subMode === "g25"
                  ? "bg-[#e879f9]/20 text-[#f5d0fe] ring-1 ring-[#e879f9]/45"
                  : "text-[#9c9789] hover:text-[#e6e2d8]"
              }`}
            >
              G25
            </button>
            <button
              type="button"
              onClick={() => setSubMode("upload")}
              className={`rounded-md py-1.5 font-mono text-[9.5px] uppercase tracking-wider transition ${
                subMode === "upload"
                  ? "bg-[#e879f9]/20 text-[#f5d0fe] ring-1 ring-[#e879f9]/45"
                  : "text-[#9c9789] hover:text-[#e6e2d8]"
              }`}
            >
              Upload
            </button>
          </div>
        </div>
      )}

      {/* Sub-Mode 1: Haplogroups */}
      {subMode === "haplogroups" && (
        <div className="flex min-h-0 flex-1 flex-col">
          <div className="border-b border-white/10 px-4 py-3 space-y-2.5">
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#9c9789]" />
              <input
                type="text"
                value={hapQuery}
                onChange={(e) => setHapQuery(e.target.value)}
                placeholder="Search 15,281 clades & 73k SNPs (C-Z5899, G-P20, R-Z93, M30)…"
                aria-label="Search deep haplogroups and SNPs"
                className="w-full rounded-xl border border-white/12 bg-white/[0.05] py-2 pl-8 pr-8 text-xs text-[#f5efe2] placeholder-[#7f7b70] outline-none transition focus:border-[#e879f9]/60"
              />
              {hapQuery && (
                <button
                  type="button"
                  onClick={() => setHapQuery("")}
                  aria-label="Clear haplogroup filter"
                  className="absolute right-2 top-1/2 -translate-y-1/2 text-[#9c9789] hover:text-white"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              )}
            </div>

            <div className="flex items-center gap-1.5">
              {(["ALL", "Y-DNA", "mtDNA"] as const).map((f) => (
                <button
                  key={f}
                  type="button"
                  onClick={() => setHapFilter(f)}
                  className={`rounded-full border px-2.5 py-0.5 font-mono text-[10px] transition ${
                    hapFilter === f
                      ? "border-[#e879f9]/60 bg-[#e879f9]/20 text-[#f5d0fe]"
                      : "border-white/10 bg-white/[0.03] text-[#9c9789] hover:text-white"
                  }`}
                >
                  {f}
                </button>
              ))}
              {selectedHaplogroup && (
                <button
                  type="button"
                  onClick={() => onSelectHaplogroup(null)}
                  className="ml-auto font-mono text-[10px] text-[#9c9789] hover:text-white"
                >
                  Clear map
                </button>
              )}
            </div>
          </div>

          <div className="atlas-scroll flex-1 overflow-y-auto px-3 py-3 space-y-2">
            {/* Selected Deep Clade Explorer Card */}
            {selectedHaplogroup?.deep_clade && (
              <div className="rounded-xl border border-[#e879f9]/50 bg-[#e879f9]/[0.10] p-3 space-y-2 text-xs">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="font-serif text-lg font-semibold text-[#f7f2e7]">
                        {selectedHaplogroup.deep_clade.id}
                      </span>
                      {selectedHaplogroup.deep_clade.clade_name !==
                        selectedHaplogroup.deep_clade.id && (
                        <span className="rounded bg-black/35 px-1.5 py-0.5 font-mono text-[9.5px] text-[#c5c0b4]">
                          {selectedHaplogroup.deep_clade.clade_name}
                        </span>
                      )}
                      <span className="rounded bg-white/10 px-1.5 py-0.5 font-mono text-[9px] text-[#f5d0fe]">
                        {selectedHaplogroup.deep_clade.type}
                      </span>
                    </div>
                    <div className="mt-0.5 text-[10.5px] text-[#c5c0b4]">
                      Globetrekker Anchor:{" "}
                      <span className="text-[#f5d0fe]">
                        {selectedHaplogroup.deep_clade.migration_anchor
                          ?.ftdna_name ??
                          selectedHaplogroup.deep_clade.migration_anchor?.id}
                      </span>{" "}
                      · {selectedHaplogroup.origin_region}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => onSelectHaplogroup(null)}
                    aria-label="Close selected clade"
                    className="rounded p-1 text-[#9c9789] hover:bg-white/10 hover:text-white"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                </div>

                {/* Phylogenetic Path */}
                {selectedHaplogroup.deep_clade.phylogenetic_path.length > 0 && (
                  <div className="rounded-lg border border-white/10 bg-black/30 p-2">
                    <div className="font-mono text-[8.5px] uppercase tracking-wider text-[#9c9789]">
                      Phylogenetic Path
                    </div>
                    <div className="mt-1 flex flex-wrap items-center gap-1 font-mono text-[10px] leading-relaxed text-[#d4cfc4]">
                      {selectedHaplogroup.deep_clade.phylogenetic_path.map(
                        (step, idx, arr) => {
                          const isLast = idx === arr.length - 1;
                          return (
                            <span
                              key={`path-${step}-${idx}`}
                              className="inline-flex items-center gap-1"
                            >
                              <button
                                type="button"
                                onClick={() =>
                                  handleJumpToClade(
                                    step,
                                    selectedHaplogroup.deep_clade?.type
                                  )
                                }
                                className={
                                  isLast
                                    ? "rounded bg-[#e879f9]/25 px-1.5 py-0.2 font-semibold text-[#fae8ff]"
                                    : "text-[#c5c0b4] hover:text-white hover:underline"
                                }
                              >
                                {step}
                              </button>
                              {!isLast && (
                                <span className="text-[#7f7b70]">→</span>
                              )}
                            </span>
                          );
                        }
                      )}
                    </div>
                  </div>
                )}

                {/* Defining SNPs */}
                {selectedHaplogroup.deep_clade.defining_snps.length > 0 && (
                  <div>
                    <div className="font-mono text-[8.5px] uppercase tracking-wider text-[#9c9789]">
                      Defining SNPs / Mutations
                    </div>
                    <div className="mt-1 flex flex-wrap gap-1">
                      {selectedHaplogroup.deep_clade.defining_snps.map(
                        (snp) => (
                          <span
                            key={`def-${snp}`}
                            className="rounded border border-emerald-400/30 bg-emerald-500/15 px-1.5 py-0.5 font-mono text-[9.5px] text-emerald-200"
                          >
                            {snp}
                          </span>
                        )
                      )}
                    </div>
                  </div>
                )}

                {/* Child Subclades */}
                {selectedHaplogroup.deep_clade.child_clades.length > 0 && (
                  <div>
                    <div className="font-mono text-[8.5px] uppercase tracking-wider text-[#9c9789]">
                      Direct Subclades (Click to Inspect)
                    </div>
                    <div className="mt-1 flex flex-wrap gap-1">
                      {selectedHaplogroup.deep_clade.child_clades.map(
                        (child) => (
                          <button
                            key={`child-${child}`}
                            type="button"
                            onClick={() =>
                              handleJumpToClade(
                                child,
                                selectedHaplogroup.deep_clade?.type
                              )
                            }
                            className="rounded border border-white/12 bg-black/35 px-1.5 py-0.5 font-mono text-[9.5px] text-[#f5d0fe] transition hover:border-[#e879f9]/60 hover:bg-[#e879f9]/20"
                          >
                            {child}
                          </button>
                        )
                      )}
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* Live Deep Clade Search Results when query is active */}
            {hapQuery.trim().length > 0 ? (
              <>
                {isSearchingClades && (
                  <div className="flex items-center justify-center gap-2 py-8 text-xs text-[#9c9789]">
                    <Loader2 className="h-4 w-4 animate-spin text-[#e879f9]" />
                    <span>Searching 9,846 Y-DNA &amp; 5,435 mtDNA clades…</span>
                  </div>
                )}

                {!isSearchingClades && cladeSearchError && (
                  <div className="rounded-xl border border-red-400/25 bg-red-500/10 px-3 py-2.5 text-xs text-red-200">
                    {cladeSearchError}
                  </div>
                )}

                {!isSearchingClades &&
                  !cladeSearchError &&
                  deepResults.length === 0 && (
                    <div className="rounded-xl border border-white/10 bg-white/[0.03] px-3.5 py-6 text-center text-xs text-[#9c9789]">
                      No clades or SNPs found matching &ldquo;{hapQuery.trim()}
                      &rdquo;. Try e.g. C-Z5899, G-P20, R-Z93, J-P58, or M30.
                    </div>
                  )}

                {!isSearchingClades &&
                  deepResults.map((match) => {
                    const isSelected =
                      selectedHaplogroup?.id === match.id &&
                      selectedHaplogroup?.type === match.type;
                    return (
                      <button
                        key={`${match.type}-${match.clade_name}-${match.id}`}
                        type="button"
                        onClick={() => handleSelectDeepClade(match)}
                        className={`w-full rounded-xl border px-3.5 py-2.5 text-left transition ${
                          isSelected
                            ? "border-[#e879f9]/70 bg-[#e879f9]/15"
                            : "border-white/[0.06] bg-white/[0.025] hover:border-[#e879f9]/40 hover:bg-white/[0.06]"
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <Dna className="h-3.5 w-3.5 text-[#e879f9]" />
                            <span className="font-serif text-base font-semibold text-[#f5efe2]">
                              {match.id}
                            </span>
                            {match.clade_name !== match.id && (
                              <span className="font-mono text-[10px] text-[#a5a093]">
                                ({match.clade_name})
                              </span>
                            )}
                            <span className="rounded bg-white/10 px-1.5 py-0.5 font-mono text-[9px] text-[#f5d0fe]">
                              {match.type}
                            </span>
                          </div>
                          {match.matched_snp && (
                            <span className="shrink-0 rounded border border-emerald-400/35 bg-emerald-500/15 px-1.5 py-0.5 font-mono text-[9px] text-emerald-200">
                              SNP: {match.matched_snp}
                            </span>
                          )}
                        </div>

                        {match.migration_anchor && (
                          <div className="mt-1 flex items-center gap-1.5 text-[11px] text-[#c5c0b4]">
                            <MapPin className="h-3 w-3 shrink-0 text-[#e879f9]" />
                            <span className="truncate">
                              {match.migration_anchor.origin_region} (Anchor:{" "}
                              {match.migration_anchor.ftdna_name ??
                                match.migration_anchor.id}
                              )
                            </span>
                          </div>
                        )}

                        {match.defining_snps.length > 0 && (
                          <div className="mt-1.5 flex flex-wrap gap-1">
                            {match.defining_snps.slice(0, 6).map((snp) => (
                              <span
                                key={`${match.clade_name}-${snp}`}
                                className="rounded border border-white/10 bg-black/30 px-1.5 py-0.5 font-mono text-[9px] text-[#b8b3a6]"
                              >
                                {snp}
                              </span>
                            ))}
                          </div>
                        )}
                      </button>
                    );
                  })}
              </>
            ) : (
              filteredHaplogroups.map((hap) => {
                const isSelected =
                  selectedHaplogroup?.id === hap.id &&
                  selectedHaplogroup?.type === hap.type &&
                  !selectedHaplogroup?.deep_clade;
                return (
                  <button
                    key={`${hap.type}-${hap.id}`}
                    type="button"
                    onClick={() => onSelectHaplogroup(isSelected ? null : hap)}
                    className={`w-full rounded-xl border px-3.5 py-2.5 text-left transition ${
                      isSelected
                        ? "border-[#e879f9]/70 bg-[#e879f9]/15"
                        : "border-white/[0.06] bg-white/[0.025] hover:border-[#e879f9]/40 hover:bg-white/[0.06]"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <Dna className="h-3.5 w-3.5 text-[#e879f9]" />
                        <span className="font-serif text-lg font-semibold text-[#f5efe2]">
                          {hap.ftdna_name ?? hap.id}
                        </span>
                        <span className="rounded bg-white/10 px-1.5 py-0.5 font-mono text-[9px] text-[#f5d0fe]">
                          {hap.type}
                        </span>
                      </div>
                      <span className="font-mono text-[10px] text-[#b8b3a6]">
                        ~{hap.estimated_age_ybp.toLocaleString()} YBP
                      </span>
                    </div>

                    <div className="mt-1 flex items-center gap-1.5 text-[11px] text-[#c5c0b4]">
                      <MapPin className="h-3 w-3 shrink-0 text-[#e879f9]" />
                      <span className="truncate">{hap.origin_region}</span>
                    </div>

                    <div className="mt-1.5 flex flex-wrap gap-1">
                      {hap.key_snps.map((snp) => (
                        <span
                          key={snp.name}
                          className="rounded border border-white/10 bg-black/30 px-1.5 py-0.5 font-mono text-[9px] text-[#b8b3a6]"
                        >
                          {snp.name}
                        </span>
                      ))}
                    </div>

                    {isSelected && (
                      <div className="mt-2 space-y-2 border-t border-white/10 pt-2">
                        <p className="text-[11px] leading-relaxed text-[#d4cfc4]">
                          {hap.summary}
                        </p>
                        {hap.waypoints && hap.waypoints.length > 0 && (
                          <div className="space-y-1">
                            <div className="font-mono text-[8.5px] uppercase tracking-wider text-[#e879f9]">
                              Globetrekker Route ({hap.waypoints.length} Stages)
                            </div>
                            {hap.waypoints.map((w, wIdx) => (
                              <div
                                key={`${hap.id}-wp-${wIdx}`}
                                className="flex items-center justify-between gap-2 rounded bg-black/25 px-2 py-1 text-[10px]"
                              >
                                <span className="truncate text-[#e6e2d8]">
                                  <span className="mr-1.5 inline-flex h-4 w-4 items-center justify-center rounded-full bg-[#e879f9]/25 font-mono text-[9px] text-[#fae8ff]">
                                    {wIdx + 1}
                                  </span>
                                  {w.label}
                                </span>
                                <span className="shrink-0 font-mono text-[9px] text-[#a5a093]">
                                  {w.date_label}
                                </span>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                  </button>
                );
              })
            )}
          </div>
        </div>
      )}

      {/* Sub-Mode 2: Full 1,872-Pop G25 Euclidean Distance + Custom Vahaduo Mode */}
      {subMode === "g25" && (
        <div className="atlas-scroll flex-1 overflow-y-auto px-4 py-3 space-y-3">
          {/* Standard G25 vs Custom (Vahaduo) Sub-Tab Toggle */}
          <div className="grid grid-cols-2 gap-1 rounded-xl border border-white/10 bg-white/[0.03] p-1">
            <button
              type="button"
              onClick={() => handleSwitchG25SubTab("standard")}
              className={`rounded-lg py-1.5 font-mono text-[10px] uppercase tracking-wider transition ${
                g25SubTab === "standard"
                  ? "bg-[#e879f9]/22 text-[#fae8ff] ring-1 ring-[#e879f9]/50"
                  : "text-[#9c9789] hover:text-white"
              }`}
            >
              Closest &amp; HG/Farmer
            </button>
            <button
              type="button"
              onClick={() => handleSwitchG25SubTab("vahaduo")}
              className={`rounded-lg py-1.5 font-mono text-[10px] uppercase tracking-wider transition ${
                g25SubTab === "vahaduo"
                  ? "bg-teal-500/22 text-teal-100 ring-1 ring-teal-400/50"
                  : "text-[#9c9789] hover:text-white"
              }`}
            >
              Custom (Vahaduo)
            </button>
          </div>

          {g25SubTab === "vahaduo" ? (
            <div className="space-y-3">
              {/* Source Panel Textarea */}
              <div>
                <div className="flex items-center justify-between gap-2">
                  <label
                    htmlFor="vahaduo-sources"
                    className="font-mono text-[10px] uppercase tracking-[0.15em] text-teal-200"
                  >
                    Source Panel (CSV)
                  </label>
                  <button
                    type="button"
                    disabled={isLoadingHgPreset}
                    onClick={handleLoadHgPanel}
                    className="rounded-lg border border-teal-400/35 bg-teal-500/15 px-2 py-0.5 font-mono text-[9.5px] text-teal-100 transition hover:bg-teal-500/25 disabled:opacity-50"
                  >
                    {isLoadingHgPreset
                      ? "Loading…"
                      : "Load Hunter-Gatherer Panel"}
                  </button>
                </div>
                <textarea
                  id="vahaduo-sources"
                  rows={5}
                  value={vahaduoSources}
                  onChange={(e) => setVahaduoSources(e.target.value)}
                  placeholder="Paste custom G25 source rows (Label,c1,c2,...,c25) — one per line…"
                  className="mt-1.5 w-full rounded-xl border border-white/12 bg-white/[0.04] p-2.5 font-mono text-[10px] text-[#f5efe2] placeholder-[#726e65] outline-none focus:border-teal-400/60"
                />
              </div>

              {/* Target Textarea */}
              <div>
                <div className="flex items-center justify-between gap-2">
                  <label
                    htmlFor="vahaduo-target"
                    className="font-mono text-[10px] uppercase tracking-[0.15em] text-[#f2d699]"
                  >
                    Target Row (CSV)
                  </label>
                  {g25Input.trim() && vahaduoTarget.trim() !== g25Input.trim() && (
                    <button
                      type="button"
                      onClick={() => setVahaduoTarget(g25Input.trim())}
                      className="font-mono text-[9.5px] text-[#d8b56c] hover:underline"
                    >
                      Use Active G25 Input
                    </button>
                  )}
                </div>
                <textarea
                  id="vahaduo-target"
                  rows={2}
                  value={vahaduoTarget}
                  onChange={(e) => setVahaduoTarget(e.target.value)}
                  placeholder="Target_Label,0.0123,-0.0456,..."
                  className="mt-1.5 w-full rounded-xl border border-white/12 bg-white/[0.04] p-2.5 font-mono text-[10px] text-[#f5efe2] placeholder-[#726e65] outline-none focus:border-[#d8b56c]/60"
                />
              </div>

              {/* Controls: ADC Penalty + Aggregate + Run Model */}
              <div className="grid grid-cols-2 gap-2">
                <div className="rounded-xl border border-white/10 bg-white/[0.03] p-2">
                  <div className="font-mono text-[9px] uppercase tracking-wider text-[#9c9789]">
                    ADC Penalty
                  </div>
                  <div className="mt-1.5 grid grid-cols-5 gap-0.5">
                    {(
                      [
                        { v: 0, label: "No" },
                        { v: 0.25, label: "0.25×" },
                        { v: 0.5, label: "0.5×" },
                        { v: 1, label: "1×" },
                        { v: 2, label: "2×" },
                      ] as const
                    ).map((opt) => (
                      <button
                        key={opt.v}
                        type="button"
                        onClick={() => setVahaduoAdc(opt.v)}
                        className={`rounded py-1 font-mono text-[9px] transition ${
                          vahaduoAdc === opt.v
                            ? "bg-teal-500/25 font-semibold text-teal-100 ring-1 ring-teal-400/50"
                            : "text-[#9c9789] hover:text-white"
                        }`}
                      >
                        {opt.label}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="rounded-xl border border-white/10 bg-white/[0.03] p-2">
                  <div className="font-mono text-[9px] uppercase tracking-wider text-[#9c9789]">
                    Aggregate Prefix (:)
                  </div>
                  <div className="mt-1.5 grid grid-cols-2 gap-1">
                    <button
                      type="button"
                      onClick={() => setVahaduoAggregate(true)}
                      className={`rounded py-1 font-mono text-[9.5px] transition ${
                        vahaduoAggregate
                          ? "bg-teal-500/25 font-semibold text-teal-100 ring-1 ring-teal-400/50"
                          : "text-[#9c9789] hover:text-white"
                      }`}
                    >
                      Yes
                    </button>
                    <button
                      type="button"
                      onClick={() => setVahaduoAggregate(false)}
                      className={`rounded py-1 font-mono text-[9.5px] transition ${
                        !vahaduoAggregate
                          ? "bg-teal-500/25 font-semibold text-teal-100 ring-1 ring-teal-400/50"
                          : "text-[#9c9789] hover:text-white"
                      }`}
                    >
                      No
                    </button>
                  </div>
                </div>
              </div>

              <button
                type="button"
                onClick={handleRunVahaduo}
                className="flex w-full items-center justify-center gap-1.5 rounded-xl border border-teal-400/50 bg-teal-500/20 py-2 text-xs font-semibold text-teal-100 transition hover:bg-teal-500/30"
              >
                <Activity className="h-3.5 w-3.5" />
                <span>Run Model (100% Local)</span>
              </button>

              {vahaduoError && (
                <div className="flex items-start gap-2 rounded-xl border border-red-400/30 bg-red-500/10 px-3 py-2 text-xs text-red-200">
                  <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-red-300" />
                  <span>{vahaduoError}</span>
                </div>
              )}

              {vahaduoResult && (
                <div className="space-y-3">
                  {/* Top Summary Pill: #1 Closest Source + Distance */}
                  {vahaduoDistances.length > 0 && (
                    <div className="flex items-center justify-between gap-2 rounded-xl border border-emerald-400/30 bg-emerald-500/[0.08] px-3 py-2 text-[11px]">
                      <div className="min-w-0">
                        <span className="font-mono text-[9px] uppercase tracking-wider text-emerald-300">
                          #1 Closest Source
                        </span>
                        <div className="truncate font-semibold text-[#f7f2e7]">
                          {vahaduoDistances[0].label.replace(/_/g, " ")}
                        </div>
                      </div>
                      <span className="shrink-0 rounded-full border border-emerald-400/40 bg-black/35 px-2.5 py-0.5 font-mono text-[10.5px] font-semibold text-emerald-200">
                        {vahaduoDistances[0].distance.toFixed(4)}
                      </span>
                    </div>
                  )}

                  {/* Explicit Single (%) vs Distance Output Tabs */}
                  <div className="grid grid-cols-2 gap-1 rounded-xl border border-white/10 bg-white/[0.03] p-1">
                    <button
                      type="button"
                      onClick={() => setVahaduoOutputTab("single")}
                      className={`rounded-lg py-1.5 font-mono text-[10px] uppercase tracking-wider transition ${
                        vahaduoOutputTab === "single"
                          ? "bg-teal-500/22 text-teal-100 ring-1 ring-teal-400/50"
                          : "text-[#9c9789] hover:text-white"
                      }`}
                    >
                      Single (Admixture %)
                    </button>
                    <button
                      type="button"
                      onClick={() => setVahaduoOutputTab("distance")}
                      className={`rounded-lg py-1.5 font-mono text-[10px] uppercase tracking-wider transition ${
                        vahaduoOutputTab === "distance"
                          ? "bg-[#e879f9]/22 text-[#fae8ff] ring-1 ring-[#e879f9]/50"
                          : "text-[#9c9789] hover:text-white"
                      }`}
                    >
                      Distance ({vahaduoDistances.length})
                    </button>
                  </div>

                  {vahaduoOutputTab === "single" ? (
                    <div className="rounded-xl border border-teal-400/35 bg-teal-500/[0.06] p-3 space-y-2.5">
                      <div className="flex items-center justify-between gap-2">
                        <div className="min-w-0">
                          <div className="truncate font-serif text-base font-semibold text-[#f7f2e7]">
                            {vahaduoResult.targetLabel.replace(/_/g, " ")}
                          </div>
                          <div className="font-mono text-[9.5px] text-[#9c9789]">
                            {vahaduoResult.sourceCount} sources · ADC{" "}
                            {vahaduoResult.adc === 0
                              ? "Off"
                              : `${vahaduoResult.adc}×`}
                          </div>
                        </div>
                        {(() => {
                          const d = vahaduoResult.fitDistance;
                          const label =
                            d < 0.025
                              ? "Tight Fit"
                              : d <= 0.045
                              ? "Good Fit"
                              : "Moderate Fit";
                          const cls =
                            d < 0.025
                              ? "border-emerald-400/40 bg-emerald-500/15 text-emerald-200"
                              : d <= 0.045
                              ? "border-amber-400/40 bg-amber-500/15 text-amber-200"
                              : "border-rose-400/40 bg-rose-500/15 text-rose-200";
                          return (
                            <span
                              className={`shrink-0 rounded-full border px-2.5 py-0.5 font-mono text-[9.5px] ${cls}`}
                            >
                              Distance: {d.toFixed(4)} · {label}
                            </span>
                          );
                        })()}
                      </div>

                      {/* Stacked Bar */}
                      <div className="flex h-2.5 w-full overflow-hidden rounded-full bg-white/10">
                        {vahaduoResult.components.map((comp) => (
                          <div
                            key={`v-stack-${comp.label}`}
                            title={`${comp.label}: ${comp.percentage.toFixed(1)}%`}
                            style={{
                              width: `${comp.percentage}%`,
                              backgroundColor: comp.color,
                            }}
                          />
                        ))}
                      </div>

                      {/* Ranked Component Bars */}
                      <div className="space-y-1.5">
                        {vahaduoResult.components.map((comp) => (
                          <div
                            key={`v-row-${comp.label}`}
                            className="space-y-0.5"
                          >
                            <div className="flex items-baseline justify-between gap-2 text-[11px]">
                              <div className="flex min-w-0 items-center gap-1.5">
                                <span
                                  className="h-2 w-2 shrink-0 rounded-full"
                                  style={{ backgroundColor: comp.color }}
                                />
                                <span className="truncate font-medium text-[#f5efe2]">
                                  {comp.label}
                                </span>
                              </div>
                              <span className="shrink-0 font-mono text-[11px] font-semibold text-[#f7e6bf]">
                                {comp.percentage.toFixed(1)}%
                              </span>
                            </div>
                            <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/10">
                              <div
                                className="h-full rounded-full transition-all duration-300"
                                style={{
                                  width: `${Math.min(100, Math.max(2, comp.percentage))}%`,
                                  backgroundColor: comp.color,
                                }}
                              />
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  ) : (
                    /* Distance Tab: Ranked Closest Source Table */
                    <div className="rounded-xl border border-[#e879f9]/30 bg-white/[0.025] p-3 space-y-2.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="inline-flex items-center gap-1 rounded-lg border border-white/10 bg-black/30 p-0.5">
                          {(
                            [
                              { id: 25, label: "Top 25" },
                              { id: 50, label: "Top 50" },
                              { id: "all", label: "All" },
                            ] as const
                          ).map((opt) => (
                            <button
                              key={String(opt.id)}
                              type="button"
                              onClick={() => setVahaduoDistLimit(opt.id)}
                              className={`rounded px-2 py-0.5 font-mono text-[9.5px] transition ${
                                vahaduoDistLimit === opt.id
                                  ? "bg-[#e879f9]/25 font-semibold text-[#fae8ff]"
                                  : "text-[#9c9789] hover:text-white"
                              }`}
                            >
                              {opt.label}
                            </button>
                          ))}
                        </div>

                        <button
                          type="button"
                          onClick={handleCopyVahaduoDistances}
                          className="inline-flex items-center gap-1 rounded-lg border border-white/12 bg-white/[0.05] px-2 py-1 font-mono text-[9.5px] text-[#e6e2d8] transition hover:border-teal-400/50 hover:text-white"
                        >
                          {copiedVahaduoDist ? (
                            <>
                              <Check className="h-3 w-3 text-emerald-300" />
                              <span className="text-emerald-200">Copied</span>
                            </>
                          ) : (
                            <>
                              <Copy className="h-3 w-3" />
                              <span>Copy Distances</span>
                            </>
                          )}
                        </button>
                      </div>

                      <div className="space-y-1">
                        {(vahaduoDistLimit === "all"
                          ? vahaduoDistances
                          : vahaduoDistances.slice(0, vahaduoDistLimit)
                        ).map((d, idx) => {
                          const badgeCls =
                            d.distance < 0.02
                              ? "border-emerald-400/45 bg-emerald-500/15 text-emerald-200"
                              : d.distance <= 0.05
                              ? "border-amber-400/40 bg-amber-500/15 text-amber-200"
                              : "border-slate-500/40 bg-slate-500/15 text-slate-300";
                          return (
                            <div
                              key={`vd-${idx}-${d.label}`}
                              className="flex items-center justify-between gap-2 rounded-lg border border-white/[0.05] bg-black/30 px-2.5 py-1.5 text-[11px]"
                            >
                              <span className="min-w-0 truncate text-[#e6e2d8]">
                                <span className="mr-1.5 font-mono text-[9.5px] text-teal-300">
                                  #{idx + 1}
                                </span>
                                {d.label.replace(/_/g, " ")}
                              </span>
                              <span
                                className={`shrink-0 rounded-full border px-2 py-0.5 font-mono text-[10px] font-semibold ${badgeCls}`}
                              >
                                {d.distance.toFixed(4)}
                              </span>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          ) : (
            <>
              {/* Era Filter Toggle: All | Modern | Ancient */}
              <div>
            <div className="flex items-center justify-between">
              <span className="text-[10px] font-mono uppercase tracking-[0.16em] text-[#e879f9]">
                Reference Era Filter
              </span>
              <span className="font-mono text-[10px] text-[#8e8a7e]">
                {g25Counts.all.toLocaleString()} Scaled Pops
              </span>
            </div>
            <div className="mt-1.5 grid grid-cols-3 gap-1 rounded-xl border border-white/10 bg-white/[0.03] p-1">
              {(
                [
                  { id: "all", label: "All", count: g25Counts.all },
                  { id: "modern", label: "Modern", count: g25Counts.modern },
                  { id: "ancient", label: "Ancient", count: g25Counts.ancient },
                ] as const
              ).map((opt) => {
                const active = g25EraFilter === opt.id;
                return (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => handleChangeG25Filter(opt.id)}
                    className={`rounded-lg px-2 py-1.5 text-center font-mono text-[10px] transition ${
                      active
                        ? "bg-[#e879f9]/20 text-[#fae8ff] ring-1 ring-[#e879f9]/50"
                        : "text-[#9c9789] hover:bg-white/[0.04] hover:text-[#f5efe2]"
                    }`}
                  >
                    <span className="font-semibold">{opt.label}</span>{" "}
                    <span className="text-[9px] opacity-75">
                      ({opt.count.toLocaleString()})
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          <div>
            <div className="text-[10px] font-mono uppercase tracking-[0.16em] text-[#9c9789]">
              One-Click Sample Presets
            </div>
            <div className="mt-1.5 space-y-1.5">
              {presets.map((preset) => (
                <button
                  key={preset.id}
                  type="button"
                  onClick={() => handleSelectPreset(preset)}
                  className={`w-full rounded-xl border px-3 py-2 text-left transition ${
                    activePresetLabel === preset.label
                      ? "border-[#e879f9]/65 bg-[#e879f9]/15"
                      : "border-white/10 bg-white/[0.03] hover:border-[#e879f9]/45 hover:bg-white/[0.06]"
                  }`}
                >
                  <div className="text-xs font-medium text-[#f5efe2]">
                    {preset.label}
                  </div>
                  <div className="mt-0.5 text-[10px] text-[#9c9789]">
                    {preset.description}
                  </div>
                </button>
              ))}
            </div>
          </div>

          <div>
            <label
              htmlFor="g25-textarea"
              className="block text-[10px] font-mono uppercase tracking-[0.16em] text-[#9c9789]"
            >
              Or Paste 25-Value Global25 Coordinates
            </label>
            <textarea
              id="g25-textarea"
              rows={3}
              value={g25Input}
              onChange={(e) => setG25Input(e.target.value)}
              placeholder="Sample,0.068,-0.012,-0.118,0.072,… (25 floats)"
              className="mt-1.5 w-full rounded-xl border border-white/12 bg-white/[0.04] p-2.5 font-mono text-[11px] text-[#f5efe2] placeholder-[#726e65] outline-none focus:border-[#e879f9]/60"
            />
            <div className="mt-2 flex items-center gap-2">
              <button
                type="button"
                disabled={isComputingG25 || !g25Input.trim()}
                onClick={() => handleRunG25(g25Input, null, g25EraFilter)}
                className="flex flex-1 items-center justify-center gap-1.5 rounded-xl border border-[#e879f9]/50 bg-[#e879f9]/20 py-2 text-xs font-medium text-[#fae8ff] transition hover:bg-[#e879f9]/30 disabled:cursor-not-allowed disabled:opacity-40"
              >
                {isComputingG25 ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Activity className="h-3.5 w-3.5" />
                )}
                <span>Compute Euclidean Distance</span>
              </button>
              {g25Matches.length > 0 && (
                <button
                  type="button"
                  onClick={() => {
                    onSetG25Matches([]);
                    setAncientOrigins(null);
                    setActivePresetLabel(null);
                  }}
                  className="rounded-xl border border-white/12 bg-white/[0.04] px-3 py-2 text-xs text-[#9c9789] hover:text-white"
                >
                  Clear
                </button>
              )}
            </div>
          </div>

          {g25Error && (
            <div className="rounded-xl border border-red-400/30 bg-red-500/10 px-3 py-2 text-xs text-red-200">
              {g25Error}
            </div>
          )}

          {/* Export PNG Card Action Row */}
          {(g25Matches.length > 0 ||
            (ancientOrigins && ancientOrigins.components.length > 0)) && (
            <div className="flex items-center justify-between gap-2 rounded-xl border border-teal-400/25 bg-teal-500/[0.06] px-3 py-2">
              <span className="font-mono text-[10px] uppercase tracking-[0.14em] text-teal-200">
                Origins Summary Ready
              </span>
              <button
                type="button"
                onClick={() =>
                  exportOriginsCardPng({
                    profileLabel: activePresetLabel,
                    isSimulatedK36: Boolean(
                      activePresetLabel?.toLowerCase().includes("k36") ||
                        g25Input.trim().startsWith("Simulated_G25_K36")
                    ),
                    ancientOrigins,
                    matches: g25Matches,
                  })
                }
                className="inline-flex items-center gap-1.5 rounded-lg border border-teal-400/45 bg-teal-500/20 px-2.5 py-1 font-mono text-[10px] font-medium text-teal-100 transition hover:bg-teal-500/30"
              >
                <Download className="h-3 w-3" />
                <span>Export PNG Card</span>
              </button>
            </div>
          )}

          {/* 2D G25 PCA Scatter Plot (PC1 x PC2) */}
          {targetPc && g25Matches.length > 0 && (
            <G25PcaPlot
              targetPc1={targetPc.pc1}
              targetPc2={targetPc.pc2}
              matches={g25Matches}
              hgFarmerComponents={ancientOrigins?.components}
            />
          )}

          {/* Periodical Ancient Admixture Breakdown (Neolithic / Bronze Age / Iron Age) */}
          {ancientOrigins && ancientOrigins.components.length > 0 && (
            <div className="rounded-xl border border-[#d8b56c]/35 bg-[#d8b56c]/[0.06] p-3 space-y-2.5">
              {/* 3-Way Periodical Era Pill Toggle */}
              <div className="grid grid-cols-3 gap-1 rounded-lg border border-white/10 bg-black/35 p-0.5">
                {(
                  [
                    { id: "neolithic", label: "Neolithic" },
                    { id: "bronze_age", label: "Bronze Age" },
                    { id: "iron_age", label: "Iron Age" },
                  ] as const
                ).map((tab) => {
                  const active = admixtureEra === tab.id;
                  return (
                    <button
                      key={tab.id}
                      type="button"
                      disabled={isSwitchingEra}
                      onClick={() => handleSelectAdmixtureEra(tab.id)}
                      className={`rounded-md py-1 font-mono text-[9.5px] uppercase tracking-wider transition ${
                        active
                          ? "bg-[#d8b56c]/25 font-semibold text-[#fff4d6] ring-1 ring-[#d8b56c]/50"
                          : "text-[#9c9789] hover:text-white"
                      }`}
                    >
                      {tab.label}
                    </button>
                  );
                })}
              </div>

              <div className="flex items-center justify-between gap-2">
                <div>
                  <div className="flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-[0.16em] text-[#f2d699]">
                    <span>
                      {admixtureEra === "neolithic"
                        ? "Neolithic (HG & Farmer)"
                        : admixtureEra === "bronze_age"
                        ? "Bronze Age Ancestry"
                        : "Iron Age Ancestry"}
                    </span>
                    {isSwitchingEra && (
                      <Loader2 className="h-3 w-3 animate-spin text-[#f2d699]" />
                    )}
                  </div>
                  <div className="text-[10px] text-[#9c9789]">
                    Simplex NNLS Periodical Admixture Model
                  </div>
                </div>
                {(() => {
                  const fit = getFitQuality(ancientOrigins.fit_distance);
                  return (
                    <span
                      className={`shrink-0 rounded-full border px-2 py-0.5 font-mono text-[9.5px] ${fit.classes}`}
                    >
                      Fit {ancientOrigins.fit_distance.toFixed(4)} · {fit.label}
                    </span>
                  );
                })()}
              </div>

              {/* Stacked Proportional Bar */}
              <div className="flex h-2.5 w-full overflow-hidden rounded-full bg-white/10">
                {ancientOrigins.components.map((comp) => (
                  <div
                    key={`stack-${comp.group_key}`}
                    title={`${comp.name}: ${comp.percentage.toFixed(1)}%`}
                    style={{
                      width: `${comp.percentage}%`,
                      backgroundColor:
                        comp.color || getAncientOriginColor(comp.group_key),
                    }}
                  />
                ))}
              </div>

              {/* Category Summary Pills (Farmer / Hunter-Gatherer / Pastoralist) */}
              {ancientOrigins.category_totals &&
                Object.keys(ancientOrigins.category_totals).length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {Object.entries(ancientOrigins.category_totals)
                      .sort((a, b) => b[1] - a[1])
                      .map(([cat, pct]) => (
                        <span
                          key={`cat-${cat}`}
                          className="rounded-full border border-white/12 bg-black/30 px-2 py-0.5 font-mono text-[9.5px] text-[#e6e2d8]"
                        >
                          {cat}:{" "}
                          <span className="font-semibold text-[#f5e1b3]">
                            {pct.toFixed(1)}%
                          </span>
                        </span>
                      ))}
                  </div>
                )}

              {/* Map Overlay Mode Toggle */}
              {onSetG25MapView && (
                <div className="grid grid-cols-2 gap-1 rounded-lg border border-white/10 bg-black/30 p-0.5">
                  <button
                    type="button"
                    onClick={() => onSetG25MapView("populations")}
                    className={`rounded-md py-1 font-mono text-[9.5px] uppercase tracking-wider transition ${
                      g25MapView === "populations"
                        ? "bg-[#e879f9]/22 text-[#fae8ff]"
                        : "text-[#9c9789] hover:text-white"
                    }`}
                  >
                    Map: Closest Pops
                  </button>
                  <button
                    type="button"
                    onClick={() => onSetG25MapView("hg_farmer")}
                    className={`rounded-md py-1 font-mono text-[9.5px] uppercase tracking-wider transition ${
                      g25MapView === "hg_farmer"
                        ? "bg-[#d8b56c]/25 text-[#fff4d6]"
                        : "text-[#9c9789] hover:text-white"
                    }`}
                  >
                    Map: HG &amp; Farmer
                  </button>
                </div>
              )}

              <div className="space-y-2">
                {ancientOrigins.components.map((comp) => {
                  const barColor =
                    comp.color || getAncientOriginColor(comp.group_key);
                  return (
                    <div key={comp.group_key} className="space-y-1">
                      <div className="flex items-baseline justify-between gap-2 text-[11px]">
                        <div className="flex min-w-0 items-center gap-1.5">
                          <span
                            className="h-2 w-2 shrink-0 rounded-full"
                            style={{ backgroundColor: barColor }}
                          />
                          <span className="truncate font-medium text-[#f5efe2]">
                            {comp.name}
                          </span>
                          {comp.category && (
                            <span className="shrink-0 rounded bg-white/[0.07] px-1.5 py-0.2 font-mono text-[8.5px] text-[#9aa4b5]">
                              {comp.category}
                            </span>
                          )}
                        </div>
                        <span className="shrink-0 font-mono text-[11px] font-semibold text-[#f7e6bf]">
                          {comp.percentage.toFixed(1)}%
                        </span>
                      </div>
                      <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/10">
                        <div
                          className="h-full rounded-full transition-all duration-500"
                          style={{
                            width: `${Math.min(100, Math.max(2, comp.percentage))}%`,
                            backgroundColor: barColor,
                          }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {g25Matches.length > 0 && (
            <div className="space-y-1.5 pt-1">
              <div className="flex items-center justify-between text-[10px] font-mono uppercase tracking-[0.16em] text-[#8e8a7e]">
                <span>
                  Top {g25Matches.length} of {g25ActiveRefs.toLocaleString()}
                </span>
                <span>Euclidean Dist.</span>
              </div>

              {g25Matches.map((m, idx) => {
                const isAncient = m.era.toLowerCase() === "ancient";
                const closenessPct = Math.max(
                  12,
                  Math.round((1 - m.distance / (maxDist * 1.15)) * 100)
                );
                return (
                  <div
                    key={`${m.era}-${m.name}`}
                    className="rounded-xl border border-white/[0.07] bg-white/[0.025] px-3 py-2"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex min-w-0 items-center gap-1.5">
                        <span className="shrink-0 font-mono text-[10px] text-[#e879f9]">
                          #{idx + 1}
                        </span>
                        <span className="truncate text-xs font-medium text-[#f5efe2]">
                          {m.name.replace(/_/g, " ")}
                        </span>
                        <span
                          className={`shrink-0 rounded-full border px-1.5 py-0.5 font-mono text-[9px] uppercase tracking-wider ${
                            isAncient
                              ? "border-amber-400/40 bg-amber-500/15 text-amber-200"
                              : "border-cyan-400/35 bg-cyan-500/15 text-cyan-200"
                          }`}
                        >
                          {isAncient ? "Ancient" : "Modern"}
                        </span>
                      </div>
                      <span className="shrink-0 font-mono text-[11px] font-medium text-[#f5d0fe]">
                        {m.distance.toFixed(4)}
                      </span>
                    </div>
                    <div className="mt-0.5 text-[10px] text-[#9c9789]">
                      {m.region}
                    </div>
                    <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-white/10">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-[#a855f7] to-[#f0abfc]"
                        style={{ width: `${closenessPct}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
            </>
          )}
        </div>
      )}

      {/* Sub-Mode 3: Universal Local Raw DNA & Big Y Upload */}
      {subMode === "upload" && (
        <div className="atlas-scroll flex-1 overflow-y-auto px-4 py-4 space-y-3">
          <div className="flex items-start gap-2.5 rounded-xl border border-emerald-400/25 bg-emerald-500/10 p-3 text-[11px] text-emerald-100">
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-300" />
            <div>
              <span className="font-semibold">100% Local Processing:</span>{" "}
              Dual-build GRCh37/GRCh38 Y-DNA tree (73,981 SNPs) + PhyloTree
              17—never sent to external servers.
            </div>
          </div>

          {/* Step 1: Required Biological Sex Selector */}
          <div className="rounded-xl border border-white/12 bg-white/[0.03] p-3 space-y-2">
            <div className="flex items-center justify-between">
              <span className="font-mono text-[10px] uppercase tracking-[0.15em] text-[#f5d0fe]">
                1. Biological Sex
              </span>
              <span
                className={`rounded-full px-2 py-0.5 font-mono text-[9px] uppercase ${
                  selectedSex
                    ? "bg-emerald-500/15 text-emerald-300"
                    : "bg-amber-500/20 text-amber-200"
                }`}
              >
                {selectedSex ? "Selected" : "Required"}
              </span>
            </div>

            <div className="grid grid-cols-1 gap-1.5">
              <button
                type="button"
                onClick={() => handleSelectSex("male")}
                className={`flex items-center justify-between rounded-lg border px-3 py-2 text-left text-xs transition ${
                  selectedSex === "male"
                    ? "border-[#e879f9]/70 bg-[#e879f9]/20 text-[#fae8ff]"
                    : "border-white/10 bg-white/[0.025] text-[#c5c0b4] hover:border-white/25 hover:text-white"
                }`}
              >
                <span className="font-medium">Male — Y-DNA + mtDNA</span>
                <span className="font-mono text-[10px] text-[#d8b4fe]">
                  Dual-Build Y-Tree + PhyloTree 17
                </span>
              </button>

              <button
                type="button"
                onClick={() => handleSelectSex("female")}
                className={`flex items-center justify-between rounded-lg border px-3 py-2 text-left text-xs transition ${
                  selectedSex === "female"
                    ? "border-[#e879f9]/70 bg-[#e879f9]/20 text-[#fae8ff]"
                    : "border-white/10 bg-white/[0.025] text-[#c5c0b4] hover:border-white/25 hover:text-white"
                }`}
              >
                <span className="font-medium">Female — mtDNA only</span>
                <span className="font-mono text-[10px] text-[#d8b4fe]">
                  PhyloTree 17
                </span>
              </button>
            </div>
          </div>

          {/* Step 2: Universal Raw DNA Dropzone */}
          <div
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              handleFileSelected(e.dataTransfer.files?.[0]);
            }}
            onClick={() => {
              if (!selectedSex) {
                setUploadError(
                  "Please select Biological Sex (Male or Female) above before uploading a raw DNA file."
                );
                return;
              }
              fileInputRef.current?.click();
            }}
            className={`rounded-2xl border border-dashed px-4 py-6 text-center transition ${
              selectedSex
                ? "cursor-pointer border-[#e879f9]/45 bg-white/[0.025] hover:border-[#e879f9]/80 hover:bg-[#e879f9]/10"
                : "cursor-not-allowed border-white/15 bg-white/[0.015] opacity-70"
            }`}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".txt,.csv,.tsv,.zip,.vcf,.vcf.gz,.gz"
              className="hidden"
              onChange={(e) => {
                handleFileSelected(e.target.files?.[0]);
                e.target.value = "";
              }}
            />
            {isUploading ? (
              <div className="flex flex-col items-center gap-2 text-xs text-[#f5d0fe]">
                <Loader2 className="h-6 w-6 animate-spin text-[#e879f9]" />
                <span>
                  {uploadStatusText ||
                    (selectedSex === "male"
                      ? "Analyzing Y-SNPs & mtDNA…"
                      : "Analyzing mtDNA…")}
                </span>
              </div>
            ) : (
              <>
                <Upload className="mx-auto h-5 w-5 text-[#e879f9]" />
                <div className="mt-2 text-xs font-medium text-[#f5efe2]">
                  {selectedSex
                    ? "2. Drop Raw DNA or Big Y (.txt, .csv, .vcf, .vcf.gz, .zip)"
                    : "Select Biological Sex above to enable upload"}
                </div>
                <p className="mt-1 text-[10px] leading-relaxed text-[#9c9789]">
                  Supports 23andMe, AncestryDNA, MyHeritage, FTDNA, &amp; Big Y
                  (.vcf / .vcf.gz / .csv)
                </p>
              </>
            )}
          </div>

          {uploadError && (
            <div className="flex items-start gap-2 rounded-xl border border-red-400/30 bg-red-500/10 px-3 py-2 text-xs text-red-200">
              <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-red-300" />
              <span>{uploadError}</span>
            </div>
          )}

          {uploadResult && (
            <div className="space-y-3">
              {/* File Summary Header */}
              <div className="rounded-xl border border-white/12 bg-white/[0.04] p-3 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate font-mono text-[10px] uppercase tracking-wider text-[#e879f9]">
                    {uploadResult.detected_format} ·{" "}
                    {uploadResult.resolved_filename}
                  </span>
                  <span className="shrink-0 rounded bg-white/10 px-1.5 py-0.5 font-mono text-[9px] uppercase text-[#f5d0fe]">
                    {uploadResult.sex}
                  </span>
                </div>
                <div className="mt-1 text-[11px] text-[#b8b3a6]">
                  Normalized{" "}
                  <span className="font-mono text-[#f5efe2]">
                    {uploadResult.total_snps_scanned.toLocaleString()}
                  </span>{" "}
                  valid SNPs (
                  <span className="font-mono text-[#f5efe2]">
                    {uploadResult.y_snps_seen.toLocaleString()}
                  </span>{" "}
                  Y-chr,{" "}
                  <span className="font-mono text-[#f5efe2]">
                    {uploadResult.mt_snps_seen.toLocaleString()}
                  </span>{" "}
                  mtDNA).
                </div>
              </div>

              {/* Y-DNA Result Card (only when sex === 'male') */}
              {uploadResult.sex === "male" && uploadResult.ydna && (
                <div className="rounded-xl border border-[#e879f9]/40 bg-[#e879f9]/10 p-3 space-y-2.5 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[10px] uppercase tracking-[0.14em] text-[#f5d0fe]">
                      Paternal Y-DNA · Modern Y-Tree
                    </span>
                    {uploadResult.ydna.haplogroup_record && (
                      <button
                        type="button"
                        onClick={() =>
                          onSelectHaplogroup(
                            uploadResult.ydna!.haplogroup_record
                          )
                        }
                        className={`rounded-full border px-2 py-0.5 font-mono text-[9px] transition ${
                          selectedHaplogroup?.id ===
                          uploadResult.ydna.haplogroup_record.id
                            ? "border-[#e879f9] bg-[#e879f9]/30 text-white"
                            : "border-white/20 bg-black/30 text-[#f5d0fe] hover:border-[#e879f9]"
                        }`}
                      >
                        {selectedHaplogroup?.id ===
                        uploadResult.ydna.haplogroup_record.id
                          ? "Plotted on Map"
                          : `Plot ${uploadResult.ydna.macro_haplogroup}`}
                      </button>
                    )}
                  </div>

                  {/* Build & Matched Y-SNP Telemetry Bar */}
                  <div className="flex flex-wrap items-center gap-1.5">
                    {uploadResult.ydna.is_bigy && (
                      <span className="rounded-full border border-amber-400/50 bg-amber-500/20 px-2 py-0.5 font-mono text-[9px] font-semibold uppercase tracking-wider text-amber-200">
                        Big Y Deep Analysis
                      </span>
                    )}
                    {uploadResult.ydna.detected_build &&
                      uploadResult.ydna.detected_build !== "unknown" && (
                        <span className="rounded border border-[#e879f9]/35 bg-black/35 px-2 py-0.5 font-mono text-[9.5px] text-[#f5d0fe]">
                          Build: {uploadResult.ydna.detected_build}
                        </span>
                      )}
                    <span className="rounded border border-white/12 bg-black/30 px-2 py-0.5 font-mono text-[9.5px] text-[#c5c0b4]">
                      {(
                        uploadResult.ydna.y_snps_matched ?? 0
                      ).toLocaleString()}{" "}
                      /{" "}
                      {(
                        uploadResult.ydna.y_snps_in_file ??
                        uploadResult.ydna.y_snps_seen
                      ).toLocaleString()}{" "}
                      Y-SNPs matched
                    </span>
                  </div>

                  {uploadResult.ydna.status === "called" &&
                  uploadResult.ydna.terminal_haplogroup ? (
                    <>
                      <div className="flex flex-wrap items-baseline gap-2">
                        <button
                          type="button"
                          onClick={() =>
                            handleJumpToClade(
                              uploadResult.ydna!.terminal_haplogroup!,
                              "Y-DNA"
                            )
                          }
                          title="Open in Globetrekker Deep Clade Explorer"
                          className="font-serif text-lg font-semibold text-[#f5efe2] underline decoration-[#e879f9]/55 underline-offset-4 transition hover:text-[#f5d0fe]"
                        >
                          {uploadResult.ydna.terminal_haplogroup}
                        </button>
                        {uploadResult.ydna.terminal_snp && (
                          <button
                            type="button"
                            onClick={() =>
                              handleJumpToClade(
                                uploadResult.ydna!.terminal_snp!,
                                "Y-DNA"
                              )
                            }
                            className="rounded border border-emerald-400/35 bg-emerald-500/20 px-1.5 py-0.5 font-mono text-[10px] text-emerald-200 transition hover:bg-emerald-500/35"
                          >
                            +{uploadResult.ydna.terminal_snp}
                          </button>
                        )}
                        {uploadResult.ydna.isogg_name &&
                          uploadResult.ydna.isogg_name !==
                            uploadResult.ydna.terminal_haplogroup && (
                            <span className="rounded border border-white/12 bg-black/30 px-1.5 py-0.5 font-mono text-[9px] text-[#c5c0b4]">
                              ISOGG: {uploadResult.ydna.isogg_name}
                            </span>
                          )}
                        {uploadResult.ydna.macro_haplogroup && (
                          <span className="rounded border border-white/15 bg-white/10 px-1.5 py-0.5 font-mono text-[9px] text-[#e6e2d8]">
                            Macro: {uploadResult.ydna.macro_haplogroup}
                          </span>
                        )}
                      </div>

                      {uploadResult.ydna.haplogroup_record && (
                        <div className="text-[11px] text-[#d4cfc4]">
                          Origin:{" "}
                          {uploadResult.ydna.haplogroup_record.origin_region}
                        </div>
                      )}

                      {/* Phylogenetic Path Breadcrumb */}
                      {uploadResult.ydna.phylogenetic_path &&
                        uploadResult.ydna.phylogenetic_path.length > 0 && (
                          <div className="rounded-lg border border-white/10 bg-black/30 p-2">
                            <div className="font-mono text-[9px] uppercase tracking-wider text-[#9c9789]">
                              Phylogenetic Path
                            </div>
                            <div className="mt-1 flex flex-wrap items-center gap-1 font-mono text-[10px] leading-relaxed text-[#d4cfc4]">
                              {uploadResult.ydna.phylogenetic_path.map(
                                (step, idx, arr) => {
                                  const isLast = idx === arr.length - 1;
                                  return (
                                    <span
                                      key={`${step}-${idx}`}
                                      className="inline-flex items-center gap-1"
                                    >
                                      <span
                                        className={
                                          isLast
                                            ? "rounded bg-[#e879f9]/25 px-1.5 py-0.2 font-semibold text-[#fae8ff]"
                                            : "text-[#c5c0b4]"
                                        }
                                      >
                                        {step}
                                      </span>
                                      {!isLast && (
                                        <span className="text-[#7f7b70]">
                                          →
                                        </span>
                                      )}
                                    </span>
                                  );
                                }
                              )}
                            </div>
                          </div>
                        )}

                      {/* Big Y Private / Novel Variants */}
                      {uploadResult.ydna.is_bigy &&
                        (uploadResult.ydna.novel_variants_count ?? 0) > 0 && (
                          <div className="rounded-lg border border-amber-400/30 bg-amber-500/[0.08] p-2">
                            <button
                              type="button"
                              onClick={() =>
                                setShowNovelVariants((prev) => !prev)
                              }
                              className="flex w-full items-center justify-between font-mono text-[10px] text-amber-200 hover:text-amber-100"
                            >
                              <span>
                                Private / Novel Variants (
                                {uploadResult.ydna.novel_variants_count})
                              </span>
                              <span className="underline">
                                {showNovelVariants ? "Hide" : "Inspect"}
                              </span>
                            </button>
                            {showNovelVariants &&
                              uploadResult.ydna.novel_variants_sample &&
                              uploadResult.ydna.novel_variants_sample.length >
                                0 && (
                                <div className="mt-1.5 flex flex-wrap gap-1">
                                  {uploadResult.ydna.novel_variants_sample.map(
                                    (nv) => (
                                      <span
                                        key={nv}
                                        className="rounded border border-amber-400/25 bg-black/35 px-1.5 py-0.5 font-mono text-[9px] text-amber-100"
                                      >
                                        {nv}
                                      </span>
                                    )
                                  )}
                                </div>
                              )}
                          </div>
                        )}

                      {/* Expandable Positive (+) Lineage SNPs (Green) */}
                      {(uploadResult.ydna.positive_snps ??
                        uploadResult.ydna.derived_snps
                      ).length > 0 && (
                        <div>
                          <button
                            type="button"
                            onClick={() => setShowPositiveSnps((prev) => !prev)}
                            className="font-mono text-[10px] text-emerald-300 underline decoration-emerald-400/35 underline-offset-2 hover:text-emerald-200"
                          >
                            {showPositiveSnps ? "Hide" : "Show"} Positive (+)
                            lineage SNPs (
                            {
                              (
                                uploadResult.ydna.positive_snps ??
                                uploadResult.ydna.derived_snps
                              ).length
                            }
                            )
                          </button>
                          {showPositiveSnps && (
                            <div className="mt-1.5 flex flex-wrap gap-1">
                              {(
                                uploadResult.ydna.positive_snps ??
                                uploadResult.ydna.derived_snps
                              ).map((s) => (
                                <span
                                  key={`pos-${s.haplogroup}-${s.snp}`}
                                  className="rounded border border-emerald-400/35 bg-emerald-500/15 px-1.5 py-0.5 font-mono text-[9.5px] text-emerald-200"
                                >
                                  +{s.snp} ({s.haplogroup}: {s.ancestral}→
                                  {s.observed})
                                </span>
                              ))}
                            </div>
                          )}
                        </div>
                      )}

                      {/* Expandable Negative (-) Sibling/Downstream SNPs (Red) */}
                      {(uploadResult.ydna.negative_snps_total ??
                        uploadResult.ydna.ancestral_snps_total) > 0 && (
                        <div>
                          <button
                            type="button"
                            onClick={() => setShowNegativeSnps((prev) => !prev)}
                            className="font-mono text-[10px] text-rose-300/90 underline decoration-rose-400/35 underline-offset-2 hover:text-rose-200"
                          >
                            {showNegativeSnps ? "Hide" : "Show"} Negative (-)
                            ruled-out branch SNPs (
                            {uploadResult.ydna.negative_snps_total ??
                              uploadResult.ydna.ancestral_snps_total}
                            )
                          </button>
                          {showNegativeSnps && (
                            <div className="mt-1.5 flex flex-wrap gap-1">
                              {(
                                uploadResult.ydna.negative_snps ??
                                uploadResult.ydna.ancestral_snps
                              ).map((s) => (
                                <span
                                  key={`neg-${s.haplogroup}-${s.snp}`}
                                  className="rounded border border-rose-400/30 bg-rose-500/12 px-1.5 py-0.5 font-mono text-[9px] text-rose-200"
                                >
                                  -{s.snp} ({s.haplogroup}: {s.observed})
                                </span>
                              ))}
                            </div>
                          )}
                        </div>
                      )}
                    </>
                  ) : (
                    <div className="text-[11px] text-[#d4cfc4]">
                      {uploadResult.ydna.message}
                    </div>
                  )}
                </div>
              )}

              {/* mtDNA Result Card (ALWAYS rendered for every upload) */}
              <div className="rounded-xl border border-cyan-400/35 bg-cyan-500/[0.08] p-3 space-y-2 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-[10px] uppercase tracking-[0.14em] text-cyan-200">
                    Maternal mtDNA · PhyloTree 17
                  </span>
                  {uploadResult.mtdna.haplogroup_record && (
                    <button
                      type="button"
                      onClick={() =>
                        onSelectHaplogroup(
                          uploadResult.mtdna.haplogroup_record
                        )
                      }
                      className={`rounded-full border px-2 py-0.5 font-mono text-[9px] transition ${
                        selectedHaplogroup?.id ===
                        uploadResult.mtdna.haplogroup_record.id
                          ? "border-cyan-300 bg-cyan-400/25 text-white"
                          : "border-white/20 bg-black/30 text-cyan-100 hover:border-cyan-300"
                      }`}
                    >
                      {selectedHaplogroup?.id ===
                      uploadResult.mtdna.haplogroup_record.id
                        ? "Plotted on Map"
                        : `Plot ${uploadResult.mtdna.macro_haplogroup}`}
                    </button>
                  )}
                </div>

                {uploadResult.mtdna.mt_snps_seen === 0 ||
                uploadResult.mtdna.status === "no_markers" ? (
                  <div className="rounded-lg border border-white/10 bg-black/25 px-2.5 py-2 font-mono text-[11px] text-amber-200">
                    0 mitochondrial (MT) markers found in this raw file
                  </div>
                ) : uploadResult.mtdna.status === "called" &&
                  uploadResult.mtdna.terminal_haplogroup ? (
                  <>
                    <div className="flex flex-wrap items-baseline gap-2">
                      <button
                        type="button"
                        onClick={() =>
                          handleJumpToClade(
                            uploadResult.mtdna.terminal_haplogroup!,
                            "mtDNA"
                          )
                        }
                        title="Open in Globetrekker Deep Clade Explorer"
                        className="font-serif text-lg font-semibold text-[#f5efe2] underline decoration-cyan-400/55 underline-offset-4 transition hover:text-cyan-200"
                      >
                        {uploadResult.mtdna.terminal_haplogroup}
                      </button>
                      {uploadResult.mtdna.macro_haplogroup && (
                        <span className="rounded border border-white/15 bg-white/10 px-1.5 py-0.5 font-mono text-[9px] text-[#e6e2d8]">
                          Macro: {uploadResult.mtdna.macro_haplogroup}
                        </span>
                      )}
                      {uploadResult.mtdna.confidence !== null && (
                        <span className="rounded bg-black/35 px-1.5 py-0.5 font-mono text-[10px] text-cyan-200">
                          {Math.round(uploadResult.mtdna.confidence * 100)}% fit
                        </span>
                      )}
                    </div>

                    {uploadResult.mtdna.haplogroup_record && (
                      <div className="text-[11px] text-[#d4cfc4]">
                        Origin:{" "}
                        {uploadResult.mtdna.haplogroup_record.origin_region}
                      </div>
                    )}

                    {uploadResult.mtdna.derived_snps.length > 0 && (
                      <div>
                        <div className="font-mono text-[9px] uppercase tracking-wider text-[#c5c0b4]">
                          Matched PhyloTree 17 Mutations (
                          {uploadResult.mtdna.derived_snps_total ??
                            uploadResult.mtdna.derived_snps.length}
                          )
                        </div>
                        <div className="mt-1 flex flex-wrap gap-1">
                          {uploadResult.mtdna.derived_snps
                            .slice(0, 14)
                            .map((s) => (
                              <span
                                key={`mt-${s.position}-${s.snp}`}
                                className="rounded bg-black/40 px-1.5 py-0.5 font-mono text-[10px] text-cyan-100"
                              >
                                {s.snp} ({s.clade})
                              </span>
                            ))}
                        </div>
                      </div>
                    )}
                  </>
                ) : (
                  <div className="text-[11px] text-[#d4cfc4]">
                    {uploadResult.mtdna.message}
                  </div>
                )}
              </div>

              <p className="text-[10px] leading-relaxed text-[#8e8a7e]">
                {uploadResult.disclaimer}
              </p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
