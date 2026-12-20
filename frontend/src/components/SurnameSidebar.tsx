"use client";

import { useEffect, useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  Compass,
  Loader2,
  MapPin,
  Search,
  Sparkles,
  Users,
  X,
} from "lucide-react";
import {
  aiLookupSurname,
  searchSurnames,
  type SurnameAiLookupResponse,
  type SurnameAiRegion,
  type SurnameResult,
} from "@/lib/api";

const QUICK_QUERIES = ["Garcia", "Kim", "Patel", "Rossi", "Okafor"];

function formatCensusDemographics(item: SurnameResult): string | null {
  const groups: { label: string; val: number | null | undefined }[] = [
    { label: "White", val: item.pct_white },
    { label: "Black", val: item.pct_black },
    { label: "Hispanic", val: item.pct_hispanic },
    { label: "Asian/PI", val: item.pct_api },
    { label: "Native", val: item.pct_aian },
    { label: "2+ Races", val: item.pct_2prace },
  ];
  const valid = groups
    .filter(
      (g): g is { label: string; val: number } =>
        typeof g.val === "number" && g.val >= 2.0
    )
    .sort((a, b) => b.val - a.val)
    .slice(0, 2);

  if (valid.length === 0) return null;
  return valid.map((g) => `${g.val.toFixed(1)}% ${g.label}`).join(" · ");
}

interface SurnameSearchPanelProps {
  selectedSurname: SurnameResult | null;
  onSelectSurname: (result: SurnameResult) => void;
}

