"use client";

import { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  ArrowRight,
  Check,
  Copy,
  Cpu,
  Loader2,
  ShieldCheck,
  Sparkles,
  Upload,
} from "lucide-react";
import type { K36WorkerResult } from "@/workers/k36Worker";

interface K36PanelProps {
  k36Result: K36WorkerResult | null;
  onSetK36Result: (res: K36WorkerResult | null) => void;
  onAnalyzeInG25: (simulatedG25Csv: string) => void;
}

export default function K36Panel({
  k36Result,
  onSetK36Result,
  onAnalyzeInG25,
}: K36PanelProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const workerRef = useRef<Worker | null>(null);

  const [isRunning, setIsRunning] = useState(false);
  const [progressStage, setProgressStage] = useState("");
  const [progressPct, setProgressPct] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [filename, setFilename] = useState<string | null>(null);
  const [showAll36, setShowAll36] = useState(false);
  const [copied, setCopied] = useState(false);
  const [isDragging, setIsDragging] = useState(false);

  useEffect(() => {
    return () => {
      workerRef.current?.terminate();
      workerRef.current = null;
    };
  }, []);

  const handleRunFile = (file: File | undefined) => {
    if (!file) return;
    setError(null);
    setFilename(file.name);
    setIsRunning(true);
    setProgressStage("Initializing K36 Web Worker…");
    setProgressPct(4);

    if (workerRef.current) {
      workerRef.current.terminate();
    }

    const worker = new Worker(
      new URL("../workers/k36Worker.ts", import.meta.url),
      { type: "module" }
    );
    workerRef.current = worker;

    worker.onmessage = (
      event: MessageEvent<
        | { type: "progress"; stage: string; percent: number }
        | { type: "result"; payload: K36WorkerResult }
        | { type: "error"; message: string }
      >
    ) => {
      const msg = event.data;
      if (msg.type === "progress") {
        setProgressStage(msg.stage);
        setProgressPct(msg.percent);
      } else if (msg.type === "result") {
        onSetK36Result(msg.payload);
        setIsRunning(false);
        setProgressPct(100);
        setProgressStage("Complete");
      } else if (msg.type === "error") {
        setError(msg.message);
        setIsRunning(false);
      }
    };

    worker.onerror = (ev) => {
      setError(ev.message || "Web Worker error while processing DNA file.");
      setIsRunning(false);
    };

    worker.postMessage({ file });
  };

  const handleCopyCoords = async () => {
    if (!k36Result) return;
    try {
      await navigator.clipboard.writeText(k36Result.simulatedG25Csv);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // ignore clipboard errors
    }
  };

  const visibleComponents = k36Result
    ? showAll36
      ? k36Result.components
      : k36Result.components.filter((c) => c.percentage >= 0.5)
    : [];

  return (
    <div className="atlas-scroll flex-1 overflow-y-auto px-4 py-4 space-y-3.5">
      {/* 100% Local Privacy Badge */}
      <div className="flex items-start gap-2.5 rounded-xl border border-emerald-400/30 bg-emerald-500/10 p-3 text-[11px] text-emerald-100">
        <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-300" />
        <div>
          <span className="font-semibold">100% Local in Browser</span> — Your
          raw DNA file never leaves your device. Eurogenes K36 EM admixture and
          Simulated G25 run entirely inside a local Web Worker.
        </div>
      </div>

      {/* Drag-and-Drop Raw DNA Picker */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setIsDragging(false);
          handleRunFile(e.dataTransfer.files?.[0]);
        }}
        onClick={() => !isRunning && fileInputRef.current?.click()}
        className={`cursor-pointer rounded-2xl border border-dashed p-5 text-center transition ${
          isDragging
            ? "border-teal-300 bg-teal-500/15"
            : "border-white/15 bg-white/[0.03] hover:border-teal-400/50 hover:bg-white/[0.05]"
        } ${isRunning ? "pointer-events-none opacity-65" : ""}`}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".txt,.csv,.gz"
          className="hidden"
          onChange={(e) => {
            handleRunFile(e.target.files?.[0]);
            e.target.value = "";
          }}
        />
        <Upload className="mx-auto h-6 w-6 text-teal-300" />
        <div className="mt-2 text-xs font-medium text-[#f5efe2]">
          {filename
            ? `Selected: ${filename}`
            : "Drop or click to select Raw Autosomal DNA"}
        </div>
        <div className="mt-1 text-[10.5px] text-[#9c9789]">
          Supports 23andMe, AncestryDNA, MyHeritage, &amp; FTDNA (.txt / .csv)
        </div>
      </div>

      {/* Live Progress Bar */}
      {isRunning && (
        <div className="rounded-xl border border-teal-400/30 bg-teal-500/[0.08] p-3 space-y-2">
          <div className="flex items-center justify-between text-xs text-teal-100">
            <span className="flex items-center gap-2">
              <Loader2 className="h-3.5 w-3.5 animate-spin text-teal-300" />
              <span>{progressStage}</span>
            </span>
            <span className="font-mono text-[11px]">{progressPct}%</span>
          </div>
          <div className="h-1.5 w-full overflow-hidden rounded-full bg-black/40">
            <div
              className="h-full rounded-full bg-gradient-to-r from-teal-400 to-cyan-300 transition-all duration-300"
              style={{ width: `${Math.max(4, progressPct)}%` }}
            />
          </div>
        </div>
      )}

      {error && (
        <div className="flex items-start gap-2 rounded-xl border border-red-400/30 bg-red-500/10 px-3 py-2.5 text-xs text-red-200">
          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-red-300" />
          <span>{error}</span>
        </div>
      )}

      {/* Results */}
      {k36Result && (
        <>
          {/* Simulated G25 Card (One-Click Pipe to G25 & Hunter-Gatherer) */}
          <div className="rounded-xl border border-[#e879f9]/40 bg-[#e879f9]/[0.08] p-3.5 space-y-2.5">
            <div className="flex items-center justify-between gap-2">
              <div className="inline-flex items-center gap-1.5 rounded-full border border-[#e879f9]/45 bg-[#e879f9]/18 px-2.5 py-0.5 font-mono text-[9.5px] uppercase tracking-wider text-[#fae8ff]">
                <Sparkles className="h-3 w-3" />
                <span>Simulated G25 (via Eurogenes K36)</span>
              </div>
              <span className="font-mono text-[10px] text-[#c5c0b4]">
                Scaled · 25D
              </span>
            </div>

            <p className="text-[10.5px] leading-relaxed text-[#c5c0b4]">
              These are K36-simulated coordinates approximating Global25 PCA
              space (not official Davidski PCA coordinates).
            </p>

            <div className="max-h-16 overflow-y-auto rounded-lg border border-white/10 bg-black/40 p-2 font-mono text-[9.5px] leading-relaxed text-[#e6e2d8] break-all">
              {k36Result.simulatedG25Csv}
            </div>

            <div className="flex flex-col gap-2 pt-0.5">
              <button
                type="button"
                onClick={() => onAnalyzeInG25(k36Result.simulatedG25Csv)}
                className="flex w-full items-center justify-center gap-1.5 rounded-xl border border-[#e879f9]/60 bg-[#e879f9]/25 py-2 text-xs font-semibold text-[#fff5ff] transition hover:bg-[#e879f9]/35"
              >
                <span>Analyze in G25 &amp; Hunter-Gatherer</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </button>

              <button
                type="button"
                onClick={handleCopyCoords}
                className="flex w-full items-center justify-center gap-1.5 rounded-xl border border-white/12 bg-white/[0.05] py-1.5 text-[11px] font-medium text-[#e6e2d8] transition hover:bg-white/[0.10]"
              >
                {copied ? (
                  <>
                    <Check className="h-3.5 w-3.5 text-emerald-300" />
                    <span className="text-emerald-200">Copied CSV Line</span>
                  </>
                ) : (
                  <>
                    <Copy className="h-3.5 w-3.5" />
                    <span>Copy Coordinates</span>
                  </>
                )}
              </button>
            </div>
          </div>

          {/* Low Coverage Warning */}
          {k36Result.lowCoverageWarning && (
            <div className="flex items-start gap-2 rounded-xl border border-amber-400/40 bg-amber-500/15 px-3 py-2 text-[11px] text-amber-100">
              <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-300" />
              <span>
                Low SNP overlap ({k36Result.matchedSnps.toLocaleString()} SNPs
                matched; recommended &ge; 20,000). Results may have wider
                variance.
              </span>
            </div>
          )}

          {/* Eurogenes K36 Breakdown */}
          <div className="rounded-xl border border-white/10 bg-white/[0.025] p-3.5 space-y-2.5">
            <div className="flex items-center justify-between gap-2">
              <div>
                <div className="font-mono text-[10px] uppercase tracking-[0.16em] text-teal-200">
                  Eurogenes K36 Breakdown
                </div>
                <div className="mt-0.5 flex items-center gap-1.5 font-mono text-[9.5px] text-[#9c9789]">
                  <Cpu className="h-3 w-3 text-teal-300" />
                  <span>
                    {k36Result.matchedSnps.toLocaleString()} /{" "}
                    {k36Result.totalPanelSnps.toLocaleString()} SNPs ·{" "}
                    {k36Result.iterations} EM iters
                  </span>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setShowAll36((v) => !v)}
                className="shrink-0 rounded-lg border border-white/12 bg-black/30 px-2 py-1 font-mono text-[9.5px] text-[#d4cfc4] transition hover:border-teal-400/50 hover:text-white"
              >
                {showAll36 ? "Show ≥ 0.5%" : "All 36"}
              </button>
            </div>

            <div className="space-y-1.5">
              {visibleComponents.map((comp) => (
                <div key={comp.name} className="space-y-0.5">
                  <div className="flex items-baseline justify-between gap-2 text-[11px]">
                    <div className="flex min-w-0 items-center gap-1.5">
                      <span
                        className="h-2 w-2 shrink-0 rounded-full"
                        style={{ backgroundColor: comp.color }}
                      />
                      <span className="truncate font-medium text-[#f5efe2]">
                        {comp.name}
                      </span>
                    </div>
                    <span className="shrink-0 font-mono text-[11px] font-semibold text-[#e6e2d8]">
                      {comp.percentage.toFixed(2)}%
                    </span>
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/10">
                    <div
                      className="h-full rounded-full transition-all duration-300"
                      style={{
                        width: `${Math.min(100, Math.max(comp.percentage > 0 ? 1.5 : 0, comp.percentage))}%`,
                        backgroundColor: comp.color,
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
