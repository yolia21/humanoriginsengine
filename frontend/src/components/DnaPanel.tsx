"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import {
  Activity,
  Dna,
  Loader2,
  MapPin,
  Search,
  ShieldCheck,
  Upload,
  X,
} from "lucide-react";
import {
  computeG25Distance,
  fetchG25Presets,
  fetchHaplogroups,
  uploadRawDna,
  type DnaUploadResponse,
  type G25Match,
  type G25Preset,
  type HaplogroupRecord,
} from "@/lib/api";

type DnaSubMode = "haplogroups" | "g25" | "upload";

interface DnaPanelProps {
  selectedHaplogroup: HaplogroupRecord | null;
  onSelectHaplogroup: (hap: HaplogroupRecord | null) => void;
  g25Matches: G25Match[];
  onSetG25Matches: (matches: G25Match[]) => void;
}

export default function DnaPanel({
  selectedHaplogroup,
  onSelectHaplogroup,
  g25Matches,
  onSetG25Matches,
}: DnaPanelProps) {
  const [subMode, setSubMode] = useState<DnaSubMode>("haplogroups");

  // Haplogroups state
  const [haplogroups, setHaplogroups] = useState<HaplogroupRecord[]>([]);
  const [hapFilter, setHapFilter] = useState<"ALL" | "Y-DNA" | "mtDNA">("ALL");
  const [hapQuery, setHapQuery] = useState("");

  // G25 state
  const [presets, setPresets] = useState<G25Preset[]>([]);
  const [g25Input, setG25Input] = useState("");
  const [activePresetLabel, setActivePresetLabel] = useState<string | null>(
    null
  );
  const [isComputingG25, setIsComputingG25] = useState(false);
  const [g25Error, setG25Error] = useState<string | null>(null);

  // Raw DNA upload state
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadResult, setUploadResult] = useState<DnaUploadResponse | null>(
    null
  );
  const [uploadError, setUploadError] = useState<string | null>(null);

  useEffect(() => {
    fetchHaplogroups()
      .then((res) => setHaplogroups(res.haplogroups))
      .catch(() => {});
    fetchG25Presets()
      .then((res) => setPresets(res.presets))
      .catch(() => {});
  }, []);

  const filteredHaplogroups = useMemo(() => {
    const q = hapQuery.trim().toLowerCase();
    return haplogroups.filter((h) => {
      if (hapFilter !== "ALL" && h.type !== hapFilter) return false;
      if (!q) return true;
      return (
        h.id.toLowerCase().includes(q) ||
        h.origin_region.toLowerCase().includes(q) ||
        h.key_snps.some((s) => s.name.toLowerCase().includes(q))
      );
    });
  }, [haplogroups, hapFilter, hapQuery]);

  const handleRunG25 = async (
    coords: string | number[],
    presetLabel?: string
  ) => {
    setIsComputingG25(true);
    setG25Error(null);
    setActivePresetLabel(presetLabel ?? null);
    try {
      const res = await computeG25Distance(coords);
      onSetG25Matches(res.matches);
    } catch (err) {
      setG25Error((err as Error).message || "Failed to compute G25 distance.");
    } finally {
      setIsComputingG25(false);
    }
  };

  const handleSelectPreset = (preset: G25Preset) => {
    const formatted = `${preset.id},${preset.vector.join(",")}`;
    setG25Input(formatted);
    handleRunG25(preset.vector, preset.label);
  };

  const handleFileSelected = async (file: File | undefined) => {
    if (!file) return;
    setIsUploading(true);
    setUploadError(null);
    setUploadResult(null);
    try {
      const res = await uploadRawDna(file);
      setUploadResult(res);
      if (res.predicted_haplogroup) {
        onSelectHaplogroup(res.predicted_haplogroup);
      }
    } catch (err) {
      setUploadError((err as Error).message || "Failed to parse raw DNA file.");
    } finally {
      setIsUploading(false);
    }
  };

  const maxDist =
    g25Matches.length > 0
      ? Math.max(...g25Matches.map((m) => m.distance), 0.15)
      : 0.25;

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      {/* Sub-mode Segmented Control */}
      <div className="border-b border-white/10 px-4 py-3">
        <div className="grid grid-cols-3 gap-1 rounded-lg border border-white/10 bg-white/[0.03] p-0.5">
          <button
            type="button"
            onClick={() => setSubMode("haplogroups")}
            className={`rounded-md py-1.5 font-mono text-[10px] uppercase tracking-wider transition ${
              subMode === "haplogroups"
                ? "bg-[#e879f9]/20 text-[#f5d0fe] ring-1 ring-[#e879f9]/45"
                : "text-[#9c9789] hover:text-[#e6e2d8]"
            }`}
          >
            Haplogroups
          </button>
          <button
            type="button"
            onClick={() => setSubMode("g25")}
            className={`rounded-md py-1.5 font-mono text-[10px] uppercase tracking-wider transition ${
              subMode === "g25"
                ? "bg-[#e879f9]/20 text-[#f5d0fe] ring-1 ring-[#e879f9]/45"
                : "text-[#9c9789] hover:text-[#e6e2d8]"
            }`}
          >
            G25 Distance
          </button>
          <button
            type="button"
            onClick={() => setSubMode("upload")}
            className={`rounded-md py-1.5 font-mono text-[10px] uppercase tracking-wider transition ${
              subMode === "upload"
                ? "bg-[#e879f9]/20 text-[#f5d0fe] ring-1 ring-[#e879f9]/45"
                : "text-[#9c9789] hover:text-[#e6e2d8]"
            }`}
          >
            Upload DNA
          </button>
        </div>
      </div>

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
                placeholder="Filter by haplogroup, SNP (M17, M172)…"
                aria-label="Filter haplogroups"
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
            {filteredHaplogroups.map((hap) => {
              const isSelected = selectedHaplogroup?.id === hap.id;
              return (
                <button
                  key={hap.id}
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
                        {hap.id}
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
                    <p className="mt-2 border-t border-white/10 pt-2 text-[11px] leading-relaxed text-[#d4cfc4]">
                      {hap.summary}
                    </p>
                  )}
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* Sub-Mode 2: G25 Euclidean Distance */}
      {subMode === "g25" && (
        <div className="atlas-scroll flex-1 overflow-y-auto px-4 py-3 space-y-3">
          <div>
            <div className="text-[10px] font-mono uppercase tracking-[0.16em] text-[#e879f9]">
              One-Click Sample Presets
            </div>
            <div className="mt-2 space-y-1.5">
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
                onClick={() => handleRunG25(g25Input)}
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

          {g25Matches.length > 0 && (
            <div className="space-y-1.5 pt-1">
              <div className="flex items-center justify-between text-[10px] font-mono uppercase tracking-[0.16em] text-[#8e8a7e]">
                <span>Top 10 Closest Populations</span>
                <span>Euclidean Dist.</span>
              </div>

              {g25Matches.map((m, idx) => {
                const closenessPct = Math.max(
                  12,
                  Math.round((1 - m.distance / (maxDist * 1.15)) * 100)
                );
                return (
                  <div
                    key={m.name}
                    className="rounded-xl border border-white/[0.07] bg-white/[0.025] px-3 py-2"
                  >
                    <div className="flex items-baseline justify-between gap-2">
                      <div className="min-w-0">
                        <span className="mr-1.5 font-mono text-[10px] text-[#e879f9]">
                          #{idx + 1}
                        </span>
                        <span className="truncate text-xs font-medium text-[#f5efe2]">
                          {m.name.replace(/_/g, " ")}
                        </span>
                      </div>
                      <span className="shrink-0 font-mono text-[11px] font-medium text-[#f5d0fe]">
                        {m.distance.toFixed(4)}
                      </span>
                    </div>
                    <div className="mt-0.5 text-[10px] text-[#9c9789]">
                      {m.era} · {m.region}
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
        </div>
      )}

      {/* Sub-Mode 3: Local Raw DNA Upload */}
      {subMode === "upload" && (
        <div className="atlas-scroll flex-1 overflow-y-auto px-4 py-4 space-y-3">
          <div className="flex items-start gap-2.5 rounded-xl border border-emerald-400/25 bg-emerald-500/10 p-3 text-[11px] text-emerald-100">
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-300" />
            <div>
              <span className="font-semibold">100% Local Processing:</span>{" "}
              Processed locally on your machine—never sent to external servers.
            </div>
          </div>

          <div
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              handleFileSelected(e.dataTransfer.files?.[0]);
            }}
            onClick={() => fileInputRef.current?.click()}
            className="cursor-pointer rounded-2xl border border-dashed border-[#e879f9]/40 bg-white/[0.025] px-4 py-8 text-center transition hover:border-[#e879f9]/75 hover:bg-[#e879f9]/10"
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".txt,.csv,.tsv"
              className="hidden"
              onChange={(e) => handleFileSelected(e.target.files?.[0])}
            />
            {isUploading ? (
              <div className="flex flex-col items-center gap-2 text-xs text-[#f5d0fe]">
                <Loader2 className="h-6 w-6 animate-spin text-[#e879f9]" />
                <span>Scanning Y-DNA &amp; mtDNA markers locally…</span>
              </div>
            ) : (
              <>
                <Upload className="mx-auto h-6 w-6 text-[#e879f9]" />
                <div className="mt-2 text-xs font-medium text-[#f5efe2]">
                  Drop 23andMe / AncestryDNA `.txt` or `.csv`
                </div>
                <p className="mt-1 text-[11px] text-[#9c9789]">
                  Expects standard `rsid, chromosome, position, genotype` rows.
                </p>
              </>
            )}
          </div>

          {uploadError && (
            <div className="rounded-xl border border-red-400/30 bg-red-500/10 px-3 py-2 text-xs text-red-200">
              {uploadError}
            </div>
          )}

          {uploadResult && (
            <div className="space-y-2 rounded-xl border border-white/12 bg-white/[0.04] p-3.5 text-xs">
              <div className="font-mono text-[10px] uppercase tracking-wider text-[#e879f9]">
                Scan Complete · {uploadResult.filename}
              </div>
              <div className="text-[11px] text-[#b8b3a6]">
                Scanned {uploadResult.total_snps_scanned.toLocaleString()} SNPs (
                {uploadResult.y_snps_seen} Y-chr, {uploadResult.mt_snps_seen}{" "}
                mtDNA).
              </div>

              {uploadResult.predicted_haplogroup ? (
                <div className="rounded-lg border border-[#e879f9]/40 bg-[#e879f9]/12 p-2.5">
                  <div className="font-serif text-base font-semibold text-[#f5efe2]">
                    Estimated: {uploadResult.predicted_haplogroup.id} (
                    {uploadResult.predicted_haplogroup.type})
                  </div>
                  <div className="mt-0.5 text-[11px] text-[#d4cfc4]">
                    Origin: {uploadResult.predicted_haplogroup.origin_region}
                  </div>
                  <div className="mt-1.5 flex flex-wrap gap-1">
                    {uploadResult.matched_snps.map((s) => (
                      <span
                        key={s.rsid}
                        className="rounded bg-black/40 px-1.5 py-0.5 font-mono text-[10px] text-[#f5d0fe]"
                      >
                        {s.snp} ({s.rsid}: {s.observed_genotype})
                      </span>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="text-[11px] text-[#c5c0b4]">
                  No diagnostic Y-DNA or mtDNA SNPs from our reference panel
                  were matched in this file.
                </div>
              )}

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
