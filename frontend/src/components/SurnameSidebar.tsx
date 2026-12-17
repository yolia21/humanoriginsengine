"use client";

import { useEffect, useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  Compass,
  Loader2,
  MapPin,
  Search,
  Users,
  X,
} from "lucide-react";
import { searchSurnames, type SurnameResult } from "@/lib/api";

const QUICK_QUERIES = ["Smith", "Ali", "Khan", "Wang", "Garcia"];

interface SurnameSidebarProps {
  selectedSurname: SurnameResult | null;
  onSelectSurname: (result: SurnameResult) => void;
}

export default function SurnameSidebar({
  selectedSurname,
  onSelectSurname,
}: SurnameSidebarProps) {
  const [isOpen, setIsOpen] = useState(true);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SurnameResult[]>([]);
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

  return (
    <aside className="pointer-events-none fixed left-4 top-4 bottom-24 z-20 flex items-start">
      {/* Main Collapsible Glassmorphic Panel */}
      <div
        className={`pointer-events-auto flex max-h-full flex-col overflow-hidden rounded-2xl border border-white/12 bg-[#0b0e15]/84 shadow-[0_16px_48px_rgba(0,0,0,0.65)] backdrop-blur-xl transition-all duration-300 ${
          isOpen
            ? "w-[340px] opacity-100 sm:w-[365px]"
            : "w-0 border-transparent opacity-0 pointer-events-none"
        }`}
      >
        {/* Brand / Title */}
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
            Query global national surname registries across 75 countries.
          </p>
        </div>

        {/* Search Box */}
        <div className="border-b border-white/10 px-4 py-3.5">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#9c9789]" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search surname (e.g. Smith, Ali, Khan)…"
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
              <span>Searching registry…</span>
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
                Enter any surname to inspect its national rankings, bearer
                counts, and geographic distribution. Click any match to fly the
                atlas to that region.
              </p>
            </div>
          )}

          {!isSearching && !error && hasSearched && results.length === 0 && (
            <div className="px-2 py-8 text-center text-xs text-[#9c9789]">
              No matching records found for{" "}
              <span className="text-[#f5efe2]">&ldquo;{query}&rdquo;</span> in
              the indexed national registries.
            </div>
          )}

          {!isSearching && !error && results.length > 0 && (
            <div className="space-y-1.5">
              <div className="flex items-center justify-between px-2 pb-1 text-[10px] font-mono uppercase tracking-[0.16em] text-[#8e8a7e]">
                <span>{results.length} matching records</span>
                <span>Click to locate</span>
              </div>

              {results.map((item) => {
                const isSelected = selectedSurname?.id === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => onSelectSurname(item)}
                    className={`group w-full rounded-xl border px-3.5 py-2.5 text-left transition ${
                      isSelected
                        ? "border-[#d8b56c]/60 bg-[#d8b56c]/15"
                        : "border-white/[0.06] bg-white/[0.025] hover:border-[#d8b56c]/35 hover:bg-white/[0.06]"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <div className="flex items-baseline gap-2">
                          <span className="truncate font-serif text-lg font-semibold leading-tight text-[#f5efe2]">
                            {item.surname}
                          </span>
                          {item.localized_name &&
                            item.localized_name !== item.surname && (
                              <span className="truncate text-xs text-[#a5a093]">
                                {item.localized_name}
                              </span>
                            )}
                        </div>
                        <div className="mt-1 flex items-center gap-1.5 text-xs text-[#c5c0b4]">
                          <MapPin className="h-3 w-3 shrink-0 text-[#d8b56c]" />
                          <span className="truncate">{item.country_name}</span>
                          <span className="rounded bg-white/10 px-1.5 py-0.2 font-mono text-[10px] text-[#a5a093]">
                            {item.country_code}
                          </span>
                        </div>
                      </div>

                      <div className="shrink-0 text-right">
                        {item.rank !== null && (
                          <div className="font-mono text-xs font-medium text-[#e6c57a]">
                            #{item.rank}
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

      {/* Collapsed Re-open Button */}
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
