"use client";

import { useEffect, useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  Compass,
  Dna,
  GitBranch,
  Loader2,
  MapPin,
  Route,
  Search,
  Users,
  X,
} from "lucide-react";
import {
  searchSurnames,
  type G25Match,
  type HaplogroupRecord,
  type LanguageTreeResponse,
  type MigrationWave,
  type SurnameResult,
} from "@/lib/api";
import DnaPanel from "@/components/DnaPanel";
import LanguagePanel from "@/components/LanguagePanel";
import MigrationPanel from "@/components/MigrationPanel";

export type SidebarTab = "surnames" | "languages" | "migrations" | "dna";

const QUICK_SURNAMES = ["Smith", "Ali", "Khan", "Wang", "Garcia"];

interface AtlasSidebarProps {
  activeTab: SidebarTab;
  onChangeTab: (tab: SidebarTab) => void;
  // Surnames (Phase 1)
  selectedSurname: SurnameResult | null;
  onSelectSurname: (result: SurnameResult) => void;
  // Languages (Phase 2)
  selectedLanguageTree: LanguageTreeResponse | null;
  isLoadingLanguageTree: boolean;
  onSelectGlottocode: (glottocode: string) => void;
  onClearLanguage: () => void;
  // Migrations (Phase 2)
  migrations: MigrationWave[];
  selectedYear: number | null;
  showAllMigrations: boolean;
  onToggleShowAllMigrations: (next: boolean) => void;
  selectedMigration: MigrationWave | null;
  onSelectMigration: (migration: MigrationWave | null) => void;
  // DNA (Phase 3)
  selectedHaplogroup: HaplogroupRecord | null;
  onSelectHaplogroup: (hap: HaplogroupRecord | null) => void;
  g25Matches: G25Match[];
  onSetG25Matches: (matches: G25Match[]) => void;
}

