"use client";

import { useEffect, useState } from "react";
import {
  GitBranch,
  Globe,
  Loader2,
  MapPin,
  Search,
  X,
} from "lucide-react";
import {
  searchLanguages,
  type LanguageSummary,
  type LanguageTreeResponse,
} from "@/lib/api";
import LanguageTree from "@/components/LanguageTree";

const QUICK_LANGUAGES = ["Urdu", "Arabic", "Turkish", "Mandarin", "Spanish"];

interface LanguagePanelProps {
  selectedTree: LanguageTreeResponse | null;
  isLoadingTree: boolean;
  onSelectGlottocode: (glottocode: string) => void;
  onClearLanguage: () => void;
}

export default function LanguagePanel({
  selectedTree,
  isLoadingTree,
  onSelectGlottocode,
  onClearLanguage,
}: LanguagePanelProps) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<LanguageSummary[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [hasSearched, setHasSearched] = useState(false);

  useEffect(() => {
    const trimmed = query.trim();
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
        const data = await searchLanguages(trimmed, controller.signal);
        setResults(data.results);
        setHasSearched(true);
      } catch (err) {
        if ((err as Error).name !== "AbortError") {
          setError("Unable to reach Glottolog language archive.");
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
            placeholder="Search language or family (e.g. Urdu, Arabic)…"
            aria-label="Search Glottolog languages"
            className="w-full rounded-xl border border-white/12 bg-white/[0.05] py-2.5 pl-9 pr-9 text-sm text-[#f5efe2] placeholder-[#7f7b70] outline-none transition focus:border-[#d8b56c]/60 focus:bg-white/[0.08]"
          />
          {query && (
            <button
              type="button"
              onClick={() => setQuery("")}
              aria-label="Clear language search"
              className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-0.5 text-[#9c9789] hover:bg-white/10 hover:text-white"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}
        </div>

        <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
          <span className="text-[10px] font-mono uppercase tracking-wider text-[#7f7b70]">
            Try:
          </span>
          {QUICK_LANGUAGES.map((sample) => (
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

      {/* Scrollable Content: Tree View + Search Results */}
      <div className="atlas-scroll flex-1 overflow-y-auto px-3 py-3 space-y-3">
        {/* Active D3 Lineage Tree */}
        {isLoadingTree && (
          <div className="flex items-center justify-center gap-2 rounded-xl border border-white/10 bg-white/[0.03] py-6 text-xs text-[#b8b3a6]">
            <Loader2 className="h-4 w-4 animate-spin text-[#d8b56c]" />
            <span>Tracing Glottolog lineage…</span>
          </div>
        )}

        {!isLoadingTree && selectedTree && (
          <div className="space-y-2">
            <div className="flex items-start justify-between gap-2 px-1">
              <div>
                <div className="flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-[0.16em] text-[#d8b56c]">
                  <GitBranch className="h-3 w-3" />
                  <span>Glottolog Lineage Tree</span>
                </div>
                <div className="mt-0.5 flex items-baseline gap-2">
                  <span className="font-serif text-lg font-semibold text-[#f5efe2]">
                    {selectedTree.target.name}
                  </span>
                  <span className="rounded bg-white/10 px-1.5 py-0.5 font-mono text-[10px] text-[#c5c0b4]">
                    {selectedTree.target.id}
                  </span>
                  {selectedTree.target.iso639p3 && (
                    <span className="font-mono text-[10px] text-[#8e8a7e]">
                      ISO {selectedTree.target.iso639p3}
                    </span>
                  )}
                </div>
                <div className="mt-0.5 text-[11px] text-[#9c9789]">
                  {selectedTree.lineage_path.length} lineage levels ·{" "}
                  {selectedTree.geo_nodes.length} mapped nodes
                </div>
              </div>
              <button
                type="button"
                onClick={onClearLanguage}
                aria-label="Clear language tree"
                className="rounded-lg p-1 text-xs text-[#9c9789] transition hover:bg-white/10 hover:text-white"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>

            <LanguageTree
              root={selectedTree.tree}
              onSelectNode={onSelectGlottocode}
            />

            <p className="px-1 text-[10px] text-[#7f7b70]">
              Click a node circle to collapse/expand branches; click a label to
              inspect that language or subfamily.
            </p>
          </div>
        )}

        {/* Search Results */}
        {isSearching && (
          <div className="flex items-center justify-center gap-2 py-8 text-xs text-[#9c9789]">
            <Loader2 className="h-4 w-4 animate-spin text-[#d8b56c]" />
            <span>Searching 27,275 Glottolog entries…</span>
          </div>
        )}

        {!isSearching && error && (
          <div className="rounded-xl border border-red-400/25 bg-red-500/10 px-3.5 py-3 text-xs text-red-200">
            {error}
          </div>
        )}

        {!isSearching && !error && !hasSearched && !selectedTree && (
          <div className="px-2 py-8 text-center">
            <Globe className="mx-auto h-7 w-7 text-[#d8b56c]/45" />
            <p className="mt-2.5 text-xs leading-relaxed text-[#9c9789]">
              Search any language, dialect, or family in Glottolog 5.4 to trace
              its phylogenetic tree from its root family and plot its geographic
              lineage on the Atlas.
            </p>
          </div>
        )}

        {!isSearching && !error && hasSearched && results.length === 0 && (
          <div className="px-2 py-6 text-center text-xs text-[#9c9789]">
            No Glottolog entries matched{" "}
            <span className="text-[#f5efe2]">&ldquo;{query}&rdquo;</span>.
          </div>
        )}

        {!isSearching && !error && results.length > 0 && (
          <div className="space-y-1.5">
            <div className="flex items-center justify-between px-2 pb-1 text-[10px] font-mono uppercase tracking-[0.16em] text-[#8e8a7e]">
              <span>{results.length} matching entries</span>
              <span>Select to trace</span>
            </div>

            {results.map((lang) => {
              const isSelected = selectedTree?.target.id === lang.id;
              return (
                <button
                  key={lang.id}
                  type="button"
                  onClick={() => onSelectGlottocode(lang.id)}
                  className={`w-full rounded-xl border px-3.5 py-2.5 text-left transition ${
                    isSelected
                      ? "border-[#d8b56c]/60 bg-[#d8b56c]/15"
                      : "border-white/[0.06] bg-white/[0.025] hover:border-[#d8b56c]/35 hover:bg-white/[0.06]"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="truncate font-serif text-base font-semibold leading-tight text-[#f5efe2]">
                        {lang.name}
                      </div>
                      <div className="mt-1 flex flex-wrap items-center gap-1.5 text-[11px] text-[#b8b3a6]">
                        {lang.family_name && (
                          <span className="truncate text-[#d8b56c]/90">
                            {lang.family_name}
                          </span>
                        )}
                        {lang.macroarea && (
                          <span className="flex items-center gap-0.5 text-[#8e8a7e]">
                            <MapPin className="h-3 w-3" />
                            {lang.macroarea.split(";")[0]}
                          </span>
                        )}
                      </div>
                    </div>

                    <div className="shrink-0 text-right">
                      <div className="rounded bg-white/10 px-1.5 py-0.5 font-mono text-[10px] text-[#e6e2d8]">
                        {lang.id}
                      </div>
                      <div className="mt-1 font-mono text-[10px] capitalize text-[#8e8a7e]">
                        {lang.level}
                      </div>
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
