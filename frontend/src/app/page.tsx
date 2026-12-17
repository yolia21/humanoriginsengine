"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Compass, Sparkles } from "lucide-react";
import AtlasMap from "@/components/AtlasMap";
import AtlasSidebar, { type SidebarTab } from "@/components/AtlasSidebar";
import OriginsBrief from "@/components/OriginsBrief";
import TimelineSlider from "@/components/TimelineSlider";
import {
  fetchEmpires,
  fetchLanguageTree,
  fetchMigrations,
  fetchYears,
  type EmpireFeatureCollection,
  type G25Match,
  type HaplogroupRecord,
  type LanguageTreeResponse,
  type MigrationWave,
  type SurnameResult,
} from "@/lib/api";

type MobileSheet = "none" | "explore" | "brief";

export default function HomePage() {
  const [activeTab, setActiveTab] = useState<SidebarTab>("surnames");
  const [mobileSheet, setMobileSheet] = useState<MobileSheet>("none");

  // Phase 1 state
  const [years, setYears] = useState<number[]>([]);
  const [selectedYear, setSelectedYear] = useState<number | null>(null);
  const [empires, setEmpires] = useState<EmpireFeatureCollection | null>(null);
  const [isLoadingEmpires, setIsLoadingEmpires] = useState(false);
  const [apiError, setApiError] = useState<string | null>(null);
  const [selectedSurname, setSelectedSurname] = useState<SurnameResult | null>(
    null
  );

  // Phase 2 state
  const [selectedLanguageTree, setSelectedLanguageTree] =
    useState<LanguageTreeResponse | null>(null);
  const [isLoadingLanguageTree, setIsLoadingLanguageTree] = useState(false);
  const [migrations, setMigrations] = useState<MigrationWave[]>([]);
  const [showAllMigrations, setShowAllMigrations] = useState(false);
  const [selectedMigration, setSelectedMigration] =
    useState<MigrationWave | null>(null);

  // Phase 3 / 5A state
  const [selectedHaplogroup, setSelectedHaplogroup] =
    useState<HaplogroupRecord | null>(null);
  const [g25Matches, setG25Matches] = useState<G25Match[]>([]);

  const empireCacheRef = useRef<Map<number, EmpireFeatureCollection>>(
    new Map()
  );

  useEffect(() => {
    let active = true;
    fetchYears()
      .then((availableYears) => {
        if (!active) return;
        setYears(availableYears);
        if (availableYears.length > 0) {
          const defaultYear = availableYears.includes(1279)
            ? 1279
            : availableYears[0];
          setSelectedYear(defaultYear);
        }
      })
      .catch(() => {
        if (active) {
          setApiError(
            "Could not connect to The Human Origins Engine API on port 8000."
          );
        }
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (selectedYear === null) return;
    let active = true;

    const cached = empireCacheRef.current.get(selectedYear);
    if (cached) {
      setEmpires(cached);
      setIsLoadingEmpires(false);
    } else {
      setIsLoadingEmpires(true);
      setApiError(null);
      fetchEmpires(selectedYear)
        .then((data) => {
          if (!active) return;
          empireCacheRef.current.set(selectedYear, data);
          setEmpires(data);
        })
        .catch(() => {
          if (active) {
            setApiError(
              `Failed to load empire boundaries for ${selectedYear}.`
            );
          }
        })
        .finally(() => {
          if (active) setIsLoadingEmpires(false);
        });
    }

    fetchMigrations(selectedYear)
      .then((res) => {
        if (!active) return;
        setMigrations(res.migrations);
      })
      .catch(() => {});

    return () => {
      active = false;
    };
  }, [selectedYear]);

  const handleSelectGlottocode = useCallback(async (glottocode: string) => {
    setIsLoadingLanguageTree(true);
    setApiError(null);
    try {
      const tree = await fetchLanguageTree(glottocode);
      setSelectedLanguageTree(tree);
    } catch {
      setApiError(`Failed to load Glottolog lineage tree for ${glottocode}.`);
    } finally {
      setIsLoadingLanguageTree(false);
    }
  }, []);

  const namedEmpireCount = useMemo(() => {
    if (!empires) return 0;
    const names = new Set<string>();
    for (const feat of empires.features) {
      const name =
        feat.properties?.NAME ||
        feat.properties?.PARTOF ||
        feat.properties?.SUBJECTO;
      if (typeof name === "string" && name.trim()) {
        names.add(name.trim());
      }
    }
    return names.size;
  }, [empires]);

  return (
    <main className="relative h-screen w-screen overflow-hidden bg-[#07090d]">
      {/* Centerpiece Full-Screen Map */}
      <AtlasMap
        empires={empires}
        selectedSurname={selectedSurname}
        onClearSurname={() => setSelectedSurname(null)}
        languageTree={selectedLanguageTree}
        onClearLanguage={() => setSelectedLanguageTree(null)}
        migrations={migrations}
        showAllMigrations={showAllMigrations}
        selectedMigration={selectedMigration}
        onClearMigration={() => setSelectedMigration(null)}
        selectedHaplogroup={selectedHaplogroup}
        onClearHaplogroup={() => setSelectedHaplogroup(null)}
        g25Matches={g25Matches}
        onClearG25={() => setG25Matches([])}
      />

      {/* Mobile (< 768px) Floating Toggle Buttons: Explore & Origins Brief */}
      <div className="pointer-events-none fixed left-3 top-3 z-20 flex items-center gap-2 md:hidden">
        <button
          type="button"
          onClick={() =>
            setMobileSheet((cur) => (cur === "explore" ? "none" : "explore"))
          }
          className={`pointer-events-auto flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-medium shadow-2xl backdrop-blur-xl transition ${
            mobileSheet === "explore"
              ? "border-[#d8b56c] bg-[#d8b56c]/25 text-[#fff4d6]"
              : "border-white/15 bg-[#0b0e15]/88 text-[#f5efe2] hover:border-[#d8b56c]/50"
          }`}
        >
          <Compass className="h-3.5 w-3.5 text-[#d8b56c]" />
          <span>Explore</span>
        </button>

        <button
          type="button"
          onClick={() =>
            setMobileSheet((cur) => (cur === "brief" ? "none" : "brief"))
          }
          className={`pointer-events-auto flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-medium shadow-2xl backdrop-blur-xl transition ${
            mobileSheet === "brief"
              ? "border-[#d8b56c] bg-[#d8b56c]/25 text-[#fff4d6]"
              : "border-[#d8b56c]/40 bg-[#0b0e15]/88 text-[#f5e1b3] hover:border-[#d8b56c]"
          }`}
        >
          <Sparkles className="h-3.5 w-3.5 text-[#d8b56c]" />
          <span>Origins Brief</span>
        </button>
      </div>

      {/* Mobile (< 768px) Backdrop Scrim when a bottom sheet is open */}
      {mobileSheet !== "none" && (
        <button
          type="button"
          aria-label="Close mobile panel"
          onClick={() => setMobileSheet("none")}
          className="fixed inset-0 z-30 bg-black/45 backdrop-blur-[1.5px] md:hidden"
        />
      )}

      {/* Left Collapsible 4-Tab Intelligence Sidebar (Desktop) + Slide-Up Sheet (Mobile) */}
      <AtlasSidebar
        activeTab={activeTab}
        onChangeTab={setActiveTab}
        mobileOpen={mobileSheet === "explore"}
        onCloseMobile={() => setMobileSheet("none")}
        selectedSurname={selectedSurname}
        onSelectSurname={setSelectedSurname}
        selectedLanguageTree={selectedLanguageTree}
        isLoadingLanguageTree={isLoadingLanguageTree}
        onSelectGlottocode={handleSelectGlottocode}
        onClearLanguage={() => setSelectedLanguageTree(null)}
        migrations={migrations}
        selectedYear={selectedYear}
        showAllMigrations={showAllMigrations}
        onToggleShowAllMigrations={setShowAllMigrations}
        selectedMigration={selectedMigration}
        onSelectMigration={setSelectedMigration}
        selectedHaplogroup={selectedHaplogroup}
        onSelectHaplogroup={setSelectedHaplogroup}
        g25Matches={g25Matches}
        onSetG25Matches={setG25Matches}
      />

      {/* Right Floating Grounded AI Historian Brief (Desktop) + Slide-Up Sheet (Mobile) */}
      <OriginsBrief
        year={selectedYear}
        selectedSurname={selectedSurname}
        selectedLanguageTree={selectedLanguageTree}
        selectedHaplogroup={selectedHaplogroup}
        g25TopMatch={g25Matches[0] ?? null}
        mobileOpen={mobileSheet === "brief"}
        onCloseMobile={() => setMobileSheet("none")}
      />

      {/* Floating Bottom Historical Timeline Slider */}
      <TimelineSlider
        years={years}
        selectedYear={selectedYear}
        onSelectYear={setSelectedYear}
        isLoading={isLoadingEmpires}
        empireCount={namedEmpireCount}
      />

      {/* Subtle API Error Banner */}
      {apiError && (
        <div className="fixed right-3 top-14 z-30 max-w-xs rounded-xl border border-red-400/30 bg-[#1a0d10]/90 px-3.5 py-2 text-xs text-red-200 shadow-2xl backdrop-blur-md md:right-16 md:top-5 md:max-w-sm md:px-4 md:py-2.5">
          {apiError}
        </div>
      )}
    </main>
  );
}