export default function AtlasSidebar({
  activeTab,
  onChangeTab,
  selectedSurname,
  onSelectSurname,
  selectedLanguageTree,
  isLoadingLanguageTree,
  onSelectGlottocode,
  onClearLanguage,
  migrations,
  selectedYear,
  showAllMigrations,
  onToggleShowAllMigrations,
  selectedMigration,
  onSelectMigration,
  selectedHaplogroup,
  onSelectHaplogroup,
  g25Matches,
  onSetG25Matches,
}: AtlasSidebarProps) {
  const [isOpen, setIsOpen] = useState(true);

  // Surname tab local state (Phase 1 preserved)
  const [surnameQuery, setSurnameQuery] = useState("");
  const [surnameResults, setSurnameResults] = useState<SurnameResult[]>([]);
  const [isSearchingSurnames, setIsSearchingSurnames] = useState(false);
  const [surnameError, setSurnameError] = useState<string | null>(null);
  const [hasSearchedSurnames, setHasSearchedSurnames] = useState(false);

  useEffect(() => {
    const trimmed = surnameQuery.trim();
    if (!trimmed) {
      setSurnameResults([]);
      setSurnameError(null);
      setHasSearchedSurnames(false);
      setIsSearchingSurnames(false);
      return;
    }

    const controller = new AbortController();
    const timer = setTimeout(async () => {
      setIsSearchingSurnames(true);
      setSurnameError(null);
      try {
        const data = await searchSurnames(trimmed, controller.signal);
        setSurnameResults(data.results);
        setHasSearchedSurnames(true);
      } catch (err) {
        if ((err as Error).name !== "AbortError") {
          setSurnameError("Unable to reach surname archive.");
        }
      } finally {
        setIsSearchingSurnames(false);
      }
    }, 220);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [surnameQuery]);

  const headerSubtitle =
    activeTab === "surnames"
      ? "Query global national surname registries across 75 countries."
      : activeTab === "languages"
      ? "Trace phylogenetic roots across 27,275 Glottolog 5.4 entries."
      : activeTab === "migrations"
      ? "Explore major human migration waves synced to the timeline."
      : "Correlate Y-DNA/mtDNA haplogroups, G25 distances, and raw DNA.";

  return (
    <aside className="pointer-events-none fixed left-4 top-4 bottom-24 z-20 flex items-start">
      {/* Main Collapsible Glassmorphic Panel */}
      <div
        className={`pointer-events-auto flex max-h-full flex-col overflow-hidden rounded-2xl border border-white/12 bg-[#0b0e15]/86 shadow-[0_16px_48px_rgba(0,0,0,0.68)] backdrop-blur-xl transition-all duration-300 ${
          isOpen
            ? "w-[360px] opacity-100 sm:w-[395px]"
            : "w-0 border-transparent opacity-0 pointer-events-none"
        }`}
      >
        {/* Brand Header */}
        <div className="border-b border-white/10 px-4 pt-4 pb-3">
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
              aria-label="Collapse atlas sidebar"
              className="rounded-lg p-1 text-[#9c9789] transition hover:bg-white/10 hover:text-white"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
          </div>

          <p className="mt-1.5 text-xs text-[#9c9789]">{headerSubtitle}</p>

          {/* 4-Tab Switcher */}
          <div
            role="tablist"
            aria-label="Atlas intelligence modules"
            className="mt-3 grid grid-cols-4 gap-1 rounded-xl border border-white/10 bg-white/[0.04] p-1"
          >
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === "surnames"}
              onClick={() => onChangeTab("surnames")}
              className={`flex items-center justify-center gap-1 rounded-lg py-1.5 text-[11px] font-medium transition ${
                activeTab === "surnames"
                  ? "bg-[#d8b56c]/20 text-[#f5e1b3] ring-1 ring-[#d8b56c]/45"
                  : "text-[#9c9789] hover:text-[#e6e2d8]"
              }`}
            >
              <Users className="h-3 w-3 shrink-0" />
              <span>Surnames</span>
            </button>

            <button
              type="button"
              role="tab"
              aria-selected={activeTab === "languages"}
              onClick={() => onChangeTab("languages")}
              className={`flex items-center justify-center gap-1 rounded-lg py-1.5 text-[11px] font-medium transition ${
                activeTab === "languages"
                  ? "bg-[#d8b56c]/20 text-[#f5e1b3] ring-1 ring-[#d8b56c]/45"
                  : "text-[#9c9789] hover:text-[#e6e2d8]"
              }`}
            >
              <GitBranch className="h-3 w-3 shrink-0" />
              <span>Languages</span>
            </button>

            <button
              type="button"
              role="tab"
              aria-selected={activeTab === "migrations"}
              onClick={() => onChangeTab("migrations")}
              className={`flex items-center justify-center gap-1 rounded-lg py-1.5 text-[11px] font-medium transition ${
                activeTab === "migrations"
                  ? "bg-[#d8b56c]/20 text-[#f5e1b3] ring-1 ring-[#d8b56c]/45"
                  : "text-[#9c9789] hover:text-[#e6e2d8]"
              }`}
            >
              <Route className="h-3 w-3 shrink-0" />
              <span>Migrations</span>
            </button>

            <button
              type="button"
              role="tab"
              aria-selected={activeTab === "dna"}
              onClick={() => onChangeTab("dna")}
              className={`flex items-center justify-center gap-1 rounded-lg py-1.5 text-[11px] font-medium transition ${
                activeTab === "dna"
                  ? "bg-[#e879f9]/20 text-[#f5d0fe] ring-1 ring-[#e879f9]/50"
                  : "text-[#9c9789] hover:text-[#e6e2d8]"
              }`}
            >
              <Dna className="h-3 w-3 shrink-0" />
              <span>DNA</span>
            </button>
          </div>
        </div>

        {/* Tab 1: Surnames (Phase 1) */}
        {activeTab === "surnames" && (
          <div className="flex min-h-0 flex-1 flex-col">
            <div className="border-b border-white/10 px-4 py-3.5">
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#9c9789]" />
                <input
                  type="text"
                  value={surnameQuery}
                  onChange={(e) => setSurnameQuery(e.target.value)}
                  placeholder="Search surname (e.g. Smith, Ali, Khan)…"
                  aria-label="Search global surnames"
                  className="w-full rounded-xl border border-white/12 bg-white/[0.05] py-2.5 pl-9 pr-9 text-sm text-[#f5efe2] placeholder-[#7f7b70] outline-none transition focus:border-[#d8b56c]/60 focus:bg-white/[0.08]"
                />
                {surnameQuery && (
                  <button
                    type="button"
                    onClick={() => setSurnameQuery("")}
                    aria-label="Clear search"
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
                {QUICK_SURNAMES.map((sample) => (
                  <button
                    key={sample}
                    type="button"
                    onClick={() => setSurnameQuery(sample)}
                    className="rounded-full border border-white/10 bg-white/[0.04] px-2.5 py-0.5 text-[11px] text-[#c5c0b4] transition hover:border-[#d8b56c]/50 hover:bg-[#d8b56c]/15 hover:text-[#f5efe2]"
                  >
                    {sample}
                  </button>
                ))}
              </div>
            </div>

            <div className="atlas-scroll flex-1 overflow-y-auto px-3 py-3">
              {isSearchingSurnames && (
                <div className="flex items-center justify-center gap-2 py-10 text-xs text-[#9c9789]">
                  <Loader2 className="h-4 w-4 animate-spin text-[#d8b56c]" />
                  <span>Searching registry…</span>
                </div>
              )}

              {!isSearchingSurnames && surnameError && (
                <div className="rounded-xl border border-red-400/25 bg-red-500/10 px-3.5 py-3 text-xs text-red-200">
                  {surnameError}
                </div>
              )}

              {!isSearchingSurnames && !surnameError && !hasSearchedSurnames && (
                <div className="px-2 py-8 text-center">
                  <Users className="mx-auto h-7 w-7 text-[#d8b56c]/45" />
                  <p className="mt-2.5 text-xs leading-relaxed text-[#9c9789]">
                    Enter any surname to inspect its national rankings, bearer
                    counts, and geographic distribution. Click any match to fly
                    the atlas to that region.
                  </p>
                </div>
              )}

              {!isSearchingSurnames &&
                !surnameError &&
                hasSearchedSurnames &&
                surnameResults.length === 0 && (
                  <div className="px-2 py-8 text-center text-xs text-[#9c9789]">
                    No matching records found for{" "}
                    <span className="text-[#f5efe2]">
                      &ldquo;{surnameQuery}&rdquo;
                    </span>{" "}
                    in the indexed national registries.
                  </div>
                )}

              {!isSearchingSurnames &&
                !surnameError &&
                surnameResults.length > 0 && (
                  <div className="space-y-1.5">
                    <div className="flex items-center justify-between px-2 pb-1 text-[10px] font-mono uppercase tracking-[0.16em] text-[#8e8a7e]">
                      <span>{surnameResults.length} matching records</span>
                      <span>Click to locate</span>
                    </div>

                    {surnameResults.map((item) => {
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
                                <span className="truncate">
                                  {item.country_name}
                                </span>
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
        )}

        {/* Tab 2: Language Roots (Phase 2) */}
        {activeTab === "languages" && (
          <LanguagePanel
            selectedTree={selectedLanguageTree}
            isLoadingTree={isLoadingLanguageTree}
            onSelectGlottocode={onSelectGlottocode}
            onClearLanguage={onClearLanguage}
          />
        )}

        {/* Tab 3: Migration Corridors (Phase 2) */}
        {activeTab === "migrations" && (
          <MigrationPanel
            migrations={migrations}
            selectedYear={selectedYear}
            showAllMigrations={showAllMigrations}
            onToggleShowAll={onToggleShowAllMigrations}
            selectedMigration={selectedMigration}
            onSelectMigration={onSelectMigration}
          />
        )}

        {/* Tab 4: DNA Correlation (Phase 3) */}
        {activeTab === "dna" && (
          <DnaPanel
            selectedHaplogroup={selectedHaplogroup}
            onSelectHaplogroup={onSelectHaplogroup}
            g25Matches={g25Matches}
            onSetG25Matches={onSetG25Matches}
          />
        )}
      </div>

      {/* Collapsed Re-open Button */}
      {!isOpen && (
        <button
          type="button"
          onClick={() => setIsOpen(true)}
          aria-label="Open Atlas Intelligence panel"
          className="pointer-events-auto flex items-center gap-2 rounded-xl border border-white/12 bg-[#0b0e15]/88 px-3.5 py-2.5 text-xs font-medium text-[#f5efe2] shadow-2xl backdrop-blur-xl transition hover:border-[#d8b56c]/50 hover:bg-[#141925]"
        >
          <Compass className="h-4 w-4 text-[#d8b56c]" />
          <span>Atlas Explorer</span>
          <ChevronRight className="h-4 w-4 text-[#9c9789]" />
        </button>
      )}
    </aside>
  );
}
