"use client";

import { useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  Compass,
  Dna,
  GitBranch,
  Route,
  Users,
  X,
} from "lucide-react";
import {
  type G25Match,
  type HaplogroupRecord,
  type LanguageTreeResponse,
  type MigrationWave,
  type SurnameResult,
} from "@/lib/api";
import DnaPanel from "@/components/DnaPanel";
import LanguagePanel from "@/components/LanguagePanel";
import MigrationPanel from "@/components/MigrationPanel";
import { SurnameSearchPanel } from "@/components/SurnameSidebar";

export type SidebarTab = "surnames" | "languages" | "migrations" | "dna";

interface AtlasSidebarProps {
  activeTab: SidebarTab;
  onChangeTab: (tab: SidebarTab) => void;
  // Mobile bottom-sheet control (< 768px)
  mobileOpen?: boolean;
  onCloseMobile?: () => void;
  // Surnames (Phase 1 + 5B)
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
  // DNA (Phase 3 + 5A)
  selectedHaplogroup: HaplogroupRecord | null;
  onSelectHaplogroup: (hap: HaplogroupRecord | null) => void;
  g25Matches: G25Match[];
  onSetG25Matches: (matches: G25Match[]) => void;
}

export default function AtlasSidebar({
  activeTab,
  onChangeTab,
  mobileOpen = false,
  onCloseMobile,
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
  const [isDesktopOpen, setIsDesktopOpen] = useState(true);

  const headerSubtitle =
    activeTab === "surnames"
      ? "Query 164,684 global & US Census surnames or analyze with AI."
      : activeTab === "languages"
      ? "Trace phylogenetic roots across 27,275 Glottolog 5.4 entries."
      : activeTab === "migrations"
      ? "Explore major human migration waves synced to the timeline."
      : "Correlate Y-DNA/mtDNA haplogroups, 1,872 G25 pops, and raw DNA.";

  const renderTabsAndBody = (isMobileSheet: boolean) => (
    <>
      <div className="border-b border-white/10 px-4 pt-3.5 pb-3">
        {isMobileSheet && (
          <div className="mx-auto mb-2.5 h-1 w-10 rounded-full bg-white/20" />
        )}
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Compass className="h-4 w-4 text-[#d8b56c]" />
            <span className="font-mono text-[10px] uppercase tracking-[0.22em] text-[#d8b56c]">
              Human Origins Engine
            </span>
          </div>
          {isMobileSheet ? (
            <button
              type="button"
              onClick={onCloseMobile}
              aria-label="Close Explore sheet"
              className="rounded-lg p-1.5 text-[#9c9789] transition hover:bg-white/10 hover:text-white"
            >
              <X className="h-4 w-4" />
            </button>
          ) : (
            <button
              type="button"
              onClick={() => setIsDesktopOpen(false)}
              aria-label="Collapse atlas sidebar"
              className="rounded-lg p-1 text-[#9c9789] transition hover:bg-white/10 hover:text-white"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
          )}
        </div>

        <p className="mt-1 text-xs text-[#9c9789]">{headerSubtitle}</p>

        {/* 4-Tab Switcher */}
        <div
          role="tablist"
          aria-label="Atlas intelligence modules"
          className="mt-2.5 grid grid-cols-4 gap-1 rounded-xl border border-white/10 bg-white/[0.04] p-1"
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

      {/* Tab 1: Surnames (164k DB + Gemini AI Fallback) */}
      {activeTab === "surnames" && (
        <SurnameSearchPanel
          selectedSurname={selectedSurname}
          onSelectSurname={(res) => {
            onSelectSurname(res);
            if (isMobileSheet && onCloseMobile) onCloseMobile();
          }}
        />
      )}

      {/* Tab 2: Language Roots */}
      {activeTab === "languages" && (
        <LanguagePanel
          selectedTree={selectedLanguageTree}
          isLoadingTree={isLoadingLanguageTree}
          onSelectGlottocode={onSelectGlottocode}
          onClearLanguage={onClearLanguage}
        />
      )}

      {/* Tab 3: Migration Corridors */}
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

      {/* Tab 4: DNA Correlation */}
      {activeTab === "dna" && (
        <DnaPanel
          selectedHaplogroup={selectedHaplogroup}
          onSelectHaplogroup={onSelectHaplogroup}
          g25Matches={g25Matches}
          onSetG25Matches={onSetG25Matches}
        />
      )}
    </>
  );

  return (
    <>
      {/* Desktop (>= 768px) Left Floating Collapsible Sidebar */}
      <aside className="pointer-events-none fixed left-4 top-4 bottom-24 z-20 hidden items-start md:flex">
        <div
          className={`pointer-events-auto flex max-h-full flex-col overflow-hidden rounded-2xl border border-white/12 bg-[#0b0e15]/86 shadow-[0_16px_48px_rgba(0,0,0,0.68)] backdrop-blur-xl transition-all duration-300 ${
            isDesktopOpen
              ? "w-[375px] opacity-100 lg:w-[395px]"
              : "w-0 border-transparent opacity-0 pointer-events-none"
          }`}
        >
          {renderTabsAndBody(false)}
        </div>

        {!isDesktopOpen && (
          <button
            type="button"
            onClick={() => setIsDesktopOpen(true)}
            aria-label="Open Atlas Intelligence panel"
            className="pointer-events-auto flex items-center gap-2 rounded-xl border border-white/12 bg-[#0b0e15]/88 px-3.5 py-2.5 text-xs font-medium text-[#f5efe2] shadow-2xl backdrop-blur-xl transition hover:border-[#d8b56c]/50 hover:bg-[#141925]"
          >
            <Compass className="h-4 w-4 text-[#d8b56c]" />
            <span>Atlas Explorer</span>
            <ChevronRight className="h-4 w-4 text-[#9c9789]" />
          </button>
        )}
      </aside>

      {/* Mobile (< 768px) Slide-Up Bottom Sheet (hidden by default) */}
      <aside
        aria-hidden={!mobileOpen}
        className={`fixed inset-x-0 bottom-0 z-40 flex h-[75vh] max-h-[75vh] flex-col overflow-hidden rounded-t-3xl border-t border-white/15 bg-[#0b0e15]/96 shadow-[0_-16px_48px_rgba(0,0,0,0.85)] backdrop-blur-2xl transition-transform duration-300 ease-out md:hidden ${
          mobileOpen
            ? "translate-y-0 pointer-events-auto"
            : "translate-y-full pointer-events-none"
        }`}
      >
        {renderTabsAndBody(true)}
      </aside>
    </>
  );
}