export function SurnameSearchPanel({
  selectedSurname,
  onSelectSurname,
}: SurnameSearchPanelProps) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SurnameResult[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [hasSearched, setHasSearched] = useState(false);

  // Gemini AI fallback / origin analysis state
  const [isAnalyzingAi, setIsAnalyzingAi] = useState(false);
  const [aiResult, setAiResult] = useState<SurnameAiLookupResponse | null>(
    null
  );
  const [aiError, setAiError] = useState<string | null>(null);

  useEffect(() => {
    const trimmed = query.trim();
    setAiResult(null);
    setAiError(null);

    if (!trimmed) {
      setResults([]);
      setError(null);
      setHasSearched(false);
      setIsSearching(false);
      return;
    }

    const controller = new AbortController();
    const timer = setTimeout(async () => {
      setIsSearching(true);
      setError(null);
      try {
        const data = await searchSurnames(trimmed, controller.signal);
        setResults(data.results);
        setHasSearched(true);
      } catch (err) {
        if ((err as Error).name !== "AbortError") {
          setError("Unable to reach surname archive.");
        }
      } finally {
        setIsSearching(false);
      }
    }, 220);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [query]);

  const handleSelectAiRegion = (
    surnameLabel: string,
    region: SurnameAiRegion,
    idx: number
  ) => {
    onSelectSurname({
      id: -(idx + 1),
      surname: surnameLabel,
      romanized_name: surnameLabel,
      localized_name: null,
      country_code: "AI",
      country_name: region.name,
      rank: null,
      count: null,
      percent: null,
      name_group: "AI-Inferred",
      custom_lng: region.lng,
      custom_lat: region.lat,
      is_ai_inferred: true,
    });
  };

  const handleAnalyzeWithAi = async () => {
    const trimmed = query.trim();
    if (!trimmed) return;
    setIsAnalyzingAi(true);
    setAiError(null);
    try {
      const res = await aiLookupSurname(trimmed);
      setAiResult(res);
      if (res.primary_regions.length > 0) {
        handleSelectAiRegion(res.surname, res.primary_regions[0], 0);
      }
    } catch (err) {
      setAiError(
        (err as Error).message || "Unable to analyze surname with AI."
      );
    } finally {
      setIsAnalyzingAi(false);
    }
  };

  const showAiOriginPrompt =
    results.length > 0 &&
    results.every(
      (r) =>
        r.source === "classified_origin" || r.source === "origin_unknown"
    );

  const renderAiOriginCard = () => (
    <>
      {aiError && (
        <div className="rounded-xl border border-red-400/25 bg-red-500/10 px-3 py-2 text-xs text-red-200">
          {aiError}
        </div>
      )}

      {aiResult && (
        <div className="rounded-2xl border border-[#d8b56c]/40 bg-[#d8b56c]/[0.08] p-3.5 space-y-2.5 text-xs">
          <div className="flex items-center justify-between gap-2">
            <span className="font-serif text-lg font-semibold text-[#f7f2e7]">
              {aiResult.surname}
            </span>
            <span className="shrink-0 rounded-full border border-amber-400/45 bg-amber-500/20 px-2.5 py-0.5 font-mono text-[9px] uppercase tracking-wider text-amber-200">
              AI-Inferred
            </span>
          </div>

          {aiResult.native_script && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#d8b56c]/30 bg-black/30 px-3 py-2">
              <span
                dir="auto"
                className="text-base font-medium tracking-wide text-[#fff2d1]"
              >
                {aiResult.native_script}
              </span>
              <span className="rounded-full border border-white/12 bg-white/[0.06] px-2 py-0.5 font-mono text-[8.5px] uppercase tracking-wider text-[#c5c0b4]">
                {aiResult.script_name || "Native Script"}
              </span>
            </div>
          )}

          <div>
            <div className="font-mono text-[9px] uppercase tracking-[0.15em] text-[#d8b56c]">
              Likely Origins
            </div>
            <p className="mt-0.5 leading-relaxed text-[#e6e2d8]">
              {aiResult.likely_origins}
            </p>
          </div>

          <div>
            <div className="font-mono text-[9px] uppercase tracking-[0.15em] text-[#d8b56c]">
              Linguistic Roots
            </div>
            <p className="mt-0.5 leading-relaxed text-[#d4cfc4]">
              {aiResult.linguistic_roots}
            </p>
          </div>

          {aiResult.evolution && (
            <div className="rounded-xl border border-white/10 bg-black/25 px-2.5 py-2">
              <div className="font-mono text-[9px] uppercase tracking-[0.15em] text-[#d8b56c]">
                Etymology &amp; Evolution
              </div>
              <p className="mt-0.5 leading-relaxed text-[#dcd7cc]">
                {aiResult.evolution}
              </p>
            </div>
          )}

          {aiResult.historical_context &&
            aiResult.historical_context !== aiResult.evolution && (
              <div>
                <div className="font-mono text-[9px] uppercase tracking-[0.15em] text-[#d8b56c]">
                  Historical Context
                </div>
                <p className="mt-0.5 leading-relaxed text-[#c5c0b4]">
                  {aiResult.historical_context}
                </p>
              </div>
            )}

          {aiResult.primary_regions.length > 0 && (
            <div className="pt-1">
              <div className="font-mono text-[9px] uppercase tracking-[0.15em] text-[#9c9789]">
                Primary Regions (Click to Fly)
              </div>
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {aiResult.primary_regions.map((reg, idx) => {
                  const isRegionSelected =
                    selectedSurname?.is_ai_inferred &&
                    selectedSurname.country_name === reg.name;
                  return (
                    <button
                      key={`${reg.name}-${idx}`}
                      type="button"
                      onClick={() =>
                        handleSelectAiRegion(aiResult.surname, reg, idx)
                      }
                      className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-[11px] transition ${
                        isRegionSelected
                          ? "border-[#d8b56c] bg-[#d8b56c]/25 text-[#fff4d6]"
                          : "border-white/15 bg-black/30 text-[#d4cfc4] hover:border-[#d8b56c]/50 hover:text-white"
                      }`}
                    >
                      <MapPin className="h-3 w-3 text-[#d8b56c]" />
                      <span>{reg.name}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      )}
    </>
  );

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      {/* Search Box */}
      <div className="border-b border-white/10 px-4 py-3.5">
        <div className="relative">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#9c9789]" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search 164k+ surnames (e.g. Garcia, Kim, Patel, Rossi, Okafor)…"
            aria-label="Search global surnames"
            className="w-full rounded-xl border border-white/12 bg-white/[0.05] py-2.5 pl-9 pr-9 text-sm text-[#f5efe2] placeholder-[#7f7b70] outline-none transition focus:border-[#d8b56c]/60 focus:bg-white/[0.08]"
          />
          {query && (
            <button
              type="button"
              onClick={() => setQuery("")}
              aria-label="Clear search"
              className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-0.5 text-[#9c9789] hover:bg-white/10 hover:text-white"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}
        </div>

        {/* Quick-search pills */}
        <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
          <span className="text-[10px] font-mono uppercase tracking-wider text-[#7f7b70]">
            Try:
          </span>
          {QUICK_QUERIES.map((sample) => (
            <button
              key={sample}
              type="button"
              onClick={() => setQuery(sample)}
              className="rounded-full border border-white/10 bg-white/[0.04] px-2.5 py-0.5 text-[11px] text-[#c5c0b4] transition hover:border-[#d8b56c]/50 hover:bg-[#d8b56c]/15 hover:text-[#f5efe2]"
            >
              {sample}
            </button>
          ))}
        </div>
      </div>

      {/* Results Area */}
      <div className="atlas-scroll flex-1 overflow-y-auto px-3 py-3">
        {isSearching && (
          <div className="flex items-center justify-center gap-2 py-10 text-xs text-[#9c9789]">
            <Loader2 className="h-4 w-4 animate-spin text-[#d8b56c]" />
            <span>Searching 164,732 surname records…</span>
          </div>
        )}

        {!isSearching && error && (
          <div className="rounded-xl border border-red-400/25 bg-red-500/10 px-3.5 py-3 text-xs text-red-200">
            {error}
          </div>
        )}

        {!isSearching && !error && !hasSearched && (
          <div className="px-2 py-8 text-center">
            <Users className="mx-auto h-7 w-7 text-[#d8b56c]/45" />
            <p className="mt-2.5 text-xs leading-relaxed text-[#9c9789]">
              Search 164,000+ surnames classified by geographic and ethnic
              origin across global registries, or analyze deeper linguistic
              roots with AI.
            </p>
          </div>
        )}

        {!isSearching && !error && hasSearched && results.length === 0 && (
          <div className="space-y-3 px-1 py-4">
            <div className="rounded-xl border border-white/10 bg-white/[0.03] px-3.5 py-4 text-center">
              <p className="text-xs leading-relaxed text-[#9c9789]">
                No indexed census or national registry records found for{" "}
                <span className="font-medium text-[#f5efe2]">
                  &ldquo;{query.trim()}&rdquo;
                </span>
                .
              </p>

              <div className="mt-3 flex flex-col items-center gap-2">
                <button
                  type="button"
                  disabled={isAnalyzingAi}
                  onClick={handleAnalyzeWithAi}
                  className="inline-flex items-center gap-2 rounded-xl border border-[#d8b56c]/55 bg-[#d8b56c]/20 px-4 py-2 text-xs font-medium text-[#f7e6bf] transition hover:bg-[#d8b56c]/30 disabled:opacity-50"
                >
                  {isAnalyzingAi ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin text-[#d8b56c]" />
                      <span>Analyzing surname roots…</span>
                    </>
                  ) : (
                    <>
                      <Sparkles className="h-3.5 w-3.5 text-[#d8b56c]" />
                      <span>Analyze with AI</span>
                    </>
                  )}
                </button>
                <span className="rounded-full border border-amber-400/35 bg-amber-500/15 px-2.5 py-0.5 font-mono text-[9px] uppercase tracking-wider text-amber-200">
                  AI-Inferred
                </span>
              </div>
            </div>

            {renderAiOriginCard()}
          </div>
        )}

        {!isSearching && !error && results.length > 0 && (
          <div className="space-y-2">
            {/* Offer deeper AI etymological breakdown for classifier-inferred or unknown origins */}
            {showAiOriginPrompt && (
              <div className="space-y-2 rounded-xl border border-white/12 bg-white/[0.035] p-3">
                <div className="flex items-start justify-between gap-2">
                  <p className="text-[11px] leading-relaxed text-[#b8b3a6]">
                    Want deeper etymological &amp; historical context for{" "}
                    <span className="text-[#f5efe2]">
                      &ldquo;{query.trim()}&rdquo;
                    </span>
                    ?
                  </p>
                  <span className="shrink-0 rounded-full border border-amber-400/35 bg-amber-500/15 px-2 py-0.5 font-mono text-[8.5px] uppercase tracking-wider text-amber-200">
                    AI-Inferred
                  </span>
                </div>
                <button
                  type="button"
                  disabled={isAnalyzingAi}
                  onClick={handleAnalyzeWithAi}
                  className="flex w-full items-center justify-center gap-2 rounded-xl border border-[#d8b56c]/50 bg-[#d8b56c]/18 px-3 py-2 text-xs font-medium text-[#f7e6bf] transition hover:bg-[#d8b56c]/28 disabled:opacity-50"
                >
                  {isAnalyzingAi ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin text-[#d8b56c]" />
                      <span>Analyzing true origin…</span>
                    </>
                  ) : (
                    <>
                      <Sparkles className="h-3.5 w-3.5 text-[#d8b56c]" />
                      <span>Analyze Origin with AI</span>
                    </>
                  )}
                </button>
              </div>
            )}

            {renderAiOriginCard()}

            <div className="flex items-center justify-between px-2 pt-0.5 text-[10px] font-mono uppercase tracking-[0.16em] text-[#8e8a7e]">
              <span>{results.length} matching records</span>
              <span>Click to locate</span>
            </div>

            {results.map((item) => {
              const isSelected = selectedSurname?.id === item.id;
              const isCuratedOrigin = item.source === "curated_origin";
              const isClassifiedOrigin = item.source === "classified_origin";
              const isOriginUnknown =
                item.source === "origin_unknown" ||
                item.country_code === "XX";
              const demoSummary =
                item.us_census_count != null
                  ? formatCensusDemographics(item)
                  : null;

              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => onSelectSurname(item)}
                  className={`group w-full rounded-xl border px-3.5 py-2.5 text-left transition ${
                    isSelected
                      ? "border-[#d8b56c]/60 bg-[#d8b56c]/15"
                      : isCuratedOrigin
                      ? "border-emerald-400/25 bg-emerald-500/[0.06] hover:border-emerald-400/50 hover:bg-emerald-500/[0.11]"
                      : "border-white/[0.06] bg-white/[0.025] hover:border-[#d8b56c]/35 hover:bg-white/[0.06]"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="truncate font-serif text-lg font-semibold leading-tight text-[#f5efe2]">
                          {item.surname}
                        </span>
                        {item.localized_name &&
                          item.localized_name !== item.surname && (
                            <span className="truncate text-xs text-[#a5a093]">
                              {item.localized_name}
                            </span>
                          )}
                        {isCuratedOrigin && (
                          <span className="rounded-full border border-emerald-400/40 bg-emerald-500/15 px-2 py-0.5 font-mono text-[8.5px] uppercase tracking-wider text-emerald-200">
                            Curated Origin
                          </span>
                        )}
                        {isClassifiedOrigin && (
                          <span className="rounded-full border border-white/15 bg-white/[0.07] px-2 py-0.5 font-mono text-[8.5px] uppercase tracking-wider text-[#b8b3a6]">
                            Inferred Origin
                          </span>
                        )}
                        {isOriginUnknown && (
                          <span className="rounded-full border border-white/12 bg-white/[0.05] px-2 py-0.5 font-mono text-[8.5px] uppercase tracking-wider text-[#9c9789]">
                            Origin Unknown
                          </span>
                        )}
                      </div>

                      <div className="mt-1 flex items-center gap-1.5 text-xs text-[#c5c0b4]">
                        <MapPin
                          className={`h-3 w-3 shrink-0 ${
                            isCuratedOrigin
                              ? "text-emerald-300"
                              : "text-[#d8b56c]"
                          }`}
                        />
                        <span className="truncate">
                          {isCuratedOrigin && item.origin_region
                            ? `${item.origin_region}, ${item.country_name}`
                            : item.country_name}
                        </span>
                        {!isOriginUnknown && (
                          <span className="rounded bg-white/10 px-1.5 py-0.2 font-mono text-[10px] text-[#a5a093]">
                            {item.country_code}
                          </span>
                        )}
                      </div>

                      {item.native_script && (
                        <div className="mt-1.5 inline-flex max-w-full flex-wrap items-center gap-1.5 rounded-lg border border-emerald-400/25 bg-black/30 px-2.5 py-1">
                          <span
                            dir="auto"
                            className="text-sm font-medium tracking-wide text-[#f7f2e7]"
                          >
                            {item.native_script}
                          </span>
                          <span className="font-mono text-[8px] uppercase tracking-wider text-emerald-300/80">
                            Native Script
                          </span>
                        </div>
                      )}

                      {isCuratedOrigin && item.linguistic_roots && (
                        <div className="mt-1.5 text-[11px] leading-snug text-[#d4cfc4]">
                          <span className="font-mono text-[9px] uppercase tracking-wider text-emerald-300/90">
                            Roots:{" "}
                          </span>
                          {item.linguistic_roots}
                        </div>
                      )}

                      {item.evolution_notes && (
                        <div className="mt-1.5 rounded-lg border border-white/[0.08] bg-black/25 px-2.5 py-1.5 text-[10.5px] leading-relaxed text-[#c5c0b4]">
                          <span className="font-mono text-[8.5px] uppercase tracking-wider text-[#d8b56c]">
                            Etymology &amp; Evolution:{" "}
                          </span>
                          {item.evolution_notes}
                        </div>
                      )}

                      {isCuratedOrigin &&
                        item.historical_context &&
                        !item.evolution_notes && (
                          <div className="mt-0.5 text-[10.5px] leading-relaxed text-[#a5a093]">
                            {item.historical_context}
                          </div>
                        )}

                      {item.us_census_count != null && (
                        <div className="mt-1 truncate font-mono text-[10px] text-[#9c9789]">
                          US Census: {item.us_census_count.toLocaleString()}
                          {demoSummary ? ` · ${demoSummary}` : ""}
                        </div>
                      )}
                    </div>

                    <div className="shrink-0 text-right">
                      {item.rank !== null && (
                        <div className="font-mono text-xs font-medium text-[#e6c57a]">
                          #{item.rank.toLocaleString()}
                        </div>
                      )}
                      {item.count !== null ? (
                        <div className="mt-0.5 font-mono text-[11px] text-[#b8b3a6]">
                          {item.count.toLocaleString()}
                        </div>
                      ) : item.percent !== null ? (
                        <div className="mt-0.5 font-mono text-[11px] text-[#b8b3a6]">
                          {item.percent.toFixed(2)}%
                        </div>
                      ) : isCuratedOrigin ? (
                        <div className="mt-0.5 font-mono text-[9.5px] text-emerald-300/85">
                          {item.name_group || "Origin"}
                        </div>
                      ) : (
                        <div className="mt-0.5 font-mono text-[10px] text-[#78746a]">
                          Ranked
                        </div>
                      )}
                    </div>
                  </div>
                </button>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}

interface SurnameSidebarProps {
  selectedSurname: SurnameResult | null;
  onSelectSurname: (result: SurnameResult) => void;
}

export default function SurnameSidebar({
  selectedSurname,
  onSelectSurname,
}: SurnameSidebarProps) {
  const [isOpen, setIsOpen] = useState(true);

  return (
    <aside className="pointer-events-none fixed left-4 top-4 bottom-24 z-20 flex items-start">
      <div
        className={`pointer-events-auto flex max-h-full flex-col overflow-hidden rounded-2xl border border-white/12 bg-[#0b0e15]/84 shadow-[0_16px_48px_rgba(0,0,0,0.65)] backdrop-blur-xl transition-all duration-300 ${
          isOpen
            ? "w-[340px] opacity-100 sm:w-[365px]"
            : "w-0 border-transparent opacity-0 pointer-events-none"
        }`}
      >
        <div className="border-b border-white/10 px-5 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Compass className="h-4 w-4 text-[#d8b56c]" />
              <span className="font-mono text-[10px] uppercase tracking-[0.22em] text-[#d8b56c]">
                Human Origins Engine
              </span>
            </div>
            <button
              type="button"
              onClick={() => setIsOpen(false)}
              aria-label="Collapse surname sidebar"
              className="rounded-lg p-1 text-[#9c9789] transition hover:bg-white/10 hover:text-white"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
          </div>
          <h1 className="mt-1 font-serif text-2xl font-semibold tracking-wide text-[#f7f2e7]">
            Surname Intelligence
          </h1>
          <p className="mt-0.5 text-xs text-[#9c9789]">
            Query 164,000+ surnames classified by geographic &amp; ethnic
            origin.
          </p>
        </div>

        <SurnameSearchPanel
          selectedSurname={selectedSurname}
          onSelectSurname={onSelectSurname}
        />
      </div>

      {!isOpen && (
        <button
          type="button"
          onClick={() => setIsOpen(true)}
          aria-label="Open Surname Intelligence panel"
          className="pointer-events-auto flex items-center gap-2 rounded-xl border border-white/12 bg-[#0b0e15]/88 px-3.5 py-2.5 text-xs font-medium text-[#f5efe2] shadow-2xl backdrop-blur-xl transition hover:border-[#d8b56c]/50 hover:bg-[#141925]"
        >
          <Search className="h-4 w-4 text-[#d8b56c]" />
          <span>Surname Intelligence</span>
          <ChevronRight className="h-4 w-4 text-[#9c9789]" />
        </button>
      )}
    </aside>
  );
}
